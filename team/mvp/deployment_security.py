"""Small security helpers shared by the local and deployed Streamlit UI."""

from __future__ import annotations

import hmac
import os
from collections.abc import Mapping


def server_api_key(environ: Mapping[str, str] | None = None) -> str:
    """Return a server-side provider key without exposing it through a widget."""
    values = os.environ if environ is None else environ
    return (
        values.get("DEEPSEEK_API_KEY", "").strip()
        or values.get("OPENAI_API_KEY", "").strip()
    )


def access_password(environ: Mapping[str, str] | None = None) -> str:
    """Return the optional password protecting a public deployment."""
    values = os.environ if environ is None else environ
    return values.get("APP_ACCESS_PASSWORD", "").strip()


def password_matches(candidate: str, expected: str) -> bool:
    """Compare access passwords without leaking prefix timing information."""
    return bool(expected) and hmac.compare_digest(candidate, expected)
