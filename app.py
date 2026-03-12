from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError
import tempfile
from pathlib import Path

import streamlit as st

from src.config import load_settings
from src.db import ensure_db, get_conn
from src.ppt_ingest import ingest_presentation
from src.rag import answer_with_navigation
from src.state import init_state, set_current_slide
from src.tts import speak
from src.voice_stt_component import stt_button


st.set_page_config(page_title="PPT Voice Assistant", layout="wide")
settings = load_settings()
init_state()


if settings.database_url:
    try:
        ensure_db(settings.database_url)
    except Exception as exc:  # pragma: no cover
        st.error(f"Database bootstrap failed: {exc}")


st.title("PPT Voice Assistant")
st.caption("Upload one PPT, ask by voice, navigate by voice.")

_TTS_TIMEOUT_SECONDS = 4


def _active_presentation_meta() -> tuple[str | None, int]:
    pid = st.session_state.get("active_presentation_id")
    if not pid or not settings.database_url:
        return None, 0
    with get_conn(settings.database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM presentations WHERE id = %s", (pid,))
            row = cur.fetchone()
            if not row or row[0] != "ready":
                return pid, 0
            cur.execute("SELECT COUNT(*) FROM slides WHERE presentation_id = %s", (pid,))
            total = int(cur.fetchone()[0])
            return pid, total


def _slide_image(pid: str, index: int) -> str | None:
    with get_conn(settings.database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT image_path FROM slides WHERE presentation_id = %s AND slide_index = %s",
                (pid, index),
            )
            row = cur.fetchone()
            return row[0] if row else None


def _generate_audio_with_timeout(answer: str) -> bytes | None:
    if not answer.strip():
        return None

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(
            speak,
            answer,
            settings.audio_cache_dir,
            settings.edge_tts_voice,
            settings.edge_tts_rate,
            settings.edge_tts_pitch,
            settings.edge_tts_volume,
        )
        try:
            return future.result(timeout=_TTS_TIMEOUT_SECONDS)
        except TimeoutError:
            return None
        except Exception:
            return None


with st.sidebar:
    st.header("Upload")
    uploaded = st.file_uploader("PPT file", type=["ppt", "pptx"])
    can_ingest = all(
        [
            settings.database_url,
            settings.xai_api_key,
        ]
    )
    if not can_ingest:
        st.warning("Set DATABASE_URL and XAI_API_KEY to enable ingestion.")

    if uploaded and st.button("Process PPT", use_container_width=True, disabled=not can_ingest):
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded.name).suffix) as tmp:
            tmp.write(uploaded.read())
            tmp_path = tmp.name
        with st.spinner("Parsing and indexing slides..."):
            try:
                result = ingest_presentation(
                    tmp_path,
                    database_url=settings.database_url,
                    api_key=settings.xai_api_key,
                    base_url=settings.xai_base_url,
                    embedding_model="local",
                    uploads_dir=settings.uploads_dir,
                    slides_dir=settings.slides_dir,
                )
                st.session_state["active_presentation_id"] = result.presentation_id
                st.session_state["current_slide"] = 1
                st.session_state["last_answer"] = ""
                st.session_state["last_audio"] = None
                st.session_state["last_error"] = ""
                st.success(f"Ready: {result.num_slides} slides indexed")
            except Exception as exc:
                st.error(f"Ingestion failed: {exc}")

pid, total_slides = _active_presentation_meta()

left, right = st.columns([1.65, 1.0])

with left:
    st.subheader("Slide Viewer")
    if not pid or total_slides == 0:
        st.info("Upload and process a PPT to start.")
    else:
        cur = set_current_slide(st.session_state["current_slide"], total_slides)
        image = _slide_image(pid, cur)
        st.caption(f"Slide {cur} / {total_slides}")
        if image and Path(image).exists():
            st.image(image, use_container_width=True)
        else:
            st.warning("Slide image not found.")

        # Manual navigation buttons
        prev_col, next_col = st.columns(2)
        with prev_col:
            if st.button("⬅ Previous", use_container_width=True, disabled=(cur <= 1)):
                st.session_state["current_slide"] = cur - 1
                st.rerun()
        with next_col:
            if st.button("Next ➡", use_container_width=True, disabled=(cur >= total_slides)):
                st.session_state["current_slide"] = cur + 1
                st.rerun()

with right:
    st.subheader("Voice Controls")
    has_session = bool(pid and total_slides > 0)

    if not has_session:
        st.warning("No active presentation.")

    transcript = stt_button("🎤 Push to Ask", key="ask_btn") if has_session else ""

    # Process new voice input
    if transcript and len(transcript.strip()) >= 2:
        # Only process if this is a new question (avoid rerun loops)
        if transcript != st.session_state.get("_last_processed_q"):
            st.session_state["_last_processed_q"] = transcript
            st.session_state["last_transcript"] = transcript
            st.session_state["last_audio"] = None
            st.session_state["last_error"] = ""

            with st.spinner("Searching slides and answering..."):
                try:
                    best_slide, answer, confidence = answer_with_navigation(
                        transcript,
                        database_url=settings.database_url,
                        api_key=settings.xai_api_key,
                        base_url=settings.xai_base_url,
                        chat_model=settings.xai_chat_model,
                        embedding_model="local",
                        presentation_id=pid,
                    )

                    if confidence >= 0.30:
                        st.session_state["current_slide"] = best_slide

                    st.session_state["last_answer"] = answer
                    st.session_state["last_confidence"] = confidence
                    st.session_state["last_nav_slide"] = best_slide
                    st.session_state["last_audio"] = _generate_audio_with_timeout(answer)
                except Exception as exc:
                    st.session_state["last_answer"] = "I could not generate an answer for that question."
                    st.session_state["last_confidence"] = 0.0
                    st.session_state["last_nav_slide"] = 0
                    st.session_state["last_audio"] = None
                    st.session_state["last_error"] = str(exc)

            # Rerun once to update slide viewer
            st.rerun()

    # Display last result (persists across reruns without re-triggering)
    if st.session_state.get("last_transcript"):
        st.divider()    
        st.caption("You asked:")
        st.code(st.session_state["last_transcript"])

    if st.session_state.get("last_answer"):
        conf = st.session_state.get("last_confidence", 0)
        nav = st.session_state.get("last_nav_slide", 0)
        if conf >= 0.30:
            st.success(f"Navigated to slide {nav}")
        else:
            st.warning("No strong match — answered from current slide")

        st.markdown(f"**Answer:** {st.session_state['last_answer']}")

        if st.session_state.get("last_audio"):
            st.audio(st.session_state["last_audio"], format="audio/mp3", autoplay=True)

    if st.session_state.get("last_error"):
        st.caption(f"Details: {st.session_state['last_error']}")
