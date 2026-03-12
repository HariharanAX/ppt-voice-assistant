from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str
    xai_api_key: str
    xai_base_url: str
    xai_chat_model: str
    app_data_dir: Path
    edge_tts_voice: str
    edge_tts_rate: str
    edge_tts_pitch: str
    edge_tts_volume: str

    @property
    def uploads_dir(self) -> Path:
        return self.app_data_dir / "uploads" / "current"

    @property
    def slides_dir(self) -> Path:
        return self.app_data_dir / "slides" / "current"

    @property
    def audio_cache_dir(self) -> Path:
        return self.app_data_dir / "audio_cache"


def load_settings() -> Settings:
    load_dotenv()

    database_url = os.getenv("DATABASE_URL", "")
    xai_api_key = os.getenv("XAI_API_KEY", "")
    xai_base_url = os.getenv("XAI_BASE_URL", "https://api.groq.com/openai/v1")
    xai_chat_model = os.getenv("XAI_CHAT_MODEL", "llama-3.3-70b-versatile")
    app_data_dir = Path(os.getenv("APP_DATA_DIR", "./data")).resolve()
    edge_tts_voice = os.getenv("EDGE_TTS_VOICE", "en-IN-NeerjaNeural")
    edge_tts_rate = os.getenv("EDGE_TTS_RATE", "-8%")
    edge_tts_pitch = os.getenv("EDGE_TTS_PITCH", "-2Hz")
    edge_tts_volume = os.getenv("EDGE_TTS_VOLUME", "+0%")

    app_data_dir.mkdir(parents=True, exist_ok=True)

    return Settings(
        database_url=database_url,
        xai_api_key=xai_api_key,
        xai_base_url=xai_base_url,
        xai_chat_model=xai_chat_model,
        app_data_dir=app_data_dir,
        edge_tts_voice=edge_tts_voice,
        edge_tts_rate=edge_tts_rate,
        edge_tts_pitch=edge_tts_pitch,
        edge_tts_volume=edge_tts_volume,
    )
