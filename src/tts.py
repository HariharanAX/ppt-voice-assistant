from __future__ import annotations

import asyncio
import hashlib
import io
from pathlib import Path
    
import edge_tts
from gtts import gTTS

_DEFAULT_EDGE_VOICE = "en-IN-NeerjaNeural"
_DEFAULT_EDGE_RATE = "-8%"
_DEFAULT_EDGE_PITCH = "-2Hz"
_DEFAULT_EDGE_VOLUME = "+0%"


def _cache_key(text: str, voice: str, rate: str, pitch: str, volume: str) -> str:
    payload = f"{text}|voice={voice}|rate={rate}|pitch={pitch}|volume={volume}|engine=edge-tts"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def _edge_audio(text: str, voice: str, rate: str, pitch: str, volume: str) -> bytes:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        volume=volume,
    )
    audio = bytearray()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            audio.extend(chunk.get("data", b""))
    return bytes(audio)


def _run_async(coro: asyncio.Future) -> bytes:
    try:
        return asyncio.run(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


def _speak_edge_tts(text: str, voice: str, rate: str, pitch: str, volume: str) -> bytes:
    selected_voice = voice or _DEFAULT_EDGE_VOICE
    return _run_async(_edge_audio(text, selected_voice, rate, pitch, volume))


def _speak_gtts(text: str) -> bytes:
    tts = gTTS(text=text, lang="en", tld="com")
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    return buf.getvalue()


def speak(
    text: str,
    cache_dir: Path,
    edge_tts_voice: str = _DEFAULT_EDGE_VOICE,
    edge_tts_rate: str = _DEFAULT_EDGE_RATE,
    edge_tts_pitch: str = _DEFAULT_EDGE_PITCH,
    edge_tts_volume: str = _DEFAULT_EDGE_VOLUME,
) -> bytes:
    cache_dir.mkdir(parents=True, exist_ok=True)

    selected_voice = edge_tts_voice or _DEFAULT_EDGE_VOICE
    selected_rate = edge_tts_rate or _DEFAULT_EDGE_RATE
    selected_pitch = edge_tts_pitch or _DEFAULT_EDGE_PITCH
    selected_volume = edge_tts_volume or _DEFAULT_EDGE_VOLUME

    digest = _cache_key(text, selected_voice, selected_rate, selected_pitch, selected_volume)
    cache_file = cache_dir / f"{digest}.mp3"
    if cache_file.exists():
        return cache_file.read_bytes()

    try:
        audio = _speak_edge_tts(text, selected_voice, selected_rate, selected_pitch, selected_volume)
    except Exception:
        audio = _speak_gtts(text)

    cache_file.write_bytes(audio)
    return audio
