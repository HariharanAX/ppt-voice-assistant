from __future__ import annotations

import re

from src.embed_store import semantic_slide_match
from src.models import IntentType, NavigationIntent


_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}


def parse_navigation_command(text: str) -> NavigationIntent:
    t = text.strip().lower()
    if not t:
        return NavigationIntent(IntentType.UNKNOWN)

    if any(k in t for k in ["next slide", "next", "forward"]):
        return NavigationIntent(IntentType.NEXT)
    if any(k in t for k in ["previous slide", "prev", "back", "go back"]):
        return NavigationIntent(IntentType.PREV)
    if "first slide" in t or t == "first":
        return NavigationIntent(IntentType.FIRST)
    if "last slide" in t or t == "last":
        return NavigationIntent(IntentType.LAST)

    m = re.search(r"(?:slide\s+)?(\d{1,3})", t)
    if m:
        return NavigationIntent(IntentType.ABSOLUTE_INDEX, int(m.group(1)))

    for word, value in _NUMBER_WORDS.items():
        if re.search(rf"\bslide\s+{word}\b", t):
            return NavigationIntent(IntentType.ABSOLUTE_INDEX, value)

    if any(k in t for k in ["go to", "open", "jump to", "take me to", "show"]):
        cleaned = re.sub(r"\b(go to|open|jump to|take me to|show|slide)\b", "", t).strip()
        if cleaned:
            return NavigationIntent(IntentType.SEMANTIC_TARGET, cleaned)

    return NavigationIntent(IntentType.SEMANTIC_TARGET, t)


def resolve_slide(
    intent: NavigationIntent,
    current_slide: int,
    total_slides: int,
    *,
    database_url: str,
    api_key: str,
    base_url: str,
    embedding_model: str,
    presentation_id: str,
) -> tuple[int, float]:
    if intent.type == IntentType.NEXT:
        return min(total_slides, current_slide + 1), 1.0
    if intent.type == IntentType.PREV:
        return max(1, current_slide - 1), 1.0
    if intent.type == IntentType.FIRST:
        return 1, 1.0
    if intent.type == IntentType.LAST:
        return total_slides, 1.0
    if intent.type == IntentType.ABSOLUTE_INDEX and isinstance(intent.value, int):
        return max(1, min(total_slides, intent.value)), 1.0
    if intent.type == IntentType.SEMANTIC_TARGET and isinstance(intent.value, str):
        results = semantic_slide_match(
            database_url, api_key, base_url, embedding_model, presentation_id, intent.value, top_k=2
        )
        if not results:
            return current_slide, 0.0
        best_idx, best_dist = results[0]
        confidence = max(0.0, min(1.0, 1.0 - best_dist))
        return max(1, min(total_slides, best_idx)), confidence
    return current_slide, 0.0
