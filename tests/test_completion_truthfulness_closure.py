"""Generic regression tests for completion truthfulness, baseline verbatim preservation, and fail-closed readiness (Phase 1.5E3D2R2).

Validates:
1. No hardcoded historical phase string ('Phase 1.5E2C2R3R1') in production audit/report AST string literals.
2. Dynamic phase_label propagation across all completion audit generators and markdown reports.
3. Verbatim pre_completion_association_baseline preservation (canonical hash, record count, fail-closed tamper detection).
4. Fail-closed downstream topology readiness distinguishing SHADOW_COMPLETION_GEOMETRY_PASSED from REVIEW_REQUIRED.
5. Qualified rejected_virtual_junction_aperture_conflict_hypotheses_count replacing ambiguous aperture_conflict_count.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
from pathlib import Path
import pytest

from cad_automation.assembly.completion_audits import (
    ArtifactConsistencyError,
    assert_atomic_artifact_consistency,
    audit_aggregate_synthesis_readiness,
    audit_topology_quality_readiness,
    audit_wall_network_completion_consistency,
    generate_all_completion_audits,
)
from cad_automation.assembly.wall_network_completion import (
    build_pre_completion_association_baseline,
    generate_completion_markdown_report,
)
from cad_automation.generalization.calibration import DrawingCalibration, ThicknessBand
from cad_automation.units import DrawingUnit, UnitInfo


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _make_calib(sha: str = "A" * 64) -> DrawingCalibration:
    band = ThicknessBand(
        band_id="120_PRIMARY",
        nominal_mm=120.0,
        min_mm=110.0,
        max_mm=130.0,
        support_count=20,
        interpretation="120mm Primary Wall Band",
        is_primary=True,
    )
    return DrawingCalibration(
        source_filename="synthetic_plan.dxf",
        source_sha256=sha,
        detected_unit="millimetres",
        scale_to_mm=1.0,
        unit_confidence="HIGH",
        thickness_bands=[band],
        primary_wall_band=band,
        is_thickness_resolved=True,
        default_wall_thickness_mm=120.0,
        calibration_status="CALIBRATED",
        tolerances={
            "junction_snap_tol_mm": 50.0,
            "endpoint_snap_tolerance_mm": 15.0,
            "virtual_junction_max_extension_mm": 120.0,
            "candidate_junction_evidence_tol_mm": 200.0,
        },
    )


def test_no_hardcoded_historical_phase_in_production_generators():
    """Verify src/cad_automation contains zero AST string literals pinning the obsolete Phase 1.5E2C2R3R1 identity."""
    src_dir = Path(__file__).resolve().parent.parent / "src" / "cad_automation"
    forbidden_tokens = ("Phase 1.5E2C2R3R1", "E2C2R3R1")
    violations: list[str] = []

    for py_file in src_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                for tok in forbidden_tokens:
                    if tok in node.value:
                        rel = py_file.relative_to(src_dir.parent.parent)
                        violations.append(f"{rel}:{node.lineno}: Found obsolete phase token '{tok}'")

    assert not violations, "Hardcoded historical phase literals found:\n" + "\n".join(violations)


def _create_synthetic_completion_fixture(tmp_path: Path):
    sha = "A" * 64
    seed_p = tmp_path / "syn_wall_network.json"
    op_p = tmp_path / "syn_opening_clusters.json"
    assoc_p = tmp_path / "syn_opening_wall_associations.json"

    seed_obj = {
        "source_filename": "synthetic_plan.dxf",
        "source_sha256": sha,
        "schema_version": "1.0",
        "producing_command": "reconstruct-wall-network",
        "wall_assemblies": [{"id": "WALL-S1"}],
    }
    op_obj = {
        "source_filename": "synthetic_plan.dxf",
        "source_sha256": sha,
        "schema_version": "1.0",
        "producing_command": "cluster-openings",
        "door_openings": [],
        "window_openings": [],
    }
    assocs = [
        {"opening_id": "DOOR-1", "association_status": "PROVISIONAL_HOST", "host_wall_id": "WALL-S1"},
        {"opening_id": "WIND-1", "association_status": "UNHOSTED_NETWORK_COVERAGE", "host_wall_id": None},
    ]
    assoc_obj = {
        "source_filename": "synthetic_plan.dxf",
        "source_sha256": sha,
        "schema_version": "1.0",
        "producing_command": "associate-openings",
        "status_counts": {"PROVISIONAL_HOST": 1, "UNHOSTED_NETWORK_COVERAGE": 1},
        "associations": assocs,
    }
    seed_p.write_text(json.dumps(seed_obj), encoding="utf-8")
    op_p.write_text(json.dumps(op_obj), encoding="utf-8")
    assoc_p.write_text(json.dumps(assoc_obj), encoding="utf-8")

    deps = {
        "seed_wall_network": {
            "path": str(seed_p),
            "source_filename": "synthetic_plan.dxf",
            "source_sha256": sha,
            "artifact_sha256": _sha256_bytes(seed_p.read_bytes()),
            "artifact_schema_version": "1.0",
            "producing_command": "reconstruct-wall-network",
            "verification_status": "VERIFIED",
        },
        "opening_clusters": {
            "path": str(op_p),
            "source_filename": "synthetic_plan.dxf",
            "source_sha256": sha,
            "artifact_sha256": _sha256_bytes(op_p.read_bytes()),
            "artifact_schema_version": "1.0",
            "producing_command": "cluster-openings",
            "verification_status": "VERIFIED",
        },
        "opening_wall_associations": {
            "path": str(assoc_p),
            "source_filename": "synthetic_plan.dxf",
            "source_sha256": sha,
            "artifact_sha256": _sha256_bytes(assoc_p.read_bytes()),
            "artifact_schema_version": "1.0",
            "producing_command": "associate-openings",
            "verification_status": "VERIFIED",
        },
    }

    w1 = {
        "id": "WALL-S1",
        "thickness_mm": 120.0,
        "length_mm": 2000.0,
        "wall_centerline_wkt": "LINESTRING (0 0, 2000 0)",
        "metadata": {"centerline_coords": [[0.0, 0.0], [2000.0, 0.0]]},
    }
    w2 = {
        "id": "WALL-N1",
        "thickness_mm": 120.0,
        "length_mm": 2000.0,
        "wall_centerline_wkt": "LINESTRING (5000 0, 7000 0)",
        "metadata": {"centerline_coords": [[5000.0, 0.0], [7000.0, 0.0]]},
    }
    walls = [w1, w2]
    pre_base = build_pre_completion_association_baseline(assoc_obj, str(assoc_p), deps["opening_wall_associations"])

    tqa = {
        "wall_count": 2,
        "physical_connected_components_count": 2,
        "virtual_connected_components_count": 2,
        "unresolved_endpoint_count": 4,
        "unresolved_endpoint_ratio": 1.0,
        "accepted_virtual_junctions_count": 0,
        "rejected_virtual_junctions_count": 10,
        "ambiguous_virtual_junctions_count": 0,
        "isolated_single_wall_components_count": 2,
        "rejected_virtual_junction_aperture_conflict_hypotheses_count": 5,
        "topology_readiness_status": "INCOMPLETE_UNRESOLVED_CONNECTIVITY",
        "readiness_rationale": "Disconnected components.",
    }

    comp_data = {
        "filename": "synthetic_plan.dxf",
        "source_filename": "synthetic_plan.dxf",
        "source_sha256": sha,
        "producing_command": "complete-wall-network",
        "immutable_seeds": [w1],
        "newly_accepted_walls": [w2],
        "all_completed_walls": walls,
        "physical_nodes": [
            {"node_id": f"PN-{i}", "coordinate": [0.0, 0.0], "attachment_records": []} for i in range(4)
        ],
        "virtual_junction_nodes": [],
        "confirmed_topology": {
            "nodes_count": 0,
            "edges_count": 0,
            "corners_count": 0,
            "t_junctions_count": 0,
            "cross_junctions_count": 0,
            "unresolved_endpoints_count": 4,
            "connected_components_count": 2,
        },
        "topology_quality_assessment": tqa,
        "preserved_opening_gaps": [],
        "all_proposals": [],
        "pre_completion_association_baseline": pre_base,
        "shadow_association_impact": {
            "original_status_counts": assoc_obj["status_counts"],
            "expanded_status_counts": assoc_obj["status_counts"],
            "deltas": {"PROVISIONAL_HOST": 0, "UNHOSTED_NETWORK_COVERAGE": 0},
        },
        "calibration_provenance": _make_calib(sha).to_provenance_dict(),
        "dependency_artifacts": deps,
        "metrics": {
            "original_seed_wall_count": 1,
            "original_seed_wall_length_mm": 2000.0,
            "total_newly_accepted_wall_count": 1,
            "newly_accepted_high_wall_count": 1,
            "provisional_wall_count": 0,
            "newly_accepted_high_wall_length_mm": 2000.0,
            "provisional_wall_length_mm": 0.0,
            "total_newly_accepted_wall_length_mm": 2000.0,
            "total_completed_wall_count": 2,
            "total_completed_wall_length_mm": 4000.0,
            "unique_seed_primitives": 2,
            "unique_newly_assigned_primitives": 2,
            "total_unique_wall_primitives": 4,
            "preserved_opening_gaps_count": 0,
            "valid_preserved_gaps_count": 0,
            "junction_snap_tol_mm": 50.0,
            "endpoint_snap_tolerance_mm": 15.0,
            "virtual_junction_max_extension_mm": 120.0,
            "candidate_junction_evidence_tol_mm": 200.0,
            "geometric_span_coverage_status": "NOT_AVAILABLE",
            "geometric_span_coverage_pct": None,
            "seed_geometric_span_coverage_pct": None,
            "wall_assembly_connected_components_count": 2,
            "wall_nodes_count": 0,
            "wall_edges_count": 0,
            "corners_count": 0,
            "t_junctions_count": 0,
            "cross_junctions_count": 0,
            "unresolved_endpoints_count": 4,
            "accepted_virtual_junctions_count": 0,
            "virtual_connected_components_count": 2,
            "topology_quality_assessment": tqa,
        },
    }

    class DummyDXF:
        filename = "synthetic_plan.dxf"
        source_sha256 = sha
        calibration = _make_calib(sha)
        unit_info = UnitInfo(DrawingUnit.MILLIMETERS, 1.0, 4, True)

    comp_path = tmp_path / "synthetic_plan_wall_network_completion.json"
    return comp_path, comp_data, DummyDXF(), assoc_obj, assoc_p, deps


def test_dynamic_phase_label_and_fail_closed_topology_review(tmp_path):
    """Verify dynamic phase labeling, fail-closed REVIEW_REQUIRED, and qualified hypothesis field across all audits."""
    comp_p, comp_data, dummy_dxf, _, _, _ = _create_synthetic_completion_fixture(tmp_path)
    comp_p.write_text(json.dumps(comp_data, indent=2), encoding="utf-8")

    out = generate_all_completion_audits(
        completion_data=comp_data,
        parsed_dxf=dummy_dxf,
        completion_json_path=str(comp_p),
        output_dir=str(tmp_path),
        phase_label="Phase Custom Evaluation Run",
    )

    for key in (
        "gap_bracketing_geometry_audit",
        "full_network_aperture_interference_audit",
        "wall_network_completion_consistency_audit",
        "virtual_junction_audit",
        "topology_quality_audit",
        "endpoint_incidence_audit",
        "aggregate_synthesis_readiness_audit",
    ):
        payload = json.loads(Path(out[key]).read_text(encoding="utf-8"))
        assert payload["audit_metadata"]["phase"] == "Phase Custom Evaluation Run"
        assert "Phase 1.5E2C2R3R1" not in json.dumps(payload)

    tq = json.loads(Path(out["topology_quality_audit"]).read_text(encoding="utf-8"))
    assert "aperture_conflict_count" not in tq["topology_quality_assessment"]
    assert tq["topology_quality_assessment"]["rejected_virtual_junction_aperture_conflict_hypotheses_count"] == 5
    assert tq["readiness_summary"]["readiness_for_downstream_synthesis"] is False
    assert tq["readiness_summary"]["status"] == "REVIEW_REQUIRED"
    assert tq["readiness_summary"]["shadow_completion_geometry_status"] == "SHADOW_COMPLETION_GEOMETRY_PASSED"

    agg = json.loads(Path(out["aggregate_synthesis_readiness_audit"]).read_text(encoding="utf-8"))
    assert agg["shadow_completion_geometry_status"] == "SHADOW_COMPLETION_GEOMETRY_PASSED"
    assert agg["overall_synthesis_ready"] is False
    assert agg["downstream_semantic_synthesis_ready"] is False
    assert agg["downstream_semantic_synthesis_status"] == "REVIEW_REQUIRED"
    assert agg["readiness_verdict"] == "REVIEW_REQUIRED"

    md = generate_completion_markdown_report(comp_data, phase_label="Phase Custom Evaluation Run")
    assert "Phase Custom Evaluation Run" in md
    assert "SHADOW_COMPLETION_GEOMETRY_PASSED" in md
    assert "REVIEW_REQUIRED" in md
    assert "hypothesis-pruning count" in md


def test_pre_completion_baseline_verbatim_equality_and_tamper_fail_closed(tmp_path):
    """Verify verbatim 1:1 association baseline integrity checks fail closed on mutation."""
    comp_p, comp_data, dummy_dxf, assoc_obj, assoc_p, deps = _create_synthetic_completion_fixture(tmp_path)
    pre_base = comp_data["pre_completion_association_baseline"]
    assert pre_base["record_count"] == 2
    assert len(pre_base["associations"]) == 2
    assert pre_base["status_counts"] == {"PROVISIONAL_HOST": 1, "UNHOSTED_NETWORK_COVERAGE": 1}

    # Valid run passes baseline verification
    consist_ok = audit_wall_network_completion_consistency(comp_data, dummy_dxf)
    assert consist_ok["pre_completion_baseline_audit"]["verified"] is True

    # Tampered association record triggers FAILED_INVARIANTS
    tampered = copy.deepcopy(comp_data)
    tampered["pre_completion_association_baseline"]["associations"][0]["association_status"] = "CONFIRMED_HOST"
    consist_bad = audit_wall_network_completion_consistency(tampered, dummy_dxf)
    assert consist_bad["pre_completion_baseline_audit"]["verified"] is False
    assert consist_bad["overall_evaluation_conclusion"]["status"] == "FAILED_INVARIANTS"
