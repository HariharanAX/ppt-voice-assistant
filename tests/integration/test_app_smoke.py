from __future__ import annotations

import os

import pytest


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL not set")
def test_env_contract_present() -> None:
    assert "XAI_API_KEY" in os.environ
