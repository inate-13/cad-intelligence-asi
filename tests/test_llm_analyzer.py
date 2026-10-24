import os

from app.llm_analyzer import analyze
from app.schemas import CadExtraction


def test_analyze_without_api_key_degrades_gracefully(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    extraction = CadExtraction(file_name="x.dxf", file_format="DXF")
    result = analyze(extraction)
    assert result.error is not None
    assert result.summary == ""
