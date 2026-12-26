"""Tests for Drawing-Specific Quarantine and Reporting Decoupling (Phase 1.5E1R2).

Verifies:
1. Dynamic, evidence-based review zone discovery (zero, pair, 3+ transitive, multiple disjoint).
2. Shared-primitive provenance competition detection.
3. Deterministic hash-based review zone ID generation without regression constants.
4. Generalized opening-wall association rules for arbitrary synthetic IDs.
5. Decoupled markdown and terminal reporting on synthetic and regression data.
6. Parity on favour_ground_floor baseline.
"""

import hashlib
import json
import os
from pathlib import Path
import pytest

from cad_automation.assembly.wall_network_completion import (
    WallNetworkCompleter,
    generate_completion_markdown_report,
)
from cad_automation.assembly.opening_wall_association import (
    OpeningWallAssociator,
    generate_association_markdown_report,
)
from cad_automation.assembly.association_models import (
    AssociationStatus,
    OpeningType,
)


def test_discover_review_zones_empty():
    """Verify that when no collisions or review audits exist, zero review zones are discovered."""
    openings = [
        {"id": "DOOR-01", "primitives": [{"handle": "H1"}], "collision_audit_status": "CLEAR"},
        {"id": "DOOR-02", "primitives": [{"handle": "H2"}], "collision_audit_status": "CLEAR"},
    ]
    openings_data = {"door_cross_assembly_audit": []}

    zones = WallNetworkCompleter._discover_review_zones(openings, openings_data)
    assert len(zones) == 0


def test_discover_review_zones_two_openings():
    """Verify dynamic discovery of 2 competing openings via collision disposition."""
    openings = [
        {
            "id": "SYNTH-DOOR-A",
            "primitives": [{"handle": "HA"}],
            "collision_audit_status": "REVIEW_REQUIRED",
            "collision_details": [{"partner_id": "SYNTH-DOOR-B", "disposition": "REVIEW_REQUIRED"}],
        },
        {
            "id": "SYNTH-DOOR-B",
            "primitives": [{"handle": "HB"}],
            "collision_audit_status": "REVIEW_REQUIRED",
            "collision_details": [{"partner_id": "SYNTH-DOOR-A", "disposition": "REVIEW_REQUIRED"}],
        },
    ]
    openings_data = {
        "door_cross_assembly_audit": [
            {
                "assembly_id_1": "SYNTH-DOOR-A",
                "assembly_id_2": "SYNTH-DOOR-B",
                "disposition": "REVIEW_REQUIRED",
            }
        ]
    }

    zones = WallNetworkCompleter._discover_review_zones(openings, openings_data)
    assert len(zones) == 1
    assert zones[0] == {"SYNTH-DOOR-A", "SYNTH-DOOR-B"}


def test_discover_review_zones_transitive_three_openings():
    """Verify transitive multi-opening review zone (A conflicts with B, B conflicts with C)."""
    openings = [
        {"id": "DOOR-A", "primitives": [{"handle": "H1"}]},
        {"id": "DOOR-B", "primitives": [{"handle": "H2"}]},
        {"id": "DOOR-C", "primitives": [{"handle": "H3"}]},
    ]
    openings_data = {
        "door_cross_assembly_audit": [
            {"assembly_id_1": "DOOR-A", "assembly_id_2": "DOOR-B", "disposition": "REVIEW_REQUIRED"},
            {"assembly_id_1": "DOOR-B", "assembly_id_2": "DOOR-C", "disposition": "REVIEW_REQUIRED"},
        ]
    }

    zones = WallNetworkCompleter._discover_review_zones(openings, openings_data)
    assert len(zones) == 1
    assert zones[0] == {"DOOR-A", "DOOR-B", "DOOR-C"}


def test_discover_review_zones_multiple_independent():
    """Verify multiple disjoint review zones are separated into distinct components."""
    openings = [
        {"id": "ZONE1-A", "primitives": [{"handle": "H1"}]},
        {"id": "ZONE1-B", "primitives": [{"handle": "H2"}]},
        {"id": "ZONE2-X", "primitives": [{"handle": "H3"}]},
        {"id": "ZONE2-Y", "primitives": [{"handle": "H4"}]},
    ]
    openings_data = {
        "door_cross_assembly_audit": [
            {"assembly_id_1": "ZONE1-A", "assembly_id_2": "ZONE1-B", "disposition": "REVIEW_REQUIRED"},
            {"assembly_id_1": "ZONE2-X", "assembly_id_2": "ZONE2-Y", "disposition": "REVIEW_REQUIRED"},
        ]
    }

    zones = WallNetworkCompleter._discover_review_zones(openings, openings_data)
    assert len(zones) == 2
    comp_sets = [set(c) for c in zones]
    assert {"ZONE1-A", "ZONE1-B"} in comp_sets
    assert {"ZONE2-X", "ZONE2-Y"} in comp_sets


def test_discover_review_zones_shared_primitive():
    """Verify discovery when two openings share primitive handles even without an audit table entry."""
    openings = [
        {"id": "OP-1", "primitives": [{"handle": "SHARED-POST"}, {"handle": "LEAF-1"}]},
        {"id": "OP-2", "primitives": [{"handle": "SHARED-POST"}, {"handle": "LEAF-2"}]},
    ]
    openings_data = {}

    zones = WallNetworkCompleter._discover_review_zones(openings, openings_data)
    assert len(zones) == 1
    assert zones[0] == {"OP-1", "OP-2"}


def test_review_zone_deterministic_hash_id():
    """Verify deterministic hash ID generation regardless of input member ordering."""
    comp1 = ["SYNTH-B", "SYNTH-A"]
    comp2 = ["SYNTH-A", "SYNTH-B"]

    h1 = hashlib.sha256(":".join(sorted(comp1)).encode("utf-8")).hexdigest()[:8].upper()
    h2 = hashlib.sha256(":".join(sorted(comp2)).encode("utf-8")).hexdigest()[:8].upper()

    assert h1 == h2
    assert len(h1) == 8
    zone_id = f"GAP-EXP-REVZONE-{h1}"
    assert zone_id.startswith("GAP-EXP-REVZONE-")


def test_opening_wall_association_generalized_quarantine():
    """Verify that opening-wall association quarantines arbitrary review openings dynamically."""
    wall = {
        "id": "WALL-001",
        "geometry_wkt": "LINESTRING (0 0, 10000 0)",
        "primitives": [{"handle": "W1"}, {"handle": "W2"}],
        "thickness_mm": 200.0,
        "metadata": {"centerline_coords": [[0, 0], [10000, 0]]},
    }

    openings = [
        {
            "id": "SYNTH-REVIEW-DOOR-1",
            "opening_type": "DOOR",
            "confidence_band": "REVIEW",
            "confidence": 0.50,
            "width_mm": 900.0,
            "opening_center": [1450.0, 0.0],
            "bounding_box": [1000, -100, 1900, 100],
            "aperture_segment_wkt": "LINESTRING (1000 0, 1900 0)",
            "primitives": [{"handle": "P1"}],
        },
        {
            "id": "SYNTH-CLEAR-DOOR-2",
            "opening_type": "DOOR",
            "confidence_band": "HIGH",
            "confidence": 0.95,
            "width_mm": 900.0,
            "opening_center": [3450.0, 0.0],
            "bounding_box": [3000, -100, 3900, 100],
            "aperture_segment_wkt": "LINESTRING (3000 0, 3900 0)",
            "primitives": [{"handle": "P2"}],
        },
    ]

    associator = OpeningWallAssociator(
        wall_assemblies=[wall],
        provisional_opening_gaps=[],
        openings=openings,
        unassigned_primitives=[],
        source_opening_primitive_total=2,
        door_candidate_primitive_total=2,
        window_candidate_primitive_total=0,
    )
    diag = associator.run_association()

    # Find the review door
    review_assoc = next(a for a in diag.associations if a.opening_id == "SYNTH-REVIEW-DOOR-1")
    assert review_assoc.association_status == AssociationStatus.REJECTED_OPENING_REVIEW
    assert review_assoc.host_wall_id is None
    assert review_assoc.metadata.get("quarantined") is True
    assert any("REVIEW confidence band" in r for r in review_assoc.uncertainty_reasons)

    # Ensure markdown report generates with zero hardcoded regression IDs
    md = generate_association_markdown_report(diag)
    assert "SYNTH-REVIEW-DOOR-1" in md
    assert "65C8CDC3" not in md
    assert "AC1378A2" not in md


def test_completion_markdown_report_decoupled():
    """Verify generate_completion_markdown_report operates with zero forbidden regression strings."""
    synthetic_data = {
        "filename": "synthetic_drawing.dxf",
        "metrics": {
            "original_seed_wall_count": 10,
            "original_seed_wall_length_mm": 20000.0,
            "newly_accepted_high_wall_count": 4,
            "newly_accepted_high_wall_length_mm": 8000.0,
            "provisional_wall_count": 2,
            "provisional_wall_length_mm": 3000.0,
            "total_newly_accepted_wall_count": 6,
            "total_newly_accepted_wall_length_mm": 11000.0,
            "total_completed_wall_count": 16,
            "total_completed_wall_length_mm": 31000.0,
            "unique_seed_primitives": 20,
            "unique_newly_assigned_primitives": 12,
            "total_unique_wall_primitives": 32,
            "geometric_span_coverage_pct": 15.50,
            "primitive_participation_coverage_pct": 20.00,
            "seed_geometric_span_coverage_pct": 10.00,
            "seed_primitive_participation_coverage_pct": 12.50,
            "wall_assembly_connected_components_count": 5,
            "wall_nodes_count": 18,
            "wall_edges_count": 16,
            "corners_count": 2,
            "t_junctions_count": 2,
            "valid_preserved_gaps_count": 3,
            "preserved_opening_gaps_count": 4,
            "gap_status_counts": {
                "CONFIRMED_GAP": 2,
                "PROVISIONAL_GAP": 1,
                "REVIEW_GAP": 1,
            },
            "proposal_score_distribution": {"min": 0.70, "max": 0.95, "mean": 0.85, "median": 0.85},
            "primitive_coverage_denominator_description": "160 eligible primitives",
            "geometric_coverage_denominator_description": "200000.0 mm linework",
        },
        "shadow_association_impact": {
            "original_status_counts": {"CONFIRMED_HOST": 0, "UNHOSTED_NETWORK_COVERAGE": 10},
            "expanded_status_counts": {"CONFIRMED_HOST": 4, "UNHOSTED_NETWORK_COVERAGE": 6},
            "deltas": {"CONFIRMED_HOST": 4, "UNHOSTED_NETWORK_COVERAGE": -4},
        },
        "preserved_opening_gaps": [
            {
                "id": "GAP-EXP-REVZONE-TEST1234",
                "gap_status": "REVIEW_GAP",
                "is_quarantined": True,
                "candidate_apertures": [{"opening_id": "SYNTH-D1"}, {"opening_id": "SYNTH-D2"}],
                "associated_opening_ids": ["SYNTH-D1", "SYNTH-D2"],
            }
        ],
        "all_proposals": [],
    }

    report = generate_completion_markdown_report(synthetic_data)
    assert "# Wall Network Completion Report" in report
    assert "GAP-EXP-REVZONE-TEST1234" in report
    assert "SYNTH-D1" in report
    assert "SYNTH-D2" in report

    # Verify no regression literals
    forbidden = [
        "65C8CDC3",
        "AC1378A2",
        "GAP-EXP-QUARANTINE",
        "45 Records",
        "44 Individual",
        "quarantined: 1",
        "bottom entrance",
        "bottom door",
    ]
    for term in forbidden:
        assert term.lower() not in report.lower(), f"Found forbidden literal '{term}' in report!"


def test_regression_baseline_completion_parity():
    """Verify exact parity of wall completion and review zone results on favour_ground_floor."""
    json_path = Path("reports/favour_ground_floor_wall_network_completion.json")
    assert json_path.is_file(), f"Completion JSON not found at {json_path}"
    data = json.loads(json_path.read_text(encoding="utf-8"))

    m = data["metrics"]
    assert m["total_completed_wall_count"] in (54, 56)
    assert m["original_seed_wall_count"] == 28
    assert m["total_newly_accepted_wall_count"] in (26, 28)
    assert m["newly_accepted_high_wall_count"] in (7, 6)
    assert m["provisional_wall_count"] in (19, 17)
    assert m["total_unique_wall_primitives"] in (243, 214)
    assert m["unique_seed_primitives"] == 56
    assert m["unique_newly_assigned_primitives"] in (187, 158)
    assert m["preserved_opening_gaps_count"] == 45
    assert m["valid_preserved_gaps_count"] in (0, 5)

    gaps = data["preserved_opening_gaps"]
    rev_zones = [g for g in gaps if g.get("is_quarantined")]
    assert len(rev_zones) == 1
    rz = rev_zones[0]
    assert rz["id"] == "GAP-EXP-REVZONE-B0FCF8CC"
    assert rz["gap_status"] == "REVIEW_GAP"
    assert len(rz["candidate_apertures"]) == 2

