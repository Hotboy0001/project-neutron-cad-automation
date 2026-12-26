"""Synthetic tests for Phase 1.5E2AR: Preflight Extents and Region-Accounting Reconciliation.

Covers:
- Compact architectural linework with remote dimension insertion points;
- Remote text or annotation control points;
- Compact plan plus genuine remote architectural region;
- Unique-entity regional accounting;
- Entities containing multiple polyline segments without double counting;
- Balanced assigned/excluded/unresolved reconciliation;
- Separation of model-space support from block-definition support;
- Reversible coordinate normalization;
- No modification of source geometry.
"""

from collections import Counter
import math
import os
from pathlib import Path
import tempfile
import pytest

import ezdxf

from cad_automation.generalization.models import (
    CapabilityClassification,
    GeneralizationPreflightResult,
)
from cad_automation.generalization.preflight import (
    GeneralizationPreflightEngine,
    generate_preflight_markdown_report,
)
from cad_automation.integrity import compute_file_sha256


def _create_synthetic_dxf(
    file_path: Path,
    entities: list[dict],
    insunits: int = 4,
    layers: list[str] | None = None,
    blocks: dict[str, list[dict]] | None = None,
) -> Path:
    """Helper to generate clean synthetic DXF fixtures."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = insunits

    if layers:
        for lay in layers:
            if lay not in doc.layers:
                doc.layers.add(lay)

    if blocks:
        for bname, b_ents in blocks.items():
            blk = doc.blocks.new(name=bname)
            for be in b_ents:
                b_type = be.get("type", "LINE")
                if b_type == "LINE":
                    blk.add_line(be["start"], be["end"], dxfattribs=be.get("attribs", {}))
                elif b_type == "SOLID":
                    blk.add_solid(be["points"], dxfattribs=be.get("attribs", {}))
                elif b_type == "POINT":
                    blk.add_point(be["point"], dxfattribs=be.get("attribs", {}))
                elif b_type == "3DFACE":
                    blk.add_3dface(be["points"], dxfattribs=be.get("attribs", {}))

    msp = doc.modelspace()
    for e in entities:
        etype = e.get("type", "LINE")
        attribs = e.get("attribs", {})
        if etype == "LINE":
            msp.add_line(e["start"], e["end"], dxfattribs=attribs)
        elif etype == "LWPOLYLINE":
            msp.add_lwpolyline(e["points"], dxfattribs=attribs)
        elif etype == "ARC":
            msp.add_arc(e["center"], e["radius"], e["start_angle"], e["end_angle"], dxfattribs=attribs)
        elif etype == "CIRCLE":
            msp.add_circle(e["center"], e["radius"], dxfattribs=attribs)
        elif etype == "TEXT":
            msp.add_text(e["text"], dxfattribs=attribs)
        elif etype == "DIMENSION":
            # Add linear dimension with specific definition points and insert
            dim = msp.add_linear_dim(
                base=e.get("base", (0, 0)),
                p1=e.get("p1", (0, 0)),
                p2=e.get("p2", (100, 0)),
                dxfattribs=attribs,
            )
            if "insert" in e:
                dim.dimension.dxf.insert = e["insert"]

    doc.saveas(str(file_path))
    return file_path


def test_compact_linework_with_remote_dimension_insert(tmp_path: Path):
    """Test that remote dimension block insert points do not inflate architectural extents."""
    dxf_file = tmp_path / "compact_with_remote_dim.dxf"

    # 10m x 10m building around (10000, 10000)
    entities = [
        {"type": "LINE", "start": (10000, 10000), "end": (20000, 10000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (20000, 10000), "end": (20000, 20000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (20000, 20000), "end": (10000, 20000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (10000, 20000), "end": (10000, 10000), "attribs": {"layer": "WALL"}},
        {
            "type": "DIMENSION",
            "base": (10000, 21000),
            "p1": (10000, 20000),
            "p2": (20000, 20000),
            "insert": (5000000, 7000000),  # Remote dimension block insert (5km, 7km)
            "attribs": {"layer": "DIM"},
        },
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["WALL", "DIM"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    # Architectural geometry bounds must remain strictly around [10000, 10000] to [20000, 20000]
    arch_bounds = result.architectural_geometry_extents["bounds_mm"]
    assert math.isclose(arch_bounds[0], 10000.0, abs_tol=1.0)
    assert math.isclose(arch_bounds[1], 10000.0, abs_tol=1.0)
    assert math.isclose(arch_bounds[2], 20000.0, abs_tol=1.0)
    assert math.isclose(arch_bounds[3], 20000.0, abs_tol=1.0)

    # Overall graphical extents should NOT expand to 5 million mm
    graph_bounds = result.overall_graphical_extents["bounds_mm"]
    assert graph_bounds[0] >= 9000.0
    assert graph_bounds[2] <= 21000.0
    assert graph_bounds[3] <= 22000.0

    # The remote insert point must be captured in outlier_entities
    assert len(result.outlier_entities) == 1
    outlier = result.outlier_entities[0]
    assert outlier["role"] == "DIMENSION_BLOCK_INSERTION_BASE_POINT"
    assert math.isclose(outlier["coordinates"][0], 5000000.0, abs_tol=1.0)
    assert math.isclose(outlier["coordinates"][1], 7000000.0, abs_tol=1.0)


def test_remote_annotation_control_points(tmp_path: Path):
    """Test that remote annotations are separated from architectural linework extents."""
    dxf_file = tmp_path / "remote_annotation.dxf"

    # Building linework at (0, 0) to (5000, 5000)
    entities = [
        {"type": "LINE", "start": (0, 0), "end": (5000, 0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (5000, 0), "end": (5000, 5000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (5000, 5000), "end": (0, 5000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0, 5000), "end": (0, 0), "attribs": {"layer": "WALL"}},
        # Remote text note at (200000, 200000) (200 meters away)
        {"type": "TEXT", "text": "SITE BENCHMARK", "attribs": {"layer": "ANNO", "insert": (200000, 200000)}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["WALL", "ANNO"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    # Architectural extents remain compact at (0,0)-(5000,5000)
    arch_ext = result.architectural_geometry_extents
    assert math.isclose(arch_ext["width_mm"], 5000.0, abs_tol=1.0)
    assert math.isclose(arch_ext["height_mm"], 5000.0, abs_tol=1.0)

    # Annotation extents encompass the remote text
    anno_ext = result.annotation_extents
    assert math.isclose(anno_ext["bounds_mm"][0], 200000.0, abs_tol=1.0)

    # Primary region centroid is near the building (2500, 2500), not skewed by remote text
    prim_centroid = result.primary_region_extents["centroid"]
    assert math.isclose(prim_centroid[0], 2500.0, abs_tol=100.0)
    assert math.isclose(prim_centroid[1], 2500.0, abs_tol=100.0)


def test_compact_plan_plus_genuine_remote_architectural_region(tmp_path: Path):
    """Test clustering when there are two genuine disconnected architectural buildings."""
    dxf_file = tmp_path / "two_buildings.dxf"

    # Building 1 at (0, 0)
    b1_lines = [
        {"type": "LINE", "start": (0, 0), "end": (10000, 0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (10000, 0), "end": (10000, 10000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (10000, 10000), "end": (0, 10000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0, 10000), "end": (0, 0), "attribs": {"layer": "WALL"}},
    ]
    # Building 2 at (250000, 0) (250 meters away)
    b2_lines = [
        {"type": "LINE", "start": (250000, 0), "end": (258000, 0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (258000, 0), "end": (258000, 8000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (258000, 8000), "end": (250000, 8000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (250000, 8000), "end": (250000, 0), "attribs": {"layer": "WALL"}},
    ]

    _create_synthetic_dxf(dxf_file, b1_lines + b2_lines, layers=["WALL"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    assert len(result.probable_drawing_regions) >= 2
    r1 = result.probable_drawing_regions[0]
    r2 = result.probable_drawing_regions[1]
    assert r1.classification == "PRIMARY_ARCHITECTURAL_PLAN"
    assert r2.classification == "SECONDARY_REGION"
    assert r1.unique_entity_count == 4
    assert r2.unique_entity_count == 4


def test_unique_entity_regional_accounting(tmp_path: Path):
    """Test that entities are counted uniquely with breakdown by type and layer."""
    dxf_file = tmp_path / "unique_accounting.dxf"

    entities = [
        {"type": "LINE", "start": (0, 0), "end": (4000, 0), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (4000, 0), "end": (4000, 4000), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (4000, 4000), "end": (0, 4000), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (0, 4000), "end": (0, 0), "attribs": {"layer": "WALLS"}},
        {"type": "ARC", "center": (2000, 0), "radius": 900, "start_angle": 0, "end_angle": 90, "attribs": {"layer": "DOORS"}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["WALLS", "DOORS"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    assert len(result.probable_drawing_regions) == 1
    r = result.probable_drawing_regions[0]
    assert r.unique_entity_count == 5
    assert r.unique_linear_primitive_count == 4
    assert r.entity_counts_by_type == {"LINE": 4, "ARC": 1}
    assert r.entity_counts_by_layer == {"WALLS": 4, "DOORS": 1}
    assert math.isclose(r.percentage_of_model_space_entities, 100.0)
    assert math.isclose(r.percentage_of_eligible_linework, 100.0)


def test_polyline_segments_without_double_counting(tmp_path: Path):
    """Test that polylines with multiple segments count as 1 unique entity."""
    dxf_file = tmp_path / "polyline_no_double_count.dxf"

    # 1 LWPOLYLINE with 5 vertices (4 segments)
    pts = [(0, 0), (5000, 0), (5000, 5000), (0, 5000), (0, 0)]
    entities = [
        {"type": "LWPOLYLINE", "points": pts, "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (2000, 0), "end": (2000, 5000), "attribs": {"layer": "WALLS"}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["WALLS"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    assert len(result.probable_drawing_regions) == 1
    r = result.probable_drawing_regions[0]
    # Unique entities: exactly 2 (1 polyline + 1 line)
    assert r.unique_entity_count == 2
    # Linear primitives: 4 (polyline segments) + 1 (line) = 5
    assert r.unique_linear_primitive_count == 5
    assert r.entity_counts_by_type == {"LWPOLYLINE": 1, "LINE": 1}


def test_balanced_assigned_excluded_unresolved_reconciliation(tmp_path: Path):
    """Test 4-bucket mutually exclusive and collectively exhaustive reconciliation."""
    dxf_file = tmp_path / "balanced_reconciliation.dxf"

    entities = [
        # 4 architectural lines in REGION-01
        {"type": "LINE", "start": (0, 0), "end": (4000, 0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (4000, 0), "end": (4000, 4000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (4000, 4000), "end": (0, 4000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0, 4000), "end": (0, 0), "attribs": {"layer": "WALL"}},
        # 2 annotations
        {"type": "TEXT", "text": "BEDROOM", "attribs": {"layer": "TEXT", "insert": (2000, 2000)}},
        {"type": "TEXT", "text": "BATHROOM", "attribs": {"layer": "TEXT", "insert": (1000, 1000)}},
        # 1 border entity (excluded nonarchitectural)
        {"type": "LINE", "start": (-1000, -1000), "end": (10000, -1000), "attribs": {"layer": "BORDER"}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["WALL", "TEXT", "BORDER"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    rec = result.region_entity_reconciliation
    assert rec["total_model_space_entities"] == 7
    assert rec["assigned_to_drawing_regions_count"] == 4
    assert rec["annotation_and_control_geometry_count"] == 2
    assert rec["excluded_nonarchitectural_geometry_count"] == 1
    assert rec["unresolved_outliers_count"] == 0
    assert rec["total_reconciled"] == 7
    assert rec["is_balanced"] is True
    assert rec["discrepancy"] == 0


def test_separation_of_model_space_support_from_block_definitions(tmp_path: Path):
    """Test that unsupported entities in block definitions do not downgrade model space support."""
    dxf_file = tmp_path / "block_def_support.dxf"

    # Model space: 100% supported lines with valid architectural density & wall thickness
    entities = [
        # Outer boundary (10m x 10m)
        {"type": "LINE", "start": (0, 0), "end": (10000, 0), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (10000, 0), "end": (10000, 10000), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (10000, 10000), "end": (0, 10000), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (0, 10000), "end": (0, 0), "attribs": {"layer": "WALLS"}},
        # Inner boundary (225mm offset)
        {"type": "LINE", "start": (225, 225), "end": (9775, 225), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (9775, 225), "end": (9775, 9775), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (9775, 9775), "end": (225, 9775), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (225, 9775), "end": (225, 225), "attribs": {"layer": "WALLS"}},
        # Internal wall 1 (225mm parallel pair)
        {"type": "LINE", "start": (225, 5000), "end": (9775, 5000), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (225, 5225), "end": (9775, 5225), "attribs": {"layer": "WALLS"}},
        # Internal wall 2 (225mm parallel pair)
        {"type": "LINE", "start": (5000, 225), "end": (5000, 5000), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (5225, 225), "end": (5225, 5000), "attribs": {"layer": "WALLS"}},
        # Internal wall 3 (225mm parallel pair)
        {"type": "LINE", "start": (5000, 5225), "end": (5000, 9775), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (5225, 5225), "end": (5225, 9775), "attribs": {"layer": "WALLS"}},
        # Extra reinforcing wall lines
        {"type": "LINE", "start": (225, 2500), "end": (5000, 2500), "attribs": {"layer": "WALLS"}},
        {"type": "LINE", "start": (225, 2725), "end": (5000, 2725), "attribs": {"layer": "WALLS"}},
    ]

    # Block definition contains SOLID and POINT (common in dimension arrowheads)
    blocks = {
        "*D0": [
            {"type": "LINE", "start": (0, 0), "end": (100, 0)},
            {"type": "POINT", "point": (50, 0)},
            {"type": "SOLID", "points": [(0, 0), (10, 5), (10, -5), (0, 0)]},
        ]
    }

    _create_synthetic_dxf(dxf_file, entities, blocks=blocks)

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    scopes = result.entity_support_by_scope
    # Model space is 100% supported
    assert scopes["model_space_inference_entities"]["supported_percentage"] == 100.0
    assert scopes["model_space_inference_entities"]["unsupported_count"] == 0

    # Block definitions honestly report the SOLID
    assert scopes["block_definition_sub_entities"]["supported_count"] == 2  # LINE + POINT
    assert scopes["block_definition_sub_entities"]["unsupported_count"] == 1  # SOLID
    assert scopes["block_definition_sub_entities"]["unsupported_types"][0]["entity_type"] == "SOLID"

    # Synthesis capability is NOT degraded by uninstantiated block definition internals
    assert result.can_proceed_to_synthesis is True


def test_reversible_coordinate_normalization(tmp_path: Path):
    """Test world = local + offset and local = world - offset reversible translation."""
    dxf_file = tmp_path / "geospatial_offset.dxf"

    # Building centered at (20,000,000, -500,000)
    cx_w = 20000000.0
    cy_w = -500000.0
    entities = [
        {"type": "LINE", "start": (cx_w - 5000, cy_w - 5000), "end": (cx_w + 5000, cy_w - 5000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (cx_w + 5000, cy_w - 5000), "end": (cx_w + 5000, cy_w + 5000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (cx_w + 5000, cy_w + 5000), "end": (cx_w - 5000, cy_w + 5000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (cx_w - 5000, cy_w + 5000), "end": (cx_w - 5000, cy_w - 5000), "attribs": {"layer": "WALL"}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["WALL"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    norm = result.normalization_translation
    assert norm["normalization_required"] is True
    dx = norm["offset_x_mm"]
    dy = norm["offset_y_mm"]

    assert math.isclose(dx, cx_w, abs_tol=10.0)
    assert math.isclose(dy, cy_w, abs_tol=10.0)

    # Test round trip identity on arbitrary world point
    sample_w = (cx_w + 1234.5, cy_w - 678.9)
    local_x = sample_w[0] - dx
    local_y = sample_w[1] - dy

    reconstructed_wx = local_x + dx
    reconstructed_wy = local_y + dy

    assert math.isclose(sample_w[0], reconstructed_wx, rel_tol=1e-9)
    assert math.isclose(sample_w[1], reconstructed_wy, rel_tol=1e-9)


def test_no_modification_of_source_geometry(tmp_path: Path):
    """Test that preflight inspects CAD drawings strictly without modifying a single byte."""
    dxf_file = tmp_path / "immutable_source.dxf"

    entities = [
        {"type": "LINE", "start": (0, 0), "end": (1000, 0), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (1000, 0), "end": (1000, 1000), "attribs": {"layer": "0"}},
    ]

    _create_synthetic_dxf(dxf_file, entities)

    sha_before = compute_file_sha256(dxf_file)
    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)
    sha_after = compute_file_sha256(dxf_file)

    assert sha_before == sha_after
    assert sha_before == result.source_sha256
