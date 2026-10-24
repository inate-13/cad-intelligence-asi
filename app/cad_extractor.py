"""CAD parsing via ezdxf (DXF) and steputils (STEP/P21). No manual byte-level
format interpretation — both formats go through a dedicated parsing library."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import ezdxf
import ezdxf.bbox
import ezdxf.units
from ezdxf import DXFError
from steputils import p21

from app.schemas import BoundingBox, CadExtraction

# SI_UNIT(prefix, name) token pairs -> human label. STEP files that define
# length units any other way (conversion-based, e.g. inch) are left unmapped.
_STEP_SI_UNITS = {
    ("", "METRE"): "Meters",
    ("MILLI", "METRE"): "Millimeters",
    ("CENTI", "METRE"): "Centimeters",
    ("KILO", "METRE"): "Kilometers",
    ("MICRO", "METRE"): "Micrometers",
}


class CadExtractionError(Exception):
    """Raised for invalid, corrupt, or unsupported CAD files."""


def extract_dxf(path: Path, original_name: str) -> CadExtraction:
    try:
        doc = ezdxf.readfile(str(path))
    except DXFError as exc:
        raise CadExtractionError(f"Not a valid DXF file: {exc}") from exc
    except (IOError, UnicodeDecodeError) as exc:
        raise CadExtractionError(f"Could not read file: {exc}") from exc

    warnings: list[str] = []

    insunits = doc.header.get("$INSUNITS", 0)
    units = ezdxf.units.unit_name(insunits)
    if insunits == 0:
        warnings.append("Drawing units are unset in the file (INSUNITS=0); treat dimensions as unitless.")

    layers = [layer.dxf.name for layer in doc.layers]

    msp = doc.modelspace()
    entity_counts = dict(Counter(e.dxftype() for e in msp))
    total_entities = sum(entity_counts.values())
    if total_entities == 0:
        warnings.append("Modelspace contains no entities.")

    bounding_box = None
    if total_entities > 0:
        try:
            bbox = ezdxf.bbox.extents(msp)
            if bbox.has_data:
                bounding_box = BoundingBox(
                    min=list(bbox.extmin),
                    max=list(bbox.extmax),
                    width=bbox.extmax.x - bbox.extmin.x,
                    height=bbox.extmax.y - bbox.extmin.y,
                )
            else:
                warnings.append("Bounding box could not be computed from the entities present.")
        except Exception as exc:  # ezdxf may fail on exotic/unsupported entity geometry
            warnings.append(f"Bounding box computation failed: {exc}")

    return CadExtraction(
        file_name=original_name,
        file_format="DXF",
        format_version=doc.dxfversion,
        units=units,
        layer_count=len(layers),
        layers=layers,
        entity_counts=entity_counts,
        total_entities=total_entities,
        bounding_box=bounding_box,
        warnings=warnings,
    )


def extract_step(path: Path, original_name: str) -> CadExtraction:
    try:
        step_file = p21.readfile(str(path))
    except (p21.StepFileStructureError, p21.ParseError) as exc:
        raise CadExtractionError(f"Not a valid STEP file: {exc}") from exc
    except (IOError, UnicodeDecodeError) as exc:
        raise CadExtractionError(f"Could not read file: {exc}") from exc

    warnings: list[str] = ["STEP support is best-effort: entity/unit metadata is read directly "
                            "from the file, but full solid geometry (volumes, true 3D extents "
                            "for curved surfaces) is not evaluated."]

    schema_names = [s for s in step_file.header.get("FILE_SCHEMA").params[0]]
    format_version = schema_names[0].split(" ")[0] if schema_names else None

    entity_counts: Counter[str] = Counter()
    cartesian_points: list[tuple[float, ...]] = []
    product_name: str | None = None
    units: str | None = None

    for data_section in step_file.data:
        for instance in data_section.instances.values():
            sub_entities = instance.entities if hasattr(instance, "entities") else [instance.entity]
            entity_counts["+".join(e.name for e in sub_entities)] += 1

            for entity in sub_entities:
                if entity.name == "CARTESIAN_POINT" and len(entity.params) > 1:
                    cartesian_points.append(tuple(entity.params[1]))
                elif entity.name == "PRODUCT" and product_name is None:
                    product_name = entity.params[1] or entity.params[0] or None
                elif entity.name == "SI_UNIT" and units is None and len(entity.params) == 2:
                    prefix, name = (p.strip(".") if isinstance(p, str) else "" for p in entity.params)
                    units = _STEP_SI_UNITS.get((prefix, name))

    total_entities = sum(entity_counts.values())
    if total_entities == 0:
        warnings.append("DATA section contains no entities.")
    if units is None:
        warnings.append("Units could not be determined (no recognized SI_UNIT length definition found).")

    bounding_box = None
    if cartesian_points:
        axes = list(zip(*cartesian_points))
        mins = [min(a) for a in axes]
        maxs = [max(a) for a in axes]
        bounding_box = BoundingBox(
            min=mins,
            max=maxs,
            width=maxs[0] - mins[0],
            height=maxs[1] - mins[1] if len(maxs) > 1 else 0.0,
            depth=maxs[2] - mins[2] if len(maxs) > 2 else None,
        )
        warnings.append("Bounding box is derived from CARTESIAN_POINT coordinates only; circles, "
                         "arcs, and splines may extend slightly beyond this box.")
    else:
        warnings.append("No CARTESIAN_POINT entities found; bounding box unavailable.")

    return CadExtraction(
        file_name=original_name,
        file_format="STEP",
        format_version=format_version,
        units=units,
        layer_count=None,
        layers=[],
        entity_counts=dict(entity_counts),
        total_entities=total_entities,
        bounding_box=bounding_box,
        product_name=product_name,
        warnings=warnings,
    )


def extract(path: Path, original_name: str) -> CadExtraction:
    suffix = Path(original_name).suffix.lower()
    if suffix == ".dxf":
        return extract_dxf(path, original_name)
    if suffix in (".step", ".stp"):
        return extract_step(path, original_name)
    raise CadExtractionError(f"Unsupported file extension '{suffix}'.")


if __name__ == "__main__":
    import sys

    result = extract(Path(sys.argv[1]), Path(sys.argv[1]).name)
    print(result.model_dump_json(indent=2))
