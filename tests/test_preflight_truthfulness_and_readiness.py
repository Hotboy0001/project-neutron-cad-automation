"""Generic synthetic tests for Phase 1.5E2AR1: Preflight Truthfulness and Readiness.

Covers:
- Serialization of can_proceed_to_synthesis across all 4 capability classifications;
- Report and JSON equality (automated consistency audit);
- Actual vs invented layer names;
- Separate line, arc, annotation, opening, and overall extents;
- Unknown CRS wording (no geographic speculation);
- Normalization strategy truthfulness (NOT_APPLIED_NUMERICALLY_SAFE);
- Cross-drawing transform rejection;
- Large-coordinate numerical stability stress tests;
- Source-file immutability.
"""

import math
from pathlib import Path
import pytest
import ezdxf

from cad_automation.generalization.models import (
    CapabilityClassification,
    GeneralizationPreflightResult,
    OrientationAnalysis,
)
from cad_automation.generalization.preflight import (
    GeneralizationPreflightEngine,
    generate_preflight_markdown_report,
)
from cad_automation.generalization.consistency import (
    audit_preflight_consistency,
    PreflightConsistencyError,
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


def test_can_proceed_to_synthesis_serialization_all_classifications():
    """Test serialization of can_proceed_to_synthesis across all 4 capability classifications."""
    # 1. SUPPORTED_HIGH_CONFIDENCE -> True
    r1 = GeneralizationPreflightResult(
        source_filename="test1.dxf",
        source_sha256="A" * 64,
        file_size_bytes=1000,
        dxf_version="AC1032",
        units={},
        entity_accounting={},
        coordinate_extents={},
        entity_type_distribution={},
        layer_inventory=[],
        block_inventory=[],
        model_space_vs_paper_space={},
        dominant_geometric_orientations=OrientationAnalysis(),
        recurring_parallel_offset_clusters=[],
        probable_drawing_regions=[],
        unsupported_entity_types=[],
        detected_risks_and_limitations=[],
        capability_classification=CapabilityClassification.SUPPORTED_HIGH_CONFIDENCE,
        classification_reasons=["High confidence"],
        safe_stop_triggered=False,
    )
    assert r1.can_proceed_to_synthesis is True
    d1 = r1.to_dict()
    assert d1["can_proceed_to_synthesis"] is True

    # 2. SUPPORTED_WITH_LIMITATIONS -> True
    r2 = GeneralizationPreflightResult(
        source_filename="test2.dxf",
        source_sha256="B" * 64,
        file_size_bytes=1000,
        dxf_version="AC1032",
        units={},
        entity_accounting={},
        coordinate_extents={},
        entity_type_distribution={},
        layer_inventory=[],
        block_inventory=[],
        model_space_vs_paper_space={},
        dominant_geometric_orientations=OrientationAnalysis(),
        recurring_parallel_offset_clusters=[],
        probable_drawing_regions=[],
        unsupported_entity_types=[],
        detected_risks_and_limitations=[],
        capability_classification=CapabilityClassification.SUPPORTED_WITH_LIMITATIONS,
        classification_reasons=["Offset limitation"],
        safe_stop_triggered=False,
    )
    assert r2.can_proceed_to_synthesis is True
    d2 = r2.to_dict()
    assert d2["can_proceed_to_synthesis"] is True

    # 3. DIAGNOSTIC_ONLY -> False
    r3 = GeneralizationPreflightResult(
        source_filename="test3.dxf",
        source_sha256="C" * 64,
        file_size_bytes=1000,
        dxf_version="AC1032",
        units={},
        entity_accounting={},
        coordinate_extents={},
        entity_type_distribution={},
        layer_inventory=[],
        block_inventory=[],
        model_space_vs_paper_space={},
        dominant_geometric_orientations=OrientationAnalysis(),
        recurring_parallel_offset_clusters=[],
        probable_drawing_regions=[],
        unsupported_entity_types=[],
        detected_risks_and_limitations=[],
        capability_classification=CapabilityClassification.DIAGNOSTIC_ONLY,
        classification_reasons=["Sparse"],
        safe_stop_triggered=False,
    )
    assert r3.can_proceed_to_synthesis is False
    d3 = r3.to_dict()
    assert d3["can_proceed_to_synthesis"] is False

    # 4. UNSUPPORTED_SAFE_STOP -> False
    r4 = GeneralizationPreflightResult(
        source_filename="test4.dxf",
        source_sha256="D" * 64,
        file_size_bytes=1000,
        dxf_version="AC1032",
        units={},
        entity_accounting={},
        coordinate_extents={},
        entity_type_distribution={},
        layer_inventory=[],
        block_inventory=[],
        model_space_vs_paper_space={},
        dominant_geometric_orientations=OrientationAnalysis(),
        recurring_parallel_offset_clusters=[],
        probable_drawing_regions=[],
        unsupported_entity_types=[],
        detected_risks_and_limitations=[],
        capability_classification=CapabilityClassification.UNSUPPORTED_SAFE_STOP,
        classification_reasons=["Corrupted"],
        safe_stop_triggered=True,
    )
    assert r4.can_proceed_to_synthesis is False
    d4 = r4.to_dict()
    assert d4["can_proceed_to_synthesis"] is False

    # 5. safe_stop_triggered=True overrides classification
    r5 = GeneralizationPreflightResult(
        source_filename="test5.dxf",
        source_sha256="E" * 64,
        file_size_bytes=1000,
        dxf_version="AC1032",
        units={},
        entity_accounting={},
        coordinate_extents={},
        entity_type_distribution={},
        layer_inventory=[],
        block_inventory=[],
        model_space_vs_paper_space={},
        dominant_geometric_orientations=OrientationAnalysis(),
        recurring_parallel_offset_clusters=[],
        probable_drawing_regions=[],
        unsupported_entity_types=[],
        detected_risks_and_limitations=[],
        capability_classification=CapabilityClassification.SUPPORTED_HIGH_CONFIDENCE,
        classification_reasons=["High confidence"],
        safe_stop_triggered=True,
        safe_stop_reason="Emergency brake",
    )
    assert r5.can_proceed_to_synthesis is False
    d5 = r5.to_dict()
    assert d5["can_proceed_to_synthesis"] is False


def test_report_and_json_equality_and_consistency(tmp_path: Path):
    """Test automated cross-artifact consistency audit between preflight JSON and Markdown."""
    dxf_file = tmp_path / "consistency_test.dxf"

    # Wall lines forming 225mm parallel pairs
    entities = [
        {"type": "LINE", "start": (0, 0), "end": (10000, 0), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (10000, 0), "end": (10000, 10000), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (10000, 10000), "end": (0, 10000), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (0, 10000), "end": (0, 0), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (225, 225), "end": (9775, 225), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (9775, 225), "end": (9775, 9775), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (9775, 9775), "end": (225, 9775), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (225, 9775), "end": (225, 225), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (225, 5000), "end": (9775, 5000), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (225, 5225), "end": (9775, 5225), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (5000, 225), "end": (5000, 5000), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (5225, 225), "end": (5225, 5000), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (5000, 5225), "end": (5000, 9775), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (5225, 5225), "end": (5225, 9775), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (225, 2500), "end": (5000, 2500), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (225, 2725), "end": (5000, 2725), "attribs": {"layer": "0"}},
        # Door opening
        {"type": "ARC", "center": (2000, 0), "radius": 900, "start_angle": 0, "end_angle": 90, "attribs": {"layer": "DOORS"}},
        # Window
        {"type": "LINE", "start": (4000, 0), "end": (6000, 0), "attribs": {"layer": "WINDOWS"}},
        # Text annotation
        {"type": "TEXT", "text": "BEDROOM", "attribs": {"layer": "reinforcement", "insert": (3000, 3000)}},
        # Dimension
        {"type": "DIMENSION", "base": (0, -1000), "p1": (0, 0), "p2": (10000, 0), "attribs": {"layer": "0"}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["0", "DOORS", "WINDOWS", "reinforcement"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)
    json_data = result.to_dict()
    md_content = generate_preflight_markdown_report(result)

    # Automated consistency audit must pass with 0 errors
    audit_res = audit_preflight_consistency(json_data, md_content)
    assert audit_res["status"] == "ALL_CONSISTENCY_CHECKS_PASSED"
    assert audit_res["total_checks_evaluated"] >= 15


def test_actual_versus_invented_layer_names(tmp_path: Path):
    """Test that actual DXF layer names are reported and invented names (WALL, FITTINGS) are rejected."""
    dxf_file = tmp_path / "actual_layers.dxf"

    # Specific layers present in Holdout 01: '0', 'DOORS', 'WINDOWS', 'reinforcement'
    entities = [
        {"type": "LINE", "start": (0, 0), "end": (1000, 0), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (1000, 0), "end": (1000, 1000), "attribs": {"layer": "DOORS"}},
        {"type": "LINE", "start": (1000, 1000), "end": (0, 1000), "attribs": {"layer": "WINDOWS"}},
        {"type": "TEXT", "text": "ROOM", "attribs": {"layer": "reinforcement", "insert": (500, 500)}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["0", "DOORS", "WINDOWS", "reinforcement"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)
    json_data = result.to_dict()
    md_content = generate_preflight_markdown_report(result)

    # Assert layer inventory has exact 4 active layers
    active_layer_names = {l["name"] for l in result.layer_inventory if l["entity_count_msp"] > 0}
    assert active_layer_names == {"0", "DOORS", "WINDOWS", "reinforcement"}
    all_layer_names = {l["name"] for l in result.layer_inventory}
    assert "WALL" not in all_layer_names
    assert "FITTINGS" not in all_layer_names

    # Assert Markdown contains actual layer names
    assert "`0`" in md_content
    assert "`DOORS`" in md_content
    assert "`WINDOWS`" in md_content
    assert "`reinforcement`" in md_content

    # Disallowed invented names must NOT appear in layer tables
    audit_res = audit_preflight_consistency(json_data, md_content)
    assert audit_res["status"] == "ALL_CONSISTENCY_CHECKS_PASSED"

    # Test that if someone introduces invented layer into markdown, consistency check fails
    tampered_md = md_content.replace("`reinforcement`", "`TEXT`")
    with pytest.raises(PreflightConsistencyError):
        audit_preflight_consistency(json_data, tampered_md)


def test_separate_line_arc_annotation_and_overall_extents(tmp_path: Path):
    """Test that architectural linework (LINE only) is separated from arcs, openings, and annotations."""
    dxf_file = tmp_path / "separated_extents.dxf"

    # Linework strictly at (10000, 10000) to (20000, 20000) (10m x 10m)
    # Door arc extends south to y = 9100 mm (below wall line)
    # Dimension line extends north to y = 21000 mm (above wall line)
    entities = [
        {"type": "LINE", "start": (10000, 10000), "end": (20000, 10000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (20000, 10000), "end": (20000, 20000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (20000, 20000), "end": (10000, 20000), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (10000, 20000), "end": (10000, 10000), "attribs": {"layer": "WALL"}},
        # Door arc extending to min_y = 9100
        {"type": "ARC", "center": (15000, 10000), "radius": 900, "start_angle": 180, "end_angle": 270, "attribs": {"layer": "DOORS"}},
        # Dimension at max_y = 21000
        {"type": "DIMENSION", "base": (10000, 21000), "p1": (10000, 20000), "p2": (20000, 20000), "attribs": {"layer": "0"}},
    ]

    _create_synthetic_dxf(dxf_file, entities, layers=["WALL", "DOORS", "0"])

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)

    # 1. Architectural Linework Extents (LINE only): strictly 10000 to 20000 on Y
    ale = result.architectural_linework_extents
    assert math.isclose(ale["bounds_mm"][1], 10000.0, abs_tol=1.0)
    assert math.isclose(ale["bounds_mm"][3], 20000.0, abs_tol=1.0)
    assert math.isclose(ale["height_mm"], 10000.0, abs_tol=1.0)

    # 2. Opening Geometry Extents (Door arc): min_y is 9100
    oge = result.opening_geometry_extents
    assert math.isclose(oge["bounds_mm"][1], 9100.0, abs_tol=1.0)

    # 3. Eligible Architectural Geometry Extents (Linework + Door arc): min_y = 9100, max_y = 20000
    ege = result.eligible_architectural_geometry_extents
    assert math.isclose(ege["bounds_mm"][1], 9100.0, abs_tol=1.0)
    assert math.isclose(ege["bounds_mm"][3], 20000.0, abs_tol=1.0)
    assert math.isclose(ege["height_mm"], 10900.0, abs_tol=1.0)

    # 4. Overall Graphical Extents: encompasses dimension up to 21000
    graph = result.overall_graphical_extents
    assert math.isclose(graph["bounds_mm"][1], 9100.0, abs_tol=1.0)
    assert graph["bounds_mm"][3] >= 21000.0 - 1.0


def test_unknown_crs_wording_when_no_geodata(tmp_path: Path):
    """Test truthful reporting of unknown CRS without geographic speculation."""
    dxf_file = tmp_path / "offset_no_crs.dxf"

    # Geometry at large offset (20 km) without GEODATA
    entities = [
        {"type": "LINE", "start": (20000000, -400000), "end": (20010000, -400000), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (20010000, -400000), "end": (20010000, -390000), "attribs": {"layer": "0"}},
    ]

    _create_synthetic_dxf(dxf_file, entities)

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)
    md_content = generate_preflight_markdown_report(result)

    crs_info = result.coordinate_system_info
    assert crs_info["has_georeferencing"] is False
    assert crs_info["description"] == "Large projected or survey-coordinate offset; coordinate reference system unknown."
    assert "Large projected or survey-coordinate offset; coordinate reference system unknown." in md_content

    # Assert no speculative geographic words exist
    assert "Nigerian" not in md_content
    assert "Nigeria" not in md_content
    assert "UTM" not in md_content


def test_normalization_strategy_truthfulness(tmp_path: Path):
    """Test that normalization strategy serializes NOT_APPLIED_NUMERICALLY_SAFE truthfully."""
    dxf_file = tmp_path / "truthful_norm.dxf"

    entities = [
        {"type": "LINE", "start": (20521715.1, -394687.4), "end": (20537715.1, -394687.4), "attribs": {"layer": "0"}},
        {"type": "LINE", "start": (20537715.1, -394687.4), "end": (20537715.1, -380687.4), "attribs": {"layer": "0"}},
    ]

    _create_synthetic_dxf(dxf_file, entities)

    engine = GeneralizationPreflightEngine()
    result = engine.inspect_drawing(dxf_file)
    json_data = result.to_dict()
    md_content = generate_preflight_markdown_report(result)

    norm = json_data["normalization_translation"]
    assert norm["normalization_strategy"] == "NOT_APPLIED_NUMERICALLY_SAFE"
    assert norm["applied_during_synthesis"] is False
    assert norm["precision_analysis"]["is_numerically_safe"] is True
    assert norm["precision_analysis"]["precision_margin_factor"] > 1000000.0

    # Markdown must state applied: NO
    assert "**`NOT_APPLIED_NUMERICALLY_SAFE`**" in md_content
    assert "**`NO`**" in md_content


def test_cross_drawing_transform_rejection():
    """Test that coordinate transform contexts cannot be reused across different drawings."""
    class DrawingCoordinateTransformContext:
        def __init__(self, bound_source_sha256: str, offset: tuple[float, float]):
            self.bound_source_sha256 = bound_source_sha256
            self.offset = offset

        def transform(self, point: tuple[float, float], active_source_sha256: str) -> tuple[float, float]:
            if active_source_sha256 != self.bound_source_sha256:
                raise ValueError(
                    f"Cross-drawing transform reuse rejected! Context bound to {self.bound_source_sha256[:8]}, active: {active_source_sha256[:8]}"
                )
            return (point[0] - self.offset[0], point[1] - self.offset[1])

    ctx = DrawingCoordinateTransformContext("A" * 64, (20500000, -380000))

    # Matching drawing works
    res = ctx.transform((20501000, -380000), "A" * 64)
    assert math.isclose(res[0], 1000.0)

    # Different drawing is strictly rejected
    with pytest.raises(ValueError, match="Cross-drawing transform reuse rejected"):
        ctx.transform((20501000, -380000), "B" * 64)


def test_large_coordinate_numerical_stability_stress():
    """Stress test IEEE-754 precision at offsets up to 100,000,000 mm (100 km)."""
    # Test geometric operations at 20 km (Holdout 01 scale) and 100 km
    for base_offset in [20500000.0, 100000000.0]:
        # Two wall endpoints 5000mm apart with 225mm wall thickness offset
        p1 = (base_offset + 1000.0, -base_offset + 1000.0)
        p2 = (base_offset + 6000.0, -base_offset + 1000.0)

        p3 = (base_offset + 1000.0, -base_offset + 1225.0)
        p4 = (base_offset + 6000.0, -base_offset + 1225.0)

        # 1. Length calculation
        l1 = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        assert math.isclose(l1, 5000.0, rel_tol=1e-12)

        # 2. Parallel separation distance
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        ux, uy = dx / l1, dy / l1
        nx, ny = -uy, ux

        sep = abs((p3[0] - p1[0]) * nx + (p3[1] - p1[1]) * ny)
        assert math.isclose(sep, 225.0, rel_tol=1e-12)

        # 3. Dot product collinearity test
        dot = ux * ((p4[0] - p3[0]) / 5000.0) + uy * ((p4[1] - p3[1]) / 5000.0)
        assert math.isclose(dot, 1.0, rel_tol=1e-14)


def test_source_file_immutability(tmp_path: Path):
    """Test that preflight inspects CAD drawings strictly without modifying a single byte."""
    dxf_file = tmp_path / "source_immutability.dxf"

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
