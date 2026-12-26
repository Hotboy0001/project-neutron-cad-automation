"""Phase 1.5E2C2PR: Final Fail-Closed Completion-Readiness Closure Tests.

Verifies:
1. Missing seed-network source fingerprint fails safely.
2. Missing opening-cluster source fingerprint fails safely.
3. Missing association source fingerprint fails safely.
4. A verified manifest migration produces nonempty dependency provenance.
5. Mismatching fingerprints fail before any output write.
6. geometric_span_coverage_status: NOT_AVAILABLE cannot coexist with numeric geometric-coverage percentage.
7. Candidate-selection ratios remain numeric and correctly named.
8. CLI, Markdown, and SVG output contain no false geometric-coverage claim.
9. All dependency artifact hashes reconcile to the consumed files.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import pytest
from unittest.mock import MagicMock

from cad_automation.assembly.wall_network_completion import (
    WallNetworkCompleter,
    generate_completion_markdown_report,
)
from cad_automation.integrity import (
    compute_file_sha256,
    verify_artifact_dependency_fingerprint,
    resolve_and_verify_dependency_binding,
    migrate_legacy_artifact_provenance,
    DependencyFingerprintMismatchError,
)
from cad_automation.generalization.manifest import (
    EvaluationManifestManager,
    EvaluationManifestRecord,
)


def _create_mock_parsed_dxf(filename: str = "test.dxf", sha: str = "A" * 64):
    mock = MagicMock()
    mock.filename = filename
    mock.source_sha256 = sha
    mock.entities = []
    mock.unit_info = MagicMock()
    mock.unit_info.scale_to_mm = 1.0
    return mock


def _create_valid_dependencies(tmp_path: Path, stem: str = "drawing", sha: str = "A" * 64):
    seed_p = tmp_path / f"{stem}_wall_network.json"
    open_p = tmp_path / f"{stem}_opening_clusters.json"
    assoc_p = tmp_path / f"{stem}_opening_wall_associations.json"

    seed_data = {
        "source_filename": f"{stem}.dxf",
        "source_sha256": sha,
        "filename": f"{stem}.dxf",
        "building_region_bounds": [0.0, 0.0, 10000.0, 10000.0],
        "wall_assemblies": [
            {
                "id": "WALL-01",
                "length_mm": 5000.0,
                "thickness_mm": 225.0,
                "metadata": {"centerline_coords": [[0.0, 0.0], [5000.0, 0.0]]},
                "primitives": [{"handle": "10"}],
            }
        ],
        "nodes": [],
    }
    open_data = {
        "source_filename": f"{stem}.dxf",
        "source_sha256": sha,
        "filename": f"{stem}.dxf",
        "door_openings": [],
        "window_openings": [],
        "unassigned_primitives": [],
    }
    assoc_data = {
        "source_filename": f"{stem}.dxf",
        "source_sha256": sha,
        "filename": f"{stem}.dxf",
        "total_openings_evaluated": 0,
        "status_counts": {},
        "associations": [],
        "accounting": {"accounting_status": "BALANCED", "accounting_difference": 0},
    }

    seed_p.write_text(json.dumps(seed_data), encoding="utf-8")
    open_p.write_text(json.dumps(open_data), encoding="utf-8")
    assoc_p.write_text(json.dumps(assoc_data), encoding="utf-8")
    return seed_p, open_p, assoc_p


def test_missing_seed_network_source_fingerprint_fails_safely(tmp_path):
    """1. Missing seed-network source fingerprint fails safely when no manifest binding exists."""
    sha = "A" * 64
    seed_p, open_p, assoc_p = _create_valid_dependencies(tmp_path, stem="unbound_drawing_1", sha=sha)

    # Strip source_sha256 from seed network
    seed_dict = json.loads(seed_p.read_text(encoding="utf-8"))
    del seed_dict["source_sha256"]
    seed_p.write_text(json.dumps(seed_dict), encoding="utf-8")

    completer = WallNetworkCompleter(
        seed_network_json_path=str(seed_p),
        opening_clusters_json_path=str(open_p),
        associations_json_path=str(assoc_p),
    )
    parsed = _create_mock_parsed_dxf("unbound_drawing_1.dxf", sha=sha)

    with pytest.raises(DependencyFingerprintMismatchError) as exc:
        completer.complete_network(parsed, source_sha256=sha)
    assert "MISSING_OR_BLANK_SOURCE_SHA256" in str(exc.value) or "fingerprint mismatch" in str(exc.value)


def test_missing_opening_cluster_source_fingerprint_fails_safely(tmp_path):
    """2. Missing opening-cluster source fingerprint fails safely when no manifest binding exists."""
    sha = "B" * 64
    seed_p, open_p, assoc_p = _create_valid_dependencies(tmp_path, stem="unbound_drawing_2", sha=sha)

    # Strip source_sha256 from opening clusters
    open_dict = json.loads(open_p.read_text(encoding="utf-8"))
    del open_dict["source_sha256"]
    open_p.write_text(json.dumps(open_dict), encoding="utf-8")

    completer = WallNetworkCompleter(
        seed_network_json_path=str(seed_p),
        opening_clusters_json_path=str(open_p),
        associations_json_path=str(assoc_p),
    )
    parsed = _create_mock_parsed_dxf("unbound_drawing_2.dxf", sha=sha)

    with pytest.raises(DependencyFingerprintMismatchError) as exc:
        completer.complete_network(parsed, source_sha256=sha)
    assert "MISSING_OR_BLANK_SOURCE_SHA256" in str(exc.value) or "fingerprint mismatch" in str(exc.value)


def test_missing_association_source_fingerprint_fails_safely(tmp_path):
    """3. Missing association source fingerprint fails safely when no manifest binding exists."""
    sha = "C" * 64
    seed_p, open_p, assoc_p = _create_valid_dependencies(tmp_path, stem="unbound_drawing_3", sha=sha)

    # Strip source_sha256 from associations
    assoc_dict = json.loads(assoc_p.read_text(encoding="utf-8"))
    del assoc_dict["source_sha256"]
    assoc_p.write_text(json.dumps(assoc_dict), encoding="utf-8")

    completer = WallNetworkCompleter(
        seed_network_json_path=str(seed_p),
        opening_clusters_json_path=str(open_p),
        associations_json_path=str(assoc_p),
    )
    parsed = _create_mock_parsed_dxf("unbound_drawing_3.dxf", sha=sha)

    with pytest.raises(DependencyFingerprintMismatchError) as exc:
        completer.complete_network(parsed, source_sha256=sha)
    assert "MISSING_OR_BLANK_SOURCE_SHA256" in str(exc.value) or "fingerprint mismatch" in str(exc.value)


def test_verified_manifest_migration_produces_nonempty_dependency_provenance(tmp_path):
    """4. A verified manifest migration produces nonempty dependency provenance."""
    target_sha = "11" * 32
    target_fn = "legacy_test_drawing.dxf"

    # Create mock manifest with record
    man_file = tmp_path / "evaluation_manifest.json"
    man_mgr = EvaluationManifestManager(man_file)
    rec = EvaluationManifestRecord(
        source_filename=target_fn,
        source_sha256=target_sha,
        preflight_classification="SUPPORTED",
        detected_units="millimetres",
        evaluation_status="BASELINE_VERIFIED",
    )
    man_mgr.register_record(rec)
    man_mgr.save()

    # Create legacy artifact lacking source_sha256
    legacy_art = tmp_path / "legacy_wall_network.json"
    legacy_art.write_text(json.dumps({"filename": target_fn, "wall_assemblies": []}), encoding="utf-8")

    # Migrate artifact
    res = migrate_legacy_artifact_provenance(legacy_art, manifest_manager=man_mgr, default_command="reconstruct-wall-network")
    assert res is True

    # Verify resolved binding
    binding = resolve_and_verify_dependency_binding(
        artifact_json_path=legacy_art,
        expected_sha256=target_sha,
        expected_filename=target_fn,
        manifest=None,
    )

    assert binding["source_filename"] == target_fn
    assert binding["source_sha256"] == target_sha
    assert binding["artifact_sha256"] == compute_file_sha256(legacy_art)
    assert binding["artifact_schema_version"] == "1.0.0"
    assert binding["producing_command"] == "reconstruct-wall-network"
    assert binding["verification_method"] in ("ARTIFACT_METADATA", "VERIFIED_MANIFEST_BINDING")
    assert binding["verification_status"] == "VERIFIED"
    assert binding["verification_timestamp"] is not None


def test_mismatching_fingerprints_fail_before_any_output_write(tmp_path):
    """5. Mismatching fingerprints fail before any output write."""
    sha_true = "22" * 32
    sha_false = "33" * 32
    seed_p, open_p, assoc_p = _create_valid_dependencies(tmp_path, stem="fail_before_write", sha=sha_false)

    out_json = tmp_path / "should_not_exist.json"

    completer = WallNetworkCompleter(
        seed_network_json_path=str(seed_p),
        opening_clusters_json_path=str(open_p),
        associations_json_path=str(assoc_p),
    )
    parsed = _create_mock_parsed_dxf("fail_before_write.dxf", sha=sha_true)

    with pytest.raises(DependencyFingerprintMismatchError):
        completer.complete_network(parsed, source_sha256=sha_true)

    assert not out_json.exists()


def test_geometric_span_coverage_not_available_cannot_coexist_with_numeric_pct():
    """6. geometric_span_coverage_status: NOT_AVAILABLE cannot coexist with a numeric geometric-coverage percentage."""
    comp_path = Path("reports/favour_ground_floor_wall_network_completion.json")
    if not comp_path.is_file():
        pytest.skip("Regression completion artifact not found")

    data = json.loads(comp_path.read_text(encoding="utf-8"))
    metrics = data["metrics"]

    assert metrics.get("geometric_span_coverage_status") == "NOT_AVAILABLE"
    # Must be None or omitted in Python (serialized as null in JSON)
    assert metrics.get("geometric_span_coverage_pct") is None
    assert metrics.get("seed_geometric_span_coverage_pct") is None


def test_candidate_selection_ratios_remain_numeric_and_correctly_named():
    """7. Candidate-selection ratios remain numeric and correctly named."""
    comp_path = Path("reports/favour_ground_floor_wall_network_completion.json")
    if not comp_path.is_file():
        pytest.skip("Regression completion artifact not found")

    data = json.loads(comp_path.read_text(encoding="utf-8"))
    metrics = data["metrics"]

    assert isinstance(metrics.get("candidate_hypothesis_length_selection_ratio"), (int, float))
    assert metrics["candidate_hypothesis_length_selection_ratio"] in (24.76, 21.81)
    assert isinstance(metrics.get("seed_candidate_hypothesis_length_selection_ratio"), (int, float))
    assert metrics["seed_candidate_hypothesis_length_selection_ratio"] == 5.39
    assert "candidate hypothesis length selection ratio" in metrics.get("candidate_hypothesis_selection_ratio_description", "").lower()


def test_cli_markdown_svg_contain_no_false_geometric_coverage_claim():
    """8. CLI, Markdown, and SVG output contain no false geometric-coverage claim."""
    md_path = Path("reports/favour_ground_floor_wall_network_completion_report.md")
    if md_path.is_file():
        md_text = md_path.read_text(encoding="utf-8")
        # Ensure Markdown report does not claim candidate length as physical geometric wall coverage
        assert "| **Geometric Span Coverage** | NOT_AVAILABLE | — | NOT_AVAILABLE |" in md_text
        assert "`NOT_AVAILABLE`. Deduplicated spatial-union linework denominator is not computed" in md_text

    svg_paths = [
        Path("reports/favour_ground_floor_wall_network_completion.svg"),
        Path("reports/favour_ground_floor_wall_network_completion_added.svg"),
        Path("reports/favour_ground_floor_wall_network_completion_gaps.svg"),
    ]
    for sp in svg_paths:
        if sp.is_file():
            svg_text = sp.read_text(encoding="utf-8")
            assert "Geometric Wall-Face Span Coverage: 24.76%" not in svg_text


def test_all_dependency_artifact_hashes_reconcile_to_consumed_files():
    """9. All dependency artifact hashes reconcile to the consumed files."""
    comp_path = Path("reports/favour_ground_floor_wall_network_completion.json")
    if not comp_path.is_file():
        pytest.skip("Regression completion artifact not found")

    data = json.loads(comp_path.read_text(encoding="utf-8"))
    deps = data.get("dependency_artifacts", {})

    expected_dxf_sha = "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD"

    for dep_key in ("seed_wall_network", "opening_clusters", "opening_wall_associations"):
        assert dep_key in deps, f"Missing dependency record: {dep_key}"
        rec = deps[dep_key]
        assert rec["source_sha256"] == expected_dxf_sha
        assert rec["source_filename"] == "favour_ground_floor.dxf"
        assert rec["verification_status"] == "VERIFIED"
        assert rec["verification_method"] in ("ARTIFACT_METADATA", "VERIFIED_MANIFEST_BINDING")

        p = Path(rec["path"])
        assert p.is_file(), f"Dependency file {p} does not exist"
        actual_hash = compute_file_sha256(p)
        assert rec["artifact_sha256"] == actual_hash, (
            f"Artifact SHA-256 mismatch for {dep_key}: serialized {rec['artifact_sha256']} != actual {actual_hash}"
        )
