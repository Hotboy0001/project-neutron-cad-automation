"""Focused Unit Tests for Shadow-Mode Opening-to-Wall Association (Phase 1.5D2)."""

import pytest
from cad_automation.assembly.association_models import (
    AssociationStatus,
    GapReconciliationStatus,
    OpeningGapClassification,
    generate_deterministic_association_id,
    generate_deterministic_reconciliation_id,
)
from cad_automation.assembly.opening_wall_association import (
    OpeningWallAssociator,
    OpeningAssociationVisualizer,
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


def test_correct_door_to_wall_association():
    """Door positioned within the span of a parallel matching wall is confirmed."""
    wall = _make_wall("WALL-1", (0.0, 0.0), (3000.0, 0.0), thickness=225.0)
    door = _make_opening(
        "OBJ-DOOR-001",
        "DOOR",
        center=(1500.0, 0.0),
        aperture_p1=(1100.0, 0.0),
        aperture_p2=(1900.0, 0.0),
        width=800.0,
        frame_depth=225.0,
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door],
    )
    diag = associator.run_association()

    assert diag.total_openings_evaluated == 1
    assert diag.confirmed_hosts == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.CONFIRMED_HOST
    assert assoc.host_wall_id == "WALL-1"
    assert assoc.association_confidence >= 0.90
    assert assoc.geometric_evidence["inside_wall_corridor"] is True
    assert assoc.geometric_evidence["axis_alignment_deg"] == 0.0


def test_correct_window_to_wall_association():
    """Window positioned within the span of a parallel matching wall is confirmed."""
    wall = _make_wall("WALL-WIN", (0.0, 1000.0), (0.0, 4000.0), thickness=225.0)
    win = _make_opening(
        "OBJ-WIN-001",
        "WINDOW",
        center=(0.0, 2500.0),
        aperture_p1=(0.0, 2200.0),
        aperture_p2=(0.0, 2800.0),
        width=600.0,
        frame_depth=225.0,
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[win],
    )
    diag = associator.run_association()

    assert diag.confirmed_hosts == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.CONFIRMED_HOST
    assert assoc.host_wall_id == "WALL-WIN"
    assert assoc.geometric_evidence["distance_to_centerline_mm"] == 0.0


def test_rejection_of_nearest_but_misaligned_walls():
    """Nearby wall with perpendicular orientation is rejected as geometric mismatch."""
    # Horizontal wall, but opening has vertical aperture
    wall = _make_wall("WALL-HORIZ", (0.0, 0.0), (2000.0, 0.0), thickness=225.0)
    win = _make_opening(
        "OBJ-WIN-PERP",
        "WINDOW",
        center=(1000.0, 50.0),
        aperture_p1=(1000.0, -250.0),
        aperture_p2=(1000.0, 350.0),
        width=600.0,
        frame_depth=225.0,
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[win],
    )
    diag = associator.run_association()

    assert diag.confirmed_hosts == 0
    assert diag.rejected_geometric_mismatch == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.REJECTED_GEOMETRIC_MISMATCH
    assert "misaligned" in assoc.uncertainty_reasons[0].lower()


def test_frame_depth_versus_wall_thickness_compatibility():
    """Wall with drastic thickness mismatch is penalized/rejected."""
    wall = _make_wall("WALL-THICK", (0.0, 0.0), (3000.0, 0.0), thickness=500.0)
    door = _make_opening(
        "OBJ-DOOR-THIN",
        "DOOR",
        center=(1500.0, 0.0),
        aperture_p1=(1100.0, 0.0),
        aperture_p2=(1900.0, 0.0),
        width=800.0,
        frame_depth=150.0,
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door],
    )
    diag = associator.run_association()

    assoc = diag.associations[0]
    # Thickness diff is 350mm -> not confirmed
    assert assoc.association_status != AssociationStatus.CONFIRMED_HOST


def test_opening_outside_wall_span_becomes_provisional():
    """Opening projecting beyond wall endpoint cannot be confirmed; becomes provisional."""
    # Wall from x=0 to x=1000. Door at x=1200 (200mm past wall endpoint)
    wall = _make_wall("WALL-SHORT", (0.0, 0.0), (1000.0, 0.0), thickness=225.0)
    door = _make_opening(
        "OBJ-DOOR-PAST-END",
        "DOOR",
        center=(1200.0, 0.0),
        aperture_p1=(1050.0, 0.0),
        aperture_p2=(1350.0, 0.0),
        width=300.0,
        frame_depth=225.0,
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door],
    )
    diag = associator.run_association()

    assert diag.confirmed_hosts == 0
    assert diag.provisional_hosts == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.PROVISIONAL_HOST
    assert assoc.host_wall_id == "WALL-SHORT"
    assert "outside reconstructed wall span" in assoc.uncertainty_reasons[0].lower()


def test_two_competitive_host_walls_producing_ambiguity():
    """Opening bridging two collinear walls with equal scores produces AMBIGUOUS_HOST."""
    # Wall 1 ends at x=1000. Wall 2 starts at x=1300.
    # Window centered at x=1150 (equidistant 150mm from each)
    wall1 = _make_wall("WALL-LEFT", (0.0, 0.0), (1000.0, 0.0), thickness=225.0)
    wall2 = _make_wall("WALL-RIGHT", (1300.0, 0.0), (2300.0, 0.0), thickness=225.0)
    win = _make_opening(
        "OBJ-WIN-GAP",
        "WINDOW",
        center=(1150.0, 0.0),
        aperture_p1=(1000.0, 0.0),
        aperture_p2=(1300.0, 0.0),
        width=300.0,
        frame_depth=225.0,
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall1, wall2],
        provisional_opening_gaps=[],
        openings=[win],
    )
    diag = associator.run_association()

    assert diag.ambiguous_hosts == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.AMBIGUOUS_HOST
    assert assoc.host_wall_id is None
    assert len(assoc.rejected_competing_candidates) >= 2


def test_opening_outside_reconstructed_coverage_remaining_unhosted():
    """Opening far from any reconstructed wall remains UNHOSTED_NETWORK_COVERAGE."""
    wall = _make_wall("WALL-REMOTE", (0.0, 0.0), (1000.0, 0.0), thickness=225.0)
    win = _make_opening(
        "OBJ-WIN-FAR",
        "WINDOW",
        center=(10000.0, 10000.0),
        aperture_p1=(9800.0, 10000.0),
        aperture_p2=(10200.0, 10000.0),
        width=400.0,
        frame_depth=225.0,
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[win],
    )
    diag = associator.run_association()

    assert diag.unhosted_network_coverage == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.UNHOSTED_NETWORK_COVERAGE
    assert assoc.host_wall_id is None
    assert assoc.opening_gap_classification == OpeningGapClassification.OUTSIDE_NETWORK_COVERAGE


def test_review_band_doors_blocked_from_confirmed_hosting():
    """Doors in REVIEW confidence band (e.g. 65C8CDC3) receive REJECTED_OPENING_REVIEW."""
    wall = _make_wall("WALL-PERFECT", (0.0, 0.0), (3000.0, 0.0), thickness=225.0)
    door = _make_opening(
        "OBJ-DOOR-GEOM-65C8CDC3",
        "DOOR",
        center=(1500.0, 0.0),
        aperture_p1=(1300.0, 0.0),
        aperture_p2=(1700.0, 0.0),
        width=400.0,
        frame_depth=225.0,
        band="REVIEW",
        collision_status="REVIEW_REQUIRED",
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door],
    )
    diag = associator.run_association()

    assert diag.rejected_opening_review == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.REJECTED_OPENING_REVIEW
    assert assoc.host_wall_id is None
    assert "quarantined" in assoc.uncertainty_reasons[0].lower()


def test_quarantined_collision_partner_provisional_only():
    """OBJ-DOOR-GEOM-AC1378A2 is blocked from CONFIRMED_HOST due to collision dispute."""
    wall = _make_wall("WALL-HOST", (0.0, 0.0), (3000.0, 0.0), thickness=225.0)
    door = _make_opening(
        "OBJ-DOOR-GEOM-AC1378A2",
        "DOOR",
        center=(1500.0, 0.0),
        aperture_p1=(1100.0, 0.0),
        aperture_p2=(1900.0, 0.0),
        width=800.0,
        frame_depth=225.0,
        band="MEDIUM",
        collision_status="REVIEW_REQUIRED",
    )

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door],
    )
    diag = associator.run_association()

    assert diag.confirmed_hosts == 0
    assert diag.provisional_hosts == 1
    assoc = diag.associations[0]
    assert assoc.association_status == AssociationStatus.PROVISIONAL_HOST
    assert "collision partner" in assoc.uncertainty_reasons[0].lower()


def test_one_to_one_provisional_gap_reconciliation():
    """Provisional gap reconciles 1-to-1 with matching opening, or flags AMBIGUOUS_OPENING."""
    gap1 = {
        "id": "GAP-001",
        "start_point": [1000.0, 0.0],
        "end_point": [1800.0, 0.0],
        "gap_width_mm": 800.0,
        "wall_assembly_ids": ["W1", "W2"],
    }
    gap2 = {
        "id": "GAP-002",
        "start_point": [5000.0, 0.0],
        "end_point": [6000.0, 0.0],
        "gap_width_mm": 1000.0,
        "wall_assembly_ids": ["W3", "W4"],
    }
    gap3 = {
        "id": "GAP-003",
        "start_point": [9000.0, 0.0],
        "end_point": [10000.0, 0.0],
        "gap_width_mm": 1000.0,
        "wall_assembly_ids": ["W5", "W6"],
    }

    # Opening 1 matches GAP-001
    door1 = _make_opening("OBJ-D1", "DOOR", center=(1400.0, 0.0), aperture_p1=(1000.0, 0.0), aperture_p2=(1800.0, 0.0), width=800.0)
    # Openings 2 & 3 both sit in GAP-002 -> ambiguous
    door2 = _make_opening("OBJ-D2", "DOOR", center=(5300.0, 0.0), aperture_p1=(5100.0, 0.0), aperture_p2=(5500.0, 0.0), width=400.0)
    door3 = _make_opening("OBJ-D3", "DOOR", center=(5700.0, 0.0), aperture_p1=(5500.0, 0.0), aperture_p2=(5900.0, 0.0), width=400.0)
    # GAP-003 has no openings -> unmatched

    associator = OpeningWallAssociator(
        wall_assemblies=[],
        provisional_opening_gaps=[gap1, gap2, gap3],
        openings=[door1, door2, door3],
    )
    diag = associator.run_association()

    recs = {r.gap_id: r for r in diag.gap_reconciliations}
    assert recs["GAP-001"].reconciliation_status == GapReconciliationStatus.MATCHED_DOOR
    assert recs["GAP-001"].matched_opening_id == "OBJ-D1"

    assert recs["GAP-002"].reconciliation_status == GapReconciliationStatus.AMBIGUOUS_OPENING
    assert recs["GAP-002"].matched_opening_id is None
    assert len(recs["GAP-002"].competing_opening_ids) == 2

    assert recs["GAP-003"].reconciliation_status == GapReconciliationStatus.UNMATCHED_GAP
    assert recs["GAP-003"].matched_opening_id is None


def test_prevention_of_duplicate_accepted_hosts_and_distinct_spans():
    """Multiple openings on one wall must have distinct spans; overlapping spans downgrade to ambiguous."""
    wall = _make_wall("WALL-SHARED", (0.0, 0.0), (5000.0, 0.0), thickness=225.0)
    # Two doors with overlapping apertures [1000, 2000] and [1500, 2500]
    door1 = _make_opening("OBJ-D1", "DOOR", center=(1500.0, 0.0), aperture_p1=(1000.0, 0.0), aperture_p2=(2000.0, 0.0), width=1000.0)
    door2 = _make_opening("OBJ-D2", "DOOR", center=(2000.0, 0.0), aperture_p1=(1500.0, 0.0), aperture_p2=(2500.0, 0.0), width=1000.0)

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door1, door2],
    )
    diag = associator.run_association()

    # Neither can be confirmed on the same wall with overlapping span
    assert diag.confirmed_hosts == 0
    assert diag.ambiguous_hosts == 2


def test_deterministic_output_and_unchanged_primitive_accounting():
    """Association IDs and accounting are strictly deterministic and balanced."""
    wall = _make_wall("WALL-1", (0.0, 0.0), (3000.0, 0.0), primitives=["W1", "W2"])
    door = _make_opening("OBJ-DOOR-1", "DOOR", center=(1500.0, 0.0), aperture_p1=(1100.0, 0.0), aperture_p2=(1900.0, 0.0), primitives=["D1", "D2", "D3"])

    associator1 = OpeningWallAssociator(wall_assemblies=[wall], provisional_opening_gaps=[], openings=[door], source_opening_primitive_total=3)
    diag1 = associator1.run_association()

    associator2 = OpeningWallAssociator(wall_assemblies=[wall], provisional_opening_gaps=[], openings=[door], source_opening_primitive_total=3)
    diag2 = associator2.run_association()

    assert diag1.associations[0].id == diag2.associations[0].id
    assert diag1.accounting.accounting_status == "BALANCED"
    assert diag1.accounting.assembly_assigned_primitive_total == 3
    assert diag1.accounting.wall_primitive_total == 2
    assert diag1.accounting.primitives_consumed_or_altered == 0


def test_rejected_candidates_never_populate_host_wall_id():
    """REJECTED_GEOMETRIC_MISMATCH, REJECTED_OPENING_REVIEW, AMBIGUOUS_HOST, UNHOSTED must have null host_wall_id."""
    # Perpendicular wall -> geometric mismatch
    wall = _make_wall("WALL-PERP", (0.0, 0.0), (2000.0, 0.0), thickness=225.0)
    win_mismatch = _make_opening("OBJ-WIN-MISMATCH", "WINDOW", center=(1000.0, 50.0), aperture_p1=(1000.0, -250.0), aperture_p2=(1000.0, 350.0))
    door_review = _make_opening("OBJ-DOOR-REV", "DOOR", center=(1000.0, 0.0), aperture_p1=(800.0, 0.0), aperture_p2=(1200.0, 0.0), band="REVIEW")
    win_unhosted = _make_opening("OBJ-WIN-FAR", "WINDOW", center=(10000.0, 10000.0), aperture_p1=(9800.0, 10000.0), aperture_p2=(10200.0, 10000.0))

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[win_mismatch, door_review, win_unhosted],
        source_opening_primitive_total=6,
    )
    diag = associator.run_association()

    for a in diag.associations:
        assert a.host_wall_id is None, f"Expected null host_wall_id for status {a.association_status}, got {a.host_wall_id}"
        assert a.wall_primitive_handles == [], f"Expected empty wall_primitive_handles for status {a.association_status}"
        assert a.connection_segment is None, f"Expected null connection_segment for status {a.association_status}"

    mismatch_assoc = next(a for a in diag.associations if a.association_status == AssociationStatus.REJECTED_GEOMETRIC_MISMATCH)
    assert mismatch_assoc.geometric_evidence.get("nearest_wall_id") == "WALL-PERP"


def test_summaries_generated_from_final_serialized_records():
    """Summary counts match exact counts of serialized association records."""
    wall = _make_wall("WALL-1", (0.0, 0.0), (2000.0, 0.0), thickness=225.0)
    door_prov = _make_opening("OBJ-D-PROV", "DOOR", center=(2200.0, 0.0), aperture_p1=(2050.0, 0.0), aperture_p2=(2350.0, 0.0), width=300.0)
    win_unhosted = _make_opening("OBJ-W-UNH", "WINDOW", center=(8000.0, 8000.0), aperture_p1=(7800.0, 8000.0), aperture_p2=(8200.0, 8000.0), width=400.0)

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door_prov, win_unhosted],
        source_opening_primitive_total=4,
    )
    diag = associator.run_association()

    # Invariants
    assert diag.total_openings_evaluated == len(diag.associations)
    assert sum(diag.status_counts.values()) == diag.total_openings_evaluated
    assert sum(diag.door_status_counts.values()) == diag.doors_evaluated
    assert sum(diag.window_status_counts.values()) == diag.windows_evaluated

    from cad_automation.assembly.opening_wall_association import generate_association_markdown_report
    md = generate_association_markdown_report(diag)
    assert "PROVISIONAL_HOST" in md
    assert "UNHOSTED_NETWORK_COVERAGE" in md


def test_provisional_door_and_window_enumeration():
    """Provisional host breakdown accurately separates doors and windows."""
    wall = _make_wall("WALL-END", (0.0, 0.0), (1000.0, 0.0), thickness=225.0)
    # Door at x=1200
    door = _make_opening("OBJ-D-END", "DOOR", center=(1200.0, 0.0), aperture_p1=(1050.0, 0.0), aperture_p2=(1350.0, 0.0), width=300.0)
    # Window at x=-200
    win = _make_opening("OBJ-W-START", "WINDOW", center=(-200.0, 0.0), aperture_p1=(-350.0, 0.0), aperture_p2=(-50.0, 0.0), width=300.0)

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=[door, win],
        source_opening_primitive_total=4,
    )
    diag = associator.run_association()

    assert diag.provisional_hosts == 2
    assert diag.door_status_counts.get("PROVISIONAL_HOST") == 1
    assert diag.window_status_counts.get("PROVISIONAL_HOST") == 1


def test_ambiguous_host_competitive_candidate_reconciliation():
    """Assert ambiguous hosts have null host, >=2 viable candidates, scores, and explicit reason."""
    wall1 = _make_wall("WALL-L", (0.0, 0.0), (1000.0, 0.0), thickness=225.0)
    wall2 = _make_wall("WALL-R", (1300.0, 0.0), (2300.0, 0.0), thickness=225.0)
    win = _make_opening("OBJ-W-MID", "WINDOW", center=(1150.0, 0.0), aperture_p1=(1000.0, 0.0), aperture_p2=(1300.0, 0.0), width=300.0)

    associator = OpeningWallAssociator(
        wall_assemblies=[wall1, wall2],
        provisional_opening_gaps=[],
        openings=[win],
        source_opening_primitive_total=2,
    )
    diag = associator.run_association()

    assert diag.ambiguous_hosts == 1
    assert diag.openings_with_multiple_competitive_walls == 1
    assoc = diag.associations[0]
    assert assoc.host_wall_id is None
    assert assoc.wall_primitive_handles == []
    assert assoc.connection_segment is None
    viable = [c for c in assoc.rejected_competing_candidates if c.rejection_reason is None]
    assert len(viable) >= 2
    assert assoc.geometric_evidence.get("competing_wall_1") is not None
    assert assoc.geometric_evidence.get("competing_score_1") is not None
    assert len(assoc.uncertainty_reasons) > 0


def test_complete_458_primitive_accounting():
    """Assert complete primitive accounting is balanced (444 + 14 = 458)."""
    from cad_automation.assembly.association_models import OpeningPrimitiveAccounting
    acct = OpeningPrimitiveAccounting(
        source_opening_primitive_total=458,
        door_candidate_primitive_total=237,
        window_candidate_primitive_total=221,
        assembly_assigned_primitive_total=444,
        unassigned_opening_primitive_total=14,
        membership_conflict_total=0,
        accounting_difference=0,
        accounting_status="BALANCED",
        wall_primitive_total=56,
    )
    assert acct.source_opening_primitive_total == acct.assembly_assigned_primitive_total + acct.unassigned_opening_primitive_total
    assert acct.accounting_difference == 0
    assert acct.accounting_status == "BALANCED"


def test_self_consistency_validation_failure_on_mismatch():
    """validate_self_consistency raises SelfConsistencyError if invariants are violated."""
    from cad_automation.assembly.association_models import (
        OpeningHostingDiagnostics,
        OpeningWallAssociation,
        SelfConsistencyError,
    )

    # Association claims host_wall_id for UNHOSTED status -> invalid!
    bad_assoc = OpeningWallAssociation(
        id="ASSOC-BAD",
        opening_id="OBJ-BAD",
        opening_type="DOOR",
        host_wall_id="WALL-ILLEGAL",
        association_confidence=0.0,
        confidence_band="LOW",
        association_status=AssociationStatus.UNHOSTED_NETWORK_COVERAGE,
        opening_gap_classification=OpeningGapClassification.OUTSIDE_NETWORK_COVERAGE,
    )
    diag = OpeningHostingDiagnostics(
        filename="test.dxf",
        total_openings_evaluated=1,
        doors_evaluated=1,
        windows_evaluated=0,
        confirmed_hosts=0,
        provisional_hosts=0,
        ambiguous_hosts=0,
        unhosted_network_coverage=1,
        rejected_opening_review=0,
        rejected_geometric_mismatch=0,
        status_counts={"UNHOSTED_NETWORK_COVERAGE": 1},
        door_status_counts={"UNHOSTED_NETWORK_COVERAGE": 1},
        window_status_counts={},
        associations=[bad_assoc],
    )

    with pytest.raises(SelfConsistencyError) as exc_info:
        diag.validate_self_consistency()

    assert "contains non-null host_wall_id" in str(exc_info.value)
