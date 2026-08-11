"""Streamlit chat UI for the partner-empowerment agent."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from deployment_security import server_api_key
from partner_agent import PartnerAgentError, TOOL_SCHEMAS, run_partner_agent


WELCOME = """你好，我是你的葡萄牙电商合伙人 Harness。

你只需要给目标，我会自己判断要调用哪些工具、观察结果并继续补证。例如：**“开放搜索葡萄牙市场，找 3 个仓库外的新候选；至少从两个角度搜索，再查 Trends 并说明还缺哪些成本和合规事实。”**按钮不会决定我的流程。"""


def _render_audit(audit: list[dict]) -> None:
    if not audit:
        return
    with st.expander("本次调用的业务工具", expanded=False):
        for item in audit:
            state = "成功" if item.get("ok") else "失败"
            step = item.get("step", "-")
            st.markdown(f"**Step {step} · `{item.get('tool')}` · {state}**")
            st.code(str(item.get("arguments")), language=None)
            if item.get("observation"):
                st.json(item["observation"], expanded=False)


def render_partner_agent(repo_root: Path) -> None:
    """Render the partner agent and stop before the manual dashboard is built."""
    st.markdown(
        """
        <div style="padding:1rem 1.1rem;border:1px solid #d9e3df;border-radius:14px;background:#f7faf9;margin:.8rem 0 1rem">
          <strong>Harness 模式：</strong>给目标 → Agent 动态选择工具 → 读取观察结果 → 继续补证 → 汇总结论。朋友补真实数据并做最终决定。
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("Agent 模型")
        deployed_api_key = server_api_key()
        if deployed_api_key:
            agent_api_key = deployed_api_key
            st.success("已连接服务器端模型凭据，密钥不会发送到浏览器。")
        else:
            agent_api_key = st.text_input(
                "API Key（仅当前会话）",
                value="",
                type="password",
                key="partner_agent_api_key",
            )
        agent_base_url = st.text_input(
            "OpenAI 兼容 Base URL",
            value=os.getenv(
                "DEEPSEEK_BASE_URL",
                os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com"),
            ),
            key="partner_agent_base_url",
        )
        agent_model = st.text_input(
            "支持工具调用的模型",
            value=os.getenv(
                "DEEPSEEK_MODEL",
                os.getenv("OPENAI_MODEL", "deepseek-v4-flash"),
            ),
            key="partner_agent_model",
        )
        st.caption("已按 DeepSeek 官方 OpenAI 兼容接口配置；模型必须支持 tool/function calling。")
        if st.button("清空对话", width="stretch", key="clear_partner_agent"):
            st.session_state.partner_agent_history = []
            st.session_state.partner_agent_reports = []
            st.rerun()

    if "partner_agent_history" not in st.session_state:
        st.session_state.partner_agent_history = []
    if "partner_agent_reports" not in st.session_state:
        st.session_state.partner_agent_reports = []
    tool_names = [item["function"]["name"] for item in TOOL_SCHEMAS]
    st.caption(f"当前动态工具注册表（{len(tool_names)}）：" + " · ".join(tool_names))

    with st.chat_message("assistant"):
        st.markdown(WELCOME)
    for item in st.session_state.partner_agent_history:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
            if item["role"] == "assistant":
                _render_audit(item.get("audit", []))

    question = st.chat_input("给 Agent 一个目标，例如：开放搜索葡萄牙市场并找 3 个新候选")

    if question:
        previous = [
            {"role": item["role"], "content": item["content"]}
            for item in st.session_state.partner_agent_history
        ]
        st.session_state.partner_agent_history.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Harness 正在规划、调用工具并检查证据…"):
                    outcome = run_partner_agent(
                        question,
                        history=previous,
                        api_key=agent_api_key,
                        base_url=agent_base_url,
                        model=agent_model,
                        repo_root=repo_root,
                    )
                st.markdown(outcome["answer"])
                _render_audit(outcome["audit"])
                st.session_state.partner_agent_history.append(
                    {
                        "role": "assistant",
                        "content": outcome["answer"],
                        "audit": outcome["audit"],
                    }
                )
                st.session_state.partner_agent_reports.extend(outcome["reports"])
            except PartnerAgentError as exc:
                message = f"Agent 暂时无法完成：{exc}"
                st.error(message)
                st.session_state.partner_agent_history.append(
                    {"role": "assistant", "content": message, "audit": []}
                )

    if st.session_state.partner_agent_reports:
        latest = st.session_state.partner_agent_reports[-1]
        st.download_button(
            "下载最近生成的合伙人报告",
            data=latest["content"].encode("utf-8"),
            file_name=f"{latest['sku_id']}-partner-agent-report.md",
            mime="text/markdown",
            type="primary",
            width="stretch",
        )

    st.caption("Agent 可读取仓库、开放搜索并做模拟；网页结果只是线索。采购、上架、投放和合规签字始终由人确认。")
