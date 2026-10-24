"""LLM analysis of extracted CAD data. Input is strictly the extracted fields —
the model is never asked to invent dimensions or metadata that weren't extracted."""
from __future__ import annotations

import json
import os

from google import genai
from google.genai import types

from app.schemas import CadExtraction, LlmAnalysis

_SYSTEM_INSTRUCTION = (
    "You are a CAD/engineering drawing analyst. You will be given ONLY data that was "
    "programmatically extracted from a DXF or STEP file. Do not invent or estimate any numeric "
    "value, dimension, or metadata field that is not present in the input — if something "
    "is missing, say so under missing_information instead of guessing. Anything in "
    "engineering_considerations that is an interpretation rather than a directly extracted "
    "fact must also be listed in assumptions, in your own words. "
    "Respond with JSON only, matching this schema: "
    '{"summary": str, "key_observations": [str], "missing_information": [str], '
    '"engineering_considerations": [str], "assumptions": [str]}'
)


def _build_prompt(extraction: CadExtraction) -> str:
    # Only pass through fields that were actually extracted; omit None values entirely
    # rather than passing "null" which invites the model to fill them in.
    facts = extraction.model_dump(exclude_none=True, exclude={"warnings"})
    payload = {"extracted_facts": facts, "extraction_warnings": extraction.warnings}
    return json.dumps(payload)


def analyze(extraction: CadExtraction) -> LlmAnalysis:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return LlmAnalysis(summary="", error="GEMINI_API_KEY is not configured.")

    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")

    try:
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=45_000))
        response = client.models.generate_content(
            model=model_name,
            contents=_build_prompt(extraction),
            config=types.GenerateContentConfig(
                system_instruction=_SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
            ),
        )
        data = json.loads(response.text)
        return LlmAnalysis(
            summary=data.get("summary", ""),
            key_observations=data.get("key_observations", []),
            missing_information=data.get("missing_information", []),
            engineering_considerations=data.get("engineering_considerations", []),
            assumptions=data.get("assumptions", []),
        )
    except json.JSONDecodeError as exc:
        return LlmAnalysis(summary="", error=f"LLM returned unparseable output: {exc}")
    except Exception as exc:  # network/auth/provider errors must not crash the request
        return LlmAnalysis(summary="", error=f"LLM analysis failed: {exc}")
