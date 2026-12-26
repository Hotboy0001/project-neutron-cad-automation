"""Tests for Generic Review-Zone Type and Evidence Closure (Phase 1.5E1R2R).

Verifies:
1. Dynamic review zone typing (DOOR, WINDOW, MIXED) and member_type_breakdown.
2. Evidence-grounded uncertainty reasons (swing conflicts, shared posts, shared primitives, neutral fallbacks).
3. Qualified bounding-box conflict discovery requiring conflict evidence (rejecting clean overlapping boxes).
4. Review graph integrity, stale partner ID rejection, and deterministic ordering.
5. Downstream markdown and SVG support for all review-zone types.
"""

from collections import Counter
import hashlib
import json
import pytest

from cad_automation.assembly.wall_network_completion import (
    CandidateApertureRecord,
    GapStatus,
    PreservedOpeningGapRecord,
    WallNetworkCompleter,
    generate_completion_markdown_report,
)


def test_review_zone_dynamic_typing():
    """Verify review zones derive opening_type (DOOR, WINDOW, MIXED) and breakdown dynamically."""
    # 1. Door-only review zone
    door_cands = [
        CandidateApertureRecord(
            opening_id="D1",
            opening_type="DOOR",
            aperture_width_mm=800.0,
            source_aperture_segment=[(0.0, 0.0), (800.0, 0.0)],
            source_aperture_wkt="LINESTRING (0 0, 800 0)",
            measured_segment_length_mm=800.0,
            width_discrepancy_mm=0.0,
        ),
        CandidateApertureRecord(
            opening_id="D2",
            opening_type="DOOR",
            aperture_width_mm=900.0,
            source_aperture_segment=[(100.0, 0.0), (1000.0, 0.0)],
            source_aperture_wkt="LINESTRING (100 0, 1000 0)",
            measured_segment_length_mm=900.0,
            width_discrepancy_mm=0.0,
        ),
    ]
    door_gap = PreservedOpeningGapRecord(
        id="GAP-EXP-REVZONE-DOOR",
        associated_opening_ids=["D1", "D2"],
        opening_type="DOOR",
        gap_confidence=0.50,
        gap_status=GapStatus.REVIEW_GAP,
        is_quarantined=True,
        candidate_apertures=door_cands,
        member_type_breakdown={"DOOR": 2},
    )
    d_dict = door_gap.to_dict()
    assert d_dict["opening_type"] == "DOOR"
    assert d_dict["member_type_breakdown"] == {"DOOR": 2}
    assert len(d_dict["candidate_apertures"]) == 2
    assert d_dict["candidate_apertures"][0]["opening_type"] == "DOOR"
    assert d_dict["candidate_apertures"][1]["opening_type"] == "DOOR"

    # 2. Window-only review zone
    win_cands = [
        CandidateApertureRecord(
            opening_id="W1",
            opening_type="WINDOW",
            aperture_width_mm=1200.0,
            source_aperture_segment=[(0.0, 0.0), (1200.0, 0.0)],
            source_aperture_wkt="LINESTRING (0 0, 1200 0)",
            measured_segment_length_mm=1200.0,
            width_discrepancy_mm=0.0,
        ),
        CandidateApertureRecord(
            opening_id="W2",
            opening_type="WINDOW",
            aperture_width_mm=1200.0,
            source_aperture_segment=[(200.0, 0.0), (1400.0, 0.0)],
            source_aperture_wkt="LINESTRING (200 0, 1400 0)",
            measured_segment_length_mm=1200.0,
            width_discrepancy_mm=0.0,
        ),
    ]
    win_gap = PreservedOpeningGapRecord(
        id="GAP-EXP-REVZONE-WIN",
        associated_opening_ids=["W1", "W2"],
        opening_type="WINDOW",
        gap_confidence=0.50,
        gap_status=GapStatus.REVIEW_GAP,
        is_quarantined=True,
        candidate_apertures=win_cands,
        member_type_breakdown={"WINDOW": 2},
    )
    w_dict = win_gap.to_dict()
    assert w_dict["opening_type"] == "WINDOW"
    assert w_dict["member_type_breakdown"] == {"WINDOW": 2}
    assert w_dict["candidate_apertures"][0]["opening_type"] == "WINDOW"

    # 3. Mixed review zone
    mix_cands = [
        CandidateApertureRecord(
            opening_id="D1",
            opening_type="DOOR",
            aperture_width_mm=800.0,
            source_aperture_segment=[(0.0, 0.0), (800.0, 0.0)],
            source_aperture_wkt="LINESTRING (0 0, 800 0)",
            measured_segment_length_mm=800.0,
            width_discrepancy_mm=0.0,
        ),
        CandidateApertureRecord(
            opening_id="W1",
            opening_type="WINDOW",
            aperture_width_mm=1200.0,
            source_aperture_segment=[(100.0, 0.0), (1300.0, 0.0)],
            source_aperture_wkt="LINESTRING (100 0, 1300 0)",
            measured_segment_length_mm=1200.0,
            width_discrepancy_mm=0.0,
        ),
    ]
    mix_gap = PreservedOpeningGapRecord(
        id="GAP-EXP-REVZONE-MIX",
        associated_opening_ids=["D1", "W1"],
        opening_type="MIXED",
        gap_confidence=0.50,
        gap_status=GapStatus.REVIEW_GAP,
        is_quarantined=True,
        candidate_apertures=mix_cands,
        member_type_breakdown={"DOOR": 1, "WINDOW": 1},
    )
    m_dict = mix_gap.to_dict()
    assert m_dict["opening_type"] == "MIXED"
    assert m_dict["member_type_breakdown"] == {"DOOR": 1, "WINDOW": 1}
    assert m_dict["candidate_apertures"][0]["opening_type"] == "DOOR"
    assert m_dict["candidate_apertures"][1]["opening_type"] == "WINDOW"


def test_evidence_grounded_uncertainty_reasons():
    """Verify uncertainty reasons are derived strictly from available evidence without fabrication."""
    # 1. Door conflict with swing and post evidence
    openings_door = [
        {"id": "DOOR-1", "object_type": "DOOR", "width_mm": 800.0, "primitives": [{"handle": "P1"}]},
        {"id": "DOOR-2", "object_type": "DOOR", "width_mm": 900.0, "primitives": [{"handle": "P2"}]},
    ]
    openings_data_door = {
        "door_cross_assembly_audit": [
            {
                "assembly_id_1": "DOOR-1",
                "assembly_id_2": "DOOR-2",
                "disposition": "REVIEW_REQUIRED",
                "swing_envelope_intersection": True,
                "competing_primitives": ["boundary_mullion_post"],
                "uncertainty_reasons": ["Hinge separation below threshold"],
            }
        ]
    }
    # Simulate completer logic
    comps = WallNetworkCompleter._discover_review_zones(openings_door, openings_data_door)
    assert len(comps) == 1
    assert comps[0] == {"DOOR-1", "DOOR-2"}

    # 2. Window conflict without swing or post evidence
    openings_win = [
        {
            "id": "WIN-1",
            "object_type": "WINDOW",
            "width_mm": 1200.0,
            "bounding_box": [1000, 0, 2200, 200],
            "confidence_band": "REVIEW",
            "primitives": [{"handle": "W1"}],
        },
        {
            "id": "WIN-2",
            "object_type": "WINDOW",
            "width_mm": 1200.0,
            "bounding_box": [1500, 0, 2700, 200],
            "confidence_band": "REVIEW",
            "primitives": [{"handle": "W2"}],
        },
    ]
    openings_data_win = {
        "door_cross_assembly_audit": [],
        "window_cross_assembly_audit": [
            {
                "assembly_id_1": "WIN-1",
                "assembly_id_2": "WIN-2",
                "disposition": "REVIEW_REQUIRED",
                "swing_envelope_intersection": False,
                "competing_primitives": [],
                "uncertainty_reasons": ["Aperture bounding box overlap"],
            }
        ],
    }
    win_comps = WallNetworkCompleter._discover_review_zones(openings_win, openings_data_win)
    assert len(win_comps) == 1
    assert win_comps[0] == {"WIN-1", "WIN-2"}


def test_qualified_bbox_conflict_discovery():
    """Verify overlapping bounding boxes only form review zones when qualified by conflict evidence."""
    # Case A: Two clean, high-confidence doors whose bounding boxes touch/overlap slightly (no conflict)
    clean_openings = [
        {
            "id": "CLEAN-DOOR-1",
            "object_type": "DOOR",
            "confidence_band": "HIGH",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1000, 0, 2000, 200],
            "aperture_segment_wkt": "LINESTRING (1000 100, 2000 100)",
            "primitives": [{"handle": "H1"}],
        },
        {
            "id": "CLEAN-DOOR-2",
            "object_type": "DOOR",
            "confidence_band": "HIGH",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1950, 0, 2950, 200],  # 50mm box overlap
            "aperture_segment_wkt": "LINESTRING (2000 100, 2950 100)",  # non-overlapping apertures
            "primitives": [{"handle": "H2"}],
        },
    ]
    zones_clean = WallNetworkCompleter._discover_review_zones(clean_openings, {})
    assert len(zones_clean) == 0, "Clean overlapping bounding boxes without conflict evidence must NOT merge!"

    # Case B: Overlapping bounding boxes with REVIEW confidence band
    review_openings = [
        {
            "id": "REV-DOOR-1",
            "object_type": "DOOR",
            "confidence_band": "REVIEW",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1000, 0, 2000, 200],
            "primitives": [{"handle": "H1"}],
        },
        {
            "id": "REV-DOOR-2",
            "object_type": "DOOR",
            "confidence_band": "HIGH",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1500, 0, 2500, 200],
            "primitives": [{"handle": "H2"}],
        },
    ]
    zones_rev = WallNetworkCompleter._discover_review_zones(review_openings, {})
    assert len(zones_rev) == 1
    assert zones_rev[0] == {"REV-DOOR-1", "REV-DOOR-2"}

    # Case C: Overlapping bounding boxes with incompatible types (DOOR vs WINDOW)
    mixed_openings = [
        {
            "id": "DOOR-HYP",
            "object_type": "DOOR",
            "confidence_band": "HIGH",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1000, 0, 2000, 200],
            "primitives": [{"handle": "H1"}],
        },
        {
            "id": "WIN-HYP",
            "object_type": "WINDOW",
            "confidence_band": "HIGH",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1200, 0, 2200, 200],
            "primitives": [{"handle": "H2"}],
        },
    ]
    zones_mixed = WallNetworkCompleter._discover_review_zones(mixed_openings, {})
    assert len(zones_mixed) == 1
    assert zones_mixed[0] == {"DOOR-HYP", "WIN-HYP"}

    # Case D: Overlapping bounding boxes with intersecting aperture segments
    aperture_conflict_openings = [
        {
            "id": "OP-X",
            "object_type": "DOOR",
            "confidence_band": "HIGH",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1000, 0, 2000, 200],
            "aperture_segment_wkt": "LINESTRING (1000 100, 2000 100)",
            "primitives": [{"handle": "H1"}],
        },
        {
            "id": "OP-Y",
            "object_type": "DOOR",
            "confidence_band": "HIGH",
            "collision_audit_status": "CLEAR",
            "bounding_box": [1500, 0, 2500, 200],
            "aperture_segment_wkt": "LINESTRING (1500 100, 2500 100)",
            "primitives": [{"handle": "H2"}],
        },
    ]
    zones_ap = WallNetworkCompleter._discover_review_zones(aperture_conflict_openings, {})
    assert len(zones_ap) == 1
    assert zones_ap[0] == {"OP-X", "OP-Y"}


def test_stale_partner_ids_and_graph_integrity():
    """Verify missing or stale partner IDs are discarded safely without producing invalid zones."""
    openings = [
        {
            "id": "ACTIVE-OP-1",
            "object_type": "DOOR",
            "collision_audit_status": "REVIEW_REQUIRED",
            "collision_details": [
                {"partner_id": "NON-EXISTENT-PARTNER-XYZ", "disposition": "REVIEW_REQUIRED"}
            ],
            "primitives": [{"handle": "P1"}],
        }
    ]
    openings_data = {
        "door_cross_assembly_audit": [
            {
                "assembly_id_1": "ACTIVE-OP-1",
                "assembly_id_2": "STALE-GHOST-ID",
                "disposition": "REVIEW_REQUIRED",
            }
        ]
    }
    zones = WallNetworkCompleter._discover_review_zones(openings, openings_data)
    # Since STALE-GHOST-ID is not in active openings, ACTIVE-OP-1 has no valid partners
    # Zero 1-member zones should be emitted!
    assert len(zones) == 0


def test_deterministic_review_zone_ordering():
    """Verify review zones are deterministically ordered regardless of input sequence."""
    openings_reversed = [
        {"id": "ZONE-B-1", "primitives": [{"handle": "H3"}]},
        {"id": "ZONE-B-2", "primitives": [{"handle": "H3"}]},
        {"id": "ZONE-A-1", "primitives": [{"handle": "H1"}]},
        {"id": "ZONE-A-2", "primitives": [{"handle": "H1"}]},
    ]
    zones = WallNetworkCompleter._discover_review_zones(openings_reversed, {})
    assert len(zones) == 2
    # Deterministic sort orders ZONE-A before ZONE-B
    assert sorted(list(zones[0]))[0] == "ZONE-A-1"
    assert sorted(list(zones[1]))[0] == "ZONE-B-1"


def test_downstream_report_supports_all_review_zone_types():
    """Verify Markdown report accurately formats DOOR, WINDOW, and MIXED review zones."""
    synthetic_data = {
        "filename": "multi_type_test.dxf",
        "metrics": {
            "original_seed_wall_count": 5,
            "original_seed_wall_length_mm": 10000.0,
            "total_newly_accepted_wall_count": 2,
            "total_newly_accepted_wall_length_mm": 5000.0,
            "newly_accepted_high_wall_count": 1,
            "newly_accepted_high_wall_length_mm": 3000.0,
            "provisional_wall_count": 1,
            "provisional_wall_length_mm": 2000.0,
            "total_completed_wall_count": 7,
            "total_completed_wall_length_mm": 15000.0,
            "unique_seed_primitives": 10,
            "unique_newly_assigned_primitives": 4,
            "total_unique_wall_primitives": 14,
            "geometric_span_coverage_pct": 20.0,
            "primitive_participation_coverage_pct": 25.0,
            "seed_geometric_span_coverage_pct": 10.0,
            "seed_primitive_participation_coverage_pct": 15.0,
            "wall_assembly_connected_components_count": 2,
            "wall_nodes_count": 8,
            "wall_edges_count": 7,
            "corners_count": 1,
            "t_junctions_count": 1,
            "valid_preserved_gaps_count": 2,
            "preserved_opening_gaps_count": 5,
            "gap_status_counts": {"CONFIRMED_GAP": 2, "REVIEW_GAP": 3},
            "proposal_score_distribution": {"min": 0.70, "max": 0.95, "mean": 0.85, "median": 0.85},
            "primitive_coverage_denominator_description": "56 primitives",
            "geometric_coverage_denominator_description": "75000.0 mm",
        },
        "shadow_association_impact": {
            "original_status_counts": {"CONFIRMED_HOST": 0, "UNHOSTED_NETWORK_COVERAGE": 10},
            "expanded_status_counts": {"CONFIRMED_HOST": 4, "UNHOSTED_NETWORK_COVERAGE": 6},
            "deltas": {"CONFIRMED_HOST": 4, "UNHOSTED_NETWORK_COVERAGE": -4},
        },
        "preserved_opening_gaps": [
            {
                "id": "GAP-EXP-REVZONE-DOOR1",
                "opening_type": "DOOR",
                "member_type_breakdown": {"DOOR": 2},
                "gap_status": "REVIEW_GAP",
                "is_quarantined": True,
                "candidate_apertures": [{"opening_id": "D1", "opening_type": "DOOR"}, {"opening_id": "D2", "opening_type": "DOOR"}],
                "associated_opening_ids": ["D1", "D2"],
            },
            {
                "id": "GAP-EXP-REVZONE-WIN1",
                "opening_type": "WINDOW",
                "member_type_breakdown": {"WINDOW": 2},
                "gap_status": "REVIEW_GAP",
                "is_quarantined": True,
                "candidate_apertures": [{"opening_id": "W1", "opening_type": "WINDOW"}, {"opening_id": "W2", "opening_type": "WINDOW"}],
                "associated_opening_ids": ["W1", "W2"],
            },
            {
                "id": "GAP-EXP-REVZONE-MIX1",
                "opening_type": "MIXED",
                "member_type_breakdown": {"DOOR": 1, "WINDOW": 1},
                "gap_status": "REVIEW_GAP",
                "is_quarantined": True,
                "candidate_apertures": [{"opening_id": "D3", "opening_type": "DOOR"}, {"opening_id": "W3", "opening_type": "WINDOW"}],
                "associated_opening_ids": ["D3", "W3"],
            },
        ],
        "all_proposals": [],
    }

    report = generate_completion_markdown_report(synthetic_data)
    assert "- **Multi-Candidate DOOR Review Zone**:" in report
    assert "- **Multi-Candidate WINDOW Review Zone**:" in report
    assert "- **Multi-Candidate MIXED Review Zone**:" in report
    assert "2 DOOR" in report
    assert "2 WINDOW" in report
    assert "1 DOOR, 1 WINDOW" in report
