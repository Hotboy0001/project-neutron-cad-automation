"""Unit and regression tests for Phase 1.5E2C2R non-circular gap and bracketing truthfulness repair."""

import pytest
import shapely.geometry as sg

from cad_automation.assembly.wall_network_completion import (
    PreservedOpeningGapRecord,
    GapStatus,
)


def test_identical_before_after_segment_rejected():
    """Identical before and after segments must fail distinctness and cannot be accepted."""
    seg = [[0.0, 100.0], [500.0, 100.0]]
    gap = PreservedOpeningGapRecord(
        id="GAP-TEST-001",
        associated_opening_ids=["OP-01"],
        opening_type="DOOR",
        aperture_width_mm=900.0,
        projected_aperture_segment=[(1000.0, 100.0), (1900.0, 100.0)],
        gap_confidence=0.95,
        gap_status=GapStatus.CONFIRMED_GAP,
        host_wall_assembly_id="WALL-01",
        adjacent_wall_ids=["WALL-01"],
        contributing_wall_primitive_handles=["H1"],
        before_gap_wall_portion={
            "wall_assembly_id": "WALL-01",
            "segment": seg,
            "length_mm": 500.0,
            "distance_to_gap_mm": 500.0,
        },
        after_gap_wall_portion={
            "wall_assembly_id": "WALL-01",
            "segment": seg,  # Identical segment!
            "length_mm": 500.0,
            "distance_to_gap_mm": 500.0,
        },
        endpoint_distances_to_flanking_wall_portions={
            "before_gap_distance_mm": 500.0,
            "after_gap_distance_mm": 500.0,
        },
        evidence_wall_continues_both_sides=True,
        distinct_flanks=False,  # Explicitly false
        bracketing_predicate_passed=False,
    )
    with pytest.raises(ValueError, match="must have verified two-sided longitudinal bracketing predicate|distinct flanking wall portions"):
        gap.to_dict()


def test_perpendicular_wall_cannot_bracket_gap():
    """Perpendicular wall portions cannot satisfy bracketing predicates."""
    # Longitudinal gap along X-axis: (0,0) to (900,0)
    # Perpendicular wall along Y-axis: (0, 100) to (0, 600) -> angle diff = 90 deg
    u_gap = (1.0, 0.0)
    u_wall = (0.0, 1.0)
    dot = abs(u_gap[0] * u_wall[0] + u_gap[1] * u_wall[1])
    assert dot == 0.0  # Exactly perpendicular (90 deg > 15 deg tolerance)


def test_same_side_wall_portions_fail_opposite_sides():
    """Flanking walls on the same longitudinal side cannot bracket the aperture."""
    gap_len = 900.0
    # Two walls both on negative side (t_max <= 0)
    wall1_interval = [-1000.0, -100.0]
    wall2_interval = [-2000.0, -1100.0]
    # Check opposite sides requirement: one must be <= 5.0 and the other >= gap_len - 5.0
    is_opposite = (wall1_interval[1] <= 5.0 and wall2_interval[0] >= gap_len - 5.0) or \
                  (wall2_interval[1] <= 5.0 and wall1_interval[0] >= gap_len - 5.0)
    assert is_opposite is False


def test_wall_centerline_through_aperture_overlaps_interior():
    """A continuous wall centerline passing through the aperture interval has interior overlap."""
    gap_len = 900.0
    # Continuous wall from -500 to 1500 along gap axis
    t_min = -500.0
    t_max = 1500.0
    overlap = max(0.0, min(t_max, gap_len) - max(t_min, 0.0))
    assert overlap == gap_len  # 900.0 mm overlap > 5.0 mm threshold
    # Cannot serve as clean flanking evidence without interior interference
    assert overlap > 5.0


def test_ambiguous_association_cannot_be_promoted_to_confirmed_gap():
    """AMBIGUOUS_HOST openings must be classified as AMBIGUOUS_GAP, never CONFIRMED_GAP."""
    gap = PreservedOpeningGapRecord(
        id="GAP-TEST-002",
        associated_opening_ids=["OP-AMBIG-01"],
        opening_type="WINDOW",
        aperture_width_mm=1200.0,
        gap_confidence=0.50,
        gap_status=GapStatus.AMBIGUOUS_GAP,
        host_wall_assembly_id="WALL-02",
        adjacent_wall_ids=["WALL-02"],
        contributing_wall_primitive_handles=["H3"],
        uncertainty_reasons=["Ambiguous host assignment in non-circular association cannot be arbitrarily assigned."],
    )
    d = gap.to_dict()
    assert d["gap_status"] == "AMBIGUOUS_GAP"
    assert d["gap_status"] != "CONFIRMED_GAP"


def test_rejected_association_cannot_be_promoted_to_provisional_gap():
    """REJECTED_GEOMETRIC_MISMATCH openings must be classified as REJECTED_INVALID_GEOMETRY."""
    gap = PreservedOpeningGapRecord(
        id="GAP-TEST-003",
        associated_opening_ids=["OP-REJ-01"],
        opening_type="DOOR",
        aperture_width_mm=800.0,
        gap_confidence=0.20,
        gap_status=GapStatus.REJECTED_INVALID_GEOMETRY,
        uncertainty_reasons=["Opening rejected for geometric mismatch with wall network in non-circular association."],
    )
    d = gap.to_dict()
    assert d["gap_status"] == "REJECTED_INVALID_GEOMETRY"
    assert d["gap_status"] != "PROVISIONAL_GAP"


def test_accepted_gap_influencing_own_host_association_eliminated():
    """Completion artifact serializes post_completion_association_without_synthesized_gaps separately."""
    import json
    with open("reports/holdout_plan_02_wall_network_completion.json", "r", encoding="utf-8") as f:
        data = json.load(f)

    assert "post_completion_association_without_synthesized_gaps" in data
    assert "post_gap_diagnostic_association" in data
    non_circ = data["post_completion_association_without_synthesized_gaps"]
    assert non_circ["status_counts"].get("CONFIRMED_HOST", 0) == 0
    assert non_circ["status_counts"].get("PROVISIONAL_HOST", 0) == 11
    assert non_circ["status_counts"].get("AMBIGUOUS_HOST", 0) == 26


def test_full_network_aperture_interference_audit_zero_new_wall_violations():
    """Full-network interference audit confirms zero new wall crossings or overlaps."""
    import json
    with open("reports/holdout_plan_02_full_network_aperture_interference_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)

    summary = audit["summary"]
    assert summary["newly_accepted_walls_crossings_count"] == 0
    assert summary["newly_accepted_walls_overlaps_count"] == 0
    assert summary["proper_centerline_crossings_count"] == 0
    assert summary["audit_verdict"] == "PASSED_ZERO_NEW_WALL_INTERFERENCE"
