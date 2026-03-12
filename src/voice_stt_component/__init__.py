from __future__ import annotations

from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component(
    "voice_stt_component",
    path=str((Path(__file__).parent / "frontend").resolve()),
)


def stt_button(label: str, key: str) -> str:
    result = _component(label=label, key=key, default="")
    return result or ""
