from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class PresentationStatus(str, Enum):
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class IntentType(str, Enum):
    NEXT = "NEXT"
    PREV = "PREV"
    ABSOLUTE_INDEX = "ABSOLUTE_INDEX"
    SEMANTIC_TARGET = "SEMANTIC_TARGET"
    FIRST = "FIRST"
    LAST = "LAST"
    UNKNOWN = "UNKNOWN"


@dataclass
class PresentationIngestResult:
    presentation_id: str
    num_slides: int
    status: PresentationStatus


@dataclass
class NavigationIntent:
    type: IntentType
    value: Optional[int | str] = None


@dataclass
class ChunkContext:
    slide_index: int
    chunk_text: str
    score: float
