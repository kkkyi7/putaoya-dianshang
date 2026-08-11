"""Small provider-neutral tool-calling harness.

The harness owns the goal → tool → observation loop. Business modules only
register tools; they do not hard-code which tool must run for a given prompt.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

import requests


class HarnessError(RuntimeError):
    """Provider, protocol, or bounded-loop failure."""


ToolHandler = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class RegisteredTool:
    schema: dict[str, Any]
    handler: ToolHandler

    @property
    def name(self) -> str:
        return str(self.schema["function"]["name"])


class ToolRegistry:
    """Allow-listed tools exposed to a model at runtime."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(self, schema: dict[str, Any], handler: ToolHandler) -> None:
        tool = RegisteredTool(schema=schema, handler=handler)
        if not tool.name:
            raise ValueError("Tool name is required")
        if tool.name in self._tools:
            raise ValueError(f"Duplicate tool: {tool.name}")
        self._tools[tool.name] = tool

    @property
    def schemas(self) -> list[dict[str, Any]]:
        return [item.schema for item in self._tools.values()]

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._tools)

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in self._tools:
            raise HarnessError(f"Tool is not registered: {name}")
        return self._tools[name].handler(arguments)


def _observation_summary(result: dict[str, Any]) -> dict[str, Any]:
    """Keep the UI trace useful without duplicating full tool payloads."""
    preferred = (
        "status",
        "sku_id",
        "name_zh",
        "decision",
        "score",
        "contribution_eur",
        "contribution_rate",
        "evidence_status",
    )
    summary = {key: result[key] for key in preferred if key in result}
    if "candidates" in result:
        summary["candidate_count"] = len(result["candidates"])
    if "comparison" in result:
        summary["compared_count"] = len(result["comparison"])
    if "metrics" in result:
        summary["trend_keywords"] = list(result["metrics"])
    if "results" in result:
        summary["query"] = result.get("query")
        summary["search_result_count"] = len(result["results"])
        summary["result_titles"] = [
            item.get("title") for item in result["results"][:5]
        ]
    if result.get("error"):
        summary["error"] = result["error"]
    return summary


class AgentHarness:
    """Run a bounded autonomous loop over a dynamic tool registry."""

    def __init__(
        self,
        *,
        system_prompt: str,
        registry: ToolRegistry,
        api_key: str,
        base_url: str,
        model: str,
        max_steps: int = 8,
        post: Callable[..., Any] = requests.post,
    ) -> None:
        self.system_prompt = system_prompt
        self.registry = registry
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_steps = max_steps
        self.post = post

    def run(
        self,
        goal: str,
        *,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        if not goal.strip():
            raise HarnessError("Goal cannot be empty")
        if not self.base_url or not self.model:
            raise HarnessError("Model and OpenAI-compatible base URL are required")

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt}
        ]
        for item in (history or [])[-10:]:
            if item.get("role") in {"user", "assistant"} and item.get("content"):
                messages.append({"role": item["role"], "content": item["content"]})
        messages.append({"role": "user", "content": goal.strip()})

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        audit: list[dict[str, Any]] = []
        artifacts: list[dict[str, str]] = []

        for step in range(1, self.max_steps + 1):
            payload: dict[str, Any] = {
                "model": self.model,
                "temperature": 0.2,
                "messages": messages,
                "tools": self.registry.schemas,
                "tool_choice": "auto",
            }
            if "api.deepseek.com" in self.base_url.lower():
                payload["thinking"] = {"type": "disabled"}

            response = self.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=60,
            )
            try:
                response.raise_for_status()
                message = response.json()["choices"][0]["message"]
            except Exception as exc:
                detail = getattr(response, "text", "")
                raise HarnessError(
                    f"Model request failed: {detail[:300] or type(exc).__name__}"
                ) from exc

            tool_calls = message.get("tool_calls") or []
            if not tool_calls:
                answer = str(message.get("content") or "").strip()
                if not answer:
                    raise HarnessError("Model returned neither an answer nor a tool call")
                return {
                    "answer": answer,
                    "audit": audit,
                    "artifacts": artifacts,
                    "steps": step,
                    "available_tools": self.registry.names,
                }

            assistant_message: dict[str, Any] = {
                "role": "assistant",
                "content": message.get("content") or "",
                "tool_calls": tool_calls,
            }
            if message.get("reasoning_content") is not None:
                assistant_message["reasoning_content"] = message["reasoning_content"]
            messages.append(assistant_message)

            for call in tool_calls:
                function = call.get("function", {})
                name = str(function.get("name", ""))
                raw_arguments = function.get("arguments") or "{}"
                try:
                    arguments = (
                        raw_arguments
                        if isinstance(raw_arguments, dict)
                        else json.loads(raw_arguments)
                    )
                    result = self.registry.execute(name, arguments)
                    audit.append(
                        {
                            "step": step,
                            "tool": name,
                            "arguments": arguments,
                            "ok": True,
                            "observation": _observation_summary(result),
                        }
                    )
                    if result.get("report_markdown"):
                        artifacts.append(
                            {
                                "kind": "selection_report",
                                "sku_id": str(result.get("sku_id", "report")),
                                "content": str(result["report_markdown"]),
                            }
                        )
                except Exception as exc:
                    result = {"error": str(exc)}
                    audit.append(
                        {
                            "step": step,
                            "tool": name,
                            "arguments": raw_arguments,
                            "ok": False,
                            "error": str(exc),
                            "observation": {"error": str(exc)},
                        }
                    )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", name),
                        "name": name,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        raise HarnessError(
            f"Goal was not completed within the {self.max_steps}-step safety limit"
        )
