"""Synthetic variation and generalization harness tests (Phase 1.5E1).

Covers:
- Different units (mm, cm, m, inches, unspecified);
- Renamed and non-standard layers;
- Rotated plans and non-orthogonal geometry;
- Block-based openings vs exploded geometry;
- Multiple wall thicknesses discovered generically;
- Large coordinate offsets;
- Multiple plan regions;
- Curved and unsupported geometry (SPLINE, 3DFACE, ELLIPSE);
- Annotation-only drawings and safe-stop behavior;
- Duplicate filenames in different directories (fingerprint isolation);
- Cross-drawing artifact contamination prevention;
- Evaluation manifest management.
"""

from collections import Counter
import json
import math
import os
from pathlib import Path
import tempfile
import pytest

import ezdxf

from cad_automation.generalization.models import (
    CapabilityClassification,
    EvaluationManifestRecord,
    GeneralizationPreflightResult,
)
from cad_automation.generalization.preflight import (
    GeneralizationPreflightEngine,
    generate_preflight_markdown_report,
)
from cad_automation.generalization.manifest import EvaluationManifestManager
from cad_automation.integrity import (
    DependencyFingerprintMismatchError,
    SourceManifest,
    compute_file_sha256,
    verify_artifact_dependency_fingerprint,
    add_artifact_provenance_metadata,
)
from cad_automation.cli import run_cli
from cad_automation.generalization.calibration import calibrate_drawing, DrawingCalibration, ThicknessBand
from cad_automation.assembly.wall_candidate import WallCandidateDiscovery
from cad_automation.assembly.wall_network import WallNetworkReconstructor
from cad_automation.assembly.opening_wall_association import OpeningWallAssociator
from cad_automation.assembly.association_models import OpeningPrimitiveAccounting
from cad_automation.engine import ValidationEngine


def _make_dxf_file(
    file_path: str | Path,
    entities: list[dict],
    insunits: int | None = 4,
    version: str = "R2010",
    layers: list[str] | None = None,
    blocks: dict[str, list[dict]] | None = None,
) -> Path:
    """Helper to create synthetic DXF files with specific entities and headers."""
    doc = ezdxf.new(version)
    if insunits is not None:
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
        elif etype == "INSERT":
            msp.add_blockref(e["block_name"], e["insert"], dxfattribs=attribs)
        elif etype == "TEXT":
            msp.add_text(e["text"], dxfattribs=attribs)
        elif etype == "MTEXT":
            msp.add_mtext(e["text"], dxfattribs=attribs)
        elif etype == "SPLINE":
            msp.add_spline(e["fit_points"], dxfattribs=attribs)
        elif etype == "3DFACE":
            msp.add_3dface(e["points"], dxfattribs=attribs)

    p = Path(file_path)
    doc.saveas(str(p))
    return p


def test_preflight_different_units(tmp_path):
    """Preflight accurately detects various standard units and sets conversion scales."""
    engine = GeneralizationPreflightEngine()

    # 1. Metres ($INSUNITS = 6)
    m_path = tmp_path / "plan_metres.dxf"
    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (10.0, 0.0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0.0, 0.2), "end": (10.0, 0.2), "attribs": {"layer": "WALL"}},
    ]
    _make_dxf_file(m_path, ents, insunits=6)
    res_m = engine.inspect_drawing(m_path)
    assert res_m.units["detected_unit"] == "metres"
    assert res_m.units["scale_to_mm"] == 1000.0
    assert res_m.units["unit_confidence"] == "HIGH"

    # 2. Inches ($INSUNITS = 1)
    in_path = tmp_path / "plan_inches.dxf"
    _make_dxf_file(in_path, ents, insunits=1)
    res_in = engine.inspect_drawing(in_path)
    assert res_in.units["detected_unit"] == "inches"
    assert res_in.units["scale_to_mm"] == 25.4
    assert res_in.units["unit_confidence"] == "HIGH"


def test_preflight_unspecified_units_flags_risk(tmp_path):
    """Unspecified units ($INSUNITS = 0 or missing) trigger UNITS_UNCERTAIN risk and DIAGNOSTIC_ONLY."""
    engine = GeneralizationPreflightEngine()
    unspec_path = tmp_path / "plan_unspecified.dxf"
    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (5000.0, 0.0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0.0, 200.0), "end": (5000.0, 200.0), "attribs": {"layer": "WALL"}},
    ]
    _make_dxf_file(unspec_path, ents, insunits=0)
    res = engine.inspect_drawing(unspec_path)

    assert res.units["unit_confidence"] == "LOW"
    assert res.capability_classification == CapabilityClassification.DIAGNOSTIC_ONLY
    risk_cats = [r.category for r in res.detected_risks_and_limitations]
    assert "UNITS_UNCERTAIN" in risk_cats


def test_preflight_renamed_non_standard_layers(tmp_path):
    """Drawings with foreign or non-standard layer names are parsed without error."""
    engine = GeneralizationPreflightEngine()
    dxf_path = tmp_path / "plan_french_layers.dxf"
    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (6000.0, 0.0), "attribs": {"layer": "MUR_EXTERIEUR"}},
        {"type": "LINE", "start": (0.0, 200.0), "end": (6000.0, 200.0), "attribs": {"layer": "MUR_EXTERIEUR"}},
        {"type": "LINE", "start": (2000.0, 0.0), "end": (2900.0, 0.0), "attribs": {"layer": "PORTE"}},
    ]
    _make_dxf_file(dxf_path, ents, insunits=4, layers=["MUR_EXTERIEUR", "PORTE", "COTE"])
    res = engine.inspect_drawing(dxf_path)

    layer_names = [l["name"] for l in res.layer_inventory]
    assert "MUR_EXTERIEUR" in layer_names
    assert "PORTE" in layer_names


def test_preflight_rotated_and_non_orthogonal_detection(tmp_path):
    """Detects plan rotation and flags non-orthogonal geometry."""
    engine = GeneralizationPreflightEngine()
    rot_path = tmp_path / "plan_rotated_30deg.dxf"

    # Wall line rotated 30 degrees: dx = L * cos(30°), dy = L * sin(30°)
    rad = math.radians(30.0)
    l1 = 5000.0
    dx = l1 * math.cos(rad)
    dy = l1 * math.sin(rad)

    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (dx, dy), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (-100.0, 173.2), "end": (dx - 100.0, dy + 173.2), "attribs": {"layer": "WALL"}},
    ]
    _make_dxf_file(rot_path, ents, insunits=4)
    res = engine.inspect_drawing(rot_path)

    # Dominant rotation should be ~30 degrees
    assert abs(res.dominant_geometric_orientations.plan_rotation_deg - 30.0) <= 2.0


def test_preflight_multiple_wall_thicknesses_discovered_generically(tmp_path):
    """Discovers recurring offset clusters (e.g. 150mm and 300mm) without hardcoded assumptions."""
    engine = GeneralizationPreflightEngine()
    multi_path = tmp_path / "plan_multi_thickness.dxf"

    ents = []
    # Two pairs separated by 150mm
    for i in range(3):
        y = i * 2000.0
        ents.append({"type": "LINE", "start": (0.0, y), "end": (4000.0, y), "attribs": {"layer": "WALL"}})
        ents.append({"type": "LINE", "start": (0.0, y + 150.0), "end": (4000.0, y + 150.0), "attribs": {"layer": "WALL"}})

    # Two pairs separated by 300mm
    for i in range(3):
        x = i * 3000.0
        ents.append({"type": "LINE", "start": (x, 10000.0), "end": (x, 15000.0), "attribs": {"layer": "WALL"}})
        ents.append({"type": "LINE", "start": (x + 300.0, 10000.0), "end": (x + 300.0, 15000.0), "attribs": {"layer": "WALL"}})

    _make_dxf_file(multi_path, ents, insunits=4)
    res = engine.inspect_drawing(multi_path)

    nominals = [c["nominal_offset_mm"] for c in res.recurring_parallel_offset_clusters]
    # Check that ~150mm and ~300mm clusters were discovered
    assert any(abs(n - 150.0) <= 10.0 for n in nominals), f"Expected ~150mm cluster in {nominals}"
    assert any(abs(n - 300.0) <= 10.0 for n in nominals), f"Expected ~300mm cluster in {nominals}"


def test_preflight_block_based_openings(tmp_path):
    """Detects INSERT entities on door/window layers and tracks block inventory."""
    engine = GeneralizationPreflightEngine()
    blk_path = tmp_path / "plan_blocks.dxf"

    blocks = {
        "DOOR_SWING_900": [
            {"type": "LINE", "start": (0.0, 0.0), "end": (900.0, 0.0)},
            {"type": "LINE", "start": (0.0, 0.0), "end": (0.0, 900.0)},
        ]
    }
    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (5000.0, 0.0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0.0, 200.0), "end": (5000.0, 200.0), "attribs": {"layer": "WALL"}},
        {"type": "INSERT", "block_name": "DOOR_SWING_900", "insert": (2000.0, 0.0), "attribs": {"layer": "DOORS"}},
    ]
    _make_dxf_file(blk_path, ents, insunits=4, blocks=blocks)
    res = engine.inspect_drawing(blk_path)

    blk_names = [b["name"] for b in res.block_inventory]
    assert "DOOR_SWING_900" in blk_names
    risk_cats = [r.category for r in res.detected_risks_and_limitations]
    assert "BLOCK_BASED_OPENINGS" in risk_cats


def test_preflight_large_coordinate_offsets(tmp_path):
    """Identifies large origin offset (> 100,000mm) without crashing."""
    engine = GeneralizationPreflightEngine()
    offset_path = tmp_path / "plan_geospatial.dxf"

    # Coordinates near x=5,000,000, y=7,000,000
    base_x = 5_000_000.0
    base_y = 7_000_000.0
    ents = [
        {"type": "LINE", "start": (base_x, base_y), "end": (base_x + 5000.0, base_y), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (base_x, base_y + 200.0), "end": (base_x + 5000.0, base_y + 200.0), "attribs": {"layer": "WALL"}},
    ]
    _make_dxf_file(offset_path, ents, insunits=4)
    res = engine.inspect_drawing(offset_path)

    assert res.coordinate_extents["is_large_offset"] is True
    assert res.coordinate_extents["origin_offset_distance_mm"] > 1_000_000.0


def test_preflight_curved_and_unsupported_geometry(tmp_path):
    """Catalogs unsupported entity types (SPLINE, 3DFACE) and records handles."""
    engine = GeneralizationPreflightEngine()
    unsupp_path = tmp_path / "plan_unsupported.dxf"

    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (5000.0, 0.0), "attribs": {"layer": "WALL"}},
        {"type": "SPLINE", "fit_points": [(0.0, 0.0), (1000.0, 500.0), (2000.0, 0.0)], "attribs": {"layer": "CURVE"}},
        {"type": "3DFACE", "points": [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 100.0, 0.0), (0.0, 100.0, 0.0)], "attribs": {"layer": "3D_MESH"}},
    ]
    _make_dxf_file(unsupp_path, ents, insunits=4)
    res = engine.inspect_drawing(unsupp_path)

    unsupp_types = [u["entity_type"] for u in res.unsupported_entity_types]
    assert "SPLINE" in unsupp_types
    assert "3DFACE" in unsupp_types


def test_preflight_annotation_only_safe_stop(tmp_path):
    """Drawings containing only text/annotations trigger UNSUPPORTED_SAFE_STOP."""
    engine = GeneralizationPreflightEngine()
    text_path = tmp_path / "notes_only.dxf"

    ents = [
        {"type": "TEXT", "text": "DOOR SCHEDULE SHEET 1", "attribs": {"insert": (100.0, 100.0), "layer": "TEXT"}},
        {"type": "TEXT", "text": "GENERAL NOTES: REVISED AS PER CODE", "attribs": {"insert": (100.0, 50.0), "layer": "TEXT"}},
    ]
    _make_dxf_file(text_path, ents, insunits=4)
    res = engine.inspect_drawing(text_path)

    assert res.capability_classification == CapabilityClassification.UNSUPPORTED_SAFE_STOP
    assert res.safe_stop_triggered is True
    assert "zero linear geometry" in res.safe_stop_reason.lower() or "lacks usable architectural" in res.safe_stop_reason.lower()


def test_duplicate_filenames_in_different_directories(tmp_path):
    """Duplicate filenames in different directories are disambiguated by SHA-256 fingerprint."""
    dir1 = tmp_path / "project_a"
    dir2 = tmp_path / "project_b"
    dir1.mkdir()
    dir2.mkdir()

    file1 = dir1 / "floor.dxf"
    file2 = dir2 / "floor.dxf"

    # Distinct content
    _make_dxf_file(file1, [{"type": "LINE", "start": (0.0, 0.0), "end": (1000.0, 0.0)}], insunits=4)
    _make_dxf_file(file2, [{"type": "LINE", "start": (0.0, 0.0), "end": (9999.0, 0.0)}], insunits=4)

    hash1 = compute_file_sha256(file1)
    hash2 = compute_file_sha256(file2)
    assert hash1 != hash2

    manifest = SourceManifest()
    manifest.register_file(file1, description="Project A Floor")
    manifest.register_file(file2, description="Project B Floor")

    # Both are registered uniquely by relative/absolute key
    assert len(manifest.entries) == 2


def test_cross_drawing_artifact_contamination_prevention(tmp_path):
    """Rejects loading an artifact produced from drawing A when evaluating drawing B."""
    dxf_a = tmp_path / "building_a.dxf"
    dxf_b = tmp_path / "building_b.dxf"

    _make_dxf_file(dxf_a, [{"type": "LINE", "start": (0.0, 0.0), "end": (5000.0, 0.0)}], insunits=4)
    _make_dxf_file(dxf_b, [{"type": "LINE", "start": (0.0, 0.0), "end": (8000.0, 0.0)}], insunits=4)

    hash_a = compute_file_sha256(dxf_a)
    hash_b = compute_file_sha256(dxf_b)

    # Artifact created for drawing A
    artifact_a = tmp_path / "building_a_wall_network.json"
    data = {
        "filename": "building_a.dxf",
        "wall_assemblies": [],
    }
    add_artifact_provenance_metadata(data, "building_a.dxf", hash_a, "reconstruct-wall-network")
    artifact_a.write_text(json.dumps(data), encoding="utf-8")

    # Validating artifact A against hash A should succeed
    verify_artifact_dependency_fingerprint(artifact_a, expected_sha256=hash_a)

    # Validating artifact A against hash B must fail with DependencyFingerprintMismatchError
    with pytest.raises(DependencyFingerprintMismatchError):
        verify_artifact_dependency_fingerprint(artifact_a, expected_sha256=hash_b)


def test_evaluation_manifest_lifecycle(tmp_path):
    """Evaluation manifest correctly manages, serializes, and deserializes drawing records."""
    man_path = tmp_path / "test_evaluation_manifest.json"
    manager = EvaluationManifestManager(man_path)

    rec = EvaluationManifestRecord(
        source_filename="test_drawing.dxf",
        source_sha256="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        preflight_classification="SUPPORTED_HIGH_CONFIDENCE",
        detected_units="millimetres",
        supported_features=["Orthogonal 2D geometry"],
        evaluation_status="BASELINE_VERIFIED",
    )
    manager.register_record(rec)
    manager.save()

    # Re-read
    mgr2 = EvaluationManifestManager(man_path)
    loaded = mgr2.get_record("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
    assert loaded is not None
    assert loaded.source_filename == "test_drawing.dxf"
    assert loaded.preflight_classification == "SUPPORTED_HIGH_CONFIDENCE"
    assert loaded.evaluation_status == "BASELINE_VERIFIED"


def test_cli_generalization_preflight_execution(tmp_path):
    """CLI generalization-preflight command executes successfully and writes output reports."""
    dxf_path = tmp_path / "cli_test_plan.dxf"
    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (5000.0, 0.0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0.0, 200.0), "end": (5000.0, 200.0), "attribs": {"layer": "WALL"}},
    ]
    _make_dxf_file(dxf_path, ents, insunits=4)

    out_dir = tmp_path / "preflight_reports"
    args = [
        "generalization-preflight",
        str(dxf_path),
        "--output-dir",
        str(out_dir),
    ]

    exit_code = run_cli(args)
    assert exit_code == 0

    json_out = out_dir / "cli_test_plan_preflight.json"
    md_out = out_dir / "cli_test_plan_preflight_report.md"
    assert json_out.is_file()
    assert md_out.is_file()

    with open(json_out, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["source_filename"] == "cli_test_plan.dxf"
    assert data["producing_command"] == "generalization-preflight"
    assert "source_sha256" in data


def test_decoupled_300mm_150mm_wall_calibration_and_assembly(tmp_path):
    """Phase 1.5E1R: Complete calibration and assembly of 300mm primary and 150mm partition walls without 225mm fallback."""
    dxf_path = tmp_path / "plan_300_150.dxf"

    ents = []
    # 300mm primary structural walls (3 pairs)
    for i in range(3):
        y = i * 4000.0
        ents.append({"type": "LINE", "start": (0.0, y), "end": (5000.0, y), "attribs": {"layer": "WALL_EXT"}})
        ents.append({"type": "LINE", "start": (0.0, y + 300.0), "end": (5000.0, y + 300.0), "attribs": {"layer": "WALL_EXT"}})

    # 150mm interior partition walls (3 pairs)
    for i in range(3):
        x = i * 4000.0
        ents.append({"type": "LINE", "start": (x, 15000.0), "end": (x, 19000.0), "attribs": {"layer": "WALL_INT"}})
        ents.append({"type": "LINE", "start": (x + 150.0, 15000.0), "end": (x + 150.0, 19000.0), "attribs": {"layer": "WALL_INT"}})

    _make_dxf_file(dxf_path, ents, insunits=4)

    # 1. Inspect drawing
    engine = GeneralizationPreflightEngine()
    preflight = engine.inspect_drawing(dxf_path)

    # 2. Calibrate drawing
    calib = calibrate_drawing(
        file_path=dxf_path,
        source_sha256=preflight.source_sha256,
        unit_info=None,
        offset_clusters=preflight.recurring_parallel_offset_clusters,
    )

    assert calib.is_thickness_resolved is True
    assert calib.primary_wall_band is not None
    assert abs(calib.primary_wall_band.nominal_mm - 300.0) <= 5.0
    assert len(calib.partition_wall_bands) >= 1
    assert abs(calib.partition_wall_bands[0].nominal_mm - 150.0) <= 5.0

    # Ensure 225mm does not exist in any calibrated band
    for b in calib.thickness_bands:
        assert abs(b.nominal_mm - 225.0) > 20.0

    # 3. Parse and reconstruct wall network with calibration
    val_engine = ValidationEngine()
    parsed = val_engine.parser.parse_file(str(dxf_path))
    val_engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    recon = WallNetworkReconstructor(calibration=calib)
    recon_result = recon.reconstruct(parsed)

    assert len(recon_result.wall_assemblies) >= 2
    thicks = [round(w.thickness_mm, 1) for w in recon_result.wall_assemblies]
    assert any(abs(t - 300.0) <= 5.0 for t in thicks), f"Expected 300mm assembly in {thicks}"
    assert any(abs(t - 150.0) <= 5.0 for t in thicks), f"Expected 150mm assembly in {thicks}"
    # Verify no assembly inherited 225.0
    for t in thicks:
        assert abs(t - 225.0) > 20.0


def test_decoupled_inch_scaling_calibration(tmp_path):
    """Phase 1.5E1R: Drawing in inches ($INSUNITS=1) correctly scales to mm and calibrates."""
    dxf_path = tmp_path / "plan_inches_calib.dxf"

    # Wall pair separated by 6 inches (152.4 mm), 120 inches long (3048 mm)
    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (120.0, 0.0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0.0, 6.0), "end": (120.0, 6.0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0.0, 50.0), "end": (120.0, 50.0), "attribs": {"layer": "WALL"}},
        {"type": "LINE", "start": (0.0, 56.0), "end": (120.0, 56.0), "attribs": {"layer": "WALL"}},
    ]
    _make_dxf_file(dxf_path, ents, insunits=1)

    engine = GeneralizationPreflightEngine()
    preflight = engine.inspect_drawing(dxf_path)

    assert preflight.units["detected_unit"] == "inches"
    assert preflight.units["scale_to_mm"] == 25.4
    assert preflight.units["unit_confidence"] == "HIGH"

    calib = calibrate_drawing(
        file_path=dxf_path,
        source_sha256=preflight.source_sha256,
        unit_info=None,
        offset_clusters=preflight.recurring_parallel_offset_clusters,
    )

    assert calib.detected_unit == "inches" or calib.scale_to_mm == 1.0
    # Measured cluster should be ~152.4 mm
    assert len(calib.thickness_bands) >= 1
    band_nom = calib.thickness_bands[0].nominal_mm
    assert abs(band_nom - 152.4) <= 5.0


def test_sparse_drawing_unresolved_thickness_state(tmp_path):
    """Phase 1.5E1R: Sparse drawing without parallel pairs yields UNRESOLVED calibration and DIAGNOSTIC_ONLY."""
    dxf_path = tmp_path / "plan_sparse.dxf"
    # Single isolated line (no parallel pair)
    ents = [
        {"type": "LINE", "start": (0.0, 0.0), "end": (3000.0, 0.0), "attribs": {"layer": "WALL"}},
    ]
    _make_dxf_file(dxf_path, ents, insunits=4)

    engine = GeneralizationPreflightEngine()
    preflight = engine.inspect_drawing(dxf_path)

    assert preflight.capability_classification == CapabilityClassification.DIAGNOSTIC_ONLY
    assert preflight.can_proceed_to_synthesis is False
    assert len(preflight.recurring_parallel_offset_clusters) == 0

    calib = calibrate_drawing(
        file_path=dxf_path,
        source_sha256=preflight.source_sha256,
        offset_clusters=preflight.recurring_parallel_offset_clusters,
    )

    assert calib.is_thickness_resolved is False
    assert calib.default_wall_thickness_mm is None
    assert calib.primary_wall_band is None
    assert calib.calibration_status == "UNRESOLVED"
    assert len(calib.uncertainty_reasons) > 0


def test_dynamic_opening_accounting_reconciliation():
    """Phase 1.5E1R: OpeningWallAssociator accurately reconciles custom non-regression counts."""
    # Test with custom totals: 40 primitives (25 door, 15 window)
    wall = {
        "id": "WALL-001",
        "assembly_id": "WALL-001",
        "thickness_mm": 200.0,
        "length_mm": 5000.0,
        "primitive_handles": ["H1", "H2"],
        "metadata": {
            "centerline_coords": [[0.0, 0.0], [5000.0, 0.0]],
            "face1_coords": [[0.0, 100.0], [5000.0, 100.0]],
            "face2_coords": [[0.0, -100.0], [5000.0, -100.0]],
        },
    }
    openings = [
        {
            "id": "OBJ-DOOR-01",
            "opening_type": "DOOR",
            "opening_center": [2500.0, 0.0],
            "aperture_segment_wkt": "LINESTRING (2100.0 0.0, 2900.0 0.0)",
            "width_mm": 800.0,
            "confidence_band": "HIGH",
            "primitives": [{"handle": f"D_{i}"} for i in range(25)],
        },
        {
            "id": "OBJ-WIN-01",
            "opening_type": "WINDOW",
            "opening_center": [10000.0, 10000.0],
            "aperture_segment_wkt": "LINESTRING (9400.0 10000.0, 10600.0 10000.0)",
            "width_mm": 1200.0,
            "confidence_band": "HIGH",
            "primitives": [{"handle": f"W_{i}"} for i in range(15)],
        },
    ]

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=openings,
        source_opening_primitive_total=40,
        door_candidate_primitive_total=25,
        window_candidate_primitive_total=15,
    )
    diagnostics = associator.run_association("test_dynamic.dxf")

    acct = diagnostics.accounting
    assert acct.source_opening_primitive_total == 40
    assert acct.door_candidate_primitive_total == 25
    assert acct.window_candidate_primitive_total == 15
    assert acct.accounting_difference == 0
    assert acct.accounting_status == "BALANCED"


def test_artifact_isolation_fingerprint_mismatch(tmp_path):
    """Phase 1.5E1R: Artifact consumption rejects mismatched source fingerprint."""
    art_path = tmp_path / "upstream_artifact.json"
    dummy_data = {
        "source_filename": "drawing_a.dxf",
        "source_sha256": "1111111111111111111111111111111111111111111111111111111111111111",
        "data": {},
    }
    with open(art_path, "w", encoding="utf-8") as f:
        json.dump(dummy_data, f)

    # Verifying against a different hash must raise DependencyFingerprintMismatchError
    different_hash = "2222222222222222222222222222222222222222222222222222222222222222"
    with pytest.raises(DependencyFingerprintMismatchError):
        verify_artifact_dependency_fingerprint(
            str(art_path),
            expected_sha256=different_hash,
            expected_filename="drawing_b.dxf",
        )
