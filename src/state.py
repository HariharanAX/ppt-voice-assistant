from __future__ import annotations

import streamlit as st


def init_state() -> None:
    st.session_state.setdefault("current_slide", 1)
    st.session_state.setdefault("active_presentation_id", None)
    st.session_state.setdefault("latest_audio", None)
    st.session_state.setdefault("last_answer", "")
    st.session_state.setdefault("last_audio", None)
    st.session_state.setdefault("last_confidence", 0.0)
    st.session_state.setdefault("last_nav_slide", 0)
    st.session_state.setdefault("last_error", "")
    st.session_state.setdefault("_last_processed_q", "")
    st.session_state.setdefault("last_transcript", "")


def set_current_slide(index: int, total_slides: int) -> int:
    index = max(1, min(index, total_slides))
    st.session_state["current_slide"] = index
    return index
