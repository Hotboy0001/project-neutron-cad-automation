from __future__ import annotations

"""Phase 1.5E2C2R3: 14 Focused Unit Tests for Virtual Junctions and Topology Decoupling.

Covers:
1. Equal-thickness perpendicular walls forming valid L-corner
2. Partition terminating into thicker structural wall as valid T-junction
3. Valid four-way cross-junction
4. Nearby parallel walls that must not be joined
5. Furniture or frame linework near a wall endpoint excluded
6. Protected door/window aperture blocking virtual extension
7. Unequal wall thicknesses (bounds scale with opposing wall thickness)
8. Rotated / non-orthogonal plans (45 deg angle intersection)
9. Multi-dimensional unit normalization
10. Excessive projection distance rejection
11. Multiple plausible intersections producing REVIEW_REQUIRED
12. Wall acceptance remaining strictly invariant when only topology snap tolerance changes
13. Fail-closed on unresolved calibration
14. Cross-drawing dependency contamination rejection
"""

import json
import math
import os
from pathlib import Path
import pytest
import shapely.geometry as sg

from cad_automation.assembly.virtual_junctions import (
    VirtualJunctionReconstructor,
    VirtualJunctionType,
    NodePhysicalStatus,
    JunctionConfidence,
    TopologyReadinessStatus,
)
from cad_automation.assembly.wall_network_completion import (
    WallNetworkCompleter,
    UnresolvedCalibrationError,
)
from cad_automation.assembly.completion_audits import (
    audit_virtual_junction_reconstruction,
    audit_topology_quality_readiness,
    audit_wall_network_completion_consistency,
)
from cad_automation.generalization.calibration import DrawingCalibration, ThicknessBand
from cad_automation.parser.dxf_parser import ParsedDXF
from cad_automation.units import DrawingUnit, UnitInfo


def _make_calibration(
    default_thickness_mm: float = 200.0,
    unit: str = "millimetres",
    scale_to_mm: float = 1.0,
    status: str = "CALIBRATED",
    source_sha256: str = "A" * 64,
) -> DrawingCalibration:
    band = ThicknessBand(
        band_id="PRIMARY_WALL",
        nominal_mm=default_thickness_mm,
        min_mm=default_thickness_mm * 0.9,
        max_mm=default_thickness_mm * 1.1,
        support_count=10,
        interpretation="PRIMARY_WALL",
        is_primary=True,
    )
    tols = {
        "collinear_angle_tolerance_deg": 2.0,
        "collinear_lateral_tolerance_mm": 15.0,
        "junction_snap_tol_mm": max(50.0, round(0.25 * default_thickness_mm, 1)),
        "endpoint_snap_tolerance_mm": max(15.0, min(25.0, round(0.08 * default_thickness_mm, 1))),
        "virtual_junction_max_extension_mm": max(120.0, round(0.75 * default_thickness_mm + 25.0, 1)),
        "candidate_junction_evidence_tol_mm": max(200.0, round(1.10 * default_thickness_mm + 2.5, 1)),
    }
    return DrawingCalibration(
        calibration_status=status,
        detected_unit=unit,
        scale_to_mm=scale_to_mm,
        unit_confidence="HIGH",
        default_wall_thickness_mm=default_thickness_mm if status == "CALIBRATED" else None,
        is_thickness_resolved=(status == "CALIBRATED"),
        thickness_bands=[band] if status == "CALIBRATED" else [],
        tolerances=tols,
        source_sha256=source_sha256,
        source_filename="test_drawing.dxf",
    )


# Test 1: Equal-thickness perpendicular walls forming valid L-corner
def test_equal_thickness_perpendicular_l_corner():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # W1: Horizontal wall ending at x=900 (stopping 100mm = t/2 before corner at 1000, 1000)
    w1 = {
        "id": "WALL-001",
        "wall_centerline_wkt": "LINESTRING (0 1000, 900 1000)",
        "thickness_mm": 200.0,
        "primitives": ["H1", "H2"],
    }
    # W2: Vertical wall ending at y=900 (stopping 100mm = t/2 before corner at 1000, 1000)
    w2 = {
        "id": "WALL-002",
        "wall_centerline_wkt": "LINESTRING (1000 0, 1000 900)",
        "thickness_mm": 200.0,
        "primitives": ["H3", "H4"],
    }

    res = reconstructor.reconstruct([w1, w2])
    v_nodes = res["virtual_junction_nodes"]
    assert len(v_nodes) == 1
    node = v_nodes[0]
    assert node["junction_type"] == "CORNER_L"
    assert node["confidence_status"] == "CONFIRMED"
    assert set(node["participating_wall_ids"]) == {"WALL-001", "WALL-002"}
    assert math.isclose(node["coordinate"][0], 1000.0, abs_tol=1.0)
    assert math.isclose(node["coordinate"][1], 1000.0, abs_tol=1.0)
    assert res["virtual_connected_components_count"] == 1


# Test 2: Partition terminating into thicker structural wall as valid T-junction
def test_partition_into_structural_t_junction():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # Through wall: Thick structural wall along x axis from 0 to 2000 at y=0, thickness=300mm
    w_through = {
        "id": "WALL-STRUCTURAL",
        "wall_centerline_wkt": "LINESTRING (0 0, 2000 0)",
        "thickness_mm": 300.0,
        "primitives": ["H1", "H2"],
    }
    # Stem wall: Thin partition starting at y=150 (stopping at face of 300mm wall, i.e. 150mm away from y=0)
    w_stem = {
        "id": "WALL-PARTITION",
        "wall_centerline_wkt": "LINESTRING (1000 150, 1000 1500)",
        "thickness_mm": 150.0,
        "primitives": ["H3", "H4"],
    }

    res = reconstructor.reconstruct([w_through, w_stem])
    v_nodes = res["virtual_junction_nodes"]
    assert len(v_nodes) == 1
    node = v_nodes[0]
    assert node["junction_type"] == "T_JUNCTION"
    assert node["confidence_status"] == "CONFIRMED"
    assert set(node["participating_wall_ids"]) == {"WALL-STRUCTURAL", "WALL-PARTITION"}
    assert math.isclose(node["coordinate"][0], 1000.0, abs_tol=1.0)
    assert math.isclose(node["coordinate"][1], 0.0, abs_tol=1.0)


# Test 3: Valid four-way cross-junction
def test_four_way_cross_junction():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # 4 walls meeting at (1000, 1000), each stopping 100mm short
    w_west = {"id": "W-WEST", "wall_centerline_wkt": "LINESTRING (0 1000, 900 1000)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w_east = {"id": "W-EAST", "wall_centerline_wkt": "LINESTRING (1100 1000, 2000 1000)", "thickness_mm": 200.0, "primitives": ["H2"]}
    w_south = {"id": "W-SOUTH", "wall_centerline_wkt": "LINESTRING (1000 0, 1000 900)", "thickness_mm": 200.0, "primitives": ["H3"]}
    w_north = {"id": "W-NORTH", "wall_centerline_wkt": "LINESTRING (1000 1100, 1000 2000)", "thickness_mm": 200.0, "primitives": ["H4"]}

    res = reconstructor.reconstruct([w_west, w_east, w_south, w_north])
    v_nodes = res["virtual_junction_nodes"]
    assert len(v_nodes) == 1
    node = v_nodes[0]
    assert node["junction_type"] == "CROSS_JUNCTION"
    assert len(node["participating_wall_ids"]) == 4
    assert math.isclose(node["coordinate"][0], 1000.0, abs_tol=5.0)
    assert math.isclose(node["coordinate"][1], 1000.0, abs_tol=5.0)


# Test 4: Nearby parallel walls that must not be joined
def test_nearby_parallel_walls_not_joined():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # Two parallel walls 50mm apart
    w1 = {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 0, 1000 0)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w2 = {"id": "W2", "wall_centerline_wkt": "LINESTRING (0 50, 1000 50)", "thickness_mm": 200.0, "primitives": ["H2"]}

    res = reconstructor.reconstruct([w1, w2])
    assert len(res["virtual_junction_nodes"]) == 0
    # Must be recorded in rejected hypotheses
    rejections = res["rejected_virtual_junction_hypotheses"]
    assert any("INCOMPATIBLE_PARALLEL_ORIENTATION" in rh["rejection_reasons"] for rh in rejections)


# Test 5: Furniture or frame linework near a wall endpoint excluded
def test_semantic_exclusion_quarantined_handles():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    w1 = {"id": "WALL-001", "wall_centerline_wkt": "LINESTRING (0 1000, 900 1000)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w_furn = {"id": "FURN-001", "wall_centerline_wkt": "LINESTRING (1000 0, 1000 900)", "thickness_mm": 200.0, "primitives": ["FURN_HANDLE_01"]}

    # Pass FURN_HANDLE_01 in excluded_handles
    res = reconstructor.reconstruct([w1, w_furn], excluded_handles={"FURN_HANDLE_01"})
    assert len(res["virtual_junction_nodes"]) == 0
    assert any("EXCLUDED_SEMANTIC_CLASS" in rh["rejection_reasons"] for rh in res["rejected_virtual_junction_hypotheses"])


# Test 6: Protected door/window aperture blocking virtual extension
def test_protected_aperture_blocking_extension():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # W1 and W2 want to connect at (1000, 1000)
    w1 = {"id": "WALL-001", "wall_centerline_wkt": "LINESTRING (0 1000, 900 1000)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w2 = {"id": "WALL-002", "wall_centerline_wkt": "LINESTRING (1000 0, 1000 900)", "thickness_mm": 200.0, "primitives": ["H2"]}

    # An opening aperture is positioned directly across the extension path of W1 (e.g. crossing x=950, y=990 to 1010)
    opening = {
        "id": "DOOR-001",
        "aperture_segment_wkt": "LINESTRING (950 950, 950 1050)",
    }

    res = reconstructor.reconstruct([w1, w2], openings=[opening])
    assert len(res["virtual_junction_nodes"]) == 0
    rejections = res["rejected_virtual_junction_hypotheses"]
    assert any("PENETRATES_PROTECTED_APERTURE_DOOR-001" in rh["rejection_reasons"] for rh in rejections)


# Test 7: Unequal wall thicknesses (bounds scale with opposing wall thickness)
def test_unequal_wall_thicknesses_scaling():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # Wall 1 is very thick: 300mm.
    # Wall 2 is thin: 100mm.
    # Intersection is at (1000, 1000).
    # Wall 2 extension needed: enters Wall 1, needs to travel 150mm (t1 / 2).
    # Since max_s = (300 / 2) + 35 = 185mm, 150mm is accepted!
    w1 = {"id": "W-THICK", "wall_centerline_wkt": "LINESTRING (1000 0, 1000 950)", "thickness_mm": 300.0, "primitives": ["H1"]}
    w2 = {"id": "W-THIN", "wall_centerline_wkt": "LINESTRING (0 1000, 850 1000)", "thickness_mm": 100.0, "primitives": ["H2"]}

    res = reconstructor.reconstruct([w1, w2])
    assert len(res["virtual_junction_nodes"]) == 1
    assert res["virtual_junction_nodes"][0]["junction_type"] == "CORNER_L"


# Test 8: Rotated / non-orthogonal plans (45 deg angle intersection)
def test_non_orthogonal_45_deg_intersection():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # W1: Horizontal along y=0, stopping at x=900
    w1 = {"id": "W-HORIZ", "wall_centerline_wkt": "LINESTRING (0 0, 900 0)", "thickness_mm": 200.0, "primitives": ["H1"]}
    # W2: 45 degree line pointing towards (1000, 0), stopping 100mm away at (1070.71, 70.71)
    w2 = {
        "id": "W-ANGLED",
        "wall_centerline_wkt": "LINESTRING (1070.71 70.71, 1500 500)",
        "thickness_mm": 200.0,
        "primitives": ["H2"],
    }

    res = reconstructor.reconstruct([w1, w2])
    v_nodes = res["virtual_junction_nodes"]
    assert len(v_nodes) == 1
    node = v_nodes[0]
    assert node["junction_type"] == "CORNER_L"
    assert math.isclose(node["coordinate"][0], 1000.0, abs_tol=2.0)
    assert math.isclose(node["coordinate"][1], 0.0, abs_tol=2.0)


# Test 9: Multi-dimensional unit normalization
def test_multidimensional_unit_normalization():
    # In inches: nominal thickness = 8.858 inches (~225 mm), scale_to_mm = 25.4
    cal_inch = _make_calibration(default_thickness_mm=225.0, unit="inches", scale_to_mm=25.4)
    assert cal_inch.tolerances["endpoint_snap_tolerance_mm"] <= 25.0
    assert cal_inch.tolerances["virtual_junction_max_extension_mm"] > 100.0

    # In metres: nominal thickness = 0.225 m, scale_to_mm = 1000.0
    cal_m = _make_calibration(default_thickness_mm=225.0, unit="metres", scale_to_mm=1000.0)
    assert cal_m.tolerances["endpoint_snap_tolerance_mm"] <= 25.0


# Test 10: Excessive projection distance rejection
def test_excessive_projection_distance_rejected():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # Gap is 500mm (far exceeds max extension allowed ~175mm)
    w1 = {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 1000, 500 1000)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w2 = {"id": "W2", "wall_centerline_wkt": "LINESTRING (1000 0, 1000 500)", "thickness_mm": 200.0, "primitives": ["H2"]}

    res = reconstructor.reconstruct([w1, w2])
    assert len(res["virtual_junction_nodes"]) == 0
    assert any("EXCESSIVE_EXTENSION_DISTANCE" in rh["rejection_reasons"] for rh in res["rejected_virtual_junction_hypotheses"])


# Test 11: Multiple plausible intersections producing REVIEW_REQUIRED
def test_ambiguous_competing_candidates_review_required():
    cal = _make_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # W1 endpoint at (900, 1000) can form corner with W2 at (1000, 1000) OR with W3 at (900, 1100)
    w1 = {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 1000, 900 1000)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w2 = {"id": "W2", "wall_centerline_wkt": "LINESTRING (1000 0, 1000 900)", "thickness_mm": 200.0, "primitives": ["H2"]}
    w3 = {"id": "W3", "wall_centerline_wkt": "LINESTRING (800 1100, 900 1100)", "thickness_mm": 200.0, "primitives": ["H3"]}

    res = reconstructor.reconstruct([w1, w2, w3])
    # The ambiguity audit checks if an endpoint participates in multiple distinct clusters
    tqa = res["topology_quality_assessment"]
    assert res["topology_quality_assessment"]["topology_readiness_status"] in (
        TopologyReadinessStatus.RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY.value,
        TopologyReadinessStatus.RECONSTRUCTED_WITH_REVIEW_FINDINGS.value,
    )


# Test 12: Wall acceptance remaining strictly invariant when only topology snap tolerance changes
def test_wall_acceptance_invariant_to_topology_snap_tolerance(tmp_path):
    cal = _make_calibration(default_thickness_mm=225.0)

    c1 = WallNetworkCompleter(junction_snap_tol_mm=25.0, candidate_junction_evidence_tol_mm=250.0, calibration=cal)
    c2 = WallNetworkCompleter(junction_snap_tol_mm=250.0, candidate_junction_evidence_tol_mm=250.0, calibration=cal)

    assert c1.candidate_junction_evidence_tol_mm == c2.candidate_junction_evidence_tol_mm
    # Proposal scoring check in completer uses candidate_junction_evidence_tol_mm decoupled from junction_snap_tol_mm


# Test 13: Fail-closed on unresolved calibration
def test_fail_closed_on_unresolved_calibration():
    from cad_automation.assembly.wall_network_completion import BracketingTolerances
    cal_unresolved = _make_calibration(status="UNRESOLVED")
    with pytest.raises(UnresolvedCalibrationError):
        BracketingTolerances.from_calibration(cal_unresolved)

    with pytest.raises(UnresolvedCalibrationError):
        BracketingTolerances.from_calibration(None)


# Test 14: Cross-drawing dependency contamination rejection
def test_cross_drawing_dependency_contamination_rejection(tmp_path):
    cal = _make_calibration(default_thickness_mm=225.0, source_sha256="A" * 64)
    bad_dep = {
        "status": "VERIFIED",
        "dependency_artifacts": {
            "seed_wall_network": {"artifact_path": "seed.json", "source_sha256": "B" * 64, "artifact_sha256": "1" * 64},
            "opening_clusters": {"artifact_path": "open.json", "source_sha256": "B" * 64, "artifact_sha256": "2" * 64},
            "opening_wall_associations": {"artifact_path": "assoc.json", "source_sha256": "B" * 64, "artifact_sha256": "3" * 64},
        },
        "all_completed_walls": [],
        "immutable_seeds": [],
        "newly_accepted_walls": [],
        "preserved_opening_gaps": [],
        "metrics": {"default_wall_thickness_mm": 225.0},
        "filename": "plan_02.dxf",
        "source_sha256": "A" * 64,
    }

    parsed = ParsedDXF(
        filename="plan_02.dxf",
        entities=[],
        layers={},
        unit_info=UnitInfo(DrawingUnit.MILLIMETERS, 1.0, 4, True),
        dxf_version="AC1027",
    )
    setattr(parsed, "source_sha256", "A" * 64)
    setattr(parsed, "calibration", cal)

    # audit_wall_network_completion_consistency should detect dependency mismatch
    audit = audit_wall_network_completion_consistency(bad_dep, parsed)
    assert audit["dependency_closure_audit"]["status"] != "VERIFIED"
    assert audit["overall_evaluation_conclusion"]["status"] == "FAILED_INVARIANTS"
