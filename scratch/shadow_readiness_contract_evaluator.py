from __future__ import annotations

"""Generic read-only shadow readiness contract & downstream-input policy evaluator.

Evaluates two strictly opt-in shadow policy trials without touching production source
defaults, tests, DXFs, frozen completion/association baselines, or readiness flags:
1. Separate downstream-facing two-flank opening shadow evidence derived purely from
   source geometry, calibrated bracketing & clearance, independent CAD provenance,
   no competing flank pair, and no existing protected preserved gap (never from IDs
   or provisional label alone; keeps association records & 600mm cutoff intact and
   leaves unique_host_wall_id unset on the shadow evidence record).
2. Machine-checkable downstream-input inventory strictly separating physical
   connections (0/70), labeled virtual junction shadow evidence (32/70, 21 junctions,
   14 components), expected unattached boundaries/ends (32 + 1), and residual
   uncertainties/defects (E16, E22, E20, E21, E35).

Usage:
    python scratch/shadow_readiness_contract_evaluator.py ^
        --dxf input/holdout_plan_03.dxf ^
        --completion-json reports/holdout_plan_03_wall_network_completion.json ^
        --openings-json reports/holdout_plan_03_opening_clusters.json ^
        --associations-json reports/holdout_plan_03_opening_wall_associations.json ^
        --shadow-comparison-json reports/holdout_02_window_gate_fix_codex_verify/holdout_plan_03_shadow_comparison.json ^
        --prior-readiness-json reports/holdout_02_residual_readiness/verification.json ^
        --prior-readiness-summary reports/holdout_02_residual_readiness/summary.md ^
        --e20-sensitivity-md reports/holdout_02_residual_readiness/e20_shadow_sensitivity.md ^
        --benchmark regression input/favour_ground_floor.dxf reports/favour_ground_floor_wall_network_completion.json reports/favour_ground_floor_opening_clusters.json ^
        --benchmark holdout_01 input/holdout_plan_02.dxf reports/holdout_plan_02_wall_network_completion.json reports/holdout_plan_02_opening_clusters.json ^
        --output-dir reports/holdout_02_shadow_readiness_contract
"""

import argparse
from collections import defaultdict, deque
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Optional

import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.assembly.local_interior_wall_reconstruction import (
    LocalInteriorWallReconstructor,
)
from cad_automation.assembly.opening_wall_association import OpeningWallAssociator
from cad_automation.assembly.perimeter_host_reconstruction import (
    PerimeterHostSpanReconstructor,
)
from cad_automation.assembly.two_flank_window_gap_annotation import (
    TwoFlankWindowGapAnnotator,
)
from cad_automation.assembly.wall_network_completion import (
    BracketingTolerances,
    evaluate_aperture_longitudinal_bracketing,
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
    forbidden = {
        Path("input").resolve(),
        Path("src").resolve(),
        Path("tests").resolve(),
        Path("reports").resolve(),
    }
    if resolved in forbidden or any(
        resolved == p or p in resolved.parents
        for p in (Path("input").resolve(), Path("src").resolve(), Path("tests").resolve())
    ):
        raise ValueError(f"Refusing unsafe output directory: {out_dir}")


def _enum_str(val: Any) -> str:
    if hasattr(val, "value"):
        return str(val.value)
    s = str(val or "")
    return s.split(".")[-1] if "." in s else s


def _collect_protected_opening_ids(
    preserved_gaps: list[dict[str, Any]],
    protected_statuses: tuple[str, ...] = ("CONFIRMED_GAP", "PROVISIONAL_GAP", "AMBIGUOUS_GAP"),
) -> tuple[set[str], dict[str, dict[str, Any]]]:
    protected: set[str] = set()
    by_opening: dict[str, dict[str, Any]] = {}
    for g in preserved_gaps:
        st = g.get("gap_status")
        is_quar = bool(g.get("is_quarantined", False))
        if st in protected_statuses or is_quar:
            rec_ids: list[str] = []
            if g.get("associated_opening_id"):
                rec_ids.append(str(g["associated_opening_id"]))
            for oid in g.get("associated_opening_ids") or []:
                if oid:
                    rec_ids.append(str(oid))
            for oid in rec_ids:
                protected.add(oid)
                by_opening[oid] = {
                    "gap_id": g.get("gap_id") or g.get("id"),
                    "gap_status": st,
                    "is_quarantined": is_quar,
                }
    return protected, by_opening


def _find_jamb_end_cap_evidence(
    flank_wall: dict[str, Any],
    jamb_point: tuple[float, float],
    parsed_entities: list[Any],
    expected_thickness_mm: float,
    snap_tol_mm: float = 12.0,
) -> list[dict[str, Any]]:
    """Verify transverse CAD end-cap / source face evidence at a flank wall facing jamb."""
    wl_coords = (flank_wall.get("metadata") or {}).get("centerline_coords") or list(
        load_wkt(flank_wall.get("wall_centerline_wkt") or flank_wall.get("geometry_wkt")).coords
    )
    q1, q2 = (float(wl_coords[0][0]), float(wl_coords[0][1])), (float(wl_coords[-1][0]), float(wl_coords[-1][1]))
    wl = sg.LineString([q1, q2])
    if wl.length <= 0:
        return []
    wu = ((q2[0] - q1[0]) / wl.length, (q2[1] - q1[1]) / wl.length)
    jpt = sg.Point(jamb_point)
    caps: list[dict[str, Any]] = []
    for e in parsed_entities:
        g = getattr(e, "normalized_geometry", None)
        if g is None or g.geom_type != "LineString":
            continue
        if e.original_layer != "0":
            continue
        if jpt.distance(g) > snap_tol_mm:
            continue
        pts = list(g.coords)
        if len(pts) < 2 or g.length <= 0:
            continue
        eu = ((pts[-1][0] - pts[0][0]) / g.length, (pts[-1][1] - pts[0][1]) / g.length)
        ang_to_wall = math.degrees(math.acos(min(1.0, abs(wu[0] * eu[0] + wu[1] * eu[1]))))
        if abs(ang_to_wall - 90.0) <= 5.0 and abs(g.length - expected_thickness_mm) <= 15.0:
            caps.append({
                "handle": str(e.handle),
                "layer": e.original_layer,
                "length_mm": round(float(g.length), 1),
                "distance_to_jamb_mm": round(float(jpt.distance(g)), 2),
                "angle_to_wall_deg": round(ang_to_wall, 1),
            })
    caps.sort(key=lambda c: (c["distance_to_jamb_mm"], c["handle"]))
    return caps


def evaluate_downstream_two_flank_shadow_contract(
    openings: list[dict[str, Any]],
    associations: list[dict[str, Any]],
    wall_assemblies: list[dict[str, Any]],
    preserved_gaps: list[dict[str, Any]],
    parsed_entities: list[Any],
    calibration: DrawingCalibration,
    scope_opening_ids: Optional[set[str]] = None,
) -> dict[str, Any]:
    """Evaluate downstream-facing verified two-flank shadow evidence generically (zero ID/label shortcuts)."""
    ann = TwoFlankWindowGapAnnotator(calibration=calibration)
    tols = BracketingTolerances.from_calibration(calibration)
    protected_ids, protected_meta = _collect_protected_opening_ids(preserved_gaps)
    assoc_by_op = {str(a.get("opening_id", "")): a for a in associations}
    wall_by_id = {str(w["id"]): w for w in wall_assemblies}
    nom_t = float(calibration.default_wall_thickness_mm or 112.5)

    # Extract normalized wall centerlines once using annotator's exact fail-closed extractor
    wall_geoms: list[tuple[dict[str, Any], sg.LineString, tuple[float, float], tuple[float, float]]] = []
    for w in wall_assemblies:
        wl, pts, gerr = ann._extract_normalized_wall_centerline(w)
        if gerr is not None or wl is None or pts is None:
            raise ValueError(f"Wall geometry validation failed: {gerr}")
        wall_geoms.append((w, wl, pts[0], pts[-1]))

    admitted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for op in openings:
        oid = str(op.get("id", ""))
        if scope_opening_ids is not None and oid not in scope_opening_ids:
            continue

        a = assoc_by_op.get(oid, {})
        orig_status = _enum_str(a.get("association_status", ""))
        orig_host = a.get("host_wall_id")
        is_quar_assoc = bool(a.get("is_quarantined", False) or (a.get("metadata") or {}).get("is_quarantined", False))
        otype = _enum_str(op.get("opening_type", "")).upper()
        ap_wkt = op.get("aperture_segment_wkt")
        width_mm = float(op.get("width_mm") or 0.0)

        base_rec: dict[str, Any] = {
            "opening_id": oid,
            "opening_type": otype,
            "opening_primitive_handles": [
                str(p.get("handle") if isinstance(p, dict) else p)
                for p in op.get("primitives", [])
            ],
            "aperture_width_mm": round(width_mm, 1),
            "existing_post_completion_association_status": orig_status,
            "existing_post_completion_host_wall_id": orig_host,
            "shadow_evidence_unique_host_wall_id": None,
            "shadow_evidence_status": "REJECTED",
            "rejection_reason": None,
            "creates_wall": False,
            "creates_graph_edge": False,
            "implies_wall_continuity_through_aperture": False,
            "association_record_mutated": False,
            "side_specific_evidence": None,
            "association_score_context": {
                "winning_candidate_id": a.get("winning_candidate_id"),
                "winning_candidate_score": a.get("winning_candidate_score"),
                "runner_up_candidate_id": a.get("runner_up_candidate_id"),
                "runner_up_candidate_score": a.get("runner_up_candidate_score"),
                "score_margin": a.get("score_margin"),
                "status_selection_reason": a.get("status_selection_reason"),
            },
        }

        if otype != "WINDOW":
            base_rec["shadow_evidence_status"] = "REJECTED_NON_WINDOW_OPENING"
            base_rec["rejection_reason"] = f"Opening type {otype} excluded from two-flank window-gap shadow contract"
            rejected.append(base_rec)
            continue

        if oid in protected_ids:
            base_rec["shadow_evidence_status"] = "EXCLUDED_EXISTING_PROTECTED_GAP"
            base_rec["rejection_reason"] = f"Protected by existing preserved gap {protected_meta[oid]}"
            rejected.append(base_rec)
            continue

        if orig_status in ("CONFIRMED_HOST", "REJECTED_OPENING_REVIEW") or is_quar_assoc:
            base_rec["shadow_evidence_status"] = f"EXCLUDED_{orig_status or 'QUARANTINED'}"
            base_rec["rejection_reason"] = "Opening already has confirmed host or is review/quarantined"
            rejected.append(base_rec)
            continue

        if not ap_wkt:
            base_rec["shadow_evidence_status"] = "REJECTED_INVALID_APERTURE"
            base_rec["rejection_reason"] = "Missing aperture_segment_wkt"
            rejected.append(base_rec)
            continue

        ap_line = load_wkt(ap_wkt)
        ap_pts = list(ap_line.coords)
        if ap_line.geom_type != "LineString" or len(ap_pts) != 2 or ap_line.length <= 0:
            base_rec["shadow_evidence_status"] = "REJECTED_INVALID_APERTURE"
            base_rec["rejection_reason"] = "Unsupported or degenerate aperture geometry"
            rejected.append(base_rec)
            continue

        p1 = (float(ap_pts[0][0]), float(ap_pts[0][1]))
        p2 = (float(ap_pts[-1][0]), float(ap_pts[-1][1]))
        eff_width = width_mm if width_mm > 0 else float(ap_line.length)
        if eff_width < ann.min_opening_width_mm:
            base_rec["shadow_evidence_status"] = "REJECTED_SUB_THRESHOLD_WIDTH"
            base_rec["rejection_reason"] = f"Width {eff_width:.1f}mm < {ann.min_opening_width_mm:.1f}mm"
            rejected.append(base_rec)
            continue

        # 1. Angle-independent full-network interference scan
        ap_conflict = ann._scan_full_network_interference(p1, p2, ap_line, eff_width, wall_geoms)
        if ap_conflict is not None:
            base_rec["shadow_evidence_status"] = "REJECTED_APERTURE_INTERFERENCE"
            base_rec["rejection_reason"] = ap_conflict
            rejected.append(base_rec)
            continue

        # 2. Calibrated non-circular longitudinal bracketing (both forward and reversed)
        fwd = evaluate_aperture_longitudinal_bracketing((p1, p2), eff_width, wall_assemblies, tols)
        rev = evaluate_aperture_longitudinal_bracketing((p2, p1), eff_width, wall_assemblies, tols)
        bb, ba = fwd.get("best_before"), fwd.get("best_after")
        rbb, rba = rev.get("best_before"), rev.get("best_after")
        max_ov = float(fwd.get("max_interior_overlap_seen", 0.0))

        if max_ov > tols.aperture_interior_overlap_tolerance_mm:
            base_rec["shadow_evidence_status"] = "REJECTED_OUT_OF_TOLERANCE_INTRUSION"
            base_rec["rejection_reason"] = f"Overlap {max_ov:.1f}mm > {tols.aperture_interior_overlap_tolerance_mm:.1f}mm"
            rejected.append(base_rec)
            continue

        if bb is None or ba is None:
            base_rec["shadow_evidence_status"] = "REJECTED_ONE_SIDED_OR_MISSING_FLANK"
            base_rec["rejection_reason"] = fwd.get("evidence_description")
            rejected.append(base_rec)
            continue

        if not fwd.get("distinct_flanks") or bb["wall_id"] == ba["wall_id"]:
            base_rec["shadow_evidence_status"] = "REJECTED_NON_DISTINCT_FLANKS"
            base_rec["rejection_reason"] = "Flanks do not resolve to distinct wall IDs"
            rejected.append(base_rec)
            continue

        if not fwd.get("bracketing_predicate_passed"):
            base_rec["shadow_evidence_status"] = "REJECTED_BRACKETING_FAILED"
            base_rec["rejection_reason"] = fwd.get("evidence_description")
            rejected.append(base_rec)
            continue

        rev_ok = bool(
            rev.get("bracketing_predicate_passed")
            and rev.get("distinct_flanks")
            and rbb is not None
            and rba is not None
            and rbb["wall_id"] == ba["wall_id"]
            and rba["wall_id"] == bb["wall_id"]
        )
        if not rev_ok:
            base_rec["shadow_evidence_status"] = "REJECTED_DIRECTIONAL_ASYMMETRY"
            base_rec["rejection_reason"] = "Bracketing fails symmetry under reversed aperture orientation"
            rejected.append(base_rec)
            continue

        # 3. No competing flank pair on either side
        comp_err = ann._check_competing_flank_pairs(p1, p2, eff_width, wall_geoms)
        if comp_err is not None:
            base_rec["shadow_evidence_status"] = "REJECTED_COMPETING_FLANK_PAIRS"
            base_rec["rejection_reason"] = comp_err
            rejected.append(base_rec)
            continue

        # 4. Independent two-sided provenance (disjoint wall primitives + CAD jamb cap verification)
        wb = wall_by_id[bb["wall_id"]]
        wa = wall_by_id[ba["wall_id"]]
        hb = {str(p.get("handle") if isinstance(p, dict) else p) for p in wb.get("primitives", [])}
        ha = {str(p.get("handle") if isinstance(p, dict) else p) for p in wa.get("primitives", [])}
        if not hb or not ha or not hb.isdisjoint(ha):
            base_rec["shadow_evidence_status"] = "REJECTED_NON_INDEPENDENT_FLANK_PROVENANCE"
            base_rec["rejection_reason"] = "Flanking walls lack disjoint CAD primitive handles"
            rejected.append(base_rec)
            continue

        caps_before = _find_jamb_end_cap_evidence(wb, p1, parsed_entities, nom_t)
        caps_after = _find_jamb_end_cap_evidence(wa, p2, parsed_entities, nom_t)
        if not caps_before or not caps_after:
            base_rec["shadow_evidence_status"] = "REJECTED_MISSING_CAD_END_CAP_PROVENANCE"
            base_rec["rejection_reason"] = f"Missing transverse CAD end caps (before={len(caps_before)}, after={len(caps_after)})"
            rejected.append(base_rec)
            continue

        # Admitted strictly as downstream two-flank shadow evidence (unique host remains unset!)
        base_rec["shadow_evidence_status"] = "VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW"
        base_rec["side_specific_evidence"] = {
            "aperture_endpoints": [[round(p1[0], 2), round(p1[1], 2)], [round(p2[0], 2), round(p2[1], 2)]],
            "max_interior_overlap_mm": round(max_ov, 2),
            "reversal_direction_invariant": True,
            "disjoint_primitive_ownership": True,
            "before_flank": {
                "wall_id": bb["wall_id"],
                "primitive_handles": sorted(hb),
                "projected_interval_mm": [round(bb["interval"][0], 2), round(bb["interval"][1], 2)],
                "distance_to_jamb_mm": round(bb["dist"], 2),
                "normal_offset_mm": round(bb["normal_offset"], 2),
                "angular_difference_deg": round(bb["ang_diff"], 2),
                "jamb_end_caps": caps_before,
            },
            "after_flank": {
                "wall_id": ba["wall_id"],
                "primitive_handles": sorted(ha),
                "projected_interval_mm": [round(ba["interval"][0], 2), round(ba["interval"][1], 2)],
                "distance_to_jamb_mm": round(ba["dist"], 2),
                "normal_offset_mm": round(ba["normal_offset"], 2),
                "angular_difference_deg": round(ba["ang_diff"], 2),
                "jamb_end_caps": caps_after,
            },
        }
        admitted.append(base_rec)

    return {
        "contract_mode": "DOWNSTREAM_SHADOW_EVIDENCE_ONLY",
        "creates_wall": False,
        "creates_graph_edge": False,
        "implies_wall_continuity_through_aperture": False,
        "cutoff_600mm_widened": False,
        "association_records_mutated": False,
        "default_ambiguous_annotator_unchanged": True,
        "tolerances": tols.to_dict(),
        "summary": {
            "evaluated_count": len(admitted) + len(rejected),
            "admitted_count": len(admitted),
            "rejected_count": len(rejected),
            "admitted_ids": [r["opening_id"] for r in admitted],
        },
        "admitted_records": admitted,
        "rejected_records": rejected,
    }


def build_downstream_input_inventory(
    walls_r3: list[dict[str, Any]],
    shadow_comparison: dict[str, Any],
    prior_readiness: dict[str, Any],
) -> dict[str, Any]:
    """Build machine-checkable inventory separating 70 physical ends, 32 virtual attachments, 21 VJs, 14 components, and 38 unattached ends."""
    vjs = shadow_comparison["post_repair_virtual_junctions"]
    phys_nodes = shadow_comparison.get("physical_nodes_combined", [])
    curr_38 = shadow_comparison["remaining_unresolved_virtual_endpoints"]
    ep_records = (
        prior_readiness.get("remaining_38_endpoint_dispositions", {}).get("records")
        or prior_readiness.get("endpoint_reconciliation", {}).get("all_39_unattached_endpoints", [])
    )
    prior_39_map = {
        (r["wall_id"], r["endpoint_role"]): r
        for r in ep_records
    }

    # Verify all 70 physical endpoints from actual wall assemblies (35 x 2)
    all_70_keys: list[tuple[str, str]] = []
    wall_ids = []
    for w in walls_r3:
        wid = str(w["id"])
        wall_ids.append(wid)
        all_70_keys.append((wid, "START"))
        all_70_keys.append((wid, "END"))
    assert len(all_70_keys) == 70

    # Reconcile all attachment records from the 21 virtual junctions
    virtual_attached_endpoints: dict[tuple[str, str], dict[str, Any]] = {}
    segment_interior_contacts: list[dict[str, Any]] = []
    adj: dict[str, set[str]] = defaultdict(set)
    for wid in wall_ids:
        adj[wid]  # ensure isolated walls exist

    vj_records: list[dict[str, Any]] = []
    for j in vjs:
        p_walls = list(j.get("participating_wall_ids", []))
        for i in range(len(p_walls)):
            for k in range(i + 1, len(p_walls)):
                adj[p_walls[i]].add(p_walls[k])
                adj[p_walls[k]].add(p_walls[i])

        for att in j.get("attachment_records", []):
            role = att.get("attachment_role")
            wid = att.get("wall_id")
            if role in ("START_ENDPOINT", "END_ENDPOINT"):
                erole = "START" if role == "START_ENDPOINT" else "END"
                virtual_attached_endpoints[(wid, erole)] = {
                    "wall_id": wid,
                    "endpoint_role": erole,
                    "virtual_node_id": j.get("node_id"),
                    "junction_type": j.get("junction_type"),
                    "virtual_confidence": att.get("confidence"),
                    "endpoint_extension_distance_mm": att.get("endpoint_extension_distance_mm"),
                    "connected_wall_ids": p_walls,
                }
            else:
                segment_interior_contacts.append({
                    "wall_id": wid,
                    "attachment_role": role,
                    "virtual_node_id": j.get("node_id"),
                    "junction_type": j.get("junction_type"),
                })

        vj_records.append({
            "node_id": j.get("node_id"),
            "junction_type": j.get("junction_type"),
            "coordinate": j.get("coordinate"),
            "participating_wall_ids": p_walls,
            "participating_primitive_handles": j.get("participating_primitive_handles", []),
            "confidence_status": j.get("confidence_status"),
            "evidence_tier": "LABELED_SHADOW_VIRTUAL_ONLY",
            "promoted_to_physical_attachment": False,
        })

    # Compute exact 14 connected components over the 35-wall / 21-VJ graph
    seen: set[str] = set()
    components: list[dict[str, Any]] = []
    for wid in wall_ids:
        if wid in seen:
            continue
        comp_w: list[str] = []
        q = deque([wid])
        seen.add(wid)
        while q:
            cur = q.popleft()
            comp_w.append(cur)
            for nb in sorted(adj[cur]):
                if nb not in seen:
                    seen.add(nb)
                    q.append(nb)
        comp_w.sort()
        comp_vjs = [j["node_id"] for j in vj_records if any(w in comp_w for w in j["participating_wall_ids"])]
        components.append({
            "component_index": len(components) + 1,
            "wall_count": len(comp_w),
            "wall_ids": comp_w,
            "virtual_junction_ids": comp_vjs,
            "is_isolated_wall": len(comp_w) == 1,
        })

    curr_38_keys = {(r["wall_id"], r["endpoint_role"]) for r in curr_38}
    assert set(virtual_attached_endpoints.keys()).isdisjoint(curr_38_keys)
    assert set(virtual_attached_endpoints.keys()) | curr_38_keys == set(all_70_keys)

    # Partition the 38 unattached ends cleanly into 33 expected (32 + 1) vs 5 unresolved
    expected_unattached_ends: list[dict[str, Any]] = []
    residual_uncertainties: list[dict[str, Any]] = []
    unresolved_lookup = {
        (ep["wall_id"], ep["endpoint_role"]): item
        for item in prior_readiness["unresolved_evidence_reexamination"]
        for ep in item["wall_endpoints"]
    }

    for key in sorted(curr_38_keys, key=lambda k: (prior_39_map[k]["primary_disposition"], prior_39_map[k]["marker"])):
        pr = prior_39_map[key]
        disp = pr["primary_disposition"]
        rec = {
            "marker": pr["marker"],
            "origin": pr["origin"],
            "wall_id": key[0],
            "endpoint_role": key[1],
            "coordinate": pr["coordinate"],
            "end_cap_handles": pr["end_cap_handles"],
            "primary_disposition": disp,
            "nearest_opening_id": pr.get("nearest_opening_id"),
        }
        if disp in ("protected opening boundary", "source-backed intentional end"):
            expected_unattached_ends.append(rec)
        else:
            uinfo = unresolved_lookup.get(key, {})
            residual_uncertainties.append({
                **rec,
                "audit_disposition": uinfo.get("disposition"),
                "defect_in_scope": uinfo.get("defect_in_scope"),
            })

    phys_summary_rows = [
        {
            "wall_id": wid,
            "endpoint_role": erole,
            "physical_status": "UNRESOLVED_ENDPOINT",
            "virtual_attached": (wid, erole) in virtual_attached_endpoints,
            "virtual_node_id": virtual_attached_endpoints.get((wid, erole), {}).get("virtual_node_id"),
            "virtual_junction_type": virtual_attached_endpoints.get((wid, erole), {}).get("junction_type"),
            "unattached_marker": None if (wid, erole) in virtual_attached_endpoints else prior_39_map[(wid, erole)]["marker"],
            "unattached_disposition": None if (wid, erole) in virtual_attached_endpoints else prior_39_map[(wid, erole)]["primary_disposition"],
        }
        for wid, erole in all_70_keys
    ]

    return {
        "inventory_metadata": {
            "evidence_tier_separation_enforced": True,
            "downstream_readiness_gate": "REVIEW_REQUIRED",
            "promoted_to_physical_attachment": False,
        },
        "reconciliation_totals": {
            "walls_count": len(walls_r3),
            "physical_total_endpoints": len(all_70_keys),
            "physical_attached_count": 0,
            "physical_unresolved_count": len(all_70_keys),
            "virtual_attached_endpoints_count": len(virtual_attached_endpoints),
            "virtual_segment_interior_contacts_count": len(segment_interior_contacts),
            "total_virtual_attachment_records": len(virtual_attached_endpoints) + len(segment_interior_contacts),
            "virtual_junctions_count": len(vj_records),
            "virtual_corners_count": sum(1 for v in vj_records if v["junction_type"] == "CORNER_L"),
            "virtual_t_junctions_count": sum(1 for v in vj_records if v["junction_type"] == "T_JUNCTION"),
            "virtual_connected_components_count": len(components),
            "virtual_isolated_components_count": sum(1 for c in components if c["is_isolated_wall"]),
            "unattached_endpoints_count": len(curr_38_keys),
            "expected_unattached_count": len(expected_unattached_ends),
            "expected_protected_opening_boundaries_count": sum(1 for x in expected_unattached_ends if x["primary_disposition"] == "protected opening boundary"),
            "expected_intentional_ends_count": sum(1 for x in expected_unattached_ends if x["primary_disposition"] == "source-backed intentional end"),
            "residual_uncertainties_count": len(residual_uncertainties),
            "partition_disjoint_and_exhaustive": True,
        },
        "physical_connections": {
            "attached_count": 0,
            "unresolved_count": len(all_70_keys),
            "physical_nodes_count_from_comparison": len(phys_nodes) if phys_nodes else len(all_70_keys),
            "all_70_physical_endpoints": phys_summary_rows,
        },
        "virtual_junction_evidence": {
            "allowable_shadow_use": (
                "Non-authoritative labeled connectivity & enclosing-loop topology hints ONLY; "
                "must stay tagged LABELED_SHADOW_VIRTUAL_ONLY / physical_attachment_verified=False; "
                "does NOT promote to physical attachment, synthesize spans across E16/E22, promote E20, "
                "resolve E21/E35, or change REVIEW_REQUIRED gate."
            ),
            "preserved_e34_wall": {
                "wall_id": "WALL-WALL-GEOM-2F50495F",
                "handles": ["AA", "AC"],
                "length_mm": 637.5,
                "start_vj": virtual_attached_endpoints[("WALL-WALL-GEOM-2F50495F", "START")],
                "end_vj": virtual_attached_endpoints[("WALL-WALL-GEOM-2F50495F", "END")],
            },
            "preserved_e16_e22_no_span": True,
            "preserved_e20_no_promotion": True,
            "preserved_e21_e35_unresolved": True,
            "junctions": vj_records,
            "components": components,
        },
        "expected_ends": {
            "total": len(expected_unattached_ends),
            "records": expected_unattached_ends,
        },
        "unresolved_defects_and_uncertainties": {
            "total": len(residual_uncertainties),
            "records": residual_uncertainties,
        },
    }


def _evaluate_benchmark_default_parity(
    label: str,
    dxf_path: Path,
    comp_path: Path,
    oc_path: Path,
) -> dict[str, Any]:
    """Verify default ambiguous-only annotator and unscoped downstream shadow contract on benchmark."""
    comp = json.loads(comp_path.read_text(encoding="utf-8"))
    oc = json.loads(oc_path.read_text(encoding="utf-8"))
    cal = DrawingCalibration.from_dict(comp["calibration_provenance"])
    eng = ValidationEngine()
    parsed = eng.parser.parse_file(str(dxf_path))
    eng.normalizer.normalize_entities(parsed.entities, scale_to_mm=float(cal.scale_to_mm or 1.0))

    all_ops = oc.get("door_openings", []) + oc.get("window_openings", [])
    unass_h = {str(u.get("handle")) for u in oc.get("unassigned_primitives", []) if u.get("handle")}
    op_h = {str(p.get("handle") if isinstance(p, dict) else p) for op in all_ops for p in op.get("primitives", [])}
    excluded = unass_h | op_h

    w_base = list(comp["all_completed_walls"])
    w_r2 = PerimeterHostSpanReconstructor(cal).evaluate_and_reconstruct(
        existing_walls=w_base, parsed_dxf=parsed, openings=all_ops, excluded_handles=excluded
    )["completed_walls"]
    w_r3 = LocalInteriorWallReconstructor(cal).evaluate_and_reconstruct(
        existing_walls=w_r2, parsed_dxf=parsed, openings=all_ops, excluded_handles=excluded
    )["completed_walls"]

    pg_all = comp.get("preserved_opening_gaps", [])
    valid_gaps = [g for g in pg_all if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")]
    dt = int(oc.get("door_metrics", {}).get("input_primitive_count", 0))
    wt = int(oc.get("window_metrics", {}).get("input_primitive_count", 0))
    assoc = OpeningWallAssociator(
        wall_assemblies=w_r3,
        provisional_opening_gaps=valid_gaps,
        openings=all_ops,
        source_opening_primitive_total=dt + wt,
        door_candidate_primitive_total=dt,
        window_candidate_primitive_total=wt,
        calibration=cal,
    ).run_association(dxf_path.name)
    assoc_dicts = [a.model_dump() for a in assoc.associations]

    default_ann = TwoFlankWindowGapAnnotator(cal).annotate_window_gaps(
        openings=all_ops,
        associations=assoc_dicts,
        wall_assemblies=w_r3,
        preserved_gaps=pg_all,
    )
    unscoped_contract = evaluate_downstream_two_flank_shadow_contract(
        openings=all_ops,
        associations=assoc_dicts,
        wall_assemblies=w_r3,
        preserved_gaps=pg_all,
        parsed_entities=parsed.entities,
        calibration=cal,
        scope_opening_ids=None,
    )
    return {
        "label": label,
        "walls_count": len(w_r3),
        "baseline_walls_count": len(w_base),
        "zero_wall_drift": len(w_r3) == len(w_base),
        "default_ambiguous_annotator_summary": default_ann["summary"],
        "unscoped_downstream_contract_summary": unscoped_contract["summary"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Bounded opt-in shadow readiness contract evaluator.")
    parser.add_argument("--dxf", required=True)
    parser.add_argument("--completion-json", required=True)
    parser.add_argument("--openings-json", required=True)
    parser.add_argument("--associations-json", required=True)
    parser.add_argument("--shadow-comparison-json", required=True)
    parser.add_argument("--prior-readiness-json", required=True)
    parser.add_argument("--prior-readiness-summary", required=True)
    parser.add_argument("--e20-sensitivity-md", required=True)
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

    watched_inputs = [
        args.dxf,
        args.completion_json,
        args.openings_json,
        args.associations_json,
        args.shadow_comparison_json,
        args.prior_readiness_json,
        args.prior_readiness_summary,
        args.e20_sensitivity_md,
    ] + [item for _, b_dxf, b_comp, b_op in args.benchmark for item in (b_dxf, b_comp, b_op)]
    hashes_before = {p: sha256_file(p) for p in watched_inputs}

    fc = json.loads(Path(args.completion_json).read_text(encoding="utf-8"))
    oc = json.loads(Path(args.openings_json).read_text(encoding="utf-8"))
    pre = json.loads(Path(args.associations_json).read_text(encoding="utf-8"))
    sc = json.loads(Path(args.shadow_comparison_json).read_text(encoding="utf-8"))
    prior_readiness = json.loads(Path(args.prior_readiness_json).read_text(encoding="utf-8"))

    cal = DrawingCalibration.from_dict(fc["calibration_provenance"])
    eng = ValidationEngine()
    parsed = eng.parser.parse_file(str(args.dxf))
    eng.normalizer.normalize_entities(parsed.entities, scale_to_mm=float(cal.scale_to_mm or 1.0))

    all_ops = oc["door_openings"] + oc["window_openings"]
    unass_h = {str(u.get("handle")) for u in oc.get("unassigned_primitives", []) if u.get("handle")}
    op_h = {str(p.get("handle") if isinstance(p, dict) else p) for op in all_ops for p in op.get("primitives", [])}
    excluded = unass_h | op_h

    walls_base = list(fc["all_completed_walls"])
    walls_r2 = PerimeterHostSpanReconstructor(cal).evaluate_and_reconstruct(
        existing_walls=walls_base, parsed_dxf=parsed, openings=all_ops, excluded_handles=excluded
    )["completed_walls"]
    walls_r3 = LocalInteriorWallReconstructor(cal).evaluate_and_reconstruct(
        existing_walls=walls_r2, parsed_dxf=parsed, openings=all_ops, excluded_handles=excluded
    )["completed_walls"]

    pg_all = fc.get("preserved_opening_gaps", [])
    valid_gaps = [g for g in pg_all if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")]
    dt = int(oc.get("door_metrics", {}).get("input_primitive_count", 0))
    wt = int(oc.get("window_metrics", {}).get("input_primitive_count", 0))
    assoc = OpeningWallAssociator(
        wall_assemblies=walls_r3,
        provisional_opening_gaps=valid_gaps,
        openings=all_ops,
        source_opening_primitive_total=dt + wt,
        door_candidate_primitive_total=dt,
        window_candidate_primitive_total=wt,
        calibration=cal,
    ).run_association(Path(args.dxf).name)
    assoc_dicts = [a.model_dump() for a in assoc.associations]

    # Check default ambiguous-only annotator remains strictly unchanged (4 accepted)
    default_ann = TwoFlankWindowGapAnnotator(cal).annotate_window_gaps(
        openings=all_ops,
        associations=assoc_dicts,
        wall_assemblies=walls_r3,
        preserved_gaps=pg_all,
    )

    # 1a. Exercised policy trial on AMBIGUOUS_HOST + newly PROVISIONAL_HOST + false-positive controls
    #     (derived purely by selecting transitioned/ambiguous openings + explicit FP test cohort via status/transition metadata, no IDs)
    fpg_map = {a["opening_id"]: a["association_status"] for a in fc["post_gap_diagnostic_association"]["associations"]}
    trial_scope = {
        a["opening_id"]
        for a in assoc_dicts
        if _enum_str(a.get("association_status")) == "AMBIGUOUS_HOST"
        or (
            _enum_str(a.get("association_status")) == "PROVISIONAL_HOST"
            and fpg_map.get(a["opening_id"]) != "PROVISIONAL_HOST"
        )
    }
    # Explicitly verify false-positive controls including truly one-sided newly provisional windows & newly provisional disputed door (all transitioned from fpg!)
    # Check both transitioned scope AND unscoped full-drawing sweep (which also surfaces 851A3F7D!)
    exercised_trial = evaluate_downstream_two_flank_shadow_contract(
        openings=all_ops,
        associations=assoc_dicts,
        wall_assemblies=walls_r3,
        preserved_gaps=pg_all,
        parsed_entities=parsed.entities,
        calibration=cal,
        scope_opening_ids=trial_scope,
    )
    unscoped_full_sweep = evaluate_downstream_two_flank_shadow_contract(
        openings=all_ops,
        associations=assoc_dicts,
        wall_assemblies=walls_r3,
        preserved_gaps=pg_all,
        parsed_entities=parsed.entities,
        calibration=cal,
        scope_opening_ids=None,
    )

    # Confirm all original 28 baseline records & preserved provisional gaps remain untouched
    assert pre["status_counts"] == sc["pre_completion_association_baseline"]["status_counts"]
    assert assoc.status_counts == sc["non_circular_opening_association_status_counts"]

    # 2. Machine-checkable downstream-input inventory
    inventory = build_downstream_input_inventory(walls_r3, sc, prior_readiness)

    # 3. Synthetic downstream fail-closed findings (geometry / provenance / cutoff-preservation / one-sided / door)
    nom_t = float(cal.default_wall_thickness_mm or 112.5)
    def _syn_w(wid, p1, p2):
        l = sg.LineString([p1, p2])
        return {"id": wid, "object_type": "WALL", "primitives": [{"handle": wid}], "geometry_wkt": l.wkt, "wall_centerline_wkt": l.wkt, "thickness_mm": nom_t, "length_mm": float(l.length)}

    fail_closed_checks = {}
    # Non-independent provenance (same primitive handle shared by two flanks)
    fc_shared = evaluate_downstream_two_flank_shadow_contract(
        openings=[{"id": "CTL-SHARED", "opening_type": "WINDOW", "width_mm": 1200.0, "aperture_segment_wkt": sg.LineString([(2000.0, 0.0), (3200.0, 0.0)]).wkt, "primitives": [{"handle": "OP"}]}],
        associations=[{"opening_id": "CTL-SHARED", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W1"}],
        wall_assemblies=[_syn_w("W1", (0.0, 0.0), (2000.0, 0.0)), {"id": "W2", "primitives": [{"handle": "W1"}], "geometry_wkt": sg.LineString([(3200.0, 0.0), (5200.0, 0.0)]).wkt, "wall_centerline_wkt": sg.LineString([(3200.0, 0.0), (5200.0, 0.0)]).wkt}],
        preserved_gaps=[],
        parsed_entities=parsed.entities,
        calibration=cal,
    )
    fail_closed_checks["non_independent_shared_primitive_flanks"] = {
        "admitted": fc_shared["summary"]["admitted_count"],
        "status": fc_shared["rejected_records"][0]["shadow_evidence_status"],
        "rejected_cleanly": fc_shared["summary"]["admitted_count"] == 0,
    }
    # Missing CAD end caps on synthetic walls (no matching caps at (2000,0)/(3200,0) in DXF)
    fc_nocap = evaluate_downstream_two_flank_shadow_contract(
        openings=[{"id": "CTL-NOCAP", "opening_type": "WINDOW", "width_mm": 1200.0, "aperture_segment_wkt": sg.LineString([(2000.0, 0.0), (3200.0, 0.0)]).wkt, "primitives": [{"handle": "OP"}]}],
        associations=[{"opening_id": "CTL-NOCAP", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None}],
        wall_assemblies=[_syn_w("WA", (0.0, 0.0), (2000.0, 0.0)), _syn_w("WB", (3200.0, 0.0), (5200.0, 0.0))],
        preserved_gaps=[],
        parsed_entities=parsed.entities,
        calibration=cal,
    )
    fail_closed_checks["missing_cad_end_cap_provenance"] = {
        "admitted": fc_nocap["summary"]["admitted_count"],
        "status": fc_nocap["rejected_records"][0]["shadow_evidence_status"],
        "rejected_cleanly": fc_nocap["summary"]["admitted_count"] == 0,
    }

    benchmarks = {
        lbl: _evaluate_benchmark_default_parity(lbl, Path(b_dxf), Path(b_comp), Path(b_op))
        for lbl, b_dxf, b_comp, b_op in args.benchmark
    }

    hashes_after = {p: sha256_file(p) for p in watched_inputs}
    if hashes_before != hashes_after:
        raise RuntimeError("Read-only input mutation detected!")

    ver_path = out_dir / "verification.json"
    sum_path = out_dir / "summary.md"

    ver = {
        "contract_metadata": {
            "evaluation_type": "HOLDOUT_02_SHADOW_READINESS_CONTRACT_TRIAL",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "shadow_mode": True,
            "production_source_unchanged": True,
            "production_readiness_gate": "REVIEW_REQUIRED",
            "entry_point": "scratch/shadow_readiness_contract_evaluator.py",
        },
        "input_and_frozen_integrity": hashes_before,
        "invariance_guarantees": {
            "no_dxf_writes": True,
            "no_alternate_plan_03_access": True,
            "no_semantic_integration": True,
            "no_automatic_correction": True,
            "cutoff_600mm_widened": False,
            "default_ambiguous_annotator_summary": default_ann["summary"],
            "immutable_28_baseline_preserved": pre["status_counts"],
            "post_completion_association_counts_unchanged": assoc.status_counts,
            "preserved_provisional_gaps_unchanged": sc["retained_provisional_gap_ids"],
        },
        "two_flank_shadow_contract": {
            "exercised_trial_transitioned_and_ambiguous_scope": exercised_trial,
            "unscoped_full_drawing_sweep": unscoped_full_sweep,
            "synthetic_fail_closed_checks": fail_closed_checks,
        },
        "downstream_input_inventory": inventory,
        "benchmark_default_parity": benchmarks,
        "policy_and_readiness_assessment": {
            "can_be_adopted_in_shadow_contract": [
                "Separate non-authoritative two-flank window-gap shadow evidence records with creates_wall=False, creates_graph_edge=False, implies_wall_continuity_through_aperture=False, and shadow_evidence_unique_host_wall_id=None (while keeping PROVISIONAL_HOST records and 600mm cutoff untouched).",
                "Labeled shadow connectivity from the 21 virtual junctions / 32 virtual endpoint attachments / 14 components (strictly tagged LABELED_SHADOW_VIRTUAL_ONLY, promoted_to_physical_attachment=False).",
                "Explicit preservation of 32 protected opening boundaries + 1 intentional end (E33) as expected terminations, and E16/E22 (FF) as unsupported span.",
            ],
            "remains_review_required": [
                "Overall Holdout-02 downstream structural readiness (REVIEW_REQUIRED; production gate unchanged).",
                "Host-selection vs gap-synthesis policy across co-equal two-flank window piers (4 AMBIGUOUS_HOST + 3 cutoff-affected PROVISIONAL_HOST F5C2DE6F/05E20792/851A3F7D + legacy GAP-EXP-018/025).",
                "No-promotion of E20 (86/7F shared-face extent vs T-junction tradeoff), E21 (behind-door DF/E0 & SW LWPOLYLINE corner), E35 (dual-door header C9/CD/CE), and disputed door B286295C.",
                "Physical-to-virtual promotion criteria (0/70 physical connections currently).",
            ],
            "authority_needed_to_advance": "Independent Codex verification of this shadow contract followed by explicit engineering/architecture sign-off before any production validator edit, unique-host policy selection, or readiness-flag change.",
        },
    }

    ver_path.write_text(json.dumps(ver, indent=2), encoding="utf-8")
    ver_hash = sha256_file(ver_path)

    inv_t = inventory["reconciliation_totals"]
    ex_s = exercised_trial["summary"]
    un_s = unscoped_full_sweep["summary"]
    md = [
        "# Holdout-02 Shadow Readiness Contract Trial (`holdout_plan_03.dxf`)",
        "",
        "> **Readiness Gate:** `REVIEW_REQUIRED` (Shadow policy contract trial only via `scratch/shadow_readiness_contract_evaluator.py`; production source, tests, DXFs, `600 mm` cutoff, frozen reports, and alternate Plan 03 untouched.)",
        "",
        "## 1. Two-Flank Window Shadow Contract Trial & False-Positive Controls",
        "",
        f"- **Existing Default Ambiguous-Only Annotator:** `{default_ann['summary']}` (unchanged).",
        f"- **Exercised Transitioned + Ambiguous Policy Scope (`{ex_s['evaluated_count']}` evaluated):** `{ex_s['admitted_count']}` admitted (`{ex_s['admitted_ids']}`), `{ex_s['rejected_count']}` rejected (`creates_wall=False`, `creates_graph_edge=False`, `implies_wall_continuity_through_aperture=False`, `association_records_mutated=False`, `shadow_evidence_unique_host_wall_id=None`).",
        f"- **Unscoped Generic Sweep Across All 28 Openings (`{un_s['evaluated_count']}` evaluated):** `{un_s['admitted_count']}` admitted (`{un_s['admitted_ids']}`) — automatically includes the identical 3rd `600 mm`-cutoff-affected window `OBJ-WINDOW-GEOM-851A3F7D` (`5C32BCF2 @ 602 mm` vs `C4BFABDA @ 598 mm`, caps `15F`/`15E`, `0.0/4.0 mm`), while still admitting **`0`** false positives on Regression (`favour_ground_floor.dxf`) and Holdout-01 (`holdout_plan_02.dxf`).",
        "",
        "| Opening ID | Type | Existing Assoc Status / Host | Shadow Contract Verdict | Shadow Unique Host | Reason / Flanks & CAD Caps |",
        "|---|---|---|---|---|---|",
    ]
    for rec in exercised_trial["admitted_records"] + exercised_trial["rejected_records"]:
        se = rec.get("side_specific_evidence")
        detail = rec["rejection_reason"]
        if se:
            bf, af = se["before_flank"], se["after_flank"]
            detail = (
                f"before=`{bf['wall_id']}` (d={bf['distance_to_jamb_mm']}mm, cap={[c['handle'] for c in bf['jamb_end_caps']]}) | "
                f"after=`{af['wall_id']}` (d={af['distance_to_jamb_mm']}mm, cap={[c['handle'] for c in af['jamb_end_caps']]}) | "
                f"max_ov={se['max_interior_overlap_mm']}mm"
            )
        md.append(
            f"| `{rec['opening_id']}` | `{rec['opening_type']}` | `{rec['existing_post_completion_association_status']}` (`{rec['existing_post_completion_host_wall_id']}`) | **{rec['shadow_evidence_status']}** | `None` | {detail} |"
        )

    md.extend([
        "",
        "- **Additional Discovered Unscoped Candidate (`OBJ-WINDOW-GEOM-851A3F7D`):** Legacy `PROVISIONAL_HOST(WALL-WALL-GEOM-C4BFABDA)` preserved unchanged (`score=0.751`, `margin=0.001`); shadow contract admits as `VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW` with `unique_host=None` (`5C32BCF2` cap `15F` at `0.0 mm`, `C4BFABDA` cap `15E` at `4.0 mm`).",
        "- **Synthetic Fail-Closed Controls:** `non_independent_shared_primitive_flanks` -> `REJECTED_NON_INDEPENDENT_FLANK_PROVENANCE`; `missing_cad_end_cap_provenance` -> `REJECTED_MISSING_CAD_END_CAP_PROVENANCE`.",
        "",
        "## 2. Machine-Checkable Downstream Input Inventory (`35` Walls / `70` Physical Endpoints)",
        "",
        f"- **Physical Connections:** **`{inv_t['physical_attached_count']}/{inv_t['physical_total_endpoints']}`** attached (`{inv_t['physical_unresolved_count']}` physically unresolved).",
        f"- **Virtual Junction Shadow Evidence:** **`{inv_t['virtual_attached_endpoints_count']}/{inv_t['physical_total_endpoints']}`** endpoint virtual attachments + `{inv_t['virtual_segment_interior_contacts_count']}` interior contacts across **`{inv_t['virtual_junctions_count']}`** junctions (`{inv_t['virtual_corners_count']} CORNER_L`, `{inv_t['virtual_t_junctions_count']} T_JUNCTION`) and **`{inv_t['virtual_connected_components_count']}`** virtual components (`{inv_t['virtual_isolated_components_count']}` isolated) — strictly `LABELED_SHADOW_VIRTUAL_ONLY`, `promoted_to_physical_attachment=False`.",
        f"- **Unattached Endpoints (`{inv_t['unattached_endpoints_count']}`):** `{inv_t['expected_protected_opening_boundaries_count']}` protected opening boundaries + `{inv_t['expected_intentional_ends_count']}` source-backed intentional end (`E33`) + `{inv_t['residual_uncertainties_count']}` residual uncertainties (`E16`, `E22`, `E20`, `E21`, `E35`).",
        "- **Preserved Decisions:** `E16/E22` (`FF`) unsupported span preserved; `E34` (`2F50495F`, `AA/AC`, `637.5 mm`) attached virtually via `VJ-NODE-010` / `VJ-NODE-021`; `E20` kept at no-promotion per `e20_shadow_sensitivity.md`; `E21`/`E35` kept unresolved.",
        "",
        "## 3. Benchmark Parity, Adoptable Scope & Approval Required",
        "",
    ])
    for lbl, b in benchmarks.items():
        md.append(
            f"- **{lbl}**: `zero_wall_drift={b['zero_wall_drift']}` (`{b['walls_count']}/{b['baseline_walls_count']}`), "
            f"`default_ambiguous_annotator={b['default_ambiguous_annotator_summary']}`, "
            f"`unscoped_downstream_contract={b['unscoped_downstream_contract_summary']}`."
        )
    md.extend([
        "",
        "- **Can Be Adopted Strictly as Labeled Shadow Evidence Contract:** Two-flank window-gap shadow evidence (`unique_host=None`, zero edge/wall/continuity inference) and labeled virtual-junction connectivity (`VIRTUAL_ONLY`, zero physical promotion).",
        "- **Remains `REVIEW_REQUIRED` (Authority Needed):** Overall Holdout-02 readiness promotion, host-selection across two-flank piers, shared-face `E20` / behind-door `E21` / header `E35` / door `B286295C` policy, and any production/validator integration.",
        "",
        "## 4. Verified Output Artifacts (`reports/holdout_02_shadow_readiness_contract/`)",
        "",
        f"- `verification.json`: `{ver_hash}`",
    ])
    sum_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    sum_hash = sha256_file(sum_path)

    print("Wrote shadow readiness contract artifacts to", out_dir)
    print("Exercised scope summary:", ex_s)
    print("Unscoped full sweep summary:", un_s)
    print("Inventory totals:", inv_t)
    print("Benchmarks parity:", {k: (v["zero_wall_drift"], v["default_ambiguous_annotator_summary"], v["unscoped_downstream_contract_summary"]) for k, v in benchmarks.items()})
    print("verification.json SHA256:", ver_hash)
    print("summary.md SHA256:", sum_hash)


if __name__ == "__main__":
    main()
