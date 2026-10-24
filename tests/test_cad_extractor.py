from pathlib import Path

import pytest

from app.cad_extractor import CadExtractionError, extract, extract_dxf, extract_step

SAMPLE = Path(__file__).parent.parent / "sample_files" / "sample.dxf"
MALFORMED = Path(__file__).parent.parent / "sample_files" / "malformed.dxf"
STEP_SAMPLE = Path(__file__).parent.parent / "sample_files" / "sample.step"
STEP_MALFORMED = Path(__file__).parent.parent / "sample_files" / "malformed.step"


def test_extract_valid_dxf():
    result = extract_dxf(SAMPLE, "sample.dxf")
    assert result.file_format == "DXF"
    assert result.units == "Millimeters"
    assert "WALLS" in result.layers
    assert result.entity_counts["LINE"] == 4
    assert result.total_entities == 7
    assert result.bounding_box is not None
    assert result.bounding_box.width == 200.0
    assert result.warnings == []


def test_extract_malformed_dxf_raises():
    with pytest.raises(CadExtractionError):
        extract_dxf(MALFORMED, "malformed.dxf")


def test_extract_missing_file_raises():
    with pytest.raises(CadExtractionError):
        extract_dxf(Path("sample_files/does_not_exist.dxf"), "does_not_exist.dxf")


def test_extract_valid_step():
    result = extract_step(STEP_SAMPLE, "sample.step")
    assert result.file_format == "STEP"
    assert result.units == "Millimeters"
    assert result.product_name == "BRACKET-01"
    assert result.entity_counts["CARTESIAN_POINT"] == 3
    assert result.total_entities == 7
    assert result.bounding_box is not None
    assert result.bounding_box.width == 100.0
    assert result.bounding_box.height == 50.0


def test_extract_malformed_step_raises():
    with pytest.raises(CadExtractionError):
        extract_step(STEP_MALFORMED, "malformed.step")


def test_extract_dispatches_on_extension():
    assert extract(SAMPLE, "sample.dxf").file_format == "DXF"
    assert extract(STEP_SAMPLE, "sample.step").file_format == "STEP"
    with pytest.raises(CadExtractionError):
        extract(SAMPLE, "sample.unsupported")
