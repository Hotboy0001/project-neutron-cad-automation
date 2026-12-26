from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import ezdxf
import pytest
import shapely.geometry as sg

from cad_automation.cli import run_cli
from cad_automation.generalization.calibration import DrawingCalibration
from cad_automation.reporting.downstream_evidence_report import compute_sha256_upper
from cad_automation.reporting.two_flank_aperture_shadow import (
    TwoFlankApertureShadowError,
    evaluate_two_flank_aperture_evidence,
    export_two_flank_aperture_shadow_report,
    validate_two_flank_stage_separation,
)


def _make_calibration(thickness_mm: float = 120.0, scale_to_mm: float = 1.0, unit: str = "millimetres") -> DrawingCalibration:
    return DrawingCalibration.from_dict(
        {
            "calibration_status": "CALIBRATED",
            "is_thickness_resolved": True,
            "default_wall_thickness_mm": thickness_mm,
            "scale_to_mm": scale_to_mm,
            "detected_unit": unit,
            "source_sha256": "0" * 64,
            "tolerances": {"opening_wall_angle_tolerance_deg": 15.0, "min_opening_width_mm": 500.0},
        }
    )


def _line_ent(handle: str, p0: tuple[float, float], p1: tuple[float, float], layer: str = "0") -> SimpleNamespace:
    return SimpleNamespace(
        handle=handle,
        original_layer=layer,
        entity_type="LINE",
        normalized_geometry=sg.LineString([p0, p1]),
    )


def _make_wall(wid: str, p0: tuple[float, float], p1: tuple[float, float], handles: list[str], thick: float = 120.0) -> dict:
    return {
        "id": wid,
        "primitives": [{"handle": h} for h in handles],
        "source_layers": ["0"],
        "thickness_mm": thick,
        "wall_centerline_wkt": f"LINESTRING ({p0[0]} {p0[1]}, {p1[0]} {p1[1]})",
        "metadata": {"centerline_coords": [list(p0), list(p1)]},
    }


def _make_window(oid: str, p0: tuple[float, float], p1: tuple[float, float], width: float, handles: list[str]) -> dict:
    return {
        "id": oid,
        "opening_type": "WINDOW",
        "width_mm": width,
        "primitives": [{"handle": h} for h in handles],
        "aperture_segment_wkt": f"LINESTRING ({p0[0]} {p0[1]}, {p1[0]} {p1[1]})",
    }


def _build_synthetic_bundle(tmp_path: Path, *, duplicate_oid: bool = False) -> dict:
    deps = tmp_path / "inputs"
    deps.mkdir(parents=True, exist_ok=True)
    dxf_path = deps / "synth_plan.dxf"
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    for lbl in ("WINDOWS",):
        if lbl not in doc.layers:
            doc.layers.add(lbl)

    # Window 1 (unprotected): x=[1000, 2000], y=0; W1=[0,1000], W2=[2000,3200] + caps at x=1000 and x=2000
    c1a = msp.add_line((1000, -60), (1000, 60), dxfattribs={"layer": "0"}).dxf.handle
    c1b = msp.add_line((2000, -60), (2000, 60), dxfattribs={"layer": "0"}).dxf.handle
    # Window 2 (corroborated legacy PROVISIONAL_GAP): x=[5000, 6000], y=0; W3=[4000,5000], W4=[6000,7200] + caps
    c2a = msp.add_line((5000, -60), (5000, 60), dxfattribs={"layer": "0"}).dxf.handle
    c2b = msp.add_line((6000, -60), (6000, 60), dxfattribs={"layer": "0"}).dxf.handle
    # Window 3 (legacy PROVISIONAL_GAP with NO independent after flank — one-sided only): x=[9000, 10000]
    c3a = msp.add_line((9000, -60), (9000, 60), dxfattribs={"layer": "0"}).dxf.handle
    # Raw wall lines (just dummy handles on layer 0)
    w_handles = [msp.add_line((0, i * 10), (10, i * 10), dxfattribs={"layer": "0"}).dxf.handle for i in range(10)]
    # Dummy window lines
    op_handles = [msp.add_line((1000 + i * 10, 0), (1010 + i * 10, 0), dxfattribs={"layer": "WINDOWS"}).dxf.handle for i in range(6)]
    doc.saveas(dxf_path)
    dxf_sha = compute_sha256_upper(dxf_path)

    walls = [
        _make_wall("W1", (0.0, 0.0), (1000.0, 0.0), [w_handles[0], w_handles[1]]),
        _make_wall("W2", (2000.0, 0.0), (3200.0, 0.0), [w_handles[2], w_handles[3]]),
        _make_wall("W3", (4000.0, 0.0), (5000.0, 0.0), [w_handles[4], w_handles[5]]),
        _make_wall("W4", (6000.0, 0.0), (7200.0, 0.0), [w_handles[6], w_handles[7]]),
        _make_wall("W5", (8000.0, 0.0), (9000.0, 0.0), [w_handles[8], w_handles[9]]),
    ]
    windows = [
        _make_window("WIN-UNPROT", (1000.0, 0.0), (2000.0, 0.0), 1000.0, [op_handles[0], op_handles[1]]),
        _make_window("WIN-GAP-OK", (5000.0, 0.0), (6000.0, 0.0), 1000.0, [op_handles[2], op_handles[3]]),
        _make_window("WIN-GAP-ONESIDED", (9000.0, 0.0), (10000.0, 0.0), 1000.0, [op_handles[4], op_handles[5]]),
    ]
    if duplicate_oid:
        windows.append(_make_window("WIN-UNPROT", (1000.0, 0.0), (2000.0, 0.0), 1000.0, [op_handles[0]]))

    seed_path = deps / "synth_seed.json"
    seed_path.write_text(json.dumps({"source_sha256": dxf_sha}), encoding="utf-8")
    seed_sha = compute_sha256_upper(seed_path)

    oc_path = deps / "synth_opening_clusters.json"
    oc_path.write_text(json.dumps({"source_sha256": dxf_sha, "door_openings": [], "window_openings": windows}), encoding="utf-8")
    oc_sha = compute_sha256_upper(oc_path)

    # Distinct frozen pre-completion vs post-completion associations to verify stage separation
    oa_path = deps / "synth_associations.json"
    oa_path.write_text(
        json.dumps(
            {
                "source_sha256": dxf_sha,
                "associations": [
                    {"opening_id": "WIN-UNPROT", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W1"},
                    {"opening_id": "WIN-GAP-OK", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W3", "matched_gap_id": "GAP-SYN-1"},
                    {"opening_id": "WIN-GAP-ONESIDED", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W5", "matched_gap_id": "GAP-SYN-2"},
                ],
            }
        ),
        encoding="utf-8",
    )
    oa_sha = compute_sha256_upper(oa_path)

    post_assocs = [
        {"opening_id": "WIN-UNPROT", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None},
        {"opening_id": "WIN-GAP-OK", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W3", "matched_gap_id": "GAP-SYN-1"},
        {"opening_id": "WIN-GAP-ONESIDED", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W5", "matched_gap_id": "GAP-SYN-2"},
    ]

    comp_path = deps / "synth_completion.json"
    comp_path.write_text(
        json.dumps(
            {
                "source_sha256": dxf_sha,
                "filename": "synth_plan.dxf",
                "calibration_provenance": {
                    "calibration_status": "CALIBRATED",
                    "is_thickness_resolved": True,
                    "default_wall_thickness_mm": 120.0,
                    "scale_to_mm": 1.0,
                    "detected_unit": "millimetres",
                    "source_sha256": dxf_sha,
                    "tolerances": {"opening_wall_angle_tolerance_deg": 15.0, "min_opening_width_mm": 500.0},
                },
                "all_completed_walls": walls,
                "preserved_opening_gaps": [
                    {
                        "id": "GAP-SYN-DIAG-REVIEW",
                        "gap_status": "REVIEW_GAP",
                        "is_quarantined": False,
                        "associated_opening_id": "WIN-UNPROT",
                    },
                    {
                        "id": "GAP-SYN-1",
                        "gap_status": "PROVISIONAL_GAP",
                        "is_quarantined": False,
                        "associated_opening_id": "WIN-GAP-OK",
                        "host_wall_assembly_id": "W3",
                        "verified_flank_wall_ids": ["W3", "W4"],
                    },
                    {
                        "id": "GAP-SYN-2",
                        "gap_status": "PROVISIONAL_GAP",
                        "is_quarantined": False,
                        "associated_opening_id": "WIN-GAP-ONESIDED",
                        "host_wall_assembly_id": "W5",
                        "verified_flank_wall_ids": ["W5"],
                    },
                ],
                "post_completion_association_without_synthesized_gaps": {"associations": post_assocs},
                "dependency_artifacts": {
                    "seed_wall_network": {"path": str(seed_path), "source_sha256": dxf_sha, "artifact_sha256": seed_sha},
                    "opening_clusters": {"path": str(oc_path), "source_sha256": dxf_sha, "artifact_sha256": oc_sha},
                    "opening_wall_associations": {"path": str(oa_path), "source_sha256": dxf_sha, "artifact_sha256": oa_sha},
                },
            }
        ),
        encoding="utf-8",
    )
    return {
        "dxf_path": dxf_path,
        "dxf_sha": dxf_sha,
        "comp_path": comp_path,
        "oc_path": oc_path,
        "oa_path": oa_path,
        "caps": {"c1a": c1a, "c1b": c1b, "c2a": c2a, "c2b": c2b, "c3a": c3a},
    }


def test_export_two_flank_positive_and_unsupported_legacy_gap_excluded(tmp_path: Path):
    bundle = _build_synthetic_bundle(tmp_path)
    out_dir = tmp_path / "shadow_out"
    rc = run_cli(
        [
            "export-two-flank-shadow",
            "--dxf",
            str(bundle["dxf_path"]),
            "--expected-dxf-sha256",
            bundle["dxf_sha"],
            "--completion-json",
            str(bundle["comp_path"]),
            "--output-dir",
            str(out_dir),
            "--base-dir",
            str(tmp_path),
        ]
    )
    assert rc == 0
    report = json.loads((out_dir / "two_flank_aperture_shadow.json").read_text(encoding="utf-8"))
    manifest = json.loads((out_dir / "verification_manifest.json").read_text(encoding="utf-8"))

    assert report["production_readiness_gate"] == "REVIEW_REQUIRED"
    assert report["constraints"]["unique_host_promoted"] is False
    assert report["constraints"]["adds_graph_edge"] is False
    assert report["constraints"]["continuity_through_aperture"] is False

    # WIN-UNPROT and WIN-GAP-OK admitted; WIN-GAP-ONESIDED (legacy gap lacking right flank) fails closed!
    s = report["summary"]
    assert s["admitted_count"] == 2
    assert s["verified_unprotected_two_flank_windows_count"] == 1
    assert s["legacy_protected_gap_corroborated_count"] == 1
    assert s["excluded_or_review_count"] == 1
    assert s["stage_difference_count"] == 1

    by_oid = {r["opening_id"]: r for r in report["admitted_records"]}
    r_unprot = by_oid["WIN-UNPROT"]
    assert r_unprot["evidence_tier"] == "VERIFIED_UNPROTECTED_TWO_FLANK_WINDOW"
    assert r_unprot["shadow_unique_host_wall_id"] is None
    assert "original_gap" not in r_unprot
    assert r_unprot["frozen_pre_completion_association"]["association_status"] == "PROVISIONAL_HOST"
    assert r_unprot["frozen_pre_completion_association"]["host_wall_id"] == "W1"
    assert r_unprot["shadow_or_post_stage_association"]["association_status"] == "AMBIGUOUS_HOST"
    assert r_unprot["shadow_or_post_stage_association"]["host_wall_id"] is None
    assert r_unprot["stage_difference"]["changed_between_stages"] is True

    r_gap = by_oid["WIN-GAP-OK"]
    assert r_gap["evidence_tier"] == "LEGACY_PROTECTED_GAP_CORROBORATED_TWO_FLANK"
    assert r_gap["shadow_unique_host_wall_id"] is None
    assert r_gap["original_gap"]["gap_id"] == "GAP-SYN-1"
    assert r_gap["before_flank"]["jamb_end_caps"][0]["handle"] == bundle["caps"]["c2a"]
    assert r_gap["after_flank"]["jamb_end_caps"][0]["handle"] == bundle["caps"]["c2b"]

    excl = report["excluded_or_review_records"]
    assert len(excl) == 1
    assert excl[0]["opening_id"] == "WIN-GAP-ONESIDED"
    assert excl[0]["exclusion_status"] == "REJECTED_ONE_SIDED_OR_MISSING_FLANK"
    assert manifest["post_write_source_invariance_verified"] is True

    # Must fail closed if invoked again on existing output directory
    with pytest.raises(TwoFlankApertureShadowError, match="existing destination"):
        export_two_flank_aperture_shadow_report(
            dxf_path=bundle["dxf_path"],
            completion_json_path=bundle["comp_path"],
            output_dir=out_dir,
            expected_dxf_sha256=bundle["dxf_sha"],
            base_dir=tmp_path,
        )


def test_stage_falsification_guard_rejects_mislabeled_stage():
    cal = _make_calibration()
    walls = [
        _make_wall("W1", (0.0, 0.0), (1000.0, 0.0), ["L1", "L2"]),
        _make_wall("W2", (2000.0, 0.0), (3000.0, 0.0), ["L3", "L4"]),
    ]
    ents = [
        _line_ent("C1", (1000.0, -60.0), (1000.0, 60.0)),
        _line_ent("C2", (2000.0, -60.0), (2000.0, 60.0)),
    ]
    wins = [_make_window("WIN-A", (1000.0, 0.0), (2000.0, 0.0), 1000.0, ["OP1"])]
    frozen = [{"opening_id": "WIN-A", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W1"}]
    shadow = [{"opening_id": "WIN-A", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None}]

    res = evaluate_two_flank_aperture_evidence(
        openings=wins,
        frozen_associations=frozen,
        post_or_shadow_associations=shadow,
        wall_assemblies=walls,
        preserved_gaps=[],
        parsed_entities=ents,
        calibration=cal,
        dxf_path_str="d.dxf",
        dxf_sha256="A" * 64,
        completion_path_str="c.json",
        completion_sha256="B" * 64,
        frozen_assoc_path_str="oa.json",
        frozen_assoc_sha256="C" * 64,
        post_or_shadow_stage="SHADOW_STAGE_POST_REPAIR",
        post_or_shadow_source_path="sc.json",
        post_or_shadow_source_sha256="D" * 64,
        derived_from_shadow_evaluation=False,
    )
    assert res["admitted_count"] == 1

    # Corrupt frozen_pre_completion_association with shadow-stage values -> must raise fail-closed!
    tampered = copy.deepcopy(res["admitted_records"])
    tampered[0]["frozen_pre_completion_association"]["association_status"] = "AMBIGUOUS_HOST"
    tampered[0]["frozen_pre_completion_association"]["host_wall_id"] = None
    with pytest.raises(TwoFlankApertureShadowError, match="disagrees with baseline"):
        validate_two_flank_stage_separation(
            tampered,
            frozen_assoc_by_id={"WIN-A": frozen[0]},
            post_or_shadow_assoc_by_id={"WIN-A": shadow[0]},
            expected_frozen_sha256="C" * 64,
            expected_post_or_shadow_stage="SHADOW_STAGE_POST_REPAIR",
        )


def test_fail_closed_shared_flanks_absent_caps_and_interference():
    cal = _make_calibration()
    # Case A: Shared flank handle H_SHARED -> REJECTED_SHARED_FLANK_OWNERSHIP
    walls_shared = [
        _make_wall("W1", (0.0, 0.0), (1000.0, 0.0), ["H_SHARED", "L1"]),
        _make_wall("W2", (2000.0, 0.0), (3000.0, 0.0), ["H_SHARED", "L2"]),
    ]
    ents_caps = [
        _line_ent("C1", (1000.0, -60.0), (1000.0, 60.0)),
        _line_ent("C2", (2000.0, -60.0), (2000.0, 60.0)),
    ]
    wins = [_make_window("WIN-S", (1000.0, 0.0), (2000.0, 0.0), 1000.0, ["OP1"])]
    assocs = [{"opening_id": "WIN-S", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None}]

    res_shared = evaluate_two_flank_aperture_evidence(
        openings=wins, frozen_associations=assocs, post_or_shadow_associations=assocs,
        wall_assemblies=walls_shared, preserved_gaps=[], parsed_entities=ents_caps, calibration=cal,
        dxf_path_str="d", dxf_sha256="A"*64, completion_path_str="c", completion_sha256="B"*64,
        frozen_assoc_path_str="o", frozen_assoc_sha256="C"*64,
        post_or_shadow_stage="POST_COMPLETION_WITHOUT_SYNTHESIZED_GAPS",
        post_or_shadow_source_path="c", post_or_shadow_source_sha256="B"*64,
        derived_from_shadow_evaluation=False,
    )
    assert res_shared["admitted_count"] == 0
    assert res_shared["excluded_or_review_records"][0]["exclusion_status"] == "REJECTED_SHARED_FLANK_OWNERSHIP"

    # Case B: Disjoint flanks but absent end caps -> REJECTED_ABSENT_CAD_END_CAPS
    walls_disjoint = [
        _make_wall("W1", (0.0, 0.0), (1000.0, 0.0), ["L1", "L2"]),
        _make_wall("W2", (2000.0, 0.0), (3000.0, 0.0), ["L3", "L4"]),
    ]
    res_nocap = evaluate_two_flank_aperture_evidence(
        openings=wins, frozen_associations=assocs, post_or_shadow_associations=assocs,
        wall_assemblies=walls_disjoint, preserved_gaps=[], parsed_entities=[], calibration=cal,
        dxf_path_str="d", dxf_sha256="A"*64, completion_path_str="c", completion_sha256="B"*64,
        frozen_assoc_path_str="o", frozen_assoc_sha256="C"*64,
        post_or_shadow_stage="POST_COMPLETION_WITHOUT_SYNTHESIZED_GAPS",
        post_or_shadow_source_path="c", post_or_shadow_source_sha256="B"*64,
        derived_from_shadow_evaluation=False,
    )
    assert res_nocap["admitted_count"] == 0
    assert res_nocap["excluded_or_review_records"][0]["exclusion_status"] == "REJECTED_ABSENT_CAD_END_CAPS"

    # Case C: Crossing wall across aperture interior -> REJECTED_APERTURE_INTERFERENCE
    walls_cross = walls_disjoint + [_make_wall("W_CROSS", (1500.0, -400.0), (1500.0, 400.0), ["LX1"])]
    res_cross = evaluate_two_flank_aperture_evidence(
        openings=wins, frozen_associations=assocs, post_or_shadow_associations=assocs,
        wall_assemblies=walls_cross, preserved_gaps=[], parsed_entities=ents_caps, calibration=cal,
        dxf_path_str="d", dxf_sha256="A"*64, completion_path_str="c", completion_sha256="B"*64,
        frozen_assoc_path_str="o", frozen_assoc_sha256="C"*64,
        post_or_shadow_stage="POST_COMPLETION_WITHOUT_SYNTHESIZED_GAPS",
        post_or_shadow_source_path="c", post_or_shadow_source_sha256="B"*64,
        derived_from_shadow_evaluation=False,
    )
    assert res_cross["admitted_count"] == 0
    assert res_cross["excluded_or_review_records"][0]["exclusion_status"] == "REJECTED_APERTURE_INTERFERENCE"


def test_fail_closed_bad_hashes_ambiguous_bindings_and_duplicate_ids(tmp_path: Path):
    bundle = _build_synthetic_bundle(tmp_path / "good")
    # 1. Wrong expected DXF SHA-256
    with pytest.raises(TwoFlankApertureShadowError, match="SHA-256 mismatch"):
        export_two_flank_aperture_shadow_report(
            dxf_path=bundle["dxf_path"],
            completion_json_path=bundle["comp_path"],
            output_dir=tmp_path / "bad_sha",
            expected_dxf_sha256="F" * 64,
            base_dir=tmp_path,
        )

    # 2. Ambiguous aliased dependency path in completion JSON
    comp_obj = json.loads(bundle["comp_path"].read_text(encoding="utf-8"))
    comp_obj["dependency_artifacts"]["opening_wall_associations"] = copy.deepcopy(
        comp_obj["dependency_artifacts"]["opening_clusters"]
    )
    aliased_comp = tmp_path / "aliased_comp.json"
    aliased_comp.write_text(json.dumps(comp_obj), encoding="utf-8")
    with pytest.raises(TwoFlankApertureShadowError, match="Ambiguous aliased"):
        export_two_flank_aperture_shadow_report(
            dxf_path=bundle["dxf_path"],
            completion_json_path=aliased_comp,
            output_dir=tmp_path / "aliased_out",
            expected_dxf_sha256=bundle["dxf_sha"],
            base_dir=tmp_path,
        )

    # 3. Duplicate opening ID in opening_clusters
    dup_bundle = _build_synthetic_bundle(tmp_path / "dup", duplicate_oid=True)
    with pytest.raises(TwoFlankApertureShadowError, match="Duplicate opening_id"):
        export_two_flank_aperture_shadow_report(
            dxf_path=dup_bundle["dxf_path"],
            completion_json_path=dup_bundle["comp_path"],
            output_dir=tmp_path / "dup_out",
            expected_dxf_sha256=dup_bundle["dxf_sha"],
            base_dir=tmp_path,
        )

    # 4. Missing shadow-comparison SHA when shadow comparison JSON provided
    sc_dummy = tmp_path / "sc.json"
    sc_dummy.write_text("{}", encoding="utf-8")
    with pytest.raises(TwoFlankApertureShadowError, match="expected-shadow-comparison-sha256"):
        export_two_flank_aperture_shadow_report(
            dxf_path=bundle["dxf_path"],
            completion_json_path=bundle["comp_path"],
            output_dir=tmp_path / "missing_sc_sha",
            expected_dxf_sha256=bundle["dxf_sha"],
            shadow_comparison_json_path=sc_dummy,
            expected_shadow_comparison_sha256=None,
            base_dir=tmp_path,
        )

    # 5. Non-millimetre calibration & non-zero unit scale (e.g., inches normalized to mm) works generically
    cal_in = _make_calibration(thickness_mm=150.0, scale_to_mm=25.4, unit="inches")
    walls_in = [
        _make_wall("W1", (0.0, 0.0), (1000.0, 0.0), ["L1"], thick=150.0),
        _make_wall("W2", (2000.0, 0.0), (3000.0, 0.0), ["L2"], thick=150.0),
    ]
    ents_in = [
        _line_ent("C1", (1000.0, -75.0), (1000.0, 75.0)),
        _line_ent("C2", (2000.0, -75.0), (2000.0, 75.0)),
    ]
    win_in = [_make_window("WIN-IN", (1000.0, 0.0), (2000.0, 0.0), 1000.0, ["OP1"])]
    ass_in = [{"opening_id": "WIN-IN", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None}]
    res_in = evaluate_two_flank_aperture_evidence(
        openings=win_in, frozen_associations=ass_in, post_or_shadow_associations=ass_in,
        wall_assemblies=walls_in, preserved_gaps=[], parsed_entities=ents_in, calibration=cal_in,
        dxf_path_str="in.dxf", dxf_sha256="A"*64, completion_path_str="c.json", completion_sha256="B"*64,
        frozen_assoc_path_str="o.json", frozen_assoc_sha256="C"*64,
        post_or_shadow_stage="POST_COMPLETION_WITHOUT_SYNTHESIZED_GAPS",
        post_or_shadow_source_path="c.json", post_or_shadow_source_sha256="B"*64,
        derived_from_shadow_evaluation=False,
    )
    assert res_in["admitted_count"] == 1
    assert res_in["admitted_records"][0]["frozen_pre_completion_association"]["snapshot"]["association_id"] is None


def test_association_snapshot_preserves_id_and_association_id_without_invention():
    cal = _make_calibration()
    walls = [
        _make_wall("W1", (0.0, 0.0), (1000.0, 0.0), ["L1"]),
        _make_wall("W2", (2000.0, 0.0), (3000.0, 0.0), ["L2"]),
    ]
    ents = [
        _line_ent("C1", (1000.0, -60.0), (1000.0, 60.0)),
        _line_ent("C2", (2000.0, -60.0), (2000.0, 60.0)),
    ]
    wins = [_make_window("WIN-ID", (1000.0, 0.0), (2000.0, 0.0), 1000.0, ["OP1"])]

    # Case 1: frozen input uses authoritative "id", shadow uses "association_id"
    frozen_with_id = [{"id": "ASSOC-WIN-AUTH-01", "opening_id": "WIN-ID", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W1"}]
    shadow_with_assoc_id = [{"association_id": "SHADOW-ASSOC-02", "opening_id": "WIN-ID", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None}]

    res = evaluate_two_flank_aperture_evidence(
        openings=wins,
        frozen_associations=frozen_with_id,
        post_or_shadow_associations=shadow_with_assoc_id,
        wall_assemblies=walls,
        preserved_gaps=[],
        parsed_entities=ents,
        calibration=cal,
        dxf_path_str="d.dxf",
        dxf_sha256="A" * 64,
        completion_path_str="c.json",
        completion_sha256="B" * 64,
        frozen_assoc_path_str="oa.json",
        frozen_assoc_sha256="C" * 64,
        post_or_shadow_stage="SHADOW_STAGE_POST_REPAIR",
        post_or_shadow_source_path="sc.json",
        post_or_shadow_source_sha256="D" * 64,
        derived_from_shadow_evaluation=True,
    )
    rec = res["admitted_records"][0]
    assert rec["frozen_pre_completion_association"]["snapshot"]["association_id"] == "ASSOC-WIN-AUTH-01"
    assert rec["shadow_or_post_stage_association"]["snapshot"]["association_id"] == "SHADOW-ASSOC-02"

    # Case 2: shadow input uses "id" while frozen uses "association_id"
    frozen_with_assoc_id = [{"association_id": "FROZEN-ASSOC-03", "opening_id": "WIN-ID", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W1"}]
    shadow_with_id = [{"id": "SHADOW-ID-04", "opening_id": "WIN-ID", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None}]
    res2 = evaluate_two_flank_aperture_evidence(
        openings=wins,
        frozen_associations=frozen_with_assoc_id,
        post_or_shadow_associations=shadow_with_id,
        wall_assemblies=walls,
        preserved_gaps=[],
        parsed_entities=ents,
        calibration=cal,
        dxf_path_str="d.dxf",
        dxf_sha256="A" * 64,
        completion_path_str="c.json",
        completion_sha256="B" * 64,
        frozen_assoc_path_str="oa.json",
        frozen_assoc_sha256="C" * 64,
        post_or_shadow_stage="SHADOW_STAGE_POST_REPAIR",
        post_or_shadow_source_path="sc.json",
        post_or_shadow_source_sha256="D" * 64,
        derived_from_shadow_evaluation=True,
    )
    rec2 = res2["admitted_records"][0]
    assert rec2["frozen_pre_completion_association"]["snapshot"]["association_id"] == "FROZEN-ASSOC-03"
    assert rec2["shadow_or_post_stage_association"]["snapshot"]["association_id"] == "SHADOW-ID-04"

    # Case 3: conflicting "id" vs "association_id" fails closed
    conflicting = [{"id": "ID-1", "association_id": "ID-2", "opening_id": "WIN-ID", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None}]
    with pytest.raises(TwoFlankApertureShadowError, match="Conflicting association identifiers"):
        evaluate_two_flank_aperture_evidence(
            openings=wins,
            frozen_associations=conflicting,
            post_or_shadow_associations=shadow_with_id,
            wall_assemblies=walls,
            preserved_gaps=[],
            parsed_entities=ents,
            calibration=cal,
            dxf_path_str="d.dxf",
            dxf_sha256="A" * 64,
            completion_path_str="c.json",
            completion_sha256="B" * 64,
            frozen_assoc_path_str="oa.json",
            frozen_assoc_sha256="C" * 64,
            post_or_shadow_stage="SHADOW_STAGE_POST_REPAIR",
            post_or_shadow_source_path="sc.json",
            post_or_shadow_source_sha256="D" * 64,
            derived_from_shadow_evaluation=True,
        )
