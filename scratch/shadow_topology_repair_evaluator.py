from __future__ import annotations

"""Generic, read-only-input shadow topology repair evaluator.

Evaluates two generic geometry/topology repair stages strictly in shadow mode against
frozen wall-network completion baselines:
1. Bounded overshoot corner vs. T-junction reclassification using CAD source-face turns.
2. Local perimeter host span reconstruction across T-junction mouths.

Safety guarantees:
- All input DXF and JSON paths must be supplied explicitly via CLI flags; no drawing IDs,
  file paths, or entity handles are hardcoded in acceptance logic.
- All input files are opened read-only and SHA-256 verified before and after evaluation.
- Outputs are written exclusively to a dedicated new comparison folder (--output-dir);
  frozen baselines, DXFs, and production modules are never modified.
- Downstream readiness remains explicitly flagged REVIEW_REQUIRED.

Example usage:
    python scratch/shadow_topology_repair_evaluator.py ^
        --dxf input/holdout_plan_03.dxf ^
        --completion-json reports/holdout_plan_03_wall_network_completion.json ^
        --openings-json reports/holdout_plan_03_opening_clusters.json ^
        --associations-json reports/holdout_plan_03_opening_wall_associations.json ^
        --benchmark regression input/favour_ground_floor.dxf reports/favour_ground_floor_wall_network_completion.json reports/favour_ground_floor_opening_clusters.json ^
        --benchmark holdout_01 input/holdout_plan_02.dxf reports/holdout_plan_02_wall_network_completion.json reports/holdout_plan_02_opening_clusters.json ^
        --output-dir reports/holdout_02_topology_shadow_repair_rerun
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Optional

from shapely.wkt import loads as load_wkt

from cad_automation.assembly.completion_audits import audit_full_network_aperture_interference
from cad_automation.assembly.opening_wall_association import OpeningWallAssociator
from cad_automation.assembly.perimeter_host_reconstruction import PerimeterHostSpanReconstructor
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
    forbidden_roots = {Path("input").resolve(), Path("src").resolve(), Path("tests").resolve(), Path("reports").resolve()}
    if resolved in forbidden_roots or any(resolved == p or p in resolved.parents for p in (Path("input").resolve(), Path("src").resolve(), Path("tests").resolve())):
        raise ValueError(f"Refusing unsafe output directory: {out_dir}")
    if out_dir.exists():
        existing_files = list(out_dir.iterdir())
        if any(p.name.endswith("_wall_network_completion.json") or p.name.endswith(".dxf") for p in existing_files):
            raise ValueError(f"Output directory contains baseline artifacts; pass a clean comparison folder: {out_dir}")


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


def evaluate_drawing(
    label: str,
    dxf_path: Path,
    completion_json_path: Path,
    openings_json_path: Path,
    associations_json_path: Optional[Path] = None,
    comparison_artifact_label: str = "shadow_comparison.json",
) -> dict[str, Any]:
    """Run generic read-only two-stage shadow evaluation on one drawing."""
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

    # Stage 0: Frozen baseline virtual topology (no DXF source-face reclassification)
    vj_base = vjr.reconstruct(
        wall_assemblies=base_walls,
        openings=all_openings,
        excluded_handles=excluded_handles,
    )

    # Stage 1: Repair 1 only (generic bounded overshoot corner reclassification)
    vj_r1 = vjr.reconstruct(
        wall_assemblies=base_walls,
        openings=all_openings,
        excluded_handles=excluded_handles,
        parsed_dxf=parsed,
        enable_overshoot_corner_reclassification=True,
    )

    # Stage 2: Generic local perimeter host span reconstruction across T-mouths
    host_rec = PerimeterHostSpanReconstructor(calibration=cal)
    r2_res = host_rec.evaluate_and_reconstruct(
        existing_walls=base_walls,
        parsed_dxf=parsed,
        openings=all_openings,
        excluded_handles=excluded_handles,
    )

    repaired_walls = r2_res["completed_walls"]
    vj_r1_r2 = vjr.reconstruct(
        wall_assemblies=repaired_walls,
        openings=all_openings,
        excluded_handles=excluded_handles,
        parsed_dxf=parsed,
        enable_overshoot_corner_reclassification=True,
    )

    # Full-network aperture interference check
    shadow_comp_stub = {
        "filename": comp.get("filename"),
        "source_sha256": comp.get("source_sha256"),
        "all_completed_walls": repaired_walls,
        "newly_accepted_walls": list(comp.get("newly_accepted_walls", [])) + r2_res["accepted_host_walls"],
        "dependency_artifacts": comp.get("dependency_artifacts", {}),
        "evaluation_phase": "SHADOW_TOPOLOGY_REPAIR_EVAL",
    }
    ap_audit = audit_full_network_aperture_interference(
        completion_data=shadow_comp_stub,
        parsed_dxf=parsed,
        openings_data=oc,
        producing_artifact_path=comparison_artifact_label,
        phase_label="SHADOW_TOPOLOGY_REPAIR_EVAL",
    )

    # Non-circular post-repair opening association using existing preserved gaps only
    preserved_gaps = comp.get("preserved_opening_gaps", [])
    valid_gaps = [
        g for g in preserved_gaps
        if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")
    ]
    door_cand_total = int(oc.get("door_metrics", {}).get("input_primitive_count", 0))
    win_cand_total = int(oc.get("window_metrics", {}).get("input_primitive_count", 0))
    assoc = OpeningWallAssociator(
        wall_assemblies=repaired_walls,
        provisional_opening_gaps=valid_gaps,
        openings=all_openings,
        source_opening_primitive_total=door_cand_total + win_cand_total,
        door_candidate_primitive_total=door_cand_total,
        window_candidate_primitive_total=win_cand_total,
        calibration=cal,
    ).run_association(filename=os.path.basename(str(dxf_path)))

    pre_assoc_baseline = None
    if associations_json_path is not None:
        assoc_raw = json.loads(associations_json_path.read_text(encoding="utf-8"))
        pre_assoc_baseline = {
            "path": str(associations_json_path),
            "sha256": sha256_file(associations_json_path),
            "total_openings_evaluated": assoc_raw.get("total_openings_evaluated"),
            "status_counts": assoc_raw.get("status_counts"),
        }

    # Physical and virtual endpoint deltas
    base_unres = {(r["wall_id"], r["endpoint_role"]) for r in vj_base["confirmed_topology"]["unresolved_endpoint_records"]}
    r1_unres = {(r["wall_id"], r["endpoint_role"]) for r in vj_r1["confirmed_topology"]["unresolved_endpoint_records"]}
    r12_unres = {(r["wall_id"], r["endpoint_role"]) for r in vj_r1_r2["confirmed_topology"]["unresolved_endpoint_records"]}

    completed_primitive_handles = sorted({
        str(p.get("handle") if isinstance(p, dict) else p)
        for w in repaired_walls
        for p in w.get("primitives", [])
    })

    # Re-verify inputs remained strictly untouched
    for p_str, exp_hash in input_hashes_before.items():
        if sha256_file(p_str) != exp_hash:
            raise RuntimeError(f"Read-only input invariance violated on {p_str}")

    return {
        "label": label,
        "stem": dxf_path.stem,
        "dxf_path": str(dxf_path),
        "input_sha256_verified": input_hashes_before,
        "baseline_summary": summarize_topology(vj_base, base_walls),
        "repair1_only_summary": summarize_topology(vj_r1, base_walls),
        "repair1_plus_repair2_summary": summarize_topology(vj_r1_r2, repaired_walls),
        "overshoot_reclassifications_r1_only": vj_r1.get("overshoot_corner_reclassifications", []),
        "overshoot_reclassifications_combined": vj_r1_r2.get("overshoot_corner_reclassifications", []),
        "perimeter_host_summary": r2_res["summary"],
        "accepted_host_walls": r2_res["accepted_host_walls"],
        "all_perimeter_candidates": r2_res["candidate_records"],
        "endpoints_resolved_virtually_by_r1_only": sorted(list(base_unres - r1_unres)),
        "endpoints_resolved_virtually_by_combined": sorted(list(base_unres - r12_unres)),
        "physical_nodes_combined": vj_r1_r2["physical_nodes"],
        "remaining_unresolved_virtual_endpoints_combined": vj_r1_r2["confirmed_topology"]["unresolved_endpoint_records"],
        "completed_wall_ids": [w["id"] for w in repaired_walls],
        "completed_wall_primitive_handles": completed_primitive_handles,
        "aperture_interference_audit": ap_audit,
        "pre_completion_association_baseline": pre_assoc_baseline,
        "frozen_post_gap_association_status_counts": comp.get("post_gap_diagnostic_association", {}).get("status_counts"),
        "non_circular_opening_association_status_counts": assoc.status_counts,
        "post_repair_virtual_junctions": vj_r1_r2["virtual_junction_nodes"],
        "post_repair_walls": repaired_walls,
        "post_repair_rejected_vj": vj_r1_r2["rejected_virtual_junction_hypotheses"],
        "openings": all_openings,
        "preserved_gaps": valid_gaps,
        "frozen_baseline_walls": base_walls,
    }


def render_before_after_overlay_svg(primary: dict[str, Any], out_svg: Path) -> None:
    walls_base = primary["frozen_baseline_walls"]
    walls_new = primary["accepted_host_walls"]
    gaps = primary["preserved_gaps"]
    reclasses = primary["overshoot_reclassifications_combined"]

    pts = []
    for w in walls_base + walls_new:
        line = load_wkt(w["wall_centerline_wkt"])
        pts.extend(list(line.coords))
    minx = min(p[0] for p in pts) - 500.0
    maxx = max(p[0] for p in pts) + 500.0
    miny = min(p[1] for p in pts) - 500.0
    maxy = max(p[1] for p in pts) + 500.0
    w_px, h_px = 1400, 1050
    scale = min((w_px - 120) / max(maxx - minx, 1.0), (h_px - 160) / max(maxy - miny, 1.0))

    def tx(x: float, y: float) -> tuple[float, float]:
        return 60 + (x - minx) * scale, h_px - 80 - (y - miny) * scale

    b_sum = primary["baseline_summary"]
    c_sum = primary["repair1_plus_repair2_summary"]
    b_phys = b_sum["physical_endpoint_accounting"]
    b_virt = b_sum["virtual_attachment_topology"]
    c_phys = c_sum["physical_endpoint_accounting"]
    c_virt = c_sum["virtual_attachment_topology"]

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px}" height="{h_px}" viewBox="0 0 {w_px} {h_px}" style="background:#0f172a;font-family:Arial,sans-serif">',
        f'<text x="30" y="32" fill="#f8fafc" font-size="18" font-weight="bold">SHADOW TOPOLOGY REPAIR OVERLAY: {primary["stem"].upper()}</text>',
        f'<text x="30" y="54" fill="#94a3b8" font-size="12">Slate/Blue: Baseline Walls ({b_sum["walls_count"]}) | Cyan Dashed: Preserved Gaps ({len(gaps)}) | Amber: Overshoot L-Corner Reclass ({len(reclasses)}) | Lime: Local Perimeter Hosts ({len(walls_new)})</text>',
    ]

    for w in walls_base:
        coords = list(load_wkt(w["wall_centerline_wkt"]).coords)
        x1, y1 = tx(*coords[0])
        x2, y2 = tx(*coords[-1])
        is_seed = w.get("metadata", {}).get("is_seed", False)
        col = "#64748b" if is_seed else "#3b82f6"
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="3.5" stroke-linecap="round"/>')

    for g in gaps:
        wkt = g.get("resolved_gap_wkt") or g.get("gap_centerline_wkt")
        if wkt:
            coords = list(load_wkt(wkt).coords)
        elif g.get("start_point") and g.get("end_point"):
            coords = [g["start_point"], g["end_point"]]
        else:
            continue
        x1, y1 = tx(*coords[0])
        x2, y2 = tx(*coords[-1])
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#22d3ee" stroke-width="5" stroke-dasharray="6,4"/>')

    for w in walls_new:
        coords = list(load_wkt(w["wall_centerline_wkt"]).coords)
        x1, y1 = tx(*coords[0])
        x2, y2 = tx(*coords[-1])
        outer_h = w.get("metadata", {}).get("handles_face_outer", ["?"])[0]
        stem_h = w.get("metadata", {}).get("trigger_stem_wall_id", "")[-8:]
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#22c55e" stroke-width="6" stroke-linecap="round"/>')
        lines.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="5" fill="#bbf7d0"/>')
        lines.append(f'<text x="{mx + 8:.1f}" y="{my:.1f}" fill="#86efac" font-size="11" font-weight="bold">HOST {outer_h} (T:{stem_h})</text>')

    for rc in reclasses:
        cx, cy = tx(*rc["coordinate"])
        lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="11" fill="none" stroke="#f59e0b" stroke-width="3"/>')
        lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#fbbf24"/>')
        lines.append(f'<text x="{cx + 14:.1f}" y="{cy - 8:.1f}" fill="#fcd34d" font-size="12" font-weight="bold">CORNER_L RECLASS (overshoot {rc["overshoot_mm"]}mm)</text>')

    lines.append('<rect x="30" y="950" width="1080" height="75" rx="6" fill="#1e293b" stroke="#334155"/>')
    lines.append(
        f'<text x="45" y="974" fill="#e2e8f0" font-size="12">'
        f'Baseline: {b_sum["walls_count"]} walls ({b_sum["total_length_mm"]} mm), {b_sum["unique_wall_primitives"]} prims | '
        f'Physical: {b_phys["physical_resolved_endpoints_count"]}/{b_phys["physical_unresolved_endpoints_count"]} of {b_phys["physical_total_endpoints_count"]} | '
        f'Virtual: {b_virt["resolved_endpoints_count"]}/{b_virt["unresolved_endpoints_count"]} of {b_virt["total_endpoints_count"]} ({b_virt["corners_count"]} L, {b_virt["t_junctions_count"]} T)</text>'
    )
    lines.append(
        f'<text x="45" y="996" fill="#86efac" font-size="12">'
        f'Shadow R1+R2: {c_sum["walls_count"]} walls ({c_sum["total_length_mm"]} mm), {c_sum["unique_wall_primitives"]} prims | '
        f'Physical: {c_phys["physical_resolved_endpoints_count"]}/{c_phys["physical_unresolved_endpoints_count"]} of {c_phys["physical_total_endpoints_count"]} | '
        f'Virtual: {c_virt["resolved_endpoints_count"]}/{c_virt["unresolved_endpoints_count"]} of {c_virt["total_endpoints_count"]} ({c_virt["corners_count"]} L, {c_virt["t_junctions_count"]} T)</text>'
    )
    lines.append(
        '<text x="45" y="1016" fill="#fbbf24" font-size="11">Readiness: REVIEW_REQUIRED (Shadow mode only; frozen inputs and baselines unmodified)</text>'
    )
    lines.append("</svg>")
    out_svg.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generic read-only-input shadow topology repair evaluator.")
    parser.add_argument("--dxf", required=True, help="Authorized primary DXF path")
    parser.add_argument("--completion-json", required=True, help="Frozen primary wall-network completion JSON path")
    parser.add_argument("--openings-json", required=True, help="Authorized primary opening clusters JSON path")
    parser.add_argument("--associations-json", default=None, help="Optional opening-wall associations baseline JSON path")
    parser.add_argument(
        "--benchmark",
        action="append",
        nargs=4,
        metavar=("LABEL", "DXF", "COMPLETION_JSON", "OPENINGS_JSON"),
        default=[],
        help="Optional benchmark drawing quadruple (repeatable) for parity/drift comparison",
    )
    parser.add_argument("--output-dir", required=True, help="New dedicated shadow comparison output folder")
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
            if k not in ("post_repair_walls", "post_repair_rejected_vj", "openings", "frozen_baseline_walls")
        }

    overlay_svg = out_dir / f"{primary['stem']}_shadow_before_after_overlay.svg"
    vj_svg = out_dir / f"{primary['stem']}_shadow_virtual_junctions.svg"
    render_before_after_overlay_svg(primary, overlay_svg)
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
        if k not in ("post_repair_walls", "post_repair_rejected_vj", "openings", "frozen_baseline_walls")
    }
    comp_path.write_text(json.dumps(primary_out, indent=2), encoding="utf-8")

    drift_path = out_dir / "benchmarks_drift_comparison.json"
    drift_path.write_text(json.dumps(benchmarks, indent=2), encoding="utf-8")

    b_sum = primary["baseline_summary"]
    r1_sum = primary["repair1_only_summary"]
    c_sum = primary["repair1_plus_repair2_summary"]

    ver = {
        "verification_metadata": {
            "evaluation_type": "GENERIC_SHADOW_TOPOLOGY_REPAIR_VERIFICATION",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "shadow_mode": True,
            "downstream_synthesis_readiness": "REVIEW_REQUIRED",
            "entry_point": "scratch/shadow_topology_repair_evaluator.py",
        },
        "input_integrity": primary["input_sha256_verified"],
        "primary_before_after_metrics": {
            "baseline_frozen": b_sum,
            "repair_1_only": r1_sum,
            "repair_1_plus_repair_2_shadow": c_sum,
            "pre_completion_association_baseline": primary["pre_completion_association_baseline"],
            "frozen_post_gap_association_status_counts": primary["frozen_post_gap_association_status_counts"],
            "non_circular_opening_association_status_counts": primary["non_circular_opening_association_status_counts"],
            "aperture_interference_verdict": primary["aperture_interference_audit"]["summary"]["audit_verdict"],
        },
        "benchmarks": {
            lbl: {
                "baseline": b["baseline_summary"],
                "shadow": b["repair1_plus_repair2_summary"],
                "zero_drift": b["baseline_summary"] == b["repair1_plus_repair2_summary"],
                "flagged_candidates_count": len(b["all_perimeter_candidates"]),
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

    summary_lines = [
        f"# Generic Shadow Topology Repair Summary ({primary['stem']})",
        "",
        "> Readiness: `REVIEW_REQUIRED` (Shadow evaluation only; inputs verified read-only).",
        "",
        "| Metric Category | Baseline | Repair 1 Only | Repair 1 + Repair 2 |",
        "|---|---:|---:|---:|",
        f"| Walls / Length (mm) / Unique Prims | {b_sum['walls_count']} / {b_sum['total_length_mm']} / {b_sum['unique_wall_primitives']} | {r1_sum['walls_count']} / {r1_sum['total_length_mm']} / {r1_sum['unique_wall_primitives']} | {c_sum['walls_count']} / {c_sum['total_length_mm']} / {c_sum['unique_wall_primitives']} |",
        f"| Physical Endpoints (Resolved / Unresolved / Total) | {b_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']} / {b_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']} / {b_sum['physical_endpoint_accounting']['physical_total_endpoints_count']} | {r1_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']} / {r1_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']} / {r1_sum['physical_endpoint_accounting']['physical_total_endpoints_count']} | {c_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']} / {c_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']} / {c_sum['physical_endpoint_accounting']['physical_total_endpoints_count']} |",
        f"| Virtual Attachments (Resolved / Unresolved / Total) | {b_sum['virtual_attachment_topology']['resolved_endpoints_count']} / {b_sum['virtual_attachment_topology']['unresolved_endpoints_count']} / {b_sum['virtual_attachment_topology']['total_endpoints_count']} | {r1_sum['virtual_attachment_topology']['resolved_endpoints_count']} / {r1_sum['virtual_attachment_topology']['unresolved_endpoints_count']} / {r1_sum['virtual_attachment_topology']['total_endpoints_count']} | {c_sum['virtual_attachment_topology']['resolved_endpoints_count']} / {c_sum['virtual_attachment_topology']['unresolved_endpoints_count']} / {c_sum['virtual_attachment_topology']['total_endpoints_count']} |",
        f"| Virtual Junctions (`CORNER_L` / `T_JUNCTION` / Components) | {b_sum['virtual_attachment_topology']['corners_count']} / {b_sum['virtual_attachment_topology']['t_junctions_count']} / {b_sum['virtual_attachment_topology']['connected_components_count']} | {r1_sum['virtual_attachment_topology']['corners_count']} / {r1_sum['virtual_attachment_topology']['t_junctions_count']} / {r1_sum['virtual_attachment_topology']['connected_components_count']} | {c_sum['virtual_attachment_topology']['corners_count']} / {c_sum['virtual_attachment_topology']['t_junctions_count']} / {c_sum['virtual_attachment_topology']['connected_components_count']} |",
    ]
    (out_dir / "summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    print(f"Wrote generic shadow evaluation artifacts to {out_dir}")
    print(f"Primary Physical Resolved/Unresolved/Total: {c_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']}/{c_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']}/{c_sum['physical_endpoint_accounting']['physical_total_endpoints_count']} vs Baseline {b_sum['physical_endpoint_accounting']['physical_resolved_endpoints_count']}/{b_sum['physical_endpoint_accounting']['physical_unresolved_endpoints_count']}/{b_sum['physical_endpoint_accounting']['physical_total_endpoints_count']}")
    print(f"Primary Virtual  Resolved/Unresolved/Total: {c_sum['virtual_attachment_topology']['resolved_endpoints_count']}/{c_sum['virtual_attachment_topology']['unresolved_endpoints_count']}/{c_sum['virtual_attachment_topology']['total_endpoints_count']} vs Baseline {b_sum['virtual_attachment_topology']['resolved_endpoints_count']}/{b_sum['virtual_attachment_topology']['unresolved_endpoints_count']}/{b_sum['virtual_attachment_topology']['total_endpoints_count']}")
    print(f"Benchmarks zero drift: { {k: v['zero_drift'] for k, v in ver['benchmarks'].items()} }")


if __name__ == "__main__":
    main()
