from __future__ import annotations

"""Phase 1.5E2C2R2: Synthetic Algorithm Tests for Gap Bracketing, Calibration, Unit Normalization, and Topology Consistency.

Direct production-level tests covering:
1. Valid two-sided collinear bracketing
2. Identical segment rejection
3. Perpendicular flank rejection
4. Same-side flank rejection
5. Aperture-interior overlap rejection
6. Excessive normal offset rejection
7. Excessive endpoint distance rejection
8. Mismatching association host rejection (invariants)
9. Unrelated parallel corridor rejection
10. Different wall thicknesses calibration derivation
11. Unit normalization across inches, cm, metres, and feet
12. Non-orthogonal but valid walls (e.g. 45 degrees)
13. No candidate flanks
14. One-sided bracketing rejection
15. Continuous wall passing through an aperture rejection
16. Audit recomputation detecting a deliberately falsified serialized evidence boolean
17. Authoritative topology metrics agreement using calibrated snap tolerance
18. Fail-closed unresolved calibration rejection
19. Dynamic data-derived audit accounting (accepted gaps = 2, seed overlaps = 3)
20. Topology discrepancy producing FAILED_INVARIANTS
21. Seed overlap producing explicit review disposition (PASSED_WITH_REVIEW_FINDINGS)
22. Dependency closure audit failing on missing or stale dependencies
23. Audit containing zero Plan 03 governance assertions
24. Cross-drawing audit-completion rejection
"""

import json
import math
import os
from pathlib import Path
import pytest
import shapely.geometry as sg

from cad_automation.assembly.wall_network_completion import (
    BracketingTolerances,
    GapStatus,
    PreservedOpeningGapRecord,
    UnresolvedCalibrationError,
    compute_wall_network_topology,
    evaluate_aperture_longitudinal_bracketing,
)
from cad_automation.assembly.completion_audits import (
    audit_dependency_artifacts_closure,
    audit_gap_bracketing_geometry,
    audit_wall_network_completion_consistency,
)
from cad_automation.generalization.calibration import DrawingCalibration, ThicknessBand
from cad_automation.integrity import compute_file_sha256


def _make_resolved_calibration(
    nominal_thickness_mm: float = 225.0,
    unit: str = "millimetres",
    scale_to_mm: float = 1.0,
    angle_tol_deg: float = 15.0,
    status: str = "CALIBRATED",
    is_thickness_resolved: bool = True,
) -> DrawingCalibration:
    band = ThicknessBand(
        band_id=f"{int(nominal_thickness_mm)}_PRIMARY",
        nominal_mm=nominal_thickness_mm,
        min_mm=nominal_thickness_mm * 0.95,
        max_mm=nominal_thickness_mm * 1.05,
        support_count=50,
        interpretation=f"{int(nominal_thickness_mm)}mm Primary Wall Band",
        is_primary=True,
    )
    return DrawingCalibration(
        source_filename="test_drawing.dxf",
        source_sha256="A" * 64,
        detected_unit=unit,
        scale_to_mm=scale_to_mm,
        is_thickness_resolved=is_thickness_resolved,
        default_wall_thickness_mm=nominal_thickness_mm,
        primary_wall_band=band,
        thickness_bands=[band],
        calibration_status=status,
        tolerances={
            "opening_wall_angle_tolerance_deg": angle_tol_deg,
            "collinear_angle_tol_deg": 3.0,
            "junction_snap_tol_mm": max(50.0, round(0.25 * nominal_thickness_mm, 1)),
        },
        uncertainty_reasons=[] if status == "CALIBRATED" else ["Calibration unresolved test"],
    )


def _make_wall(wall_id: str, p1: tuple[float, float], p2: tuple[float, float], thickness_mm: float = 225.0) -> dict:
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length_mm = math.hypot(dx, dy)
    line = sg.LineString([p1, p2])
    return {
        "id": wall_id,
        "thickness_mm": thickness_mm,
        "length_mm": length_mm,
        "geometry_wkt": line.wkt,
        "wall_centerline_wkt": line.wkt,
        "metadata": {
            "centerline_coords": [list(p1), list(p2)],
        },
        "primitives": [{"handle": f"H_{wall_id}_1"}, {"handle": f"H_{wall_id}_2"}],
    }


def test_valid_two_sided_collinear_bracketing():
    """1. Separate collinear walls flanking an aperture on opposite sides must pass bracketing."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w_before = _make_wall("WALL_BEFORE", (0.0, 0.0), (1000.0, 0.0))
    w_after = _make_wall("WALL_AFTER", (1900.0, 0.0), (3000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_before, w_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["bracketing_predicate_passed"] is True
    assert res["evidence_continues"] is True
    assert res["distinct_flanks"] is True
    assert res["best_before"]["wall_id"] == "WALL_BEFORE"
    assert res["best_after"]["wall_id"] == "WALL_AFTER"


def test_identical_segment_rejection():
    """2. Single wall assembly serving as both before and after flank must be rejected."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w1 = _make_wall("WALL_01", (0.0, 0.0), (1000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w1],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is not None
    assert res["best_after"] is None
    assert res["distinct_flanks"] is False
    assert res["evidence_continues"] is False
    assert res["bracketing_predicate_passed"] is False

    with pytest.raises(ValueError, match="must have both before-gap and after-gap"):
        bad_rec = PreservedOpeningGapRecord(
            id="GAP-BAD-01",
            associated_opening_ids=["OP-01"],
            opening_type="DOOR",
            aperture_width_mm=900.0,
            projected_aperture_segment=[(1000.0, 0.0), (1900.0, 0.0)],
            gap_confidence=0.9,
            gap_status=GapStatus.CONFIRMED_GAP,
            host_wall_assembly_id="WALL_01",
            adjacent_wall_ids=["WALL_01"],
            contributing_wall_primitive_handles=["H1", "H2"],
            before_gap_wall_portion={"wall_assembly_id": "WALL_01", "segment": [(0.0, 0.0), (1000.0, 0.0)]},
            after_gap_wall_portion=None,
        )
        bad_rec.to_dict()


def test_perpendicular_flank_rejection():
    """3. Wall segment perpendicular to host direction must be rejected as a valid flank."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w_perp = _make_wall("WALL_PERP", (1000.0, 0.0), (1000.0, 1000.0))
    w_after = _make_wall("WALL_AFTER", (1900.0, 0.0), (3000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_perp, w_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["bracketing_predicate_passed"] is False


def test_same_side_flank_rejection():
    """4. Two walls on the same side of the aperture (both before) cannot provide two-sided bracketing."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w1 = _make_wall("WALL_B1", (0.0, 0.0), (500.0, 0.0))
    w2 = _make_wall("WALL_B2", (500.0, 0.0), (1000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w1, w2],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is not None
    assert res["best_after"] is None
    assert res["bracketing_predicate_passed"] is False


def test_aperture_interior_overlap_rejection():
    """5. Wall penetrating into the aperture interior beyond tolerance (5mm) must be rejected."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w_overlap = _make_wall("WALL_OVERLAP", (0.0, 0.0), (1050.0, 0.0))
    w_after = _make_wall("WALL_AFTER", (1900.0, 0.0), (3000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_overlap, w_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["bracketing_predicate_passed"] is False


def test_excessive_normal_offset():
    """6. Wall exceeding the calibrated host corridor lateral tolerance must be rejected."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    assert tols.host_corridor_tolerance_mm == 150.0

    w_far = _make_wall("WALL_FAR", (0.0, 200.0), (1000.0, 200.0))
    w_after = _make_wall("WALL_AFTER", (1900.0, 0.0), (3000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_far, w_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["bracketing_predicate_passed"] is False


def test_excessive_endpoint_distance():
    """7. Wall ending too far from aperture (> max_flank_endpoint_distance_mm) must be rejected."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    assert tols.max_flank_endpoint_distance_mm == 350.0

    w_distant = _make_wall("WALL_DISTANT", (0.0, 0.0), (600.0, 0.0))
    w_after = _make_wall("WALL_AFTER", (1900.0, 0.0), (3000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_distant, w_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["bracketing_predicate_passed"] is False


def test_mismatching_association_host():
    """8. Fail-closed invariants reject gap if selected host is not among flanking evidence."""
    with pytest.raises(ValueError, match="not present in verified flanking evidence"):
        bad_rec = PreservedOpeningGapRecord(
            id="GAP-BAD-HOST",
            associated_opening_ids=["OP-01"],
            opening_type="DOOR",
            aperture_width_mm=900.0,
            projected_aperture_segment=[(1000.0, 0.0), (1900.0, 0.0)],
            gap_confidence=0.9,
            gap_status=GapStatus.CONFIRMED_GAP,
            host_wall_assembly_id="WALL_UNRELATED",
            adjacent_wall_ids=["WALL_BEFORE", "WALL_AFTER"],
            contributing_wall_primitive_handles=["H1", "H2"],
            before_gap_wall_portion={"wall_assembly_id": "WALL_BEFORE", "segment": [(0.0, 0.0), (1000.0, 0.0)]},
            after_gap_wall_portion={"wall_assembly_id": "WALL_AFTER", "segment": [(1900.0, 0.0), (3000.0, 0.0)]},
            evidence_wall_continues_both_sides=True,
            distinct_flanks=True,
            bracketing_predicate_passed=True,
        )
        bad_rec.to_dict()


def test_unrelated_parallel_corridor():
    """9. Flanking walls in unrelated parallel corridor must not satisfy bracketing."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w_par_before = _make_wall("WALL_PAR_B", (0.0, 500.0), (1000.0, 500.0))
    w_par_after = _make_wall("WALL_PAR_A", (1900.0, 500.0), (3000.0, 500.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_par_before, w_par_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["best_after"] is None
    assert res["bracketing_predicate_passed"] is False


def test_different_wall_thicknesses_calibration():
    """10. Calibrated tolerances adapt dynamically to different wall thickness bands."""
    cal_partition = _make_resolved_calibration(nominal_thickness_mm=100.0)
    tols_partition = BracketingTolerances.from_calibration(cal_partition)
    assert tols_partition.default_wall_thickness_mm == 100.0
    assert tols_partition.host_corridor_tolerance_mm == 75.0  # bounded floor
    assert tols_partition.max_flank_endpoint_distance_mm == 200.0  # bounded floor
    assert tols_partition.aperture_interior_overlap_tolerance_mm == 5.0
    assert tols_partition.min_usable_flank_length_mm == 25.0

    cal_structural = _make_resolved_calibration(nominal_thickness_mm=300.0)
    tols_structural = BracketingTolerances.from_calibration(cal_structural)
    assert tols_structural.default_wall_thickness_mm == 300.0
    assert tols_structural.host_corridor_tolerance_mm == 200.0  # (2/3) * 300 = 200.0mm
    assert tols_structural.max_flank_endpoint_distance_mm == 462.5  # 1.5 * 300 + 12.5 = 462.5mm
    assert tols_structural.aperture_interior_overlap_tolerance_mm == 6.6  # 0.022 * 300 = 6.6mm
    assert tols_structural.min_usable_flank_length_mm == 30.0  # 0.1 * 300 = 30.0mm


def test_unit_normalization_multidimensional():
    """11. Tolerances and geometric bracketing evaluate identically across normalized units: inches, cm, metres, and feet."""
    # 1. 6-inch wall (152.4 mm)
    cal_inch = _make_resolved_calibration(nominal_thickness_mm=152.4, unit="inches", scale_to_mm=25.4)
    tols_inch = BracketingTolerances.from_calibration(cal_inch)
    assert tols_inch.detected_unit == "inches"
    assert tols_inch.unit_scale_used == 25.4
    assert tols_inch.default_wall_thickness_mm == 152.4
    assert tols_inch.host_corridor_tolerance_mm == 101.6  # (2/3) * 152.4 = 101.6 mm, within [75.0, 250.0]
    assert tols_inch.max_flank_endpoint_distance_mm == 241.1  # 1.5 * 152.4 + 12.5 = 241.1 mm, within [200.0, 500.0]
    assert tols_inch.aperture_interior_overlap_tolerance_mm == 5.0  # max(5.0, 0.022*152.4 = 3.35)
    assert tols_inch.min_usable_flank_length_mm == 25.0  # max(25.0, 0.1*152.4 = 15.24)

    # Geometric accept/reject on 6-inch wall
    w_close = _make_wall("W_CLOSE", (0.0, 80.0), (1000.0, 80.0), thickness_mm=152.4)
    w_after = _make_wall("W_AFTER", (1900.0, 0.0), (3000.0, 0.0), thickness_mm=152.4)
    res_close = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_close, w_after],
        tolerances=tols_inch,
        host_direction=(1.0, 0.0),
    )
    assert res_close["bracketing_predicate_passed"] is True

    w_far = _make_wall("W_FAR", (0.0, 120.0), (1000.0, 120.0), thickness_mm=152.4)
    res_far = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_far, w_after],
        tolerances=tols_inch,
        host_direction=(1.0, 0.0),
    )
    assert res_far["best_before"] is None
    assert res_far["bracketing_predicate_passed"] is False

    # 2. 15 cm wall (150.0 mm)
    cal_cm = _make_resolved_calibration(nominal_thickness_mm=150.0, unit="centimetres", scale_to_mm=10.0)
    tols_cm = BracketingTolerances.from_calibration(cal_cm)
    assert tols_cm.host_corridor_tolerance_mm == 100.0  # (2/3) * 150.0 = 100.0 mm
    assert tols_cm.max_flank_endpoint_distance_mm == 237.5  # 1.5 * 150.0 + 12.5 = 237.5 mm
    assert tols_cm.aperture_interior_overlap_tolerance_mm == 5.0
    assert tols_cm.min_usable_flank_length_mm == 25.0

    # 3. 0.2 m wall (200.0 mm)
    cal_m = _make_resolved_calibration(nominal_thickness_mm=200.0, unit="metres", scale_to_mm=1000.0)
    tols_m = BracketingTolerances.from_calibration(cal_m)
    assert tols_m.host_corridor_tolerance_mm == 133.3  # (2/3) * 200.0 = 133.3 mm
    assert tols_m.max_flank_endpoint_distance_mm == 312.5  # 1.5 * 200.0 + 12.5 = 312.5 mm

    # 4. 0.75 ft wall (228.6 mm)
    cal_ft = _make_resolved_calibration(nominal_thickness_mm=228.6, unit="feet", scale_to_mm=304.8)
    tols_ft = BracketingTolerances.from_calibration(cal_ft)
    assert tols_ft.host_corridor_tolerance_mm == 152.4  # (2/3) * 228.6 = 152.4 mm
    assert tols_ft.max_flank_endpoint_distance_mm == 355.4  # 1.5 * 228.6 + 12.5 = 355.4 mm


def test_non_orthogonal_valid_walls_bracketing():
    """12. Aperture and flanking walls at 45 degrees bracket correctly."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    u = (1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0))
    p1 = (0.0, 0.0)
    p2 = (1000.0 * u[0], 1000.0 * u[1])
    ap1 = p2
    ap2 = (1900.0 * u[0], 1900.0 * u[1])
    p3 = ap2
    p4 = (3000.0 * u[0], 3000.0 * u[1])

    w_before = _make_wall("WALL_45_BEFORE", p1, p2)
    w_after = _make_wall("WALL_45_AFTER", p3, p4)

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=(ap1, ap2),
        aperture_width_mm=900.0,
        wall_assemblies=[w_before, w_after],
        tolerances=tols,
        host_direction=u,
    )

    assert res["bracketing_predicate_passed"] is True
    assert res["distinct_flanks"] is True
    assert res["best_before"]["wall_id"] == "WALL_45_BEFORE"
    assert res["best_after"]["wall_id"] == "WALL_45_AFTER"


def test_no_candidate_flanks():
    """13. Aperture with no walls in proximity returns no flanks and fails bracketing."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["best_after"] is None
    assert res["distinct_flanks"] is False
    assert res["bracketing_predicate_passed"] is False


def test_one_sided_bracketing_rejection():
    """14. Wall present on only one side of aperture fails bracketing."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w_after = _make_wall("WALL_AFTER_ONLY", (1900.0, 0.0), (3000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["best_after"] is not None
    assert res["distinct_flanks"] is False
    assert res["bracketing_predicate_passed"] is False


def test_continuous_wall_passing_through_aperture():
    """15. Continuous wall passing through aperture is rejected (interior overlap)."""
    cal = _make_resolved_calibration()
    tols = BracketingTolerances.from_calibration(cal)
    w_continuous = _make_wall("WALL_CONT", (0.0, 0.0), (3000.0, 0.0))

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=((1000.0, 0.0), (1900.0, 0.0)),
        aperture_width_mm=900.0,
        wall_assemblies=[w_continuous],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )

    assert res["best_before"] is None
    assert res["best_after"] is None
    assert res["bracketing_predicate_passed"] is False


def test_audit_recomputation_detects_falsified_boolean():
    """16. Audit detects when a serialized record claims bracketing passed but geometry fails."""
    cal = _make_resolved_calibration()
    w_before = _make_wall("WALL_B", (0.0, 0.0), (1000.0, 0.0))
    # Missing after flank
    completion_data = {
        "filename": "fake.dxf",
        "source_sha256": "A" * 64,
        "all_completed_walls": [w_before],
        "preserved_opening_gaps": [
            {
                "id": "GAP-FALSIFIED",
                "gap_status": "CONFIRMED_GAP",
                "is_quarantined": False,
                "projected_aperture_segment": [(1000.0, 0.0), (1900.0, 0.0)],
                "evidence_wall_continues_both_sides": True,
                "distinct_flanks": True,
                "bracketing_predicate_passed": True,  # Falsified!
                "host_wall_direction": [1.0, 0.0],
            }
        ],
    }

    class MockParsed:
        filename = "fake.dxf"
        source_sha256 = "A" * 64
        calibration = cal

    audit_res = audit_gap_bracketing_geometry(completion_data, MockParsed())
    assert audit_res["summary"]["discrepancies_detected_count"] == 1
    assert audit_res["summary"]["audit_verdict"] == "FAILED_DISCREPANCIES_DETECTED"
    rec = audit_res["per_gap_audit_records"][0]
    assert rec["audit_verdict"] == "AUDIT_DISCREPANCY_DETECTED"
    assert len(rec["discrepancy_reasons"]) > 0


def test_topology_metrics_matching_between_completion_and_consistency():
    """17. Topology metrics agree exactly between compute_wall_network_topology and consistency audit using calibrated snap tolerance."""
    w1 = _make_wall("W1", (0.0, 0.0), (1000.0, 0.0))
    w2 = _make_wall("W2", (1000.0, 0.0), (1000.0, 1000.0))  # Corner at (1000, 0)
    w3 = _make_wall("W3", (1000.0, 0.0), (2000.0, 0.0))    # T-junction at (1000, 0)

    walls = [w1, w2, w3]
    top = compute_wall_network_topology(walls, junction_snap_tol_mm=50.0)

    assert top["wall_nodes_count"] == 4
    assert top["wall_edges_count"] == 3
    assert top["t_junctions_count"] == 1
    assert top["corners_count"] == 0
    assert top["unresolved_endpoints_count"] == 3

    completion_data = {
        "filename": "synthetic_top.dxf",
        "source_sha256": "A" * 64,
        "all_completed_walls": walls,
        "immutable_seeds": [w1],
        "newly_accepted_walls": [w2, w3],
        "preserved_opening_gaps": [],
        "dependency_artifacts": {},
        "metrics": {
            "wall_nodes_count": 4,
            "wall_edges_count": 3,
            "corners_count": 0,
            "t_junctions_count": 1,
            "cross_junctions_count": 0,
            "unresolved_endpoints_count": 3,
            "total_unique_wall_primitives": 6,
            "junction_snap_tol_mm": 50.0,
            "topology_tolerance_applied": {
                "applied_junction_snap_tol_mm": 50.0,
                "derivation_rule": "Test 50mm",
            },
            "geometric_span_coverage_status": "NOT_AVAILABLE",
            "geometric_span_coverage_pct": None,
        },
    }

    class MockParsed:
        filename = "synthetic_top.dxf"
        source_sha256 = "A" * 64
        calibration = _make_resolved_calibration()

    audit = audit_wall_network_completion_consistency(completion_data, MockParsed(), interference_audit={"summary": {}})
    assert audit["topology_reconciliation_audit"]["status"] == "VERIFIED"
    assert audit["topology_reconciliation_audit"]["topology_agreement_with_completion_json"] is True
    assert len(audit["topology_reconciliation_audit"]["discrepancies"]) == 0


def test_unresolved_calibration_fails_closed():
    """18. Calibration without resolved thickness, scale, or CALIBRATED status fails closed."""
    # 1. Missing calibration raises UnresolvedCalibrationError
    with pytest.raises(UnresolvedCalibrationError, match="Drawing calibration is missing"):
        BracketingTolerances.from_calibration(None)

    # 2. Unresolved thickness raises UnresolvedCalibrationError
    cal_unresolved_thk = _make_resolved_calibration(is_thickness_resolved=False)
    with pytest.raises(UnresolvedCalibrationError, match="Drawing wall thickness is unresolved"):
        BracketingTolerances.from_calibration(cal_unresolved_thk)

    # 3. Non-calibrated status raises UnresolvedCalibrationError
    cal_failed = _make_resolved_calibration(status="FAILED")
    with pytest.raises(UnresolvedCalibrationError, match="calibration status is 'FAILED'"):
        BracketingTolerances.from_calibration(cal_failed)


def test_dynamic_data_derived_audit_outcomes(tmp_path):
    """19. Audit dynamically derives accepted_gaps_count=2 and seed_overlaps=3 without hardcoding."""
    w1 = _make_wall("W1", (0.0, 0.0), (1000.0, 0.0))
    w2 = _make_wall("W2", (1900.0, 0.0), (3000.0, 0.0))
    walls = [w1, w2]

    # Two valid accepted gaps
    g1 = {
        "id": "GAP-01",
        "gap_status": "CONFIRMED_GAP",
        "host_wall_assembly_id": "W1",
        "contributing_wall_primitive_handles": ["H1"],
        "evidence_wall_continues_both_sides": True,
        "distinct_flanks": True,
        "bracketing_predicate_passed": True,
    }
    g2 = {
        "id": "GAP-02",
        "gap_status": "PROVISIONAL_GAP",
        "host_wall_assembly_id": "W1",
        "contributing_wall_primitive_handles": ["H1"],
        "evidence_wall_continues_both_sides": True,
        "distinct_flanks": True,
        "bracketing_predicate_passed": True,
    }

    # Create dummy dependency files
    dxf_sha = "B" * 64
    dxf_fn = "test_drawing.dxf"

    dep_files = {}
    dep_artifacts = {}
    for k in ("seed_wall_network", "opening_clusters", "opening_wall_associations"):
        fp = tmp_path / f"{k}.json"
        content = {
            "source_filename": dxf_fn,
            "source_sha256": dxf_sha,
            "artifact_schema_version": "1.0",
            "producing_command": "test-cmd",
        }
        fp.write_text(json.dumps(content), encoding="utf-8")
        h = compute_file_sha256(fp)
        dep_artifacts[k] = {
            "path": str(fp),
            "source_filename": dxf_fn,
            "source_sha256": dxf_sha,
            "artifact_sha256": h,
            "artifact_schema_version": "1.0",
            "producing_command": "test-cmd",
            "verification_status": "VERIFIED",
        }

    completion_data = {
        "filename": dxf_fn,
        "source_sha256": dxf_sha,
        "all_completed_walls": walls,
        "immutable_seeds": [w1],
        "newly_accepted_walls": [w2],
        "preserved_opening_gaps": [g1, g2],
        "dependency_artifacts": dep_artifacts,
        "metrics": {
            "wall_nodes_count": 4,
            "wall_edges_count": 2,
            "corners_count": 0,
            "t_junctions_count": 0,
            "cross_junctions_count": 0,
            "unresolved_endpoints_count": 4,
            "total_unique_wall_primitives": 4,
            "junction_snap_tol_mm": 50.0,
            "geometric_span_coverage_status": "NOT_AVAILABLE",
            "geometric_span_coverage_pct": None,
        },
    }

    mock_parsed = DrawingCalibration(
        source_filename=dxf_fn,
        source_sha256=dxf_sha,
        detected_unit="mm",
        scale_to_mm=1.0,
        is_thickness_resolved=True,
        default_wall_thickness_mm=225.0,
        tolerances={"junction_snap_tol_mm": 50.0},
    )

    # Mock interference audit with 3 seed overlaps
    interf_audit = {
        "summary": {
            "newly_accepted_walls_crossings_count": 0,
            "newly_accepted_walls_overlaps_count": 0,
            "seed_walls_overlaps_count": 3,
        }
    }

    audit = audit_wall_network_completion_consistency(
        completion_data, mock_parsed, interference_audit=interf_audit
    )

    concl = audit["overall_evaluation_conclusion"]
    assert concl["accepted_gaps_count"] == 2
    assert concl["retained_seed_overlaps_count"] == 3
    assert concl["status"] == "PASSED_WITH_REVIEW_FINDINGS"
    assert audit["gap_reconciliation_audit"]["accepted_gaps_count"] == 2
    assert audit["gap_reconciliation_audit"]["status"] == "VERIFIED_ACCEPTED_GAPS_PASS_INVARIANTS"
    assert "plan_03_embargo_intact" not in concl


def test_topology_discrepancy_produces_failed_invariants():
    """20. A discrepancy between serialized and recomputed topology triggers FAILED_INVARIANTS."""
    w1 = _make_wall("W1", (0.0, 0.0), (1000.0, 0.0))
    walls = [w1]

    completion_data = {
        "filename": "test.dxf",
        "source_sha256": "A" * 64,
        "all_completed_walls": walls,
        "immutable_seeds": [w1],
        "newly_accepted_walls": [],
        "preserved_opening_gaps": [],
        "dependency_artifacts": {},
        "metrics": {
            "wall_nodes_count": 999,  # Discrepancy! Actual is 2
            "wall_edges_count": 1,
            "corners_count": 0,
            "t_junctions_count": 0,
            "cross_junctions_count": 0,
            "unresolved_endpoints_count": 2,
            "total_unique_wall_primitives": 2,
            "junction_snap_tol_mm": 50.0,
            "geometric_span_coverage_status": "NOT_AVAILABLE",
            "geometric_span_coverage_pct": None,
        },
    }

    class MockParsed:
        filename = "test.dxf"
        source_sha256 = "A" * 64
        calibration = _make_resolved_calibration()

    audit = audit_wall_network_completion_consistency(completion_data, MockParsed(), interference_audit={"summary": {}})
    assert audit["topology_reconciliation_audit"]["status"] == "FAILED_DISCREPANCY"
    assert audit["overall_evaluation_conclusion"]["status"] == "FAILED_INVARIANTS"


def test_dependency_closure_audit_stale_hash(tmp_path):
    """22. Dependency closure audit fails safely when a dependency artifact hash is stale."""
    dxf_sha = "C" * 64
    dxf_fn = "dep_test.dxf"

    dep_p = tmp_path / "seed_wall_network.json"
    dep_p.write_text(json.dumps({"source_filename": dxf_fn, "source_sha256": dxf_sha}), encoding="utf-8")
    actual_hash = compute_file_sha256(dep_p)

    comp_data = {
        "dependency_artifacts": {
            "seed_wall_network": {
                "path": str(dep_p),
                "source_filename": dxf_fn,
                "source_sha256": dxf_sha,
                "artifact_sha256": "STALE_WRONG_HASH",
                "artifact_schema_version": "1.0",
                "producing_command": "reconstruct-wall-network",
                "verification_status": "VERIFIED",
            },
            "opening_clusters": {
                "path": str(dep_p),
                "source_filename": dxf_fn,
                "source_sha256": dxf_sha,
                "artifact_sha256": actual_hash,
                "artifact_schema_version": "1.0",
                "producing_command": "cluster-openings",
                "verification_status": "VERIFIED",
            },
            "opening_wall_associations": {
                "path": str(dep_p),
                "source_filename": dxf_fn,
                "source_sha256": dxf_sha,
                "artifact_sha256": actual_hash,
                "artifact_schema_version": "1.0",
                "producing_command": "associate-openings",
                "verification_status": "VERIFIED",
            },
        }
    }

    res = audit_dependency_artifacts_closure(comp_data, dxf_fn, dxf_sha)
    assert res["status"] == "FAILED"
    assert any("does not match disk file hash" in d for d in res["discrepancies"])


def test_cli_audit_completion_cross_drawing_rejection(tmp_path):
    """23. audit-completion CLI command fails closed (exit code 2) on cross-drawing combinations."""
    from cad_automation.cli import run_cli

    # Attempt running audit-completion pairing Regression DXF with Holdout-01 completion JSON
    out_dir = tmp_path / "cross_audit_reports"
    exit_code = run_cli([
        "audit-completion",
        "input/favour_ground_floor.dxf",
        "--completion-json",
        "reports/holdout_plan_02_wall_network_completion.json",
        "--output-dir",
        str(out_dir),
    ])
    assert exit_code == 2
    # Verify zero audit output files written
    assert not os.path.exists(out_dir) or len(os.listdir(out_dir)) == 0

    # Also test reversed combination if regression completion exists
    reg_comp = "reports/favour_ground_floor_wall_network_completion.json"
    if os.path.exists(reg_comp):
        exit_code_rev = run_cli([
            "audit-completion",
            "input/holdout_plan_02.dxf",
            "--completion-json",
            reg_comp,
            "--output-dir",
            str(out_dir),
        ])
        assert exit_code_rev == 2
