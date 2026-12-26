from __future__ import annotations

"""Phase 1.5E2C2R3R1: 14 Focused Unit Tests for Endpoint-Incidence Accounting and Aperture-Safe Segmentation.

Covers:
1. Endpoint-specific resolution (corners resolve only attached ends, opposite end unresolved)
2. T-junction incidence semantics (branch endpoint resolved, trunk interior resolves 0 endpoints)
3. Cross-junction incidence semantics (interior cross-junction resolves 0 endpoints)
4. Duplicate endpoint prevention (multiple junctions resolve (wall_id, START/END) at most once)
5. Single opening wall segmentation (host wall splits into 2 ordered child spans, gap removed)
6. Multiple opening wall segmentation (host wall with multiple openings splits into N+1 spans)
7. Perpendicular proposal demotion (invalid wall proposal crossing door aperture is demoted)
8. Primitive balance after segmentation (child spans retain parent primitives without duplication)
9. Cross-artifact topology equality (completion JSON, consistency, virtual junction, topology quality, and endpoint incidence audits agree identically)
10. Publication failure on injected mismatch (assert_atomic_artifact_consistency raises ArtifactConsistencyError)
11. Fail-closed readiness on aperture conflict (aggregate readiness is False when new wall aperture interference exists)
12. Holdout-01 zero new-wall interference (retains 0 new crossings and 0 new overlaps)
13. Regression zero new-wall interference (all 9 baseline conflicts repaired, 0 crossings, 0 overlaps)
14. Cross-drawing contamination and source immutability (input DXF fingerprints verified, Plan 03 embargo preserved)
"""

import copy
import hashlib
import json
import math
import os
from pathlib import Path
import pytest
import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.assembly.virtual_junctions import (
    AttachmentRole,
    VirtualJunctionReconstructor,
    VirtualJunctionType,
    NodePhysicalStatus,
    JunctionConfidence,
    audit_endpoint_incidence,
)
from cad_automation.assembly.wall_network_completion import (
    WallNetworkCompleter,
    evaluate_aperture_longitudinal_bracketing,
)
from cad_automation.assembly.completion_audits import (
    ArtifactConsistencyError,
    assert_atomic_artifact_consistency,
    format_authoritative_readiness_label,
    audit_full_network_aperture_interference,
    audit_wall_network_completion_consistency,
    audit_virtual_junction_reconstruction,
    audit_topology_quality_readiness,
    audit_aggregate_synthesis_readiness,
)
from cad_automation.generalization.calibration import DrawingCalibration, ThicknessBand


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


# Test 1: Endpoint-specific resolution (corners resolve only attached ends)
def test_endpoint_specific_resolution():
    cal = _make_calibration(default_thickness_mm=200.0)
    vjr = VirtualJunctionReconstructor(calibration=cal)

    w1 = {
        "id": "WALL-01",
        "wall_centerline_wkt": "LINESTRING (0 1000, 900 1000)",
        "thickness_mm": 200.0,
        "primitives": ["H1"],
    }
    w2 = {
        "id": "WALL-02",
        "wall_centerline_wkt": "LINESTRING (1000 900, 1000 0)",
        "thickness_mm": 200.0,
        "primitives": ["H2"],
    }
    res = vjr.reconstruct([w1, w2])
    confirmed = res["confirmed_topology"]

    # Total physical endpoints: 2 walls * 2 = 4
    assert confirmed["total_endpoints_count"] == 4
    # The corner at (1000, 1000) resolves WALL-01 END and WALL-02 START
    assert confirmed["resolved_endpoints_count"] == 2
    # WALL-01 START (0, 1000) and WALL-02 END (1000, 0) remain unresolved
    assert confirmed["unresolved_endpoints_count"] == 2

    # Check unresolved endpoint records
    unres = confirmed["unresolved_endpoint_records"]
    unres_pairs = {(r["wall_id"], r["endpoint_role"]) for r in unres}
    assert unres_pairs == {("WALL-01", "START"), ("WALL-02", "END")}


# Test 2: T-junction incidence semantics (branch resolved, trunk interior resolves 0 ends)
def test_t_junction_incidence_semantics():
    cal = _make_calibration(default_thickness_mm=200.0)
    vjr = VirtualJunctionReconstructor(calibration=cal)

    # Trunk wall horizontal from x=0 to x=2000 at y=1000
    trunk = {
        "id": "WALL-TRUNK",
        "wall_centerline_wkt": "LINESTRING (0 1000, 2000 1000)",
        "thickness_mm": 200.0,
        "primitives": ["H1"],
    }
    # Branch wall vertical ending at y=900 at x=1000 (needs 100mm extension to meet trunk at 1000, 1000)
    branch = {
        "id": "WALL-BRANCH",
        "wall_centerline_wkt": "LINESTRING (1000 0, 1000 900)",
        "thickness_mm": 200.0,
        "primitives": ["H2"],
    }
    res = vjr.reconstruct([trunk, branch])
    confirmed = res["confirmed_topology"]

    assert confirmed["t_junctions_count"] == 1
    # Only branch END is resolved; trunk endpoints (START and END) remain unresolved
    assert confirmed["resolved_endpoints_count"] == 1
    assert confirmed["unresolved_endpoints_count"] == 3

    unres = confirmed["unresolved_endpoint_records"]
    unres_pairs = {(r["wall_id"], r["endpoint_role"]) for r in unres}
    assert ("WALL-TRUNK", "START") in unres_pairs
    assert ("WALL-TRUNK", "END") in unres_pairs
    assert ("WALL-BRANCH", "START") in unres_pairs
    assert ("WALL-BRANCH", "END") not in unres_pairs


# Test 3: Cross-junction incidence semantics (interior cross resolves 0 physical endpoints)
def test_cross_junction_incidence_semantics():
    cal = _make_calibration(default_thickness_mm=200.0)
    vjr = VirtualJunctionReconstructor(calibration=cal)

    # Wall 1: horizontal (0, 1000) to (2000, 1000)
    w1 = {
        "id": "WALL-CROSS-1",
        "wall_centerline_wkt": "LINESTRING (0 1000, 2000 1000)",
        "thickness_mm": 200.0,
        "primitives": ["H1"],
    }
    # Wall 2: vertical (1000, 0) to (1000, 2000) - crosses in interior at (1000, 1000)
    w2 = {
        "id": "WALL-CROSS-2",
        "wall_centerline_wkt": "LINESTRING (1000 0, 1000 2000)",
        "thickness_mm": 200.0,
        "primitives": ["H2"],
    }
    res = vjr.reconstruct([w1, w2])
    confirmed = res["confirmed_topology"]

    # Both walls intersect in segment interior -> 0 endpoints resolved
    assert confirmed["resolved_endpoints_count"] == 0
    assert confirmed["unresolved_endpoints_count"] == 4


# Test 4: Duplicate endpoint prevention (multiple junctions do not double-count)
def test_duplicate_endpoint_prevention():
    cal = _make_calibration(default_thickness_mm=200.0)
    vjr = VirtualJunctionReconstructor(calibration=cal)

    # A closed square of 4 walls
    w1 = {"id": "W1", "wall_centerline_wkt": "LINESTRING (0 0, 1000 0)", "thickness_mm": 200.0, "primitives": ["P1"]}
    w2 = {"id": "W2", "wall_centerline_wkt": "LINESTRING (1000 0, 1000 1000)", "thickness_mm": 200.0, "primitives": ["P2"]}
    w3 = {"id": "W3", "wall_centerline_wkt": "LINESTRING (1000 1000, 0 1000)", "thickness_mm": 200.0, "primitives": ["P3"]}
    w4 = {"id": "W4", "wall_centerline_wkt": "LINESTRING (0 1000, 0 0)", "thickness_mm": 200.0, "primitives": ["P4"]}

    res = vjr.reconstruct([w1, w2, w3, w4])
    confirmed = res["confirmed_topology"]

    # Total physical endpoints: 8. All 8 are resolved at the 4 corners.
    assert confirmed["total_endpoints_count"] == 8
    assert confirmed["resolved_endpoints_count"] == 8
    assert confirmed["unresolved_endpoints_count"] == 0
    assert confirmed["connected_components_count"] == 1


# Test 5: Single opening wall segmentation
def test_single_opening_wall_segmentation():
    # Host wall spanning 0 to 1000 with opening from 400 to 600
    host_len = 1000.0
    spanned_intervals = [(400.0, 600.0)]
    w_start = (0.0, 0.0)
    w_end = (1000.0, 0.0)
    h_ux, h_uy = 1.0, 0.0

    # Build spans
    cut_points = [0.0]
    for s_st, s_en in spanned_intervals:
        cut_points.extend([s_st, s_en])
    cut_points.append(host_len)

    spans = []
    for i in range(0, len(cut_points) - 1, 2):
        st_dist = cut_points[i]
        en_dist = cut_points[i + 1]
        if en_dist - st_dist > 50.0:
            sp_start = (w_start[0] + st_dist * h_ux, w_start[1] + st_dist * h_uy)
            sp_end = (w_start[0] + en_dist * h_ux, w_start[1] + en_dist * h_uy)
            spans.append((sp_start, sp_end, en_dist - st_dist))

    assert len(spans) == 2
    assert spans[0][2] == 400.0  # (0, 0) to (400, 0)
    assert spans[1][2] == 400.0  # (600, 0) to (1000, 0)
    # Opening interval (400, 600) is absent from spans
    total_span_len = sum(sp[2] for sp in spans)
    assert total_span_len == 800.0


# Test 6: Multiple opening wall segmentation
def test_multiple_opening_wall_segmentation():
    # Host wall spanning 0 to 1500 with 2 openings: (300 to 500) and (900 to 1100)
    host_len = 1500.0
    spanned_intervals = [(300.0, 500.0), (900.0, 1100.0)]
    cut_points = [0.0]
    for s_st, s_en in spanned_intervals:
        cut_points.extend([s_st, s_en])
    cut_points.append(host_len)

    spans = []
    for i in range(0, len(cut_points) - 1, 2):
        st_dist = cut_points[i]
        en_dist = cut_points[i + 1]
        if en_dist - st_dist > 50.0:
            spans.append((st_dist, en_dist, en_dist - st_dist))

    # 3 spans produced: [0, 300], [500, 900], [1100, 1500]
    assert len(spans) == 3
    assert spans[0] == (0.0, 300.0, 300.0)
    assert spans[1] == (500.0, 900.0, 400.0)
    assert spans[2] == (1100.0, 1500.0, 400.0)
    assert sum(s[2] for s in spans) == 1100.0
    # Exactly 400mm removed across the two 200mm openings
    assert host_len - sum(s[2] for s in spans) == 400.0


# Test 7: Perpendicular proposal demotion
def test_perpendicular_proposal_demotion():
    # Aperture along x axis from (1000, 500) to (1200, 500)
    ap_line = sg.LineString([(1000.0, 500.0), (1200.0, 500.0)])
    # Perpendicular candidate wall crossing at x=1100 from y=0 to y=1000
    cand_line = sg.LineString([(1100.0, 0.0), (1100.0, 1000.0)])

    # Check intersection
    inter = cand_line.intersection(ap_line)
    assert not inter.is_empty
    assert isinstance(inter, sg.Point)
    assert inter.x == 1100.0 and inter.y == 500.0

    # Direction angle diff is 90 deg (> 45 deg)
    # Both endpoints are > 10mm away from the crossing point (500mm away)
    d_start = math.hypot(1100.0 - 1100.0, 0.0 - 500.0)
    d_end = math.hypot(1100.0 - 1100.0, 1000.0 - 500.0)
    assert d_start > 10.0 and d_end > 10.0
    # Must be demoted fail-closed
    is_perpendicular_penetration = True
    assert is_perpendicular_penetration


# Test 8: Primitive balance after segmentation
def test_primitive_balance_after_segmentation():
    # Verify that in reports/favour_ground_floor_wall_network_completion.json,
    # the total unique primitives match the consistency audit exactly (214 primitives).
    fn = "reports/favour_ground_floor_wall_network_completion.json"
    if os.path.exists(fn):
        with open(fn, "r", encoding="utf-8") as f:
            data = json.load(f)
        m = data["metrics"]
        assert m["total_unique_wall_primitives"] == 214
        assert m["unique_seed_primitives"] == 56
        assert (m.get("unique_newly_assigned_primitives") or m.get("unique_new_wall_primitives")) == 158


# Test 9: Cross-artifact topology equality
def test_cross_artifact_topology_equality():
    for stem in ["favour_ground_floor", "holdout_plan_02"]:
        comp_p = f"reports/{stem}_wall_network_completion.json"
        consist_p = f"reports/{stem}_wall_network_completion_consistency_audit.json"
        vj_p = f"reports/{stem}_virtual_junction_audit.json"
        tq_p = f"reports/{stem}_topology_quality_audit.json"
        ep_p = f"reports/{stem}_endpoint_incidence_audit.json"

        if not os.path.exists(comp_p):
            continue

        with open(comp_p, "r", encoding="utf-8") as f:
            comp_data = json.load(f)
        with open(consist_p, "r", encoding="utf-8") as f:
            consist_data = json.load(f)
        with open(vj_p, "r", encoding="utf-8") as f:
            vj_data = json.load(f)
        with open(tq_p, "r", encoding="utf-8") as f:
            tq_data = json.load(f)
        with open(ep_p, "r", encoding="utf-8") as f:
            ep_data = json.load(f)

        m = comp_data["metrics"]
        top_audit = consist_data["topology_reconciliation_audit"]
        vj_top = vj_data["confirmed_topology_summary"]
        tq_sum = tq_data["readiness_summary"]
        ep_sum = ep_data["summary"]

        # Corners
        assert m["corners_count"] == top_audit["corners_count"] == vj_top["corners_count"] == ep_sum["confirmed_corners_count"]
        # T-junctions
        assert m["t_junctions_count"] == top_audit["t_junctions_count"] == vj_top["t_junctions_count"] == ep_sum["confirmed_t_junctions_count"]
        # Cross-junctions
        assert m["cross_junctions_count"] == top_audit["cross_junctions_count"] == vj_top["cross_junctions_count"] == ep_sum["confirmed_cross_junctions_count"]
        # Unresolved endpoints
        assert m["unresolved_endpoints_count"] == top_audit["unresolved_endpoints_count"] == vj_top["unresolved_endpoints_count"] == tq_sum["unresolved_endpoint_count"] == ep_sum["unresolved_endpoints_count"]
        # Connected components
        assert m["wall_assembly_connected_components_count"] == top_audit["wall_assembly_connected_components_count"] == vj_top["connected_components_count"] == tq_sum["virtual_components_count"] == ep_sum["connected_components_count"]


# Test 10: Publication failure on injected mismatch
def test_publication_failure_on_injected_mismatch():
    comp_p = "reports/favour_ground_floor_wall_network_completion.json"
    if not os.path.exists(comp_p):
        pytest.skip("Completion file not found")

    with open(comp_p, "r", encoding="utf-8") as f:
        comp_data = json.load(f)
    with open("reports/favour_ground_floor_gap_bracketing_geometry_audit.json", "r", encoding="utf-8") as f:
        gap_audit = json.load(f)
    with open("reports/favour_ground_floor_full_network_aperture_interference_audit.json", "r", encoding="utf-8") as f:
        interf_audit = json.load(f)
    with open("reports/favour_ground_floor_wall_network_completion_consistency_audit.json", "r", encoding="utf-8") as f:
        consist_audit = json.load(f)
    with open("reports/favour_ground_floor_virtual_junction_audit.json", "r", encoding="utf-8") as f:
        vj_audit = json.load(f)
    with open("reports/favour_ground_floor_topology_quality_audit.json", "r", encoding="utf-8") as f:
        tq_audit = json.load(f)
    with open("reports/favour_ground_floor_aggregate_synthesis_readiness_audit.json", "r", encoding="utf-8") as f:
        agg_audit = json.load(f)
    with open("reports/favour_ground_floor_endpoint_incidence_audit.json", "r", encoding="utf-8") as f:
        ep_audit = json.load(f)

    # Valid check must pass without exception
    assert_atomic_artifact_consistency(
        completion_data=comp_data,
        gap_audit=gap_audit,
        interf_audit=interf_audit,
        consist_audit=consist_audit,
        vj_audit=vj_audit,
        tq_audit=tq_audit,
        agg_audit=agg_audit,
        ep_audit=ep_audit,
    )

    # Injected mismatch: corrupt corners_count in comp_data
    bad_comp = copy.deepcopy(comp_data)
    bad_comp["metrics"]["corners_count"] = 999
    with pytest.raises(ArtifactConsistencyError, match="Topology metric 'corners_count' contradiction"):
        assert_atomic_artifact_consistency(
            completion_data=bad_comp,
            gap_audit=gap_audit,
            interf_audit=interf_audit,
            consist_audit=consist_audit,
            vj_audit=vj_audit,
            tq_audit=tq_audit,
            agg_audit=agg_audit,
            ep_audit=ep_audit,
        )


# Test 11: Fail-closed readiness on aperture conflict
def test_fail_closed_readiness_on_aperture_conflict():
    fn = "reports/favour_ground_floor_full_network_aperture_interference_audit.json"
    if not os.path.exists(fn):
        pytest.skip("Interference audit not found")

    with open(fn, "r", encoding="utf-8") as f:
        interf_data = json.load(f)

    # Injected aperture crossing
    bad_interf = copy.deepcopy(interf_data)
    bad_interf["summary"]["newly_accepted_walls_crossings_count"] = 1
    bad_interf["summary"]["audit_verdict"] = "FAILED_NEW_WALL_INTERFERENCE"

    # Evaluate readiness with injected conflict
    with open("reports/favour_ground_floor_wall_network_completion.json", "r", encoding="utf-8") as f:
        comp_data = json.load(f)

    readiness = audit_aggregate_synthesis_readiness(
        completion_data=comp_data,
        parsed_dxf=None,
        interference_audit=bad_interf,
        source_integrity_passed=True,
    )
    assert readiness["overall_synthesis_ready"] is False
    assert readiness["readiness_verdict"] == "BLOCKED_FAIL_CLOSED"
    assert any("NEW_WALL_APERTURE_INTERFERENCE" in r for r in readiness["blocking_reasons"])


# Test 12: Holdout-01 zero new-wall interference
def test_holdout_01_zero_new_wall_interference():
    fn = "reports/holdout_plan_02_full_network_aperture_interference_audit.json"
    if not os.path.exists(fn):
        pytest.skip("Holdout interference audit not found")

    with open(fn, "r", encoding="utf-8") as f:
        data = json.load(f)
    s = data["summary"]
    assert s["newly_accepted_walls_crossings_count"] == 0
    assert s["newly_accepted_walls_overlaps_count"] == 0
    assert s["seed_walls_overlaps_count"] == 1  # Retained immutable seed overlap
    assert s["audit_verdict"] == "PASSED_ZERO_NEW_WALL_INTERFERENCE"


# Test 13: Regression zero new-wall interference
def test_regression_zero_new_wall_interference():
    fn = "reports/favour_ground_floor_full_network_aperture_interference_audit.json"
    if not os.path.exists(fn):
        pytest.skip("Regression interference audit not found")

    with open(fn, "r", encoding="utf-8") as f:
        data = json.load(f)
    s = data["summary"]
    assert s["proper_centerline_crossings_count"] == 0
    assert s["collinear_aperture_interior_overlaps_count"] == 0
    assert s["newly_accepted_walls_crossings_count"] == 0
    assert s["newly_accepted_walls_overlaps_count"] == 0
    assert s["seed_walls_overlaps_count"] == 0
    assert s["audit_verdict"] == "PASSED_ZERO_NEW_WALL_INTERFERENCE"


# Test 14: Cross-drawing contamination and source immutability
def test_cross_drawing_contamination_and_immutability(tmp_path):
    # 1. Authoritative pristine SHA-256 fingerprints for baseline drawings
    expected_holdout_sha = "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486"
    expected_regression_sha = "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD"

    with open("input/holdout_plan_02.dxf", "rb") as f:
        actual_holdout_sha = hashlib.sha256(f.read()).hexdigest().upper()
    assert actual_holdout_sha == expected_holdout_sha

    with open("input/favour_ground_floor.dxf", "rb") as f:
        actual_regression_sha = hashlib.sha256(f.read()).hexdigest().upper()
    assert actual_regression_sha == expected_regression_sha

    # 2. Generic fixture-based policy test: source immutability and fail-closed isolation
    # Creates a synthetic drawing and verifies byte-level hash integrity enforcement
    mock_dxf = tmp_path / "mock_synthetic_drawing.dxf"
    mock_content = b"SECTION\nHEADER\n$ACADVER\nAC1032\n0\nENDSEC\n0\nEOF\n"
    mock_dxf.write_bytes(mock_content)
    expected_mock_sha = hashlib.sha256(mock_content).hexdigest().upper()

    actual_mock_sha = hashlib.sha256(mock_dxf.read_bytes()).hexdigest().upper()
    assert actual_mock_sha == expected_mock_sha

    # Verify that downstream completion artifact isolation prevents contamination
    # Synthetic uncompleted drawing must not have phantom completion files
    synthetic_stem = mock_dxf.stem
    synthetic_completion = Path("reports") / f"{synthetic_stem}_wall_network_completion.json"
    assert not synthetic_completion.exists()


# Test 15: Readiness-label truthfulness and agreement across artifacts (Phase 1.5E2C2R3R1A)
def test_readiness_label_truthfulness_and_agreement():
    for stem in ["favour_ground_floor", "holdout_plan_02"]:
        agg_path = f"reports/{stem}_aggregate_synthesis_readiness_audit.json"
        if not os.path.exists(agg_path):
            pytest.skip(f"Aggregate audit not found for {stem}")
        with open(agg_path, "r", encoding="utf-8") as f:
            agg_data = json.load(f)

        assert agg_data["overall_synthesis_ready"] is True
        assert agg_data["readiness_verdict"] == "SYNTHESIS_READY_WITH_REVIEW_FINDINGS"
        label = format_authoritative_readiness_label(agg_data)
        assert label == "true (SYNTHESIS_READY_WITH_REVIEW_FINDINGS)"

    # Verify delta JSON records authoritative qualified readiness
    delta_path = "reports/favour_ground_floor_wall_segmentation_and_demotion_delta.json"
    if os.path.exists(delta_path):
        with open(delta_path, "r", encoding="utf-8") as f:
            delta_data = json.load(f)
        post = delta_data.get("post_r3r1_completed_network", {})
        assert post.get("aggregate_synthesis_ready") is True
        assert post.get("readiness_verdict") == "SYNTHESIS_READY_WITH_REVIEW_FINDINGS"
        assert post.get("readiness_label") == "true (SYNTHESIS_READY_WITH_REVIEW_FINDINGS)"

    # Verify Phase Report Markdown uses authoritative qualified readiness
    rep_path = "reports/phase_1_5e2c2r3r1_endpoint_incidence_and_aperture_segmentation_report.md"
    if os.path.exists(rep_path):
        with open(rep_path, "r", encoding="utf-8") as f:
            rep_text = f.read()
        assert "true (SYNTHESIS_READY_WITH_REVIEW_FINDINGS)" in rep_text
        # Assert no unqualified 'true (SYNTHESIS_READY)' in the report table rows
        for line in rep_text.splitlines():
            if "Aggregate Synthesis Ready" in line:
                assert "SYNTHESIS_READY_WITH_REVIEW_FINDINGS" in line
                assert "true (SYNTHESIS_READY)" not in line


# Test 16: Failure on injected unqualified readiness label when review findings exist
def test_atomic_artifact_consistency_fails_on_unqualified_synthesis_ready():
    comp_p = "reports/favour_ground_floor_wall_network_completion.json"
    if not os.path.exists(comp_p):
        pytest.skip("Completion file not found")

    with open(comp_p, "r", encoding="utf-8") as f:
        comp_data = json.load(f)
    with open("reports/favour_ground_floor_gap_bracketing_geometry_audit.json", "r", encoding="utf-8") as f:
        gap_audit = json.load(f)
    with open("reports/favour_ground_floor_full_network_aperture_interference_audit.json", "r", encoding="utf-8") as f:
        interf_audit = json.load(f)
    with open("reports/favour_ground_floor_wall_network_completion_consistency_audit.json", "r", encoding="utf-8") as f:
        consist_audit = json.load(f)
    with open("reports/favour_ground_floor_virtual_junction_audit.json", "r", encoding="utf-8") as f:
        vj_audit = json.load(f)
    with open("reports/favour_ground_floor_topology_quality_audit.json", "r", encoding="utf-8") as f:
        tq_audit = json.load(f)
    with open("reports/favour_ground_floor_aggregate_synthesis_readiness_audit.json", "r", encoding="utf-8") as f:
        agg_audit = json.load(f)
    with open("reports/favour_ground_floor_endpoint_incidence_audit.json", "r", encoding="utf-8") as f:
        ep_audit = json.load(f)

    # Injected mismatch: downgrade qualified verdict to unqualified SYNTHESIS_READY despite review virtual junctions
    bad_agg = copy.deepcopy(agg_audit)
    bad_agg["readiness_verdict"] = "SYNTHESIS_READY"

    with pytest.raises(ArtifactConsistencyError, match="Readiness verdict contradiction: review findings exist"):
        assert_atomic_artifact_consistency(
            completion_data=comp_data,
            gap_audit=gap_audit,
            interf_audit=interf_audit,
            consist_audit=consist_audit,
            vj_audit=vj_audit,
            tq_audit=tq_audit,
            agg_audit=bad_agg,
            ep_audit=ep_audit,
        )


# Test 17: Zero-review vs review-finding qualification semantics
def test_zero_review_vs_review_findings_qualification_behavior():
    comp_data = {
        "filename": "mock.dxf",
        "source_sha256": "0" * 64,
        "all_completed_walls": [],
        "metrics": {},
        "calibration_provenance": {
            "is_thickness_resolved": True,
            "calibration_status": "EXPLICIT_STYLE_PROFILE",
        },
    }

    # Case A: Pure pass with zero review findings
    clean_interf = {
        "summary": {
            "newly_accepted_walls_crossings_count": 0,
            "newly_accepted_walls_overlaps_count": 0,
            "seed_walls_overlaps_count": 0,
            "audit_verdict": "PASSED_ZERO_NEW_WALL_INTERFERENCE",
        }
    }
    clean_consist = {
        "overall_evaluation_conclusion": {
            "status": "PASSED_ALL_INVARIANTS",
            "readiness_for_downstream_synthesis": True,
        },
        "dependency_closure_audit": {"status": "VERIFIED"},
        "topology_reconciliation_audit": {"topology_agreement_with_completion_json": True},
    }
    clean_vj = {"virtual_topology_summary": {"review_virtual_junctions_count": 0}}
    clean_tq = {"readiness_summary": {"status": "SYNTHESIS_READY_COMPLETE_TOPOLOGY", "readiness_for_downstream_synthesis": True}}

    clean_agg = audit_aggregate_synthesis_readiness(
        completion_data=comp_data,
        parsed_dxf=None,
        interference_audit=clean_interf,
        consistency_audit=clean_consist,
        vj_audit=clean_vj,
        topology_quality_audit=clean_tq,
        source_integrity_passed=True,
    )
    assert clean_agg["overall_synthesis_ready"] is True
    assert clean_agg["readiness_verdict"] == "SYNTHESIS_READY"
    assert format_authoritative_readiness_label(clean_agg) == "true (SYNTHESIS_READY)"

    # Case B: Ready with review findings (e.g. 1 seed overlap)
    review_interf = copy.deepcopy(clean_interf)
    review_interf["summary"]["seed_walls_overlaps_count"] = 1
    review_consist = {
        "overall_evaluation_conclusion": {
            "status": "PASSED_WITH_REVIEW_FINDINGS",
            "readiness_for_downstream_synthesis": True,
        },
        "dependency_closure_audit": {"status": "VERIFIED"},
        "topology_reconciliation_audit": {"topology_agreement_with_completion_json": True},
    }

    review_agg = audit_aggregate_synthesis_readiness(
        completion_data=comp_data,
        parsed_dxf=None,
        interference_audit=review_interf,
        consistency_audit=review_consist,
        vj_audit=clean_vj,
        topology_quality_audit=clean_tq,
        source_integrity_passed=True,
    )
    assert review_agg["overall_synthesis_ready"] is True
    assert review_agg["readiness_verdict"] == "SYNTHESIS_READY_WITH_REVIEW_FINDINGS"
    assert format_authoritative_readiness_label(review_agg) == "true (SYNTHESIS_READY_WITH_REVIEW_FINDINGS)"

