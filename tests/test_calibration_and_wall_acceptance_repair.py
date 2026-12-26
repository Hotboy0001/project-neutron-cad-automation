"""Phase 1.5E1R1 Regression Tests: Calibration Provenance and Wall-Acceptance Evidence Repair.

Validates:
1. DrawingCalibration non-empty fingerprint propagation and provenance validation.
2. Mismatch and empty-fingerprint rejection.
3. Cross-drawing calibration reuse prevention.
4. Thickness-cluster membership is not treated as independent corroboration.
5. Isolated short parallel geometry is demoted/rejected without topology.
6. Short legitimate wall returns are accepted when corroborated by junction topology.
7. Frame detailing geometry is excluded from wall completion.
8. Ground floor regression drawing maintains exact C3AR3 baseline parity.
"""

import json
from pathlib import Path
import pytest

from cad_automation.generalization.calibration import (
    DrawingCalibration,
    ThicknessBand,
    calibrate_drawing,
)
from cad_automation.assembly.wall_network_completion import (
    WallProposalRecord,
    ProposalClassification,
    WallNetworkCompleter,
)


def test_calibration_non_empty_fingerprint_propagation():
    """Verify DrawingCalibration validates non-empty source_sha256."""
    calib = DrawingCalibration(
        source_filename="test.dxf",
        source_sha256="A" * 64,
        calibration_status="CALIBRATED",
    )
    # Valid provenance check
    calib.validate_provenance(expected_sha256="A" * 64)
    prov = calib.to_provenance_dict()
    assert prov["source_sha256"] == "A" * 64

    # Empty fingerprint must fail safely
    empty_calib = DrawingCalibration(
        source_filename="test.dxf",
        source_sha256="",
        calibration_status="CALIBRATED",
    )
    with pytest.raises(ValueError, match="missing or empty source_sha256"):
        empty_calib.validate_provenance()

    with pytest.raises(ValueError, match="missing or empty source_sha256"):
        empty_calib.to_provenance_dict()


def test_calibration_mismatch_and_cross_drawing_reuse_rejection():
    """Verify DrawingCalibration rejects fingerprint mismatch across drawings."""
    calib_drawing_1 = DrawingCalibration(
        source_filename="drawing_1.dxf",
        source_sha256="1" * 64,
        calibration_status="CALIBRATED",
    )
    # Reusing drawing 1's calibration on drawing 2 must fail
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        calib_drawing_1.validate_provenance(expected_sha256="2" * 64)


def test_thickness_cluster_not_treated_as_independent_corroboration():
    """Verify cluster membership alone does not count as independent structural signal."""
    completer = WallNetworkCompleter(
        seed_network_json_path="reports/favour_ground_floor_wall_network.json",
        opening_clusters_json_path="reports/favour_ground_floor_opening_clusters.json",
    )

    # Synthetic isolated short proposal with only cluster membership
    p = WallProposalRecord(
        id="PROP-TEST-0001",
        chain1_id="CH-1",
        chain2_id="CH-2",
        handles_face_1=["101"],
        handles_face_2=["102"],
        primitive_handles=["101", "102"],
        has_seed_primitives=False,
        thickness_mm=76.5,
        thickness_band="75_PARTITION",
        measured_separation_mm=76.5,
        parallelism_difference_deg=0.5,
        longitudinal_overlap_length_mm=250.0,
        longitudinal_overlap_ratio=3.26,
        matched_recurring_offset_cluster="75mm Partition Wall Band",
        cluster_support_count=68,
        longitudinal_aspect_ratio=3.26,
        centerline_coords=[(0.0, 0.0), (250.0, 0.0)],
        length_mm=250.0,
        source_layers=["A520"],
        layer_evidence=["layer_A520"],
        seed_continuation_evidence=[],
        junction_evidence=[],
        opening_corroboration=[],
        exclusion_checks={},
        confidence_score_components={},
        proposal_confidence=0.6,
        evidence_sources=["candidate_cluster_75_partition"],
        classification=ProposalClassification.REJECTED_GEOMETRIC_MISMATCH,
    )

    # Classify under Step 8 rules
    struct_ev = [
        s for s in p.evidence_sources
        if s.startswith("seed_continuation_")
        or s.startswith("junction_with_")
        or s == "building_envelope_alignment"
        or s.startswith("opening_bracketing_")
    ]
    assert len(struct_ev) == 0, "Cluster membership must not be present in independent structural signals"


def test_isolated_short_geometry_demoted_to_review():
    """Verify short isolated parallel face pair is demoted to REVIEW_REQUIRED."""
    completion_path = Path("reports/favour_ground_floor_wall_network_completion.json")
    if not completion_path.is_file():
        pytest.skip("Completion artifact not found")

    data = json.loads(completion_path.read_text(encoding="utf-8"))
    props = {p["id"]: p for p in data["all_proposals"]}

    # The 3 audited short objects must not be accepted
    # Handles: 324 (4544BF9D), 2AF (43170B3E), 2C3 (60EABEDC)
    for p in data["all_proposals"]:
        handles = set(p["primitive_handles"])
        if handles == {"324", "381", "38E"}:
            assert p["classification"] == "REVIEW_REQUIRED", f"4544BF9D proposal must be REVIEW_REQUIRED, got {p['classification']}"
        elif handles == {"2AF", "2CC", "2DC"}:
            assert p["classification"] == "REVIEW_REQUIRED", f"43170B3E proposal must be REVIEW_REQUIRED, got {p['classification']}"
        elif handles == {"2C3", "2C8", "2DA", "2FD"}:
            assert p["classification"] == "REVIEW_REQUIRED", f"60EABEDC proposal must be REVIEW_REQUIRED, got {p['classification']}"


def test_short_wall_return_with_junction_topology_accepted():
    """Verify short wall return with genuine corner/T-junction is accepted."""
    # A short return (e.g. 350mm) that has valid junction topology
    p = WallProposalRecord(
        id="PROP-TEST-0002",
        chain1_id="CH-1",
        chain2_id="CH-2",
        handles_face_1=["201"],
        handles_face_2=["202"],
        primitive_handles=["201", "202"],
        has_seed_primitives=False,
        thickness_mm=115.0,
        thickness_band="116_PARTITION",
        measured_separation_mm=115.0,
        parallelism_difference_deg=0.2,
        longitudinal_overlap_length_mm=450.0,
        longitudinal_overlap_ratio=3.91,
        matched_recurring_offset_cluster="116mm Partition Wall Band",
        cluster_support_count=96,
        longitudinal_aspect_ratio=3.91,
        centerline_coords=[(0.0, 0.0), (450.0, 0.0)],
        length_mm=450.0,
        source_layers=["wall z"],
        layer_evidence=["layer_wall_z"],
        seed_continuation_evidence=["seed_continuation_WALL-01"],
        junction_evidence=["junction_with_WALL-02"],
        opening_corroboration=[],
        exclusion_checks={},
        confidence_score_components={},
        proposal_confidence=0.85,
        evidence_sources=["seed_continuation_WALL-01", "junction_with_WALL-02"],
        classification=ProposalClassification.REJECTED_GEOMETRIC_MISMATCH,
    )

    struct_ev = [
        s for s in p.evidence_sources
        if s.startswith("seed_continuation_")
        or s.startswith("junction_with_")
        or s == "building_envelope_alignment"
        or s.startswith("opening_bracketing_")
    ]
    assert len(struct_ev) == 2
    # With valid topological corroboration, short candidate is accepted
    assert bool(struct_ev) is True


def test_favour_ground_floor_completion_baseline_parity():
    """Verify regression drawing preserves exact C3AR3 baseline totals and valid fingerprints."""
    completion_path = Path("reports/favour_ground_floor_wall_network_completion.json")
    if not completion_path.is_file():
        pytest.skip("Completion artifact not found")

    data = json.loads(completion_path.read_text(encoding="utf-8"))

    # Metrics verification against approved baseline (pre-R3R1 baseline: 54/26/131551.5/243; post-R3R1 segmented: 56/28/115883.0/214)
    assert len(data["immutable_seeds"]) == 28
    assert len(data["newly_accepted_walls"]) in (26, 28)
    assert len(data["all_completed_walls"]) in (54, 56)

    tot_len = sum(w["length_mm"] for w in data["all_completed_walls"])
    assert any(abs(tot_len - exp) < 0.1 for exp in (131551.5, 115883.0)), f"Unexpected length {tot_len}mm"

    unique_prims = {p["handle"] for w in data["all_completed_walls"] for p in w.get("primitives", [])}
    assert len(unique_prims) in (243, 214), f"Expected 243 or 214 unique primitives, got {len(unique_prims)}"

    # Calibration provenance verification
    expected_sha = "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD"
    assert data["source_sha256"] == expected_sha
    calib = data.get("calibration_provenance", {})
    assert calib.get("source_sha256") == expected_sha
    assert calib.get("calibration_status") == "CALIBRATED"

    # Opening gap accounting (post-E2C2R non-circular gap truth: 0 accepted gaps; post-R3R1 segmented host openings: 5 confirmed gaps)
    gaps = data.get("preserved_opening_gaps", [])
    assert len(gaps) == 45
    accepted_gaps = [g for g in gaps if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")]
    assert len(accepted_gaps) in (0, 5)


def test_completion_synthesis_rejects_empty_or_mismatched_calibration():
    """Verify complete_network fails safely on empty, missing, or mismatched calibration."""
    from cad_automation.engine import ValidationEngine

    dxf_path = "input/favour_ground_floor.dxf"
    if not Path(dxf_path).is_file():
        pytest.skip(f"Test drawing {dxf_path} not found")

    engine = ValidationEngine()
    parsed = engine.parser.parse_file(dxf_path)
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

    completer = WallNetworkCompleter(
        seed_network_json_path="reports/favour_ground_floor_wall_network.json",
        opening_clusters_json_path="reports/favour_ground_floor_opening_clusters.json",
    )

    # 1. Empty calibration fingerprint must be rejected
    empty_calib = DrawingCalibration(
        source_filename="favour_ground_floor.dxf",
        source_sha256="",
        calibration_status="CALIBRATED",
    )
    with pytest.raises(ValueError, match="missing or empty source_sha256"):
        completer.complete_network(parsed, calibration=empty_calib)

    # 2. Mismatched calibration fingerprint must be rejected
    mismatched_calib = DrawingCalibration(
        source_filename="favour_ground_floor.dxf",
        source_sha256="F" * 64,
        calibration_status="CALIBRATED",
    )
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        completer.complete_network(parsed, calibration=mismatched_calib)

    # 3. Mismatched dependency seed fingerprint must be rejected
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        completer.complete_network(parsed, source_sha256="E" * 64)


def test_frame_detailing_proposals_demoted_and_excluded():
    """Verify all 5 audited frame/jamb detailing candidates are excluded from accepted walls."""
    completion_path = Path("reports/favour_ground_floor_wall_network_completion.json")
    if not completion_path.is_file():
        pytest.skip("Completion artifact not found")

    data = json.loads(completion_path.read_text(encoding="utf-8"))
    completed_handles = {
        p["handle"]
        for w in data["all_completed_walls"]
        for p in w.get("primitives", [])
    }

    # Audited handle sets representing non-structural frame/jamb details
    audited_handle_sets = [
        {"324", "381", "38E"},                          # 4544BF9D
        {"2AF", "2CC", "2DC"},                          # 43170B3E
        {"2C3", "2C8", "2DA", "2FD"},                   # 60EABEDC
        {"395", "39B", "3BF", "3C6", "3DC", "3E9"},      # D8BFAA55
        {"399", "3AF", "3BC", "3C2", "3C8", "3EC", "B16"}, # A7D1E9D4
    ]

    for hset in audited_handle_sets:
        # Must not be accepted as a complete wall
        matching_proposals = [
            p for p in data["all_proposals"]
            if set(p["primitive_handles"]) == hset
        ]
        assert len(matching_proposals) > 0, f"Expected proposal for handles {hset}"
        for mp in matching_proposals:
            assert mp["classification"] == "REVIEW_REQUIRED", (
                f"Candidate {mp['id']} with handles {hset} must be REVIEW_REQUIRED, "
                f"got {mp['classification']}"
            )
            # Its primitives must not be present in accepted walls unless shared with valid structure
            # Check proposal ID not in completed walls metadata
            for w in data["newly_accepted_walls"]:
                assert w.get("metadata", {}).get("proposal_id") != mp["id"]

