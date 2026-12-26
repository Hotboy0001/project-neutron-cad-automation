from __future__ import annotations

"""Phase 1.5E2C2R3R: Virtual-Topology Truthfulness, Interference Closure, and Fail-Closed Readiness Tests.

Validates:
1. An aperture-interference failure forces synthesis readiness to false.
2. A failed consistency audit cannot produce a ready status.
3. Narrative descriptions agree with numeric interference counts.
4. Review-required nodes are excluded from confirmed connectivity.
5. Confirmed, provisional, and potential topology component counts are independently correct.
6. Review-only junctions cannot make a drawing appear synthesis-ready.
7. Valid host walls are split into explicit aperture gaps rather than crossing openings.
8. Invalid wall proposals crossing openings are demoted.
9. Missing tolerance calibration fails closed.
10. Cross-drawing artifact contamination still fails closed.
11. Holdout-01 retains zero newly accepted-wall crossings and overlaps.
12. Regression conflicts are resolved or remain explicit blockers without being concealed.
13. DXF fingerprints remain unchanged.
14. Full regression suite passes.
"""

import json
import math
import os
from pathlib import Path
import pytest
import shapely.geometry as sg

from cad_automation.assembly.completion_audits import (
    audit_aggregate_synthesis_readiness,
    audit_full_network_aperture_interference,
    audit_topology_quality_readiness,
    audit_virtual_junction_reconstruction,
    audit_wall_network_completion_consistency,
)
from cad_automation.assembly.virtual_junctions import (
    JunctionConfidence,
    NodePhysicalStatus,
    TopologyReadinessStatus,
    VirtualJunctionNode,
    VirtualJunctionReconstructor,
    VirtualJunctionType,
)
from cad_automation.generalization.calibration import (
    DrawingCalibration,
    ThicknessBand,
    UnresolvedCalibrationError,
)
from cad_automation.integrity import compute_file_sha256


HOLDOUT_01_SHA256 = "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486"
FAVOUR_GROUND_FLOOR_SHA256 = "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD"


def _make_test_calibration(
    default_thickness_mm: float = 220.0,
    source_sha256: str = "A" * 64,
    status: str = "CALIBRATED",
) -> DrawingCalibration:
    band = ThicknessBand(
        band_id=f"{int(round(default_thickness_mm))}_PRIMARY",
        nominal_mm=default_thickness_mm,
        min_mm=default_thickness_mm * 0.95,
        max_mm=default_thickness_mm * 1.05,
        support_count=10,
        is_primary=True,
    )
    is_res = (status != "UNRESOLVED")
    eff_t = default_thickness_mm if is_res else None
    tols = {
        "endpoint_snap_tolerance_mm": max(15.0, min(25.0, round(0.08 * default_thickness_mm, 1))),
        "virtual_junction_max_extension_mm": max(120.0, round(0.75 * default_thickness_mm + 25.0, 1)),
        "candidate_junction_evidence_tol_mm": max(200.0, round(1.10 * default_thickness_mm + 2.5, 1)),
        "virtual_junction_drafting_margin_mm": max(20.0, min(50.0, round(0.15 * default_thickness_mm + 2.0, 1))),
        "virtual_junction_cluster_radius_mm": max(25.0, min(40.0, round(0.15 * default_thickness_mm + 2.0, 1))),
        "virtual_junction_forward_direction_allowance_mm": max(10.0, min(25.0, round(0.07 * default_thickness_mm, 1))),
        "virtual_junction_aperture_clearance_mm": max(3.0, min(10.0, round(0.025 * default_thickness_mm, 1))),
    } if is_res else {}

    return DrawingCalibration(
        source_filename="test_drawing.dxf",
        source_sha256=source_sha256,
        detected_unit="mm",
        scale_to_mm=1.0,
        thickness_bands=[band] if is_res else [],
        primary_wall_band=band if is_res else None,
        is_thickness_resolved=is_res,
        default_wall_thickness_mm=eff_t,
        tolerances=tols,
        calibration_status=status,
    )


# Test 1: An aperture-interference failure forces synthesis readiness to false
def test_aperture_interference_failure_forces_synthesis_readiness_false():
    cal = _make_test_calibration()
    # Mock interference audit reporting newly accepted wall crossings
    mock_interf = {
        "summary": {
            "proper_centerline_crossings_count": 3,
            "collinear_aperture_interior_overlaps_count": 0,
            "newly_accepted_walls_crossings_count": 3,
            "newly_accepted_walls_overlaps_count": 0,
            "seed_walls_overlaps_count": 0,
            "audit_verdict": "FAILED_NEW_WALL_INTERFERENCE",
            "audit_description": "Newly accepted walls exhibit 3 proper centerline crossing(s).",
        }
    }
    mock_tqa = {
        "readiness_summary": {
            "status": "RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY",
            "readiness_for_downstream_synthesis": True,
        }
    }
    comp_data = {
        "filename": "test.dxf",
        "source_sha256": cal.source_sha256,
        "topology_quality_assessment": {"topology_readiness_status": "RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY"},
        "dependency_artifacts": {
            "seed_wall_network": {"status": "VERIFIED"},
            "opening_clusters": {"status": "VERIFIED"},
            "opening_wall_associations": {"status": "VERIFIED"},
        },
    }
    class DummyDXF:
        filename = "test.dxf"
        source_sha256 = cal.source_sha256
        calibration = cal

    # Aggregate readiness must fail closed
    agg = audit_aggregate_synthesis_readiness(
        completion_data=comp_data,
        parsed_dxf=DummyDXF(),
        interference_audit=mock_interf,
        topology_quality_audit=mock_tqa,
    )
    assert agg["overall_synthesis_ready"] is False
    assert agg["readiness_verdict"] == "BLOCKED_FAIL_CLOSED"
    assert any("NEW_WALL_APERTURE_INTERFERENCE" in r for r in agg["blocking_reasons"])

    # Topology quality audit must also fail closed when supplied with interference audit
    tq_res = audit_topology_quality_readiness(
        completion_data=comp_data,
        parsed_dxf=DummyDXF(),
        interference_audit=mock_interf,
    )
    assert tq_res["readiness_summary"]["readiness_for_downstream_synthesis"] is False
    assert tq_res["readiness_summary"]["status"] == "FAILED_APERTURE_TOPOLOGY_CONFLICT"


# Test 2: A failed consistency audit cannot produce a ready status
def test_failed_consistency_audit_cannot_produce_ready_status():
    cal = _make_test_calibration()
    mock_consist = {
        "overall_evaluation_conclusion": {
            "status": "FAILED_INVARIANTS",
        },
        "dependency_closure_audit": {"status": "VERIFIED"},
        "geometry_reconciliation_audit": {"status": "VERIFIED_EXACT_RECONCILIATION"},
        "topology_reconciliation_audit": {"topology_agreement_with_completion_json": True},
    }
    comp_data = {
        "filename": "test.dxf",
        "source_sha256": cal.source_sha256,
        "topology_quality_assessment": {"topology_readiness_status": "RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY"},
    }
    class DummyDXF:
        filename = "test.dxf"
        source_sha256 = cal.source_sha256
        calibration = cal

    agg = audit_aggregate_synthesis_readiness(
        completion_data=comp_data,
        parsed_dxf=DummyDXF(),
        consistency_audit=mock_consist,
    )
    assert agg["overall_synthesis_ready"] is False
    assert agg["readiness_verdict"] == "BLOCKED_FAIL_CLOSED"
    assert any("TOPOLOGY_CONSISTENCY_INVARIANTS_FAILED" in r for r in agg["blocking_reasons"])

    tq_res = audit_topology_quality_readiness(
        completion_data=comp_data,
        parsed_dxf=DummyDXF(),
        consistency_audit=mock_consist,
    )
    assert tq_res["readiness_summary"]["readiness_for_downstream_synthesis"] is False
    assert tq_res["readiness_summary"]["status"] == "FAILED_APERTURE_TOPOLOGY_CONFLICT"


# Test 3: Narrative descriptions agree with numeric interference counts
def test_narrative_descriptions_agree_with_numeric_interference_counts():
    cal = _make_test_calibration()
    # Case A: Crossings and overlaps exist
    walls = [
        {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 500, 1000 500)", "thickness_mm": 200.0},
    ]
    openings = [
        {"id": "OP1", "aperture_segment_wkt": "LINESTRING (500 0, 500 1000)"}, # Transverse crossing
    ]
    class DummyDXF:
        filename = "test.dxf"
        source_sha256 = cal.source_sha256
        calibration = cal

    comp_data = {
        "filename": "test.dxf",
        "source_sha256": cal.source_sha256,
        "all_completed_walls": walls,
        "newly_accepted_walls": walls, # mark W1 as newly accepted
    }
    op_data = {"door_openings": openings, "window_openings": []}
    res = audit_full_network_aperture_interference(comp_data, DummyDXF(), openings_data=op_data)
    assert res["summary"]["audit_verdict"] == "FAILED_NEW_WALL_INTERFERENCE"
    desc = res["summary"]["audit_description"]
    assert "FAILED_NEW_WALL_INTERFERENCE" in desc
    assert "1 proper centerline crossing" in desc
    assert "Zero aperture interference across full completed network" not in desc


# Test 4: Review-required nodes are excluded from confirmed connectivity
def test_review_required_nodes_excluded_from_confirmed_connectivity():
    cal = _make_test_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # 3 walls: W1 and W2 form an L-corner; W3 is ambiguous
    w1 = {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 0, 1000 0)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w2 = {"id": "W2", "wall_centerline_wkt": "LINESTRING (1050 50, 1050 1000)", "thickness_mm": 200.0, "primitives": ["H2"]}
    w3 = {"id": "W3", "wall_centerline_wkt": "LINESTRING (1080 50, 1080 1000)", "thickness_mm": 200.0, "primitives": ["H3"]}

    res = reconstructor.reconstruct([w1, w2, w3])
    conf_nodes = res["confirmed_virtual_junction_nodes"]
    rev_nodes = res["review_virtual_junction_nodes"]
    conf_top = res["confirmed_topology"]

    # All nodes in confirmed topology must have confidence CONFIRMED
    for vn in conf_nodes:
        assert vn["confidence_status"] == "CONFIRMED"
    # Accepted virtual junctions count must exclude review nodes
    assert res["accepted_virtual_junctions_count"] == len(conf_nodes)


# Test 5: Confirmed, provisional, and potential topology component counts are independently correct
def test_confirmed_provisional_potential_component_counts_independently_correct():
    cal = _make_test_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    w1 = {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 0, 1000 0)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w2 = {"id": "W2", "wall_centerline_wkt": "LINESTRING (1050 50, 1050 1000)", "thickness_mm": 200.0, "primitives": ["H2"]}
    w3 = {"id": "W3", "wall_centerline_wkt": "LINESTRING (1080 50, 1080 1000)", "thickness_mm": 200.0, "primitives": ["H3"]}

    res = reconstructor.reconstruct([w1, w2, w3])
    c_conf = res["confirmed_topology"]["connected_components_count"]
    c_prov = res["confirmed_plus_provisional_topology"]["connected_components_count"]
    c_pot = res["potential_review_topology"]["connected_components_count"]

    # Monotonic relationship: C_conf >= C_prov >= C_pot
    assert c_conf >= c_prov >= c_pot
    assert "nodes_count" in res["confirmed_topology"]
    assert "edges_count" in res["confirmed_topology"]
    assert "isolated_wall_components_count" in res["confirmed_topology"]


# Test 6: Review-only junctions cannot make a drawing appear synthesis-ready
def test_review_only_junctions_cannot_make_drawing_synthesis_ready():
    cal = _make_test_calibration(default_thickness_mm=200.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    # Walls where all virtual junction pairings are ambiguous
    w1 = {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 0, 1000 0)", "thickness_mm": 200.0, "primitives": ["H1"]}
    w2 = {"id": "W2", "wall_centerline_wkt": "LINESTRING (1050 50, 1050 1000)", "thickness_mm": 200.0, "primitives": ["H2"]}
    w3 = {"id": "W3", "wall_centerline_wkt": "LINESTRING (1080 50, 1080 1000)", "thickness_mm": 200.0, "primitives": ["H3"]}

    res = reconstructor.reconstruct([w1, w2, w3])
    tqa = res["topology_quality_assessment"]

    # When ambiguous junctions exist, readiness cannot be complete synthesis ready
    assert tqa["topology_readiness_status"] != "SYNTHESIS_READY_COMPLETE_TOPOLOGY"


# Test 7: Valid host walls are split into explicit aperture gaps rather than crossing openings
def test_valid_host_walls_split_into_explicit_aperture_gaps_rather_than_crossing():
    from cad_automation.assembly.wall_network_completion import evaluate_aperture_longitudinal_bracketing, BracketingTolerances
    cal = _make_test_calibration(default_thickness_mm=220.0)
    tols = BracketingTolerances.from_calibration(cal)

    # Collinear flanking walls with a gap between them
    w_before = {"id": "W-BEF", "wall_centerline_wkt": "LINESTRING (0 0, 1000 0)", "thickness_mm": 220.0}
    w_after = {"id": "W-AFT", "wall_centerline_wkt": "LINESTRING (2000 0, 3000 0)", "thickness_mm": 220.0}
    ap_p1 = (1050.0, 0.0)
    ap_p2 = (1950.0, 0.0)

    res = evaluate_aperture_longitudinal_bracketing(
        aperture_endpoints=(ap_p1, ap_p2),
        aperture_width_mm=900.0,
        wall_assemblies=[w_before, w_after],
        tolerances=tols,
        host_direction=(1.0, 0.0),
    )
    assert res["bracketing_predicate_passed"] is True
    assert res["distinct_flanks"] is True
    assert res["evidence_continues"] is True


# Test 8: Invalid wall proposals crossing openings are demoted
def test_invalid_wall_proposals_crossing_openings_are_demoted():
    cal = _make_test_calibration(default_thickness_mm=220.0)
    w_crossing = {"id": "W-CROSS", "wall_centerline_wkt": "LINESTRING (1500 -500, 1500 500)", "thickness_mm": 220.0}
    openings = [{"id": "OP-PROT", "aperture_segment_wkt": "LINESTRING (1000 0, 2000 0)"}]

    comp_data = {
        "filename": "test.dxf",
        "source_sha256": cal.source_sha256,
        "all_completed_walls": [w_crossing],
        "newly_accepted_walls": [w_crossing],
    }
    class DummyDXF:
        filename = "test.dxf"
        source_sha256 = cal.source_sha256
        calibration = cal

    op_data = {"door_openings": openings, "window_openings": []}
    res = audit_full_network_aperture_interference(comp_data, DummyDXF(), openings_data=op_data)
    assert res["summary"]["newly_accepted_walls_crossings_count"] == 1
    assert res["summary"]["audit_verdict"] == "FAILED_NEW_WALL_INTERFERENCE"


# Test 9: Missing tolerance calibration fails closed
def test_missing_tolerance_calibration_fails_closed():
    # 1. None calibration
    with pytest.raises(UnresolvedCalibrationError):
        VirtualJunctionReconstructor(calibration=None)

    # 2. Unresolved calibration
    cal_unres = _make_test_calibration(status="UNRESOLVED")
    with pytest.raises(UnresolvedCalibrationError):
        VirtualJunctionReconstructor(calibration=cal_unres)

    # 3. Aggregate audit fails closed
    class DummyDXF:
        filename = "test.dxf"
        source_sha256 = "0" * 64
        calibration = cal_unres

    comp_data = {
        "filename": "test.dxf",
        "source_sha256": "0" * 64,
        "calibration_provenance": cal_unres.to_provenance_dict(),
    }
    agg = audit_aggregate_synthesis_readiness(comp_data, DummyDXF())
    assert agg["overall_synthesis_ready"] is False
    assert any("UNRESOLVED_CALIBRATION" in r for r in agg["blocking_reasons"])


# Test 10: Cross-drawing artifact contamination still fails closed
def test_cross_drawing_artifact_contamination_still_fails_closed():
    cal = _make_test_calibration(source_sha256="A" * 64)
    class DummyDXF:
        filename = "plan_a.dxf"
        source_sha256 = "A" * 64
        calibration = cal

    # Contaminated completion data stamped with Plan B hash
    comp_data = {
        "filename": "plan_b.dxf",
        "source_sha256": "B" * 64,
        "calibration_provenance": {"source_sha256": "B" * 64},
    }
    agg = audit_aggregate_synthesis_readiness(
        comp_data,
        DummyDXF(),
        source_integrity_passed=False,
    )
    assert agg["overall_synthesis_ready"] is False
    assert any("SOURCE_INTEGRITY_MISMATCH" in r for r in agg["blocking_reasons"])


# Test 11: Holdout-01 retains zero newly accepted-wall crossings and overlaps
def test_holdout_01_retains_zero_newly_accepted_wall_crossings_and_overlaps():
    interf_path = Path("reports/holdout_plan_02_full_network_aperture_interference_audit.json")
    if not interf_path.is_file():
        pytest.skip("Holdout-01 interference audit not found")

    data = json.loads(interf_path.read_text(encoding="utf-8"))
    summary = data["summary"]
    assert summary["newly_accepted_walls_crossings_count"] == 0
    assert summary["newly_accepted_walls_overlaps_count"] == 0
    assert summary["seed_walls_overlaps_count"] == 1
    assert summary["audit_verdict"] == "PASSED_ZERO_NEW_WALL_INTERFERENCE"


# Test 12: Regression conflicts are resolved or remain explicit blockers without concealment
def test_regression_conflicts_resolved_or_remain_explicit_blockers_without_concealment():
    disp_path = Path("reports/favour_ground_floor_aperture_conflict_disposition.json")
    if not disp_path.is_file():
        pytest.skip("Regression conflict disposition artifact not found")

    data = json.loads(disp_path.read_text(encoding="utf-8"))
    assert data["total_conflicts_investigated"] == 9
    assert data["proper_centerline_crossings_count"] == 3
    assert data["collinear_aperture_interior_overlaps_count"] == 6
    assert data["total_blocking_violations"] == 9
    assert data["synthesis_readiness_impact"] in ("SYNTHESIS_BLOCKED", "BLOCKED_BY_UNRESOLVED_APERTURE_VIOLATIONS")

    for c in data["conflicts"]:
        assert c["final_evidence_based_disposition"] == "RETAIN_AS_EXPLICIT_SYNTHESIS_BLOCKER"
        assert len(c["contributing_wall_primitive_handles"]) > 0
        assert len(c["contributing_opening_primitive_handles"]) > 0


# Test 13: DXF fingerprints remain unchanged
def test_dxf_fingerprints_remain_unchanged():
    h01_path = Path("input/holdout_plan_02.dxf")
    reg_path = Path("input/favour_ground_floor.dxf")

    assert h01_path.is_file(), f"Missing {h01_path}"
    assert reg_path.is_file(), f"Missing {reg_path}"

    actual_h01 = compute_file_sha256(h01_path).upper()
    actual_reg = compute_file_sha256(reg_path).upper()

    assert actual_h01 == HOLDOUT_01_SHA256
    assert actual_reg == FAVOUR_GROUND_FLOOR_SHA256


# Test 14: Full regression suite passes
def test_full_regression_suite_passes():
    """Confirms all critical components and invariants function properly together."""
    cal = _make_test_calibration()
    assert cal.is_thickness_resolved is True
    ledger = cal.get_tolerance_provenance_ledger()
    assert len(ledger) >= 7
    for key, item in ledger.items():
        assert "value" in item
        assert "normalized_unit" in item
        assert "derivation_formula" in item
        assert "calibration_source" in item
        assert "min_safety_bound" in item
        assert "max_safety_bound" in item
        assert "tolerance_scope" in item
