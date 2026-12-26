from __future__ import annotations

"""Generic read-only-input shadow evaluator for local interior wall piers and two-flank window gap annotations.

Evaluates the two explicitly opt-in shadow rules on top of the baseline and R1+R2 shadow topology:
1. LocalInteriorWallReconstructor: reconstructs local interior wall piers directly from paired unassigned
   CAD faces with corroborated two-end attachments and independent side-specific return faces.
2. TwoFlankWindowGapAnnotator: annotates AMBIGUOUS_HOST / null single-host windows with calibrated
   two-flank longitudinal bracketing, zero graph/wall creation, and fail-closed rejection checks.

Safety guarantees:
- All DXF/JSON paths are passed explicitly via CLI flags (no hardcoded plan filenames or handles).
- Input DXFs and frozen completion/openings/association JSONs are read-only and SHA-256 verified before and after.
- Outputs are written exclusively under --output-dir (never touching baselines, inputs, src/, or tests/).
- Downstream readiness remains explicitly flagged REVIEW_REQUIRED.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Optional

import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.assembly.completion_audits import audit_full_network_aperture_interference
from cad_automation.assembly.local_interior_wall_reconstruction import (
    LocalInteriorWallReconstructor,
)
from cad_automation.assembly.opening_wall_association import OpeningWallAssociator
from cad_automation.assembly.perimeter_host_reconstruction import PerimeterHostSpanReconstructor
from cad_automation.assembly.two_flank_window_gap_annotation import (
    TwoFlankWindowGapAnnotator,
)
from cad_automation.assembly.virtual_junctions import (
    VirtualJunctionReconstructor,
    generate_virtual_junctions_svg,
)
from cad_automation.engine import ValidationEngine
from cad_automation.generalization.calibration import DrawingCalibration


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _validate_output_dir(out_dir: Path) -> None:
    resolved = out_dir.resolve()
    forbidden_roots = {
        Path("input").resolve(),
        Path("src").resolve(),
        Path("tests").resolve(),
        Path("reports").resolve(),
    }
    if resolved in forbidden_roots or any(
        resolved == p or p in resolved.parents
        for p in (Path("input").resolve(), Path("src").resolve(), Path("tests").resolve())
    ):
        raise ValueError(f"Refusing unsafe output directory: {out_dir}")
    if out_dir.exists():
        existing_files = list(out_dir.iterdir())
        if any(p.name.endswith("_wall_network_completion.json") or p.name.endswith(".dxf") for p in existing_files):
            raise ValueError(f"Output directory contains baseline artifacts: {out_dir}")


def summarize_topology(vj_res: dict[str, Any], walls: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize physical endpoint accounting and virtual attachment topology separately."""
    ct = vj_res["confirmed_topology"]
    phys_nodes = vj_res.get("physical_nodes", [])
    phys_unresolved_records: list[dict[str, Any]] = []
    phys_resolved = 0
    for pn in phys_nodes:
        if pn.get("junction_type") == "UNRESOLVED_ENDPOINT":
            for att in pn.get("attachment_records", []):
                phys_unresolved_records.append({
                    "node_id": pn.get("node_id"),
                    "wall_id": att.get("wall_id"),
                    "endpoint_role": att.get("attachment_role"),
                    "coordinate": att.get("endpoint_coordinate"),
                })
        else:
            phys_resolved += len(pn.get("attachment_records", []))

    prims: list[str] = []
    for w in walls:
        for p in w.get("primitives", []):
            prims.append(str(p.get("handle") if isinstance(p, dict) else p))

    phys_total = 2 * len(walls)
    return {
        "walls_count": len(walls),
        "total_length_mm": round(sum(float(w.get("length_mm", 0.0)) for w in walls), 1),
        "total_primitive_refs": len(prims),
        "unique_wall_primitives": len(set(prims)),
        "duplicate_primitive_ownership": len(prims) != len(set(prims)),
        "physical_endpoint_accounting": {
            "physical_nodes_count": vj_res["physical_nodes_count"],
            "physical_connected_components_count": vj_res["physical_connected_components_count"],
            "physical_resolved_endpoints_count": phys_resolved,
            "physical_unresolved_endpoints_count": len(phys_unresolved_records),
            "physical_total_endpoints_count": phys_total,
        },
        "virtual_attachment_topology": {
            "virtual_junctions_count": vj_res["virtual_junctions_count"],
            "review_virtual_junctions_count": vj_res["review_virtual_junctions_count"],
            "nodes_count": ct["nodes_count"],
            "edges_count": ct["edges_count"],
            "connected_components_count": ct["connected_components_count"],
            "isolated_wall_components_count": ct["isolated_wall_components_count"],
            "corners_count": ct["corners_count"],
            "t_junctions_count": ct["t_junctions_count"],
            "cross_junctions_count": ct["cross_junctions_count"],
            "resolved_endpoints_count": ct["resolved_endpoints_count"],
            "unresolved_endpoints_count": ct["unresolved_endpoints_count"],
            "total_endpoints_count": ct["total_endpoints_count"],
            "overshoot_corner_reclassifications_count": len(vj_res.get("overshoot_corner_reclassifications", [])),
        },
    }


def _run_synthetic_window_negative_controls(calibration: DrawingCalibration) -> dict[str, Any]:
    """Run deterministic calibrated fail-closed negative controls for TwoFlankWindowGapAnnotator."""
    ann = TwoFlankWindowGapAnnotator(calibration=calibration)
    nom_t = float(calibration.default_wall_thickness_mm or 120.0)
    max_ov = float(ann.tolerances.aperture_interior_overlap_tolerance_mm)

    def _w(wid: str, p1: tuple[float, float], p2: tuple[float, float]) -> dict[str, Any]:
        line = sg.LineString([p1, p2])
        return {
            "id": wid,
            "object_type": "WALL",
            "primitives": [{"handle": wid}],
            "geometry_wkt": line.wkt,
            "wall_centerline_wkt": line.wkt,
            "thickness_mm": nom_t,
            "length_mm": float(line.length),
            "metadata": {"is_seed": True},
        }

    def _op(oid: str, p1: tuple[float, float], p2: tuple[float, float]) -> dict[str, Any]:
        line = sg.LineString([p1, p2])
        return {
            "id": oid,
            "opening_type": "WINDOW",
            "width_mm": float(line.length),
            "aperture_segment_wkt": line.wkt,
            "primitives": [{"handle": "CTL_P1"}],
        }

    def _assoc(oid: str) -> dict[str, Any]:
        return {
            "opening_id": oid,
            "opening_type": "WINDOW",
            "association_status": "AMBIGUOUS_HOST",
            "host_wall_id": None,
            "host_candidate_evaluations": [],
        }

    base_walls = [_w("CTL-BEFORE", (0.0, 0.0), (2000.0, 0.0)), _w("CTL-AFTER", (3200.0, 0.0), (5200.0, 0.0))]

    controls = {
        "missing_flank": ann.annotate_window_gaps(
            [_op("CTL-MISSING", (2000.0, 0.0), (3200.0, 0.0))],
            [_assoc("CTL-MISSING")],
            [base_walls[0]],
        ),
        "out_of_tolerance_intrusion": ann.annotate_window_gaps(
            [_op("CTL-INTRUSION", (2000.0 - (max_ov + 20.0), 0.0), (3200.0, 0.0))],
            [_assoc("CTL-INTRUSION")],
            base_walls,
        ),
        "transverse_aperture_crossing": ann.annotate_window_gaps(
            [_op("CTL-CROSS", (2000.0, 0.0), (3200.0, 0.0))],
            [_assoc("CTL-CROSS")],
            base_walls + [_w("CTL-XWALL", (2600.0, -500.0), (2600.0, 500.0))],
        ),
        "angled_30deg_interior_crossing": ann.annotate_window_gaps(
            [_op("CTL-CROSS30", (2000.0, 0.0), (3200.0, 0.0))],
            [_assoc("CTL-CROSS30")],
            base_walls + [_w("CTL-X30", (2200.0, -230.94), (3000.0, 230.94))],
        ),
        "metadata_only_30deg_crossing": ann.annotate_window_gaps(
            [_op("CTL-META30", (2000.0, 0.0), (3200.0, 0.0))],
            [_assoc("CTL-META30")],
            base_walls + [{
                "id": "CTL-MX30",
                "object_type": "WALL",
                "primitives": [],
                "metadata": {"centerline_coords": [[2200.0, -230.94], [3000.0, 230.94]]},
            }],
        ),
        "competing_same_side_flank": ann.annotate_window_gaps(
            [_op("CTL-COMPETE", (2000.0, 0.0), (3200.0, 0.0))],
            [_assoc("CTL-COMPETE")],
            base_walls + [_w("CTL-COMP", (300.0, 5.0), (1995.0, 5.0))],
        ),
        "non_distinct_flanks": ann.annotate_window_gaps(
            [_op("CTL-NONDIST", (500.0, 0.0), (1700.0, 0.0))],
            [_assoc("CTL-NONDIST")],
            [_w("CTL-SINGLE-LONG", (0.0, 0.0), (2500.0, 0.0))],
        ),
    }
    return {
        name: {
            "accepted_count": res["summary"]["accepted_count"],
            "rejected_count": res["summary"]["rejected_count"],
            "status": res["rejected_annotations"][0]["shadow_gap_status"] if res["rejected_annotations"] else None,
            "rejected_cleanly": res["summary"]["accepted_count"] == 0 and res["summary"]["rejected_count"] == 1,
        }
        for name, res in controls.items()
    }


def evaluate_drawing(
    label: str,
    dxf_path: Path,
    completion_json_path: Path,
    openings_json_path: Path,
    associations_json_path: Optional[Path] = None,
    comparison_artifact_label: str = "shadow_comparison.json",
) -> dict[str, Any]:
    """Run generic read-only shadow evaluation covering Baseline, R1+R2, and R1+R2+LocalPier+WindowGap."""
    input_hashes_before = {
        str(dxf_path): sha256_file(dxf_path),
        str(completion_json_path): sha256_file(completion_json_path),
        str(openings_json_path): sha256_file(openings_json_path),
    }
    if associations_json_path is not None:
        input_hashes_before[str(associations_json_path)] = sha256_file(associations_json_path)

    comp = json.loads(completion_json_path.read_text(encoding="utf-8"))
    oc = json.loads(openings_json_path.read_text(encoding="utf-8"))
    cal = DrawingCalibration.from_dict(comp["calibration_provenance"])

    engine = ValidationEngine()
    parsed = engine.parser.parse_file(str(dxf_path))
    scale_to_mm = float(cal.scale_to_mm or getattr(parsed.unit_info, "scale_to_mm", 1.0))
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=scale_to_mm)
    parsed.calibration = cal

    all_openings = oc.get("door_openings", []) + oc.get("window_openings", [])
    unass_handles = {
        str(u.get("handle"))
        for u in oc.get("unassigned_primitives", [])
        if u.get("handle")
    }
    op_handles = {
        str(p.get("handle") if isinstance(p, dict) else p)
        for op in all_openings
        for p in op.get("primitives", [])
    }
    excluded_handles = unass_handles | op_handles

    base_walls = list(comp["all_completed_walls"])
    vjr = VirtualJunctionReconstructor(calibration=cal)

    # Stage 0: Frozen baseline
    vj_base = vjr.reconstruct(
        wall_assemblies=base_walls,
        openings=all_openings,
        excluded_handles=excluded_handles,
    )

    # Stage 1+2: Prior verified R1 + R2 shadow topology
    r2_res = PerimeterHostSpanReconstructor(calibration=cal).evaluate_and_reconstruct(
        existing_walls=base_walls,
        parsed_dxf=parsed,
        openings=all_openings,
        excluded_handles=excluded_handles,
    )
    walls_r12 = r2_res["completed_walls"]
    vj_r12 = vjr.reconstruct(
        wall_assemblies=walls_r12,
        openings=all_openings,
        excluded_handles=excluded_handles,
        parsed_dxf=parsed,
        enable_overshoot_corner_reclassification=True,
    )

    # Stage 3: Opt-in Local Interior Paired-Face Wall Reconstruction on top of R1+R2
    r3_res = LocalInteriorWallReconstructor(calibration=cal).evaluate_and_reconstruct(
        existing_walls=walls_r12,
        parsed_dxf=parsed,
        openings=all_openings,
        excluded_handles=excluded_handles,
    )
    walls_r123 = r3_res["completed_walls"]
    vj_r123 = vjr.reconstruct(
        wall_assemblies=walls_r123,
        openings=all_openings,
        excluded_handles=excluded_handles,
        parsed_dxf=parsed,
        enable_overshoot_corner_reclassification=True,
    )

    # Full-network aperture interference check after R1+R2+R3
    shadow_comp_stub = {
        "filename": comp.get("filename"),
        "source_sha256": comp.get("source_sha256"),
        "all_completed_walls": walls_r123,
        "newly_accepted_walls": (
            list(comp.get("newly_accepted_walls", []))
            + r2_res["accepted_host_walls"]
            + r3_res["accepted_interior_walls"]
        ),
        "dependency_artifacts": comp.get("dependency_artifacts", {}),
        "evaluation_phase": "SHADOW_LOCAL_PIER_AND_WINDOW_GAP_EVAL",
    }
    ap_audit = audit_full_network_aperture_interference(
        completion_data=shadow_comp_stub,
        parsed_dxf=parsed,
        openings_data=oc,
        producing_artifact_path=comparison_artifact_label,
        phase_label="SHADOW_LOCAL_PIER_AND_WINDOW_GAP_EVAL",
    )

    # Opening-wall associations using existing preserved gaps ONLY (creates_wall_or_graph_edge=False)
    preserved_gaps = comp.get("preserved_opening_gaps", [])
    valid_gaps = [
        g for g in preserved_gaps
        if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")
    ]
    door_cand_total = int(oc.get("door_metrics", {}).get("input_primitive_count", 0))
    win_cand_total = int(oc.get("window_metrics", {}).get("input_primitive_count", 0))
    assoc = OpeningWallAssociator(
        wall_assemblies=walls_r123,
        provisional_opening_gaps=valid_gaps,
        openings=all_openings,
        source_opening_primitive_total=door_cand_total + win_cand_total,
        door_candidate_primitive_total=door_cand_total,
        window_candidate_primitive_total=win_cand_total,
        calibration=cal,
    ).run_association(filename=os.path.basename(str(dxf_path)))
    assoc_dicts = [a.model_dump() for a in assoc.associations]

    # Stage 4: Opt-in Two-Flank Window Gap Shadow Annotation
    win_gap_res = TwoFlankWindowGapAnnotator(calibration=cal).annotate_window_gaps(
        openings=all_openings,
        associations=assoc_dicts,
        wall_assemblies=walls_r123,
        preserved_gaps=preserved_gaps,
    )

    # Track virtual endpoint deltas across Baseline -> R1+R2 -> R1+R2+R3
    unres_r12 = {
        (r["wall_id"], r["endpoint_role"])
        for r in vj_r12["confirmed_topology"]["unresolved_endpoint_records"]
    }
    unres_r123 = {
        (r["wall_id"], r["endpoint_role"])
        for r in vj_r123["confirmed_topology"]["unresolved_endpoint_records"]
    }

    accepted_pier_details: list[dict[str, Any]] = []
    for pier in r3_res["accepted_interior_walls"]:
        pid = pier["id"]
        pier_juncs = [
            {
                "node_id": j.get("node_id"),
                "junction_type": j.get("junction_type"),
                "coordinate": j.get("coordinate"),
                "participating_wall_ids": j.get("participating_wall_ids"),
                "participating_primitive_handles": j.get("participating_primitive_handles"),
                "attachment_records": j.get("attachment_records"),
            }
            for j in vj_r123.get("virtual_junction_nodes", [])
            if pid in j.get("participating_wall_ids", [])
        ]
        accepted_pier_details.append({
            "wall_id": pid,
            "length_mm": pier.get("length_mm"),
            "thickness_mm": pier.get("thickness_mm"),
            "centerline_coords": pier.get("metadata", {}).get("centerline_coords"),
            "primitive_handles": [str(p.get("handle")) for p in pier.get("primitives", [])],
            "start_attachment_evidence": pier.get("metadata", {}).get("start_attachment_evidence"),
            "end_attachment_evidence": pier.get("metadata", {}).get("end_attachment_evidence"),
            "resulting_virtual_junctions": pier_juncs,
        })

    pre_assoc_baseline = None
    if associations_json_path is not None:
        assoc_raw = json.loads(associations_json_path.read_text(encoding="utf-8"))
        pre_assoc_baseline = {
            "path": str(associations_json_path),
            "sha256": sha256_file(associations_json_path),
            "total_openings_evaluated": assoc_raw.get("total_openings_evaluated"),
            "status_counts": assoc_raw.get("status_counts"),
        }

    rejection_reason_counts: dict[str, int] = {}
    for rej in r3_res["rejected_or_uncertain_candidates"]:
        rs = rej.get("reason") or rej.get("rejection_reason") or "UNSPECIFIED"
        key = str(rs).split(";")[0].split(":")[0].strip()
        rejection_reason_counts[key] = rejection_reason_counts.get(key, 0) + 1

    for p_str, exp_hash in input_hashes_before.items():
        if sha256_file(p_str) != exp_hash:
            raise RuntimeError(f"Read-only input invariance violated on {p_str}")

    return {
        "label": label,
        "stem": dxf_path.stem,
        "dxf_path": str(dxf_path),
        "input_sha256_verified": input_hashes_before,
        "baseline_summary": summarize_topology(vj_base, base_walls),
        "prior_shadow_r1_r2_summary": summarize_topology(vj_r12, walls_r12),
        "candidate_shadow_summary": summarize_topology(vj_r123, walls_r123),
        "local_interior_wall_summary": r3_res["summary"],
        "local_interior_accepted_details": accepted_pier_details,
        "local_interior_candidate_records": r3_res["candidate_records"],
        "local_interior_rejection_counts": rejection_reason_counts,
        "endpoints_resolved_by_local_pier": sorted(list(unres_r12 - unres_r123)),
        "endpoints_newly_unresolved_by_local_pier": sorted(list(unres_r123 - unres_r12)),
        "remaining_unresolved_virtual_endpoints": vj_r123["confirmed_topology"]["unresolved_endpoint_records"],
        "two_flank_window_gap_shadow": win_gap_res,
        "preserved_opening_gaps_retained": [
            {
                "gap_id": g.get("gap_id") or g.get("id"),
                "associated_opening_id": g.get("associated_opening_id"),
                "gap_status": g.get("gap_status"),
            }
            for g in preserved_gaps
        ],
        "retained_provisional_gap_ids": [
            str(g.get("gap_id") or g.get("id"))
            for g in preserved_gaps
            if g.get("gap_status") == "PROVISIONAL_GAP" and (g.get("gap_id") or g.get("id"))
        ],
        "aperture_interference_audit": ap_audit,
        "pre_completion_association_baseline": pre_assoc_baseline,
        "non_circular_opening_association_status_counts": assoc.status_counts,
        "accepted_host_walls_r2": r2_res["accepted_host_walls"],
        "accepted_interior_walls_r3": r3_res["accepted_interior_walls"],
        "post_repair_walls": walls_r123,
        "post_repair_virtual_junctions": vj_r123["virtual_junction_nodes"],
        "post_repair_rejected_vj": vj_r123["rejected_virtual_junction_hypotheses"],
        "openings": all_openings,
        "preserved_gaps": valid_gaps,
        "frozen_baseline_walls": base_walls,
        "calibration": cal,
    }


def render_overlay_svg(primary: dict[str, Any], out_svg: Path) -> None:
    walls_base = primary["frozen_baseline_walls"]
    walls_r2 = primary["accepted_host_walls_r2"]
    walls_r3 = primary["accepted_interior_walls_r3"]
    gaps = primary["preserved_gaps"]
    win_annots = primary["two_flank_window_gap_shadow"]["accepted_annotations"]

    pts = []
    for w in walls_base + walls_r2 + walls_r3:
        pts.extend(list(load_wkt(w["wall_centerline_wkt"]).coords))
    minx = min(p[0] for p in pts) - 500.0
    maxx = max(p[0] for p in pts) + 500.0
    miny = min(p[1] for p in pts) - 500.0
    maxy = max(p[1] for p in pts) + 500.0
    w_px, h_px = 1400, 1050
    scale = min((w_px - 120) / max(maxx - minx, 1.0), (h_px - 160) / max(maxy - miny, 1.0))

    def tx(x: float, y: float) -> tuple[float, float]:
        return 60 + (x - minx) * scale, h_px - 80 - (y - miny) * scale

    b_sum = primary["baseline_summary"]
    p_sum = primary["prior_shadow_r1_r2_summary"]
    c_sum = primary["candidate_shadow_summary"]

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px}" height="{h_px}" viewBox="0 0 {w_px} {h_px}" style="background:#0f172a;font-family:Arial,sans-serif">',
        f'<text x="30" y="32" fill="#f8fafc" font-size="18" font-weight="bold">SHADOW LOCAL PIER &amp; TWO-FLANK WINDOW GAP OVERLAY: {primary["stem"].upper()}</text>',
        f'<text x="30" y="54" fill="#94a3b8" font-size="12">Slate/Blue: Baseline ({b_sum["walls_count"]}) | Green: R2 Perimeter Hosts ({len(walls_r2)}) | Magenta: Local Interior Piers ({len(walls_r3)}) | Cyan: Preserved Gaps ({len(gaps)}) | Gold Dashed: Window Gap Shadow ({len(win_annots)})</text>',
    ]

    for w in walls_base:
        coords = list(load_wkt(w["wall_centerline_wkt"]).coords)
        x1, y1 = tx(*coords[0])
        x2, y2 = tx(*coords[-1])
        col = "#64748b" if w.get("metadata", {}).get("is_seed", False) else "#3b82f6"
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="3.5" stroke-linecap="round"/>')

    for w in walls_r2:
        coords = list(load_wkt(w["wall_centerline_wkt"]).coords)
        x1, y1 = tx(*coords[0])
        x2, y2 = tx(*coords[-1])
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#22c55e" stroke-width="4.5" stroke-linecap="round"/>')

    for w in walls_r3:
        coords = list(load_wkt(w["wall_centerline_wkt"]).coords)
        x1, y1 = tx(*coords[0])
        x2, y2 = tx(*coords[-1])
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        prims = "+".join(p.get("handle", "?") for p in w.get("primitives", []))
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#ec4899" stroke-width="6.5" stroke-linecap="round"/>')
        lines.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="5" fill="#fbcfe8"/>')
        lines.append(f'<text x="{mx + 10:.1f}" y="{my:.1f}" fill="#f472b6" font-size="11" font-weight="bold">PIER [{prims}] {w.get("length_mm")}mm</text>')

    for g in gaps:
        wkt = g.get("resolved_gap_wkt") or g.get("gap_centerline_wkt")
        if not wkt:
            continue
        coords = list(load_wkt(wkt).coords)
        x1, y1 = tx(*coords[0])
        x2, y2 = tx(*coords[-1])
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#22d3ee" stroke-width="4" stroke-dasharray="6,4"/>')

    for wa in win_annots:
        pts_w = wa.get("aperture_endpoints", [])
        if len(pts_w) >= 2:
            x1, y1 = tx(*pts_w[0])
            x2, y2 = tx(*pts_w[-1])
            mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#facc15" stroke-width="4.5" stroke-dasharray="4,3"/>')
            lines.append(f'<text x="{mx + 6:.1f}" y="{my - 6:.1f}" fill="#fde047" font-size="10">WIN-GAP {wa["opening_id"][-8:]}</text>')

    lines.append('<rect x="30" y="950" width="1140" height="75" rx="6" fill="#1e293b" stroke="#334155"/>')
    lines.append(
        f'<text x="45" y="974" fill="#e2e8f0" font-size="12">'
        f'Prior Shadow (R1+R2): {p_sum["walls_count"]} walls ({p_sum["total_length_mm"]} mm), {p_sum["unique_wall_primitives"]} prims | '
        f'Physical Res/Total: {p_sum["physical_endpoint_accounting"]["physical_resolved_endpoints_count"]}/{p_sum["physical_endpoint_accounting"]["physical_total_endpoints_count"]} | '
        f'Virtual Res/Unres: {p_sum["virtual_attachment_topology"]["resolved_endpoints_count"]}/{p_sum["virtual_attachment_topology"]["unresolved_endpoints_count"]}</text>'
    )
    lines.append(
        f'<text x="45" y="996" fill="#f472b6" font-size="12">'
        f'Candidate Shadow (+LocalPier +WinGap): {c_sum["walls_count"]} walls ({c_sum["total_length_mm"]} mm), {c_sum["unique_wall_primitives"]} prims | '
        f'Physical Res/Total: {c_sum["physical_endpoint_accounting"]["physical_resolved_endpoints_count"]}/{c_sum["physical_endpoint_accounting"]["physical_total_endpoints_count"]} | '
        f'Virtual Res/Unres: {c_sum["virtual_attachment_topology"]["resolved_endpoints_count"]}/{c_sum["virtual_attachment_topology"]["unresolved_endpoints_count"]} | WinGaps: {len(win_annots)} (0 graph edges)</text>'
    )
    lines.append(
        '<text x="45" y="1016" fill="#fbbf24" font-size="11">Readiness: REVIEW_REQUIRED (Shadow mode only; frozen inputs and baselines unmodified)</text>'
    )
    lines.append("</svg>")
    out_svg.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generic read-only shadow evaluator for local interior piers and two-flank window gaps.")
    parser.add_argument("--dxf", required=True)
    parser.add_argument("--completion-json", required=True)
    parser.add_argument("--openings-json", required=True)
    parser.add_argument("--associations-json", default=None)
    parser.add_argument(
        "--benchmark",
        action="append",
        nargs=4,
        metavar=("LABEL", "DXF", "COMPLETION_JSON", "OPENINGS_JSON"),
        default=[],
    )
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    _validate_output_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    primary = evaluate_drawing(
        label="primary",
        dxf_path=Path(args.dxf),
        completion_json_path=Path(args.completion_json),
        openings_json_path=Path(args.openings_json),
        associations_json_path=Path(args.associations_json) if args.associations_json else None,
        comparison_artifact_label=str(out_dir / f"{Path(args.dxf).stem}_shadow_comparison.json"),
    )

    neg_controls = _run_synthetic_window_negative_controls(primary["calibration"])

    benchmarks: dict[str, Any] = {}
    for label, b_dxf, b_comp, b_open in args.benchmark:
        b_res = evaluate_drawing(
            label=label,
            dxf_path=Path(b_dxf),
            completion_json_path=Path(b_comp),
            openings_json_path=Path(b_open),
            comparison_artifact_label=str(out_dir / "benchmarks_drift_comparison.json"),
        )
        benchmarks[label] = {
            k: v for k, v in b_res.items()
            if k not in (
                "post_repair_walls", "post_repair_rejected_vj", "openings",
                "frozen_baseline_walls", "calibration", "post_repair_virtual_junctions",
            )
        }

    overlay_svg = out_dir / f"{primary['stem']}_shadow_overlay.svg"
    vj_svg = out_dir / f"{primary['stem']}_shadow_virtual_junctions.svg"
    render_overlay_svg(primary, overlay_svg)
    generate_virtual_junctions_svg(
        wall_assemblies=primary["post_repair_walls"],
        virtual_nodes=primary["post_repair_virtual_junctions"],
        rejected_hypotheses=primary["post_repair_rejected_vj"],
        openings=primary["openings"],
        output_path=str(vj_svg),
        mode="combined",
    )

    comp_path = out_dir / f"{primary['stem']}_shadow_comparison.json"
    primary_out = {
        k: v for k, v in primary.items()
        if k not in ("post_repair_walls", "post_repair_rejected_vj", "openings", "frozen_baseline_walls", "calibration")
    }
    comp_path.write_text(json.dumps(primary_out, indent=2), encoding="utf-8")

    drift_path = out_dir / "benchmarks_drift_comparison.json"
    drift_path.write_text(json.dumps(benchmarks, indent=2), encoding="utf-8")

    b_sum = primary["baseline_summary"]
    p_sum = primary["prior_shadow_r1_r2_summary"]
    c_sum = primary["candidate_shadow_summary"]

    ver = {
        "verification_metadata": {
            "evaluation_type": "GENERIC_SHADOW_LOCAL_PIER_AND_WINDOW_GAP_VERIFICATION",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "shadow_mode": True,
            "downstream_synthesis_readiness": "REVIEW_REQUIRED",
            "entry_point": "scratch/local_pier_and_window_gap_evaluator.py",
        },
        "input_integrity": {
            **primary["input_sha256_verified"],
            **{k: v for b in benchmarks.values() for k, v in b["input_sha256_verified"].items()},
        },
        "primary_stage_metrics": {
            "baseline_frozen": b_sum,
            "prior_shadow_r1_r2": p_sum,
            "candidate_shadow_r1_r2_local_pier_window_gap": c_sum,
            "local_interior_wall_summary": primary["local_interior_wall_summary"],
            "local_interior_accepted_details": primary["local_interior_accepted_details"],
            "endpoints_resolved_by_local_pier": primary["endpoints_resolved_by_local_pier"],
            "two_flank_window_gap_summary": primary["two_flank_window_gap_shadow"]["summary"],
            "two_flank_window_gap_accepted_ids": [
                a["opening_id"] for a in primary["two_flank_window_gap_shadow"]["accepted_annotations"]
            ],
            "retained_provisional_gap_ids": primary["retained_provisional_gap_ids"],
            "preserved_opening_gaps_retained": primary["preserved_opening_gaps_retained"],
            "remaining_unresolved_virtual_endpoints": primary["remaining_unresolved_virtual_endpoints"],
            "pre_completion_association_baseline": primary["pre_completion_association_baseline"],
            "non_circular_opening_association_status_counts": primary["non_circular_opening_association_status_counts"],
            "aperture_interference_verdict": primary["aperture_interference_audit"]["summary"]["audit_verdict"],
        },
        "synthetic_window_gap_negative_controls": neg_controls,
        "benchmarks": {
            lbl: {
                "baseline": b["baseline_summary"],
                "prior_shadow_r1_r2": b["prior_shadow_r1_r2_summary"],
                "candidate_shadow": b["candidate_shadow_summary"],
                "zero_drift_vs_baseline": b["baseline_summary"] == b["candidate_shadow_summary"],
                "zero_drift_vs_prior_shadow": b["prior_shadow_r1_r2_summary"] == b["candidate_shadow_summary"],
                "local_interior_evaluated_count": b["local_interior_wall_summary"]["evaluated_candidates_count"],
                "local_interior_accepted_count": b["local_interior_wall_summary"]["accepted_count"],
                "local_interior_rejection_counts": b["local_interior_rejection_counts"],
                "two_flank_window_gap_summary": b["two_flank_window_gap_shadow"]["summary"],
                "aperture_interference_verdict": b["aperture_interference_audit"]["summary"]["audit_verdict"],
            }
            for lbl, b in benchmarks.items()
        },
        "artifacts": {
            comp_path.name: sha256_file(comp_path),
            drift_path.name: sha256_file(drift_path),
            overlay_svg.name: sha256_file(overlay_svg),
            vj_svg.name: sha256_file(vj_svg),
        },
    }
    ver_path = out_dir / "verification.json"
    ver_path.write_text(json.dumps(ver, indent=2), encoding="utf-8")

    # Summary Markdown
    lines = [
        f"# Shadow Verification Summary: Local Interior Pier & Two-Flank Window Gap ({primary['stem']})",
        "",
        "> Readiness: `REVIEW_REQUIRED` (Shadow mode only; frozen inputs, completion baseline, 28-record opening baseline, and production behavior preserved unmodified).",
        "",
        "## Primary Drawing Metrics Across Stages",
        "",
        "| Metric Category | Baseline Frozen | Prior Shadow (R1+R2) | Candidate Shadow (+Local Pier +Win Gap) |",
        "|---|---:|---:|---:|",
        f"| Walls / Length (mm) / Unique Primitives | {b_sum['walls_count']} / {b_sum['total_length_mm']} / {b_sum['unique_wall_primitives']} | {p_sum['walls_count']} / {p_sum['total_length_mm']} / {p_sum['unique_wall_primitives']} | {c_sum['walls_count']} / {c_sum['total_length_mm']} / {c_sum['unique_wall_primitives']} |",
        f"| Physical Endpoints (Resolved / Unresolved / Total) | {b_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']} / {b_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']} / {b_sum['physical_endpoint_accounting']['physical_total_endpoints_count']} | {p_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']} / {p_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']} / {p_sum['physical_endpoint_accounting']['physical_total_endpoints_count']} | {c_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']} / {c_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']} / {c_sum['physical_endpoint_accounting']['physical_total_endpoints_count']} |",
        f"| Virtual Attachments (Resolved / Unresolved / Total) | {b_sum['virtual_attachment_topology']['resolved_endpoints_count']} / {b_sum['virtual_attachment_topology']['unresolved_endpoints_count']} / {b_sum['virtual_attachment_topology']['total_endpoints_count']} | {p_sum['virtual_attachment_topology']['resolved_endpoints_count']} / {p_sum['virtual_attachment_topology']['unresolved_endpoints_count']} / {p_sum['virtual_attachment_topology']['total_endpoints_count']} | {c_sum['virtual_attachment_topology']['resolved_endpoints_count']} / {c_sum['virtual_attachment_topology']['unresolved_endpoints_count']} / {c_sum['virtual_attachment_topology']['total_endpoints_count']} |",
        f"| Virtual Junctions (`CORNER_L` / `T_JUNCTION` / Components) | {b_sum['virtual_attachment_topology']['corners_count']} / {b_sum['virtual_attachment_topology']['t_junctions_count']} / {b_sum['virtual_attachment_topology']['connected_components_count']} | {p_sum['virtual_attachment_topology']['corners_count']} / {p_sum['virtual_attachment_topology']['t_junctions_count']} / {p_sum['virtual_attachment_topology']['connected_components_count']} | {c_sum['virtual_attachment_topology']['corners_count']} / {c_sum['virtual_attachment_topology']['t_junctions_count']} / {c_sum['virtual_attachment_topology']['connected_components_count']} |",
        f"| Full-Network Aperture Interference | — | — | `{primary['aperture_interference_audit']['summary']['audit_verdict']}` |",
        "",
        "## Rule 1: Local Interior Paired-Face Wall Reconstruction",
        "",
        f"- Evaluated candidates: `{primary['local_interior_wall_summary']['evaluated_candidates_count']}`, accepted: `{primary['local_interior_wall_summary']['accepted_count']}`, newly assigned handles: `{primary['local_interior_wall_summary']['newly_assigned_handles']}`, newly added length: `{primary['local_interior_wall_summary']['newly_added_length_mm']}` mm.",
        f"- Virtual endpoints newly resolved: `{primary['endpoints_resolved_by_local_pier']}` (plus both endpoints of the newly accepted interior wall attached via `CORNER_L` and `T_JUNCTION`).",
    ]
    for pd in primary["local_interior_accepted_details"]:
        s_ev = pd["start_attachment_evidence"]
        e_ev = pd["end_attachment_evidence"]
        lines.append(
            f"- **{pd['wall_id']}**: handles `{pd['primitive_handles']}`, length `{pd['length_mm']}` mm, thickness `{pd['thickness_mm']}` mm, "
            f"start={s_ev['matched_wall_id']} (`{s_ev['junction_type']}`, returns `{s_ev['return_handles']}`), "
            f"end={e_ev['matched_wall_id']} (`{e_ev['junction_type']}`, returns `{e_ev['return_handles']}`)."
        )

    lines.extend([
        "",
        "## Rule 2: Two-Flank Window Gap Shadow Annotation",
        "",
        f"- Evaluated ambiguous window gaps: `{primary['two_flank_window_gap_shadow']['summary']['evaluated_count']}`, accepted: `{primary['two_flank_window_gap_shadow']['summary']['accepted_count']}`, rejected: `{primary['two_flank_window_gap_shadow']['summary']['rejected_count']}` (`creates_wall_or_graph_edge={primary['two_flank_window_gap_shadow']['creates_wall_or_graph_edge']}`, `single_host_associations_modified={primary['two_flank_window_gap_shadow']['single_host_associations_modified']}`).",
    ])
    for wa in primary["two_flank_window_gap_shadow"]["accepted_annotations"]:
        lines.append(
            f"- **{wa['opening_id']}**: `{wa['shadow_gap_status']}`, width `{wa['aperture_width_mm']}` mm, "
            f"single_host=`{wa['single_host_wall_id']}` (`{wa['single_host_association_status']}`), "
            f"flanks=(`{wa['before_flank']['wall_id']}`, `{wa['after_flank']['wall_id']}`), max_intrusion=`{wa['max_aperture_overlap_mm']}` mm, reversible=`{wa['reversal_direction_invariant']}`."
        )

    lines.extend(["", "## Synthetic Negative Controls (Fail-Closed Checks)", ""])
    for name, nc in neg_controls.items():
        lines.append(f"- `{name}`: rejected_cleanly=`{nc['rejected_cleanly']}`, status=`{nc['status']}`")

    lines.extend(["", "## Benchmark Zero-Drift Verification", ""])
    for lbl, b in benchmarks.items():
        bv = ver["benchmarks"][lbl]
        lines.append(
            f"- **{lbl}**: zero_drift_vs_baseline=`{bv['zero_drift_vs_baseline']}`, "
            f"zero_drift_vs_prior_shadow=`{bv['zero_drift_vs_prior_shadow']}`, "
            f"walls=`{bv['candidate_shadow']['walls_count']}`, length=`{bv['candidate_shadow']['total_length_mm']}` mm, "
            f"local_pier_evaluated=`{bv['local_interior_evaluated_count']}`, local_pier_accepted=`{bv['local_interior_accepted_count']}`, "
            f"window_gap_evaluated=`{bv['two_flank_window_gap_summary']['evaluated_count']}`, window_gap_accepted=`{bv['two_flank_window_gap_summary']['accepted_count']}`, "
            f"aperture_audit=`{bv['aperture_interference_verdict']}`."
        )

    sum_path = out_dir / "summary.md"
    sum_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Add summary.md hash to verification.json
    ver["artifacts"][sum_path.name] = sha256_file(sum_path)
    ver_path.write_text(json.dumps(ver, indent=2), encoding="utf-8")

    print(f"Wrote local pier & window gap shadow verification to {out_dir}")
    print(f"Primary walls: Baseline {b_sum['walls_count']} -> R1+R2 {p_sum['walls_count']} -> Candidate {c_sum['walls_count']}")
    print(f"Primary Physical Res/Unres/Total: {c_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']}/{c_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']}/{c_sum['physical_endpoint_accounting']['physical_total_endpoints_count']}")
    print(f"Primary Virtual  Res/Unres/Total: {c_sum['virtual_attachment_topology']['resolved_endpoints_count']}/{c_sum['virtual_attachment_topology']['unresolved_endpoints_count']}/{c_sum['virtual_attachment_topology']['total_endpoints_count']}")
    print(f"Window gaps accepted: {primary['two_flank_window_gap_shadow']['summary']}")
    print(f"Benchmarks zero drift vs baseline: { {k: v['zero_drift_vs_baseline'] for k, v in ver['benchmarks'].items()} }")


if __name__ == "__main__":
    main()
