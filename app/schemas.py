"""Normalized data structures shared between the extractor, LLM module, and API."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class BoundingBox(BaseModel):
    min: list[float]
    max: list[float]
    width: float
    height: float
    depth: Optional[float] = None  # 3D formats only (e.g. STEP)


class CadExtraction(BaseModel):
    """Everything directly extracted from the CAD file. No inferred values."""

    file_name: str
    file_format: str
    format_version: Optional[str] = None  # DXF version code, or STEP schema name
    units: Optional[str] = None
    layer_count: Optional[int] = None
    layers: list[str] = []
    entity_counts: dict[str, int] = {}
    total_entities: Optional[int] = None
    bounding_box: Optional[BoundingBox] = None
    product_name: Optional[str] = None  # STEP PRODUCT entity, if present
    warnings: list[str] = []


class LlmAnalysis(BaseModel):
    """AI-generated interpretation, always clearly separated from CadExtraction."""

    summary: str
    key_observations: list[str] = []
    missing_information: list[str] = []
    engineering_considerations: list[str] = []
    assumptions: list[str] = []
    error: Optional[str] = None


class AnalyzeResponse(BaseModel):
    status: str  # "success" | "error"
    extraction: Optional[CadExtraction] = None
    analysis: Optional[LlmAnalysis] = None
    errors: list[str] = []
