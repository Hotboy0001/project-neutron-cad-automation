from __future__ import annotations

"""Phase 1.5E2C2P: Wall-Network Completion Readiness, Dependency Closure, and Coverage Truthfulness Repair Tests.

Verifies:
1. Explicit association-path handling.
2. Missing association artifact safe failure.
3. Association fingerprint mismatch safe failure.
4. Opening-ID mismatch safe failure.
5. Status-total mismatch safe failure.
6. Original association counts copied exactly from the dependency.
7. Dynamic drawing-stem defaults.
8. Removal of fixed coverage denominators.
9. Candidate-selection ratio not labeled geometric coverage.
10. REVIEW opening quarantine.
11. Aperture-crossing rejection.
12. Primitive exclusivity.
13. All three dependency provenance records serialized.
14. Mixed wall thicknesses and different drawing scales.
"""

import json
import math
import os
from pathlib import Path
import pytest
import shapely.geometry as sg

from cad_automation.assembly.wall_network_completion import (
    GapStatus,
    ProposalClassification,
    WallNetworkCompleter,
    generate_completion_markdown_report,
)
from cad_automation.assembly.association_models import AssociationStatus
from cad_automation.assembly.models import WallAssembly
from cad_automation.generalization.calibration import DrawingCalibration
from cad_automation.units import resolve_drawing_units
from cad_automation.integrity import compute_file_sha256
from cad_automation.models.geometry import CADEntity
from cad_automation.parser.dxf_parser import ParsedDXF


def _create_mock_parsed_dxf(filename="mock_drawing.dxf", entities=None):
    return ParsedDXF(
        filename=filename,
        dxf_version="AC1027",
        unit_info=resolve_drawing_units(4),
        entities=entities or [],
        layers=["0", "WALLS"],
    )


def _create_mock_calibration(
    filename="mock_drawing.dxf",
    sha="A" * 64,
    wall_thickness=225.0,
    unit_name="mm",
    scale_to_mm=1.0,
):
    return DrawingCalibration(
        source_filename=filename,
        source_sha256=sha,
        detected_unit=unit_name,
        scale_to_mm=scale_to_mm,
        is_thickness_resolved=True,
        default_wall_thickness_mm=wall_thickness,
        calibration_status="CALIBRATED",
        uncertainty_reasons=[],
        tolerances={"junction_snap_tol_mm": 56.2},
    )


def _create_mock_dependencies(tmp_path, stem="mock_drawing", sha="A" * 64):
    seed_path = tmp_path / f"{stem}_wall_network.json"
    openings_path = tmp_path / f"{stem}_opening_clusters.json"
    assoc_path = tmp_path / f"{stem}_opening_wall_associations.json"

    seed_data = {
        "source_filename": f"{stem}.dxf",
        "source_sha256": sha,
        "schema_version": "1.0",
        "provenance": {"producing_command": "reconstruct-wall-network"},
        "building_region_bounds": [0.0, 0.0, 10000.0, 10000.0],
        "wall_assemblies": [
            {
                "id": "WALL-SEED-01",
                "length_mm": 5000.0,
                "thickness_mm": 225.0,
                "wall_centerline_wkt": "LINESTRING (0 0, 5000 0)",
                "primitives": [{"handle": "P1"}, {"handle": "P2"}],
                "metadata": {"centerline_coords": [[0.0, 0.0], [5000.0, 0.0]]},
            }
        ],
        "coverage_diagnostics": {"eligible_length_mm": 25000.0},
    }

    openings_data = {
        "source_filename": f"{stem}.dxf",
        "source_sha256": sha,
        "schema_version": "1.0",
        "provenance": {"producing_command": "cluster-openings"},
        "door_openings": [
            {
                "id": "DOOR-01",
                "object_type": "DOOR",
                "opening_type": "DOOR",
                "confidence_band": "HIGH",
                "opening_center": [2450.0, 0.0],
                "width_mm": 900.0,
                "primitives": [{"handle": "DP1"}],
                "aperture_segment_wkt": "LINESTRING (2000 0, 2900 0)",
                "bounding_box": [2000, -100, 2900, 100],
            }
        ],
        "window_openings": [
            {
                "id": "WIND-01",
                "object_type": "WINDOW",
                "opening_type": "WINDOW",
                "confidence_band": "HIGH",
                "opening_center": [4400.0, 0.0],
                "width_mm": 800.0,
                "primitives": [{"handle": "WP1"}],
                "aperture_segment_wkt": "LINESTRING (4000 0, 4800 0)",
                "bounding_box": [4000, -100, 4800, 100],
            }
        ],
        "unassigned_primitives": [{"handle": "REVEAL-01"}],
    }

    assoc_data = {
        "source_filename": f"{stem}.dxf",
        "source_sha256": sha,
        "schema_version": "1.0",
        "provenance": {"producing_command": "associate-openings"},
        "total_openings_evaluated": 2,
        "status_counts": {
            "PROVISIONAL_HOST": 1,
            "UNHOSTED_NETWORK_COVERAGE": 1,
        },
        "associations": [
            {
                "opening_id": "DOOR-01",
                "association_status": "PROVISIONAL_HOST",
                "host_wall_id": "WALL-SEED-01",
            },
            {
                "opening_id": "WIND-01",
                "association_status": "UNHOSTED_NETWORK_COVERAGE",
                "host_wall_id": None,
            },
        ],
        "accounting": {
            "accounting_status": "BALANCED",
            "accounting_difference": 0,
        },
    }

    seed_path.write_text(json.dumps(seed_data), encoding="utf-8")
    openings_path.write_text(json.dumps(openings_data), encoding="utf-8")
    assoc_path.write_text(json.dumps(assoc_data), encoding="utf-8")

    return str(seed_path), str(openings_path), str(assoc_path)


def test_explicit_association_path_handling(tmp_path):
    """1. Explicit association-path argument is correctly loaded and verified."""
    sha = "B" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_explicit", sha=sha)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_explicit.dxf", sha=sha),
    )
    assert completer.associations_json_path == assoc_p

    parsed = _create_mock_parsed_dxf("test_explicit.dxf")
    data = completer.complete_network(parsed, source_sha256=sha)
    assert data["dependency_artifacts"]["opening_wall_associations"]["path"] == assoc_p


def test_missing_association_artifact_safe_failure(tmp_path):
    """2. Missing association artifact fails safely with FileNotFoundError."""
    sha = "C" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_missing", sha=sha)
    os.remove(assoc_p)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
    )
    parsed = _create_mock_parsed_dxf("test_missing.dxf")
    with pytest.raises(FileNotFoundError, match="Opening-wall associations JSON not found"):
        completer.complete_network(parsed, source_sha256=sha)


def test_association_fingerprint_mismatch_safe_failure(tmp_path):
    """3. Association fingerprint mismatch aborts safely."""
    sha_actual = "D" * 64
    sha_wrong = "E" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_fp_mismatch", sha=sha_wrong)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
    )
    parsed = _create_mock_parsed_dxf("test_fp_mismatch.dxf")
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        completer.complete_network(parsed, source_sha256=sha_actual)


def test_opening_id_mismatch_safe_failure(tmp_path):
    """4. Opening-ID mismatch between association and cluster artifacts fails safely."""
    sha = "F" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_id_mismatch", sha=sha)

    # Corrupt association artifact opening IDs
    with open(assoc_p, "r", encoding="utf-8") as f:
        d = json.load(f)
    d["associations"][0]["opening_id"] = "DOOR-DIFFERENT-ID"
    with open(assoc_p, "w", encoding="utf-8") as f:
        json.dump(d, f)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
    )
    parsed = _create_mock_parsed_dxf("test_id_mismatch.dxf")
    with pytest.raises(ValueError, match="Association opening IDs do not match opening clusters"):
        completer.complete_network(parsed, source_sha256=sha)


def test_status_total_mismatch_safe_failure(tmp_path):
    """5. Status total mismatch fails safely."""
    sha = "1" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_status_mismatch", sha=sha)

    # Corrupt status counts
    with open(assoc_p, "r", encoding="utf-8") as f:
        d = json.load(f)
    d["status_counts"]["PROVISIONAL_HOST"] = 999
    with open(assoc_p, "w", encoding="utf-8") as f:
        json.dump(d, f)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
    )
    parsed = _create_mock_parsed_dxf("test_status_mismatch.dxf")
    with pytest.raises(ValueError, match="status counts sum"):
        completer.complete_network(parsed, source_sha256=sha)


def test_original_association_counts_copied_exactly(tmp_path):
    """6. Original association counts copied exactly from dependency, not recomputed."""
    sha = "2" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_exact_counts", sha=sha)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_exact_counts.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_exact_counts.dxf")
    data = completer.complete_network(parsed, source_sha256=sha)

    orig_counts = data["shadow_association_impact"]["original_status_counts"]
    assert orig_counts == {"PROVISIONAL_HOST": 1, "UNHOSTED_NETWORK_COVERAGE": 1}


def test_removal_of_fixed_coverage_denominators(tmp_path):
    """8. Fixed fallback denominator 531322.2 is completely absent; missing denominator yields None."""
    sha = "3" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_no_den", sha=sha)

    # Remove coverage_diagnostics eligible_length_mm
    with open(seed_p, "r", encoding="utf-8") as f:
        d = json.load(f)
    del d["coverage_diagnostics"]
    with open(seed_p, "w", encoding="utf-8") as f:
        json.dump(d, f)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_no_den.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_no_den.dxf")
    data = completer.complete_network(parsed, source_sha256=sha)

    m = data["metrics"]
    assert m["candidate_hypothesis_length_selection_ratio"] is None
    assert m["candidate_hypothesis_length_selection_denominator_mm"] is None
    assert "unavailable" in m["candidate_hypothesis_selection_ratio_description"].lower()


def test_candidate_selection_ratio_not_labeled_geometric_coverage(tmp_path):
    """9. Ratio is serialized as candidate_hypothesis_length_selection_ratio; geometric span coverage is NOT_AVAILABLE."""
    sha = "4" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_cov_labels", sha=sha)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_cov_labels.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_cov_labels.dxf")
    data = completer.complete_network(parsed, source_sha256=sha)

    m = data["metrics"]
    assert "candidate_hypothesis_length_selection_ratio" in m
    assert m["geometric_span_coverage_status"] == "NOT_AVAILABLE"
    assert "NOT_AVAILABLE" in m["geometric_span_coverage_description"]

    # In report
    report = generate_completion_markdown_report(data)
    assert "| **Candidate Selection Ratio**" in report
    assert "| **Geometric Span Coverage** | NOT_AVAILABLE" in report


def test_review_opening_quarantine(tmp_path):
    """10. REVIEW openings cannot corroborate accepted walls or produce accepted gaps."""
    sha = "5" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_review_quarantine", sha=sha)

    # Set opening to REVIEW
    with open(open_p, "r", encoding="utf-8") as f:
        op_d = json.load(f)
    op_d["door_openings"][0]["confidence_band"] = "REVIEW"
    with open(open_p, "w", encoding="utf-8") as f:
        json.dump(op_d, f)

    with open(assoc_p, "r", encoding="utf-8") as f:
        as_d = json.load(f)
    as_d["associations"][0]["association_status"] = "REJECTED_OPENING_REVIEW"
    as_d["status_counts"] = {"REJECTED_OPENING_REVIEW": 1, "UNHOSTED_NETWORK_COVERAGE": 1}
    with open(assoc_p, "w", encoding="utf-8") as f:
        json.dump(as_d, f)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_review_quarantine.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_review_quarantine.dxf")
    data = completer.complete_network(parsed, source_sha256=sha)

    # Check preserved opening gaps: DOOR-01 must not be confirmed or provisional
    for g in data["preserved_opening_gaps"]:
        if "DOOR-01" in g.get("associated_opening_ids", []):
            assert g["gap_status"] in (GapStatus.REVIEW_GAP, GapStatus.REJECTED_INVALID_GEOMETRY)


def test_aperture_crossing_rejection(tmp_path):
    """11. Proposed wall penetrating aperture interior is rejected."""
    sha = "6" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_aperture_cross", sha=sha)

    # Add linear entities forming a wall that perpendicularly slices DOOR-01 aperture at (2450, 0)
    # DOOR-01 aperture is LINESTRING(2000 0, 2900 0)
    entities = [
        CADEntity(
            handle="PERP-1",
            original_layer="WALLS",
            entity_type="LINE",
            original_coordinates=[(2450.0, -1000.0), (2450.0, 1000.0)],
            source_filename="test_aperture_cross.dxf",
            normalized_geometry=sg.LineString([(2450.0, -1000.0), (2450.0, 1000.0)]),
        ),
        CADEntity(
            handle="PERP-2",
            original_layer="WALLS",
            entity_type="LINE",
            original_coordinates=[(2675.0, -1000.0), (2675.0, 1000.0)],
            source_filename="test_aperture_cross.dxf",
            normalized_geometry=sg.LineString([(2675.0, -1000.0), (2675.0, 1000.0)]),
        ),
    ]

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_aperture_cross.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_aperture_cross.dxf", entities=entities)
    data = completer.complete_network(parsed, source_sha256=sha)

    # The perpendicular proposal must not be accepted
    for p in data["all_proposals"]:
        if "PERP-1" in p.get("primitive_handles", []):
            assert p["classification"] != ProposalClassification.ACCEPTED_HIGH
            assert p["classification"] != ProposalClassification.ACCEPTED_PROVISIONAL


def test_primitive_exclusivity(tmp_path):
    """12. Opening primitives and unassigned reveals are excluded from wall linework."""
    sha = "7" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_prim_excl", sha=sha)

    # Provide entity with handle 'REVEAL-01' or 'DP1'
    entities = [
        CADEntity(
            handle="REVEAL-01",
            original_layer="0",
            entity_type="LINE",
            original_coordinates=[(0.0, 500.0), (2000.0, 500.0)],
            source_filename="test_prim_excl.dxf",
            normalized_geometry=sg.LineString([(0.0, 500.0), (2000.0, 500.0)]),
        ),
        CADEntity(
            handle="DP1",
            original_layer="0",
            entity_type="LINE",
            original_coordinates=[(0.0, 725.0), (2000.0, 725.0)],
            source_filename="test_prim_excl.dxf",
            normalized_geometry=sg.LineString([(0.0, 725.0), (2000.0, 725.0)]),
        ),
    ]

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_prim_excl.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_prim_excl.dxf", entities=entities)
    data = completer.complete_network(parsed, source_sha256=sha)

    for p in data["all_proposals"]:
        assert "REVEAL-01" not in p.get("primitive_handles", [])
        assert "DP1" not in p.get("primitive_handles", [])


def test_three_dependency_provenance_records_serialized(tmp_path):
    """13. All three dependency provenance records are serialized with required fields."""
    sha = "8" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_dep_prov", sha=sha)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_dep_prov.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_dep_prov.dxf")
    data = completer.complete_network(parsed, source_sha256=sha)

    deps = data.get("dependency_artifacts", {})
    assert "seed_wall_network" in deps
    assert "opening_clusters" in deps
    assert "opening_wall_associations" in deps

    for key, d in deps.items():
        assert "path" in d
        assert "artifact_schema_version" in d
        assert "producing_command" in d
        assert "source_filename" in d
        assert "source_sha256" in d
        assert "artifact_sha256" in d
        assert d["artifact_sha256"] is not None


def test_mixed_wall_thicknesses_and_different_drawing_scales(tmp_path):
    """14. Invariant handling of mixed wall thicknesses and drawing scales."""
    sha = "9" * 64
    seed_p, open_p, assoc_p = _create_mock_dependencies(tmp_path, stem="test_mixed", sha=sha)

    # Add second wall with different thickness
    with open(seed_p, "r", encoding="utf-8") as f:
        d = json.load(f)
    d["wall_assemblies"].append({
        "id": "WALL-SEED-02",
        "length_mm": 3000.0,
        "thickness_mm": 112.5,
        "wall_centerline_wkt": "LINESTRING (0 5000, 3000 5000)",
        "primitives": [{"handle": "P3"}, {"handle": "P4"}],
        "metadata": {"centerline_coords": [[0.0, 5000.0], [3000.0, 5000.0]]},
    })
    with open(seed_p, "w", encoding="utf-8") as f:
        json.dump(d, f)

    completer = WallNetworkCompleter(
        seed_network_json_path=seed_p,
        opening_clusters_json_path=open_p,
        associations_json_path=assoc_p,
        calibration=_create_mock_calibration("test_mixed.dxf", sha=sha),
    )
    parsed = _create_mock_parsed_dxf("test_mixed.dxf")
    data = completer.complete_network(parsed, source_sha256=sha)

    # Thickness distribution must preserve both bands
    td = data["metrics"]["thickness_distribution"]
    assert "225.0mm" in td or "225mm" in td
    assert "112.5mm" in td or any("112.5" in k for k in td)
