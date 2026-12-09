import asyncio
import pytest
from app import llm


def test_missing_groq_key(monkeypatch):
    monkeypatch.setattr(llm.settings, "groq_api_key", "")
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        asyncio.run(llm.generate_answer("Question", []))
