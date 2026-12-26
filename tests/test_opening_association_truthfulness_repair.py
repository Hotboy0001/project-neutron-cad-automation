"""
Unit and Regression Tests for Opening-Association Evidence and Reporting Truthfulness Repair (Phase 1.5E2C1R).

Verifies:
1. Unassigned opening primitive provenance, propagation, and mutual disjointness.
2. Selected provisional host evidence and non-contradiction (never labeled as rejected).
3. Candidate evaluation dispositions, component scores, and score margin reconciliation.
4. Dynamic opening width distributions preserved without dimension collapsing.
5. Four-tier confidence separation (geometric score, decision confidence, cluster confidence, final status).
6. Conservative Holdout 01 baseline preservation (51 openings: 0 confirmed, 9 provisional, 26 ambiguous, 1 unhosted, 2 review, 13 mismatch, 0 gaps).
"""

import json
import os
import pytest

from cad_automation.assembly.association_models import (
    AssociationStatus,
    CandidateDisposition,
    GapReconciliationStatus,
    HostCandidateEvaluation,
    OpeningGapClassification,
    OpeningHostingDiagnostics,
    OpeningPrimitiveAccounting,
    OpeningWallAssociation,
    OpeningWallCandidate,
    SelfConsistencyError,
    UnassignedOpeningPrimitive,
)
from cad_automation.assembly.models import OpeningType
from cad_automation.assembly.opening_wall_association import (
    OpeningWallAssociator,
    generate_association_markdown_report,
    build_opening_association_consistency_audit,
)


def _make_wall(
    wall_id: str,
    p1: tuple[float, float],
    p2: tuple[float, float],
    thickness: float = 225.0,
    confidence: float = 0.95,
    band: str = "HIGH",
    primitives: list[str] | None = None,
) -> dict:
    return {
        "id": wall_id,
        "wall_centerline_wkt": f"LINESTRING ({p1[0]} {p1[1]}, {p2[0]} {p2[1]})",
        "thickness_mm": thickness,
        "classification_confidence": confidence,
        "metadata": {"original_confidence_band": band},
        "primitives": [{"handle": h} for h in (primitives or ["W1", "W2"])],
    }


def _make_opening(
    op_id: str,
    op_type: str,
    center: tuple[float, float],
    aperture_p1: tuple[float, float],
    aperture_p2: tuple[float, float],
    width: float = 800.0,
    frame_depth: float = 225.0,
    confidence: float = 0.95,
    band: str = "HIGH",
    collision_status: str = "NO_CONFLICT",
    primitives: list[str] | None = None,
) -> dict:
    return {
        "id": op_id,
        "opening_type": op_type,
        "opening_center": list(center),
        "aperture_segment_wkt": f"LINESTRING ({aperture_p1[0]} {aperture_p1[1]}, {aperture_p2[0]} {aperture_p2[1]})",
        "width_mm": width,
        "frame_depth_mm": frame_depth,
        "assembly_confidence": confidence,
        "confidence_band": band,
        "collision_audit_status": collision_status,
        "primitives": [{"handle": h} for h in (primitives or ["O1", "O2"])],
    }


def test_unassigned_opening_primitives_propagation_and_provenance():
    """Verify unassigned opening primitives are propagated with rich diagnostic attributes."""
    wall = _make_wall("WALL1", (0.0, 0.0), (3000.0, 0.0), primitives=["W10", "W11"])
    op = _make_opening(
        "OP1", "DOOR", (500.0, 0.0), (100.0, 0.0), (900.0, 0.0),
        primitives=["O10", "O11"],
    )
    unassigned = [
        {
            "handle": "U100",
            "entity_type": "LINE",
            "source_layer": "DOORS",
            "length_mm": 50.0,
            "coordinates": [[500.0, 150.0], [500.0, 200.0]],
            "nearest_assembly_id": "OP1",
            "distance_to_nearest_assembly_mm": 175.0,
            "classification_category": "WALL_REVEAL_TICK",
            "rejection_reason": "Outer face reveal tick",
        }
    ]

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[op],
        unassigned_primitives=unassigned,
        source_opening_primitive_total=3,  # 2 assigned + 1 unassigned
        door_candidate_primitive_total=3,
        window_candidate_primitive_total=0,
    )
    diagnostics = associator.run_association("test_drawing.dxf")

    assert len(diagnostics.unassigned_opening_primitives) == 1
    u = diagnostics.unassigned_opening_primitives[0]
    assert u.handle == "U100"
    assert u.source_layer == "DOORS"
    assert u.length == 50.0
    assert u.classification_category == "WALL_REVEAL_TICK"
    assert u.nearest_wall_assembly == "WALL1"
    assert u.distance_to_wall_assembly == pytest.approx(175.0, abs=1.0)

    # Verify Markdown report formatting
    report = generate_association_markdown_report(diagnostics)
    assert "`U100`" in report
    assert "WALL_REVEAL_TICK" in report
    assert "`WALL1`" in report


def test_unassigned_primitives_disjointness_enforcement():
    """Verify that any overlap between unassigned primitives and opening or wall handles raises SelfConsistencyError."""
    wall = _make_wall("WALL1", (0.0, 0.0), (3000.0, 0.0), primitives=["W10", "W11"])
    op = _make_opening(
        "OP1", "DOOR", (500.0, 0.0), (100.0, 0.0), (900.0, 0.0),
        primitives=["O10", "O11"],
    )

    # Overlap with opening primitive
    bad_unassigned_op = [{"handle": "O10", "source_layer": "DOORS"}]
    associator_op = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[op],
        unassigned_primitives=bad_unassigned_op,
        source_opening_primitive_total=3,
    )
    with pytest.raises(SelfConsistencyError, match="overlap with assigned opening primitives"):
        associator_op.run_association("test.dxf")

    # Overlap with wall primitive
    bad_unassigned_wall = [{"handle": "W10", "source_layer": "DOORS"}]
    associator_wall = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[op],
        unassigned_primitives=bad_unassigned_wall,
        source_opening_primitive_total=3,
    )
    with pytest.raises(SelfConsistencyError, match="overlap with wall primitives"):
        associator_wall.run_association("test.dxf")


def test_selected_provisional_host_never_rejected_and_non_contradiction():
    """Verify that a selected provisional host is never marked as rejected or present in rejected_competing_candidates."""
    # Place opening projecting past the end of the wall (forces PROVISIONAL_HOST)
    wall = _make_wall("WALL1", (0.0, 0.0), (1000.0, 0.0), thickness=225.0, primitives=["W1", "W2"])
    op = _make_opening(
        "OP1", "DOOR", (1200.0, 0.0), (1000.0, 0.0), (1400.0, 0.0),
        width=400.0, primitives=["O1", "O2"],
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[op],
        unassigned_primitives=[],
        source_opening_primitive_total=2,
    )
    diagnostics = associator.run_association("test.dxf")

    assoc = diagnostics.associations[0]
    assert assoc.association_status == AssociationStatus.PROVISIONAL_HOST
    assert assoc.host_wall_id == "WALL1"

    # Non-contradiction checks
    # 1. Not in rejected_competing_candidates
    assert not any(rc.wall_id == "WALL1" for rc in assoc.rejected_competing_candidates)

    # 2. HostCandidateEvaluation disposition is SELECTED_PROVISIONAL with rejection_reason=None
    eval_wall1 = next(he for he in assoc.host_candidate_evaluations if he.wall_id == "WALL1")
    assert eval_wall1.disposition == CandidateDisposition.SELECTED_PROVISIONAL
    assert eval_wall1.rejection_reason is None

    # 3. Selection reason is truthful and explicit
    assert "terminates before opening center" in assoc.status_selection_reason.lower() or "projects outside" in assoc.status_selection_reason.lower()

    # 4. Invariant self-consistency passes cleanly
    diagnostics.validate_self_consistency()


def test_selected_host_contradiction_raises_self_consistency_error():
    """Verify validate_self_consistency raises SelfConsistencyError if selected host is contradictory."""
    wall = _make_wall("WALL1", (0.0, 0.0), (1000.0, 0.0), primitives=["W1", "W2"])
    op = _make_opening("OP1", "DOOR", (500.0, 0.0), (100.0, 0.0), (900.0, 0.0), primitives=["O1", "O2"])

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[op],
        unassigned_primitives=[],
        source_opening_primitive_total=2,
    )
    diagnostics = associator.run_association("test.dxf")
    assoc = diagnostics.associations[0]

    # Inject contradiction: selected host also in rejected_competing_candidates
    assoc.rejected_competing_candidates.append(OpeningWallCandidate(
        wall_id=assoc.host_wall_id,
        wall_thickness_mm=225.0,
        wall_confidence=0.95,
        wall_confidence_band="HIGH",
        distance_to_centerline_mm=0.0,
        longitudinal_offset_mm=0.0,
        longitudinal_position="WITHIN_SPAN",
        aperture_span_overlap_mm=800.0,
        axis_alignment_deg=0.0,
        thickness_diff_mm=0.0,
        inside_wall_corridor=True,
        candidate_score=0.95,
        rejection_reason="Contradictory rejection label",
    ))

    with pytest.raises(SelfConsistencyError, match="appears in rejected_competing_candidates"):
        diagnostics.validate_self_consistency()


def test_score_margin_reconciliation():
    """Verify that candidate winning/runner-up scores reconcile with score_margin."""
    # Opening placed near two competing walls
    wall1 = _make_wall("WALL1", (0.0, 0.0), (2000.0, 0.0), primitives=["W1", "W2"])
    wall2 = _make_wall("WALL2", (0.0, 50.0), (2000.0, 50.0), primitives=["W3", "W4"])
    op = _make_opening("OP1", "DOOR", (500.0, 25.0), (100.0, 25.0), (900.0, 25.0), primitives=["O1", "O2"])

    associator = OpeningWallAssociator(
        wall_assemblies=[wall1, wall2],
        provisional_opening_gaps=[],
        openings=[op],
        unassigned_primitives=[],
        source_opening_primitive_total=2,
    )
    diagnostics = associator.run_association("test.dxf")
    assoc = diagnostics.associations[0]

    assert assoc.winning_candidate_score is not None
    assert assoc.runner_up_candidate_score is not None
    assert assoc.score_margin is not None
    calc_margin = round(abs(assoc.winning_candidate_score - assoc.runner_up_candidate_score), 3)
    assert abs(assoc.score_margin - calc_margin) <= 0.001

    # Check that corrupting score margin triggers error
    assoc.score_margin = 0.555
    with pytest.raises(SelfConsistencyError, match="score margin"):
        diagnostics.validate_self_consistency()


def test_dynamic_opening_width_distribution_uncollapsed():
    """Verify that distinct opening widths (e.g. 300mm vs 312mm) are dynamically preserved and not collapsed."""
    wall = _make_wall("WALL1", (0.0, 0.0), (5000.0, 0.0), primitives=["W1", "W2"])
    # 2 windows at 300.0mm, 1 window at 312.0mm
    w1 = _make_opening("WIN1", "WINDOW", (500.0, 0.0), (350.0, 0.0), (650.0, 0.0), width=300.0, primitives=["P1"])
    w2 = _make_opening("WIN2", "WINDOW", (1500.0, 0.0), (1350.0, 0.0), (1650.0, 0.0), width=300.0, primitives=["P2"])
    w3 = _make_opening("WIN3", "WINDOW", (2500.0, 0.0), (2344.0, 0.0), (2656.0, 0.0), width=312.0, primitives=["P3"])
    d1 = _make_opening("DOOR1", "DOOR", (3500.0, 0.0), (3050.0, 0.0), (3950.0, 0.0), width=900.0, primitives=["P4"])

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[w1, w2, w3, d1],
        unassigned_primitives=[],
        source_opening_primitive_total=4,
    )
    diagnostics = associator.run_association("test.dxf")

    dist = diagnostics.opening_width_distribution
    assert dist["WINDOW"]["300.0mm"] == 2
    assert dist["WINDOW"]["312.0mm"] == 1
    assert dist["DOOR"]["900.0mm"] == 1

    report = generate_association_markdown_report(diagnostics)
    assert "300.0mm" in report
    assert "312.0mm" in report


def test_four_tier_confidence_separation():
    """Verify distinct separation of geometric score, decision confidence, cluster confidence, and final status."""
    wall = _make_wall("WALL1", (0.0, 0.0), (3000.0, 0.0), primitives=["W1", "W2"])
    op = _make_opening(
        "OP1", "DOOR", (500.0, 0.0), (100.0, 0.0), (900.0, 0.0),
        confidence=0.92, primitives=["O1", "O2"],
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[op],
        unassigned_primitives=[],
        source_opening_primitive_total=2,
    )
    diagnostics = associator.run_association("test.dxf")
    assoc = diagnostics.associations[0]

    # Continuous geometric candidate score
    assert isinstance(assoc.geometric_candidate_score, float)
    assert 0.0 <= assoc.geometric_candidate_score <= 1.0

    # Categorical decision confidence
    assert isinstance(assoc.association_decision_confidence, float)
    assert assoc.association_decision_confidence_band in ("HIGH", "MEDIUM", "LOW", "REVIEW")

    # Clustered opening confidence
    assert assoc.opening_cluster_confidence == pytest.approx(0.92)

    # Final association status
    assert assoc.final_association_status == assoc.association_status


def test_holdout_01_full_association_truthfulness():
    """Run full association on actual holdout 01 artifacts and verify consistency audit passes."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    wall_net_path = os.path.join(base_dir, "reports", "holdout_plan_02_wall_network.json")
    openings_path = os.path.join(base_dir, "reports", "holdout_plan_02_opening_clusters.json")
    dxf_path = os.path.join(base_dir, "input", "holdout_plan_02.dxf")

    if not os.path.exists(wall_net_path) or not os.path.exists(openings_path):
        pytest.skip("Holdout 01 baseline artifacts not present")

    with open(wall_net_path, "r", encoding="utf-8") as f:
        wall_net = json.load(f)
    with open(openings_path, "r", encoding="utf-8") as f:
        openings_data = json.load(f)

    wall_assemblies = wall_net.get("wall_assemblies", [])
    provisional_gaps = wall_net.get("provisional_opening_gaps", [])
    doors = openings_data.get("door_openings", [])
    windows = openings_data.get("window_openings", [])
    all_openings = doors + windows
    building_bounds = openings_data.get("building_region_bounds") or wall_net.get("building_region_bounds")
    unassigned_prims = openings_data.get("unassigned_primitive_diagnostics") or openings_data.get("unassigned_primitives", [])

    door_input = openings_data.get("door_metrics", {}).get("input_primitive_count", 265)
    wind_input = openings_data.get("window_metrics", {}).get("input_primitive_count", 170)
    total_input = door_input + wind_input

    associator = OpeningWallAssociator(
        wall_assemblies=wall_assemblies,
        provisional_opening_gaps=provisional_gaps,
        openings=all_openings,
        unassigned_primitives=unassigned_prims,
        source_opening_primitive_total=total_input,
        door_candidate_primitive_total=door_input,
        window_candidate_primitive_total=wind_input,
        building_region_bounds=building_bounds,
    )
    diagnostics = associator.run_association("holdout_plan_02.dxf")

    # 1. Total openings breakdown
    assert diagnostics.total_openings_evaluated == 51
    assert diagnostics.doors_evaluated == 17
    assert diagnostics.windows_evaluated == 34

    # 2. Conservative baseline preservation
    assert diagnostics.confirmed_hosts == 0
    assert diagnostics.provisional_hosts == 9
    assert diagnostics.ambiguous_hosts == 26
    assert diagnostics.unhosted_network_coverage == 1
    assert diagnostics.rejected_opening_review == 2
    assert diagnostics.rejected_geometric_mismatch == 13
    assert len(diagnostics.gap_reconciliations) == 0

    # 3. Unassigned primitives provenance
    expected_unassigned = sorted([
        "1B5", "1C2", "1CD", "1DA", "1E6", "1FE", "214", "22A",
        "23F", "256", "266", "277", "288", "299", "2AC", "2BE"
    ])
    actual_unassigned = sorted([p.handle for p in diagnostics.unassigned_opening_primitives])
    assert actual_unassigned == expected_unassigned

    # 4. Window width distribution
    win_dist = diagnostics.opening_width_distribution["WINDOW"]
    assert win_dist["300.0mm"] == 33
    assert win_dist["312.0mm"] == 1
    w_312 = next(a for a in diagnostics.associations if a.opening_id == "OBJ-WINDOW-GEOM-55DE6E94")
    assert w_312.geometric_evidence["width_mm"] == pytest.approx(312.0)

    # 5. Non-contradiction: no selected host marked as rejected
    for a in diagnostics.associations:
        if a.host_wall_id:
            for he in a.host_candidate_evaluations:
                if he.wall_id == a.host_wall_id:
                    assert he.rejection_reason is None
                    assert he.disposition in (CandidateDisposition.SELECTED_CONFIRMED, CandidateDisposition.SELECTED_PROVISIONAL)
            for rc in a.rejected_competing_candidates:
                assert rc.wall_id != a.host_wall_id

    # 6. Consistency audit JSON passes
    audit = build_opening_association_consistency_audit(
        diagnostics=diagnostics,
        dxf_path=dxf_path,
        dxf_sha256="C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486",
    )
    assert audit["audit_summary"]["status"] == "PASSED"
    assert audit["unassigned_primitives_provenance_audit"]["provenance_verified"] is True
    assert audit["opening_dimensions_and_width_audit"]["width_distribution_truthfulness_verified"] is True
    assert audit["host_candidate_evidence_and_non_contradiction_audit"]["non_contradiction_verified"] is True
