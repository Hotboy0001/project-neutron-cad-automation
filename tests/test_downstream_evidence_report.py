from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import copy
import json
from pathlib import Path

import pytest

from cad_automation.cli import run_cli
from cad_automation.reporting.downstream_evidence_report import (
    DownstreamEvidenceReportError,
    compute_sha256_upper,
    export_downstream_evidence_package,
)


def _write_synthetic_contract(tmp_path: Path):
    deps_dir = tmp_path / "deps"
    deps_dir.mkdir(parents=True, exist_ok=True)

    dxf_file = deps_dir / "plan.dxf"
    dxf_file.write_text("0\nEOF\n", encoding="utf-8")
    dxf_sha = compute_sha256_upper(dxf_file)

    walls_base = [
        {"id": "W-WEST", "primitives": [{"handle": "P1"}, {"handle": "P2"}]},
        {"id": "W-EAST", "primitives": [{"handle": "P3"}, {"handle": "P4"}]},
    ]
    comp_file = deps_dir / "plan_wall_network_completion.json"
    comp_file.write_text(
        json.dumps({
            "source_sha256": dxf_sha,
            "all_completed_walls": walls_base,
            "preserved_opening_gaps": [
                {
                    "id": "LEGACY-GAP-A",
                    "gap_status": "PROVISIONAL_GAP",
                    "associated_opening_id": "WIN-LEGACY-01",
                    "gap_width_mm": 1200.0,
                    "host_wall_assembly_id": "W-WEST",
                    "verified_flank_wall_ids": ["W-WEST"],
                },
                {
                    "id": "LEGACY-GAP-B",
                    "gap_status": "PROVISIONAL_GAP",
                    "associated_opening_id": "WIN-LEGACY-02",
                    "gap_width_mm": 1200.0,
                    "host_wall_assembly_id": "W-EAST",
                    "verified_flank_wall_ids": ["W-EAST"],
                },
            ],
        }),
        encoding="utf-8",
    )
    comp_sha = compute_sha256_upper(comp_file)

    oc_file = deps_dir / "plan_opening_clusters.json"
    oc_file.write_text(
        json.dumps({
            "source_sha256": dxf_sha,
            "door_openings": [],
            "window_openings": [
                {"id": "WIN-TEST-01", "opening_type": "WINDOW", "primitives": [{"handle": "H1"}, {"handle": "H2"}]},
                {"id": "WIN-LEGACY-01", "opening_type": "WINDOW", "primitives": [{"handle": "H3"}]},
            ],
        }),
        encoding="utf-8",
    )
    oc_sha = compute_sha256_upper(oc_file)

    assoc_file = deps_dir / "plan_opening_wall_associations.json"
    assoc_file.write_text(
        json.dumps({
            "source_sha256": dxf_sha,
            "total_openings_evaluated": 2,
            "status_counts": {"PROVISIONAL_HOST": 1, "REJECTED_GEOMETRIC_MISMATCH": 1},
            "associations": [
                {"opening_id": "WIN-TEST-01", "opening_type": "WINDOW", "association_status": "REJECTED_GEOMETRIC_MISMATCH", "host_wall_id": None},
                {"opening_id": "WIN-LEGACY-01", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W-WEST"},
            ],
        }),
        encoding="utf-8",
    )
    assoc_sha = compute_sha256_upper(assoc_file)

    vjs_sc = [
        {
            "node_id": "VJ-1",
            "junction_type": "CORNER_L",
            "participating_wall_ids": ["W-WEST", "W-EAST"],
            "attachment_records": [
                {"wall_id": "W-WEST", "attachment_role": "START_ENDPOINT"},
                {"wall_id": "W-EAST", "attachment_role": "END_ENDPOINT"},
            ],
        }
    ]
    sc_file = deps_dir / "plan_shadow_comparison.json"
    sc_file.write_text(
        json.dumps({
            "label": "primary",
            "input_sha256_verified": {
                "deps/plan.dxf": dxf_sha,
                "deps/plan_wall_network_completion.json": comp_sha,
                "deps/plan_opening_clusters.json": oc_sha,
                "deps/plan_opening_wall_associations.json": assoc_sha,
            },
            "candidate_shadow_summary": {"walls_count": 2},
            "pre_completion_association_baseline": {"status_counts": {"PROVISIONAL_HOST": 1, "REJECTED_GEOMETRIC_MISMATCH": 1}},
            "non_circular_opening_association_status_counts": {"PROVISIONAL_HOST": 2},
            "retained_provisional_gap_ids": ["LEGACY-GAP-A", "LEGACY-GAP-B"],
            "accepted_host_walls_r2": [],
            "accepted_interior_walls_r3": [],
            "post_repair_virtual_junctions": vjs_sc,
            "remaining_unresolved_virtual_endpoints": [
                {"wall_id": "W-WEST", "endpoint_role": "END"},
                {"wall_id": "W-EAST", "endpoint_role": "START"},
            ],
        }),
        encoding="utf-8",
    )
    sc_sha = compute_sha256_upper(sc_file)

    two_flank_rec = {
        "opening_id": "WIN-TEST-01",
        "opening_type": "WINDOW",
        "opening_primitive_handles": ["H1", "H2"],
        "aperture_width_mm": 1200.0,
        "existing_post_completion_association_status": "PROVISIONAL_HOST",
        "existing_post_completion_host_wall_id": "W-EAST",
        "shadow_evidence_unique_host_wall_id": None,
        "shadow_evidence_status": "VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW",
        "rejection_reason": None,
        "creates_wall": False,
        "creates_graph_edge": False,
        "implies_wall_continuity_through_aperture": False,
        "association_record_mutated": False,
        "side_specific_evidence": {
            "aperture_endpoints": [[1200.0, 0.0], [2400.0, 0.0]],
            "max_interior_overlap_mm": 4.0,
            "reversal_direction_invariant": True,
            "disjoint_primitive_ownership": True,
            "before_flank": {
                "wall_id": "W-WEST",
                "primitive_handles": ["P1", "P2"],
                "projected_interval_mm": [-1000.0, 0.0],
                "distance_to_jamb_mm": 0.0,
                "normal_offset_mm": 0.0,
                "angular_difference_deg": 0.0,
                "jamb_end_caps": [{"handle": "CAP1", "length_mm": 120.0, "distance_to_jamb_mm": 0.0}],
            },
            "after_flank": {
                "wall_id": "W-EAST",
                "primitive_handles": ["P3", "P4"],
                "projected_interval_mm": [1196.0, 2200.0],
                "distance_to_jamb_mm": 4.0,
                "normal_offset_mm": 0.0,
                "angular_difference_deg": 0.0,
                "jamb_end_caps": [{"handle": "CAP2", "length_mm": 120.0, "distance_to_jamb_mm": 4.0}],
            },
        },
        "association_score_context": {"winning_candidate_id": "W-EAST", "score_margin": 0.001},
    }

    phys_rows = [
        {
            "wall_id": "W-WEST",
            "endpoint_role": "START",
            "physical_status": "UNRESOLVED_ENDPOINT",
            "virtual_attached": True,
            "virtual_node_id": "VJ-1",
            "virtual_junction_type": "CORNER_L",
            "unattached_marker": None,
            "unattached_disposition": None,
        },
        {
            "wall_id": "W-WEST",
            "endpoint_role": "END",
            "physical_status": "UNRESOLVED_ENDPOINT",
            "virtual_attached": False,
            "virtual_node_id": None,
            "virtual_junction_type": None,
            "unattached_marker": "M1",
            "unattached_disposition": "protected opening boundary",
        },
        {
            "wall_id": "W-EAST",
            "endpoint_role": "START",
            "physical_status": "UNRESOLVED_ENDPOINT",
            "virtual_attached": False,
            "virtual_node_id": None,
            "virtual_junction_type": None,
            "unattached_marker": "M2",
            "unattached_disposition": "unresolved evidence",
        },
        {
            "wall_id": "W-EAST",
            "endpoint_role": "END",
            "physical_status": "UNRESOLVED_ENDPOINT",
            "virtual_attached": True,
            "virtual_node_id": "VJ-1",
            "virtual_junction_type": "CORNER_L",
            "unattached_marker": None,
            "unattached_disposition": None,
        },
    ]

    contract = {
        "contract_metadata": {
            "evaluation_type": "SYNTHETIC_CONTRACT_TEST",
            "shadow_mode": True,
            "production_readiness_gate": "REVIEW_REQUIRED",
        },
        "input_and_frozen_integrity": {
            "deps/plan.dxf": dxf_sha,
            "deps/plan_wall_network_completion.json": comp_sha,
            "deps/plan_opening_clusters.json": oc_sha,
            "deps/plan_opening_wall_associations.json": assoc_sha,
            "deps/plan_shadow_comparison.json": sc_sha,
        },
        "invariance_guarantees": {
            "cutoff_600mm_widened": False,
            "immutable_28_baseline_preserved": {"PROVISIONAL_HOST": 1, "REJECTED_GEOMETRIC_MISMATCH": 1},
            "post_completion_association_counts_unchanged": {"PROVISIONAL_HOST": 2},
            "preserved_provisional_gaps_unchanged": ["LEGACY-GAP-A", "LEGACY-GAP-B"],
        },
        "two_flank_shadow_contract": {
            "unscoped_full_drawing_sweep": {
                "contract_mode": "DOWNSTREAM_SHADOW_EVIDENCE_ONLY",
                "creates_wall": False,
                "creates_graph_edge": False,
                "implies_wall_continuity_through_aperture": False,
                "association_records_mutated": False,
                "tolerances": {"aperture_interior_overlap_tolerance_mm": 5.0},
                "summary": {"admitted_count": 1, "admitted_ids": ["WIN-TEST-01"]},
                "admitted_records": [two_flank_rec],
                "rejected_records": [],
            }
        },
        "downstream_input_inventory": {
            "inventory_metadata": {
                "evidence_tier_separation_enforced": True,
                "downstream_readiness_gate": "REVIEW_REQUIRED",
                "promoted_to_physical_attachment": False,
            },
            "reconciliation_totals": {
                "walls_count": 2,
                "physical_total_endpoints": 4,
                "physical_attached_count": 0,
                "physical_unresolved_count": 4,
                "virtual_attached_endpoints_count": 2,
                "virtual_segment_interior_contacts_count": 0,
                "virtual_junctions_count": 1,
                "virtual_corners_count": 1,
                "virtual_t_junctions_count": 0,
                "virtual_connected_components_count": 1,
                "virtual_isolated_components_count": 0,
                "unattached_endpoints_count": 2,
                "expected_unattached_count": 1,
                "expected_protected_opening_boundaries_count": 1,
                "expected_intentional_ends_count": 0,
                "residual_uncertainties_count": 1,
            },
            "physical_connections": {
                "attached_count": 0,
                "unresolved_count": 4,
                "all_70_physical_endpoints": phys_rows,
            },
            "virtual_junction_evidence": {
                "junctions": [
                    {
                        "node_id": "VJ-1",
                        "junction_type": "CORNER_L",
                        "participating_wall_ids": ["W-WEST", "W-EAST"],
                        "evidence_tier": "LABELED_SHADOW_VIRTUAL_ONLY",
                        "promoted_to_physical_attachment": False,
                    }
                ],
                "components": [
                    {
                        "component_index": 1,
                        "wall_count": 2,
                        "wall_ids": ["W-WEST", "W-EAST"],
                        "virtual_junction_ids": ["VJ-1"],
                        "is_isolated_wall": False,
                    }
                ],
            },
            "expected_ends": {
                "records": [
                    {"wall_id": "W-WEST", "endpoint_role": "END", "primary_disposition": "protected opening boundary"}
                ]
            },
            "unresolved_defects_and_uncertainties": {
                "records": [
                    {"wall_id": "W-EAST", "endpoint_role": "START", "primary_disposition": "unresolved evidence"}
                ]
            },
        },
        "policy_and_readiness_assessment": {
            "remains_review_required": ["Host policy remains unresolved"],
            "authority_needed_to_advance": "Explicit approval",
        },
    }
    contract_dir = tmp_path / "contract_dir"
    contract_dir.mkdir(parents=True, exist_ok=True)
    contract_path = contract_dir / "verification.json"
    contract_path.write_text(json.dumps(contract, indent=2), encoding="utf-8")
    return contract, contract_path, {"dxf": dxf_file, "comp": comp_file, "oc": oc_file, "assoc": assoc_file, "sc": sc_file}


def test_export_downstream_evidence_package_valid_and_cli(tmp_path: Path):
    _, contract_path, _ = _write_synthetic_contract(tmp_path)
    csha = compute_sha256_upper(contract_path)
    out_dir = tmp_path / "export_out"

    rc = run_cli([
        "export-downstream-evidence",
        "--contract-json",
        str(contract_path),
        "--expected-contract-sha256",
        csha,
        "--output-dir",
        str(out_dir),
        "--base-dir",
        str(tmp_path),
    ])
    assert rc == 0

    pkg = json.loads((out_dir / "downstream_evidence_package.json").read_text(encoding="utf-8"))
    man = json.loads((out_dir / "verification_manifest.json").read_text(encoding="utf-8"))
    assert pkg["package_metadata"]["production_readiness_gate"] == "REVIEW_REQUIRED"
    assert len(pkg["opening_baseline_and_legacy_gaps_preserved"]["immutable_opening_baseline_records"]) == 2
    assert len(pkg["opening_baseline_and_legacy_gaps_preserved"]["preserved_provisional_gap_records"]) == 2
    assert pkg["verified_two_flank_opening_evidence"]["records"][0]["evidence_unique_host_wall_id"] is None
    assert man["outputs"]["downstream_evidence_package.json"]["sha256"] == compute_sha256_upper(out_dir / "downstream_evidence_package.json")


def test_export_requires_mandatory_valid_digest_and_cli_flag(tmp_path: Path):
    _, contract_path, _ = _write_synthetic_contract(tmp_path)

    # CLI without --expected-contract-sha256 must fail argument parsing (SystemExit code 2)
    with pytest.raises(SystemExit):
        run_cli(["export-downstream-evidence", "--contract-json", str(contract_path), "--output-dir", str(tmp_path / "o1")])

    # API with missing/malformed digest must raise
    with pytest.raises(DownstreamEvidenceReportError, match="64-hex SHA-256"):
        export_downstream_evidence_package(contract_path, tmp_path / "o2", expected_contract_sha256="", base_dir=tmp_path)


def test_export_fails_closed_on_missing_or_stale_bindings_and_self_authored_minimal(tmp_path: Path):
    contract, contract_path, files = _write_synthetic_contract(tmp_path)
    csha = compute_sha256_upper(contract_path)

    with pytest.raises(DownstreamEvidenceReportError, match="SHA-256 mismatch"):
        export_downstream_evidence_package(contract_path, tmp_path / "out1", expected_contract_sha256="0" * 64, base_dir=tmp_path)

    # Removing required baseline association binding fails closed even with self-computed SHA
    stripped = copy.deepcopy(contract)
    stripped["input_and_frozen_integrity"].pop("deps/plan_opening_wall_associations.json")
    stripped_path = tmp_path / "stripped.json"
    stripped_path.write_text(json.dumps(stripped), encoding="utf-8")
    with pytest.raises(DownstreamEvidenceReportError, match="missing from contract"):
        export_downstream_evidence_package(stripped_path, tmp_path / "out_s", expected_contract_sha256=compute_sha256_upper(stripped_path), base_dir=tmp_path)

    # Tamper bound associations JSON
    files["assoc"].write_text('{"bad": true}', encoding="utf-8")
    with pytest.raises(DownstreamEvidenceReportError, match="SHA-256 mismatch"):
        export_downstream_evidence_package(contract_path, tmp_path / "out3", expected_contract_sha256=csha, base_dir=tmp_path)

    # Missing bound file
    files["assoc"].unlink()
    with pytest.raises(DownstreamEvidenceReportError, match="not found"):
        export_downstream_evidence_package(contract_path, tmp_path / "out4", expected_contract_sha256=csha, base_dir=tmp_path)


def test_export_fails_closed_on_graph_topology_and_wall_endpoint_contradictions(tmp_path: Path):
    contract, contract_path, _ = _write_synthetic_contract(tmp_path)

    def _run_mut(mutator, name: str):
        bad = copy.deepcopy(contract)
        mutator(bad)
        bp = tmp_path / f"bad_{name}.json"
        bp.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(DownstreamEvidenceReportError):
            export_downstream_evidence_package(bp, tmp_path / f"out_{name}", expected_contract_sha256=compute_sha256_upper(bp), base_dir=tmp_path)

    # Duplicate START on same wall instead of START + END
    _run_mut(lambda d: d["downstream_input_inventory"]["physical_connections"]["all_70_physical_endpoints"][1].__setitem__("endpoint_role", "START"), "dup_start")
    # Unknown participating wall in virtual junction
    _run_mut(lambda d: d["downstream_input_inventory"]["virtual_junction_evidence"]["junctions"][0].__setitem__("participating_wall_ids", ["W-WEST", "W-UNKNOWN"]), "unknown_vj_wall")
    # Wrong component partitioning (splitting a connected 2-wall graph into 2 isolated components)
    def _split_comp(d):
        d["downstream_input_inventory"]["reconciliation_totals"]["virtual_connected_components_count"] = 2
        d["downstream_input_inventory"]["virtual_junction_evidence"]["components"] = [
            {"component_index": 1, "wall_count": 1, "wall_ids": ["W-WEST"], "is_isolated_wall": True},
            {"component_index": 2, "wall_count": 1, "wall_ids": ["W-EAST"], "is_isolated_wall": True},
        ]
    _run_mut(_split_comp, "wrong_comps")
    # Wrong node_id on attached physical endpoint vs VJ attachment
    _run_mut(lambda d: d["downstream_input_inventory"]["physical_connections"]["all_70_physical_endpoints"][0].__setitem__("virtual_node_id", "VJ-WRONG"), "wrong_vj_id")
    # Non-null evidence unique host
    _run_mut(lambda d: d["two_flank_shadow_contract"]["unscoped_full_drawing_sweep"]["admitted_records"][0].__setitem__("shadow_evidence_unique_host_wall_id", "W-EAST"), "non_null_host")
    # Promoted VJ
    _run_mut(lambda d: d["downstream_input_inventory"]["virtual_junction_evidence"]["junctions"][0].__setitem__("promoted_to_physical_attachment", True), "promoted_vj")


def test_export_atomic_reservation_refuses_existing_and_concurrent_writes(tmp_path: Path):
    _, contract_path, files = _write_synthetic_contract(tmp_path)
    csha = compute_sha256_upper(contract_path)

    # Aliasing bound folder rejected
    with pytest.raises(DownstreamEvidenceReportError, match="aliasing"):
        export_downstream_evidence_package(contract_path, contract_path.parent, expected_contract_sha256=csha, base_dir=tmp_path)
    with pytest.raises(DownstreamEvidenceReportError, match="aliasing"):
        export_downstream_evidence_package(contract_path, files["comp"].parent, expected_contract_sha256=csha, base_dir=tmp_path)

    # Pre-existing empty destination dir refused cleanly
    existing = tmp_path / "already_here"
    existing.mkdir()
    with pytest.raises(DownstreamEvidenceReportError, match="existing destination directory"):
        export_downstream_evidence_package(contract_path, existing, expected_contract_sha256=csha, base_dir=tmp_path)

    # First export succeeds; retry leaves original package untouched byte-for-byte
    out_ok = tmp_path / "safe_out"
    res = export_downstream_evidence_package(contract_path, out_ok, expected_contract_sha256=csha, base_dir=tmp_path)
    pkg_sha_before = compute_sha256_upper(res["downstream_evidence_package"])
    with pytest.raises(DownstreamEvidenceReportError, match="existing destination directory"):
        export_downstream_evidence_package(contract_path, out_ok, expected_contract_sha256=csha, base_dir=tmp_path)
    assert compute_sha256_upper(res["downstream_evidence_package"]) == pkg_sha_before

    # Concurrent export to same new destination: strictly one succeeds, one fails cleanly
    race_dir = tmp_path / "race_out"
    results = []
    errors = []

    def _worker():
        try:
            results.append(export_downstream_evidence_package(contract_path, race_dir, expected_contract_sha256=csha, base_dir=tmp_path))
        except DownstreamEvidenceReportError as exc:
            errors.append(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_worker)
        f2 = pool.submit(_worker)
        f1.result()
        f2.result()

    assert len(results) == 1
    assert len(errors) == 1
    assert (race_dir / "verification_manifest.json").exists()
