from __future__ import annotations

from src.commands import parse_navigation_command, resolve_slide
from src.models import IntentType


def test_parse_absolute_slide_number() -> None:
    intent = parse_navigation_command("go to slide 3")
    assert intent.type == IntentType.ABSOLUTE_INDEX
    assert intent.value == 3


def test_parse_next() -> None:
    intent = parse_navigation_command("next slide")
    assert intent.type == IntentType.NEXT


def test_parse_semantic_target() -> None:
    intent = parse_navigation_command("go to market analysis")
    assert intent.type == IntentType.SEMANTIC_TARGET
    assert intent.value == "market analysis"


def test_slide_bounds_prev_and_next() -> None:
    prev_slide, _ = resolve_slide(
        parse_navigation_command("previous slide"),
        current_slide=1,
        total_slides=10,
        database_url="",
        api_key="",
        base_url="",
        embedding_model="",
        presentation_id="",
    )
    next_slide, _ = resolve_slide(
        parse_navigation_command("next slide"),
        current_slide=10,
        total_slides=10,
        database_url="",
        api_key="",
        base_url="",
        embedding_model="",
        presentation_id="",
    )
    assert prev_slide == 1
    assert next_slide == 10


def test_semantic_resolver(monkeypatch) -> None:
    def fake_match(*args, **kwargs):
        return [(4, 0.1)]

    monkeypatch.setattr("src.commands.semantic_slide_match", fake_match)
    slide, confidence = resolve_slide(
        parse_navigation_command("go to pricing"),
        current_slide=1,
        total_slides=10,
        database_url="db",
        api_key="k",
        base_url="https://api.x.ai/v1",
        embedding_model="text-embedding-3-small",
        presentation_id="p",
    )
    assert slide == 4
    assert confidence > 0.8
