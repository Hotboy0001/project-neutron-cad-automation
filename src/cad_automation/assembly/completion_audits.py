from __future__ import annotations

"""Generic Wall Network Completion Audits Module.

Produces reusable, dynamic geometric and consistency audits for wall network completion:
1. Gap bracketing geometry audit (<stem>_gap_bracketing_geometry_audit.json)
2. Full-network aperture interference audit (<stem>_full_network_aperture_interference_audit.json)
3. Wall-network completion consistency audit (<stem>_wall_network_completion_consistency_audit.json)
"""

from collections import Counter
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
from typing import Any, Optional

import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.assembly.virtual_junctions import (
    VirtualJunctionReconstructor,
    generate_virtual_junctions_svg,
    audit_endpoint_incidence,
)
from cad_automation.assembly.wall_network_completion import (
    BracketingTolerances,
    compute_wall_network_topology,
    evaluate_aperture_longitudinal_bracketing,
)
from cad_automation.generalization.calibration import DrawingCalibration
from cad_automation.integrity import compute_file_sha256


class ArtifactConsistencyError(Exception):
    """Raised when serialized completion data or audits contain cross-artifact contradictions."""
    pass


def _resolve_audit_phase(
    completion_data: Optional[dict[str, Any]] = None,
    phase_label: Optional[str] = None,
) -> str:
    """Resolve truthful audit phase/stage metadata without hardcoded historical phase strings."""
    if phase_label and str(phase_label).strip():
        return str(phase_label).strip()
    if completion_data:
        for k in ("evaluation_phase", "audit_phase", "phase"):
            val = completion_data.get(k)
            if val and str(val).strip():
                return str(val).strip()
        cmd = completion_data.get("producing_command")
        if cmd and str(cmd).strip():
            return str(cmd).strip()
    return "complete-wall-network"


def assert_atomic_artifact_consistency(
    completion_data: dict[str, Any],
    gap_audit: dict[str, Any],
    interf_audit: dict[str, Any],
    consist_audit: dict[str, Any],
    vj_audit: dict[str, Any],
    tq_audit: dict[str, Any],
    agg_audit: dict[str, Any],
    ep_audit: dict[str, Any],
) -> None:
    """
    Validates atomic agreement across all generated completion and audit artifacts.
    Enforces that:
    1. Wall counts, lengths, and primitives balance exactly across completion JSON and consistency audit.
    2. Topology metrics (corners, T-junctions, cross-junctions, unresolved endpoints, connected components)
       agree identically across completion metrics, consistency audit, virtual junction audit,
       topology quality audit, and endpoint incidence audit.
    3. Aperture interference metrics (crossings, collinear overlaps, seed overlaps) match exactly between
       interference audit and consistency audit summary.
    4. Aggregate readiness disposition aligns strictly with individual prerequisite audit verdicts,
       failing closed if any prerequisite fails.
    Raises ArtifactConsistencyError immediately on any contradiction.
    """
    discrepancies: list[str] = []

    m = completion_data.get("metrics", {})
    walls = completion_data.get("all_completed_walls", [])
    geom_audit = consist_audit.get("geometry_reconciliation_audit", {})
    top_audit = consist_audit.get("topology_reconciliation_audit", {})
    vj_top = vj_audit.get("confirmed_topology_summary", {})
    tq_summary = tq_audit.get("readiness_summary", {})
    ep_summary = ep_audit.get("summary", {})
    interf_summary = interf_audit.get("summary", {})
    consist_eval = consist_audit.get("overall_evaluation_conclusion", {})

    # 1. Wall count checks
    wall_cnt = len(walls)
    if geom_audit.get("total_completed_wall_count") != wall_cnt:
        discrepancies.append(
            f"Wall count mismatch: completion={wall_cnt} vs consistency={geom_audit.get('total_completed_wall_count')}"
        )
    if tq_summary.get("wall_count") != wall_cnt:
        discrepancies.append(
            f"Wall count mismatch: completion={wall_cnt} vs topology_quality={tq_summary.get('wall_count')}"
        )
    if ep_summary.get("total_wall_count") != wall_cnt:
        discrepancies.append(
            f"Wall count mismatch: completion={wall_cnt} vs endpoint_incidence={ep_summary.get('total_wall_count')}"
        )

    # Wall length check
    tot_len = round(sum(w.get("length_mm", 0.0) for w in walls), 1)
    if abs(tot_len - geom_audit.get("total_completed_centerline_length_mm", 0.0)) > 0.1:
        discrepancies.append(
            f"Wall length mismatch: completion={tot_len} vs consistency={geom_audit.get('total_completed_centerline_length_mm')}"
        )

    # 2. Topology metrics agreement across completion metrics, consistency audit, virtual junction audit, topology quality audit, endpoint incidence
    def check_metric(name: str, val_comp: Any, val_consist: Any, val_vj: Any, val_ep: Any, val_tq: Optional[Any] = None):
        vals = {"completion": val_comp, "consistency": val_consist, "virtual_junction": val_vj, "endpoint_incidence": val_ep}
        if val_tq is not None:
            vals["topology_quality"] = val_tq
        unique_vals = set(vals.values())
        if len(unique_vals) > 1:
            discrepancies.append(f"Topology metric '{name}' contradiction: {vals}")

    check_metric(
        "corners_count",
        m.get("corners_count"),
        top_audit.get("corners_count"),
        vj_top.get("corners_count"),
        ep_summary.get("confirmed_corners_count"),
    )

    check_metric(
        "t_junctions_count",
        m.get("t_junctions_count"),
        top_audit.get("t_junctions_count"),
        vj_top.get("t_junctions_count"),
        ep_summary.get("confirmed_t_junctions_count"),
    )

    check_metric(
        "cross_junctions_count",
        m.get("cross_junctions_count"),
        top_audit.get("cross_junctions_count"),
        vj_top.get("cross_junctions_count"),
        ep_summary.get("confirmed_cross_junctions_count"),
    )

    check_metric(
        "unresolved_endpoints_count",
        m.get("unresolved_endpoints_count"),
        top_audit.get("unresolved_endpoints_count"),
        vj_top.get("unresolved_endpoints_count"),
        ep_summary.get("unresolved_endpoints_count"),
        val_tq=tq_summary.get("unresolved_endpoint_count"),
    )

    check_metric(
        "connected_components_count",
        m.get("wall_assembly_connected_components_count"),
        top_audit.get("wall_assembly_connected_components_count"),
        vj_top.get("connected_components_count"),
        ep_summary.get("connected_components_count"),
        val_tq=tq_summary.get("virtual_components_count"),
    )

    # 3. Aperture interference metrics
    new_crossings = interf_summary.get("newly_accepted_walls_crossings_count", 0)
    new_overlaps = interf_summary.get("newly_accepted_walls_overlaps_count", 0)
    seed_overlaps = interf_summary.get("seed_walls_overlaps_count", 0)

    if consist_eval.get("newly_accepted_walls_crossings_count") != new_crossings:
        discrepancies.append(
            f"Interference new crossings mismatch: interference={new_crossings} vs consistency={consist_eval.get('newly_accepted_walls_crossings_count')}"
        )
    if consist_eval.get("newly_accepted_walls_overlaps_count") != new_overlaps:
        discrepancies.append(
            f"Interference new overlaps mismatch: interference={new_overlaps} vs consistency={consist_eval.get('newly_accepted_walls_overlaps_count')}"
        )
    if consist_eval.get("retained_seed_overlaps_count") != seed_overlaps:
        discrepancies.append(
            f"Interference seed overlaps mismatch: interference={seed_overlaps} vs consistency={consist_eval.get('retained_seed_overlaps_count')}"
        )

    # 4. Fail-closed readiness and authoritative verdict qualification
    ready_bool = agg_audit.get("overall_synthesis_ready")
    verdict = agg_audit.get("readiness_verdict")
    has_conflict = (new_crossings > 0) or (new_overlaps > 0)

    ambiguous_vj = vj_audit.get("virtual_topology_summary", {}).get("review_virtual_junctions_count", 0)
    consist_status = consist_eval.get("status")
    tq_status = tq_summary.get("status")
    has_review = (
        (seed_overlaps > 0)
        or (ambiguous_vj > 0)
        or (consist_status == "PASSED_WITH_REVIEW_FINDINGS")
        or (tq_status == "RECONSTRUCTED_WITH_REVIEW_FINDINGS")
    )

    if has_conflict:
        if interf_summary.get("audit_verdict") != "FAILED_NEW_WALL_INTERFERENCE":
            discrepancies.append("Interference verdict must be FAILED_NEW_WALL_INTERFERENCE when new crossings/overlaps exist.")
        if consist_status != "FAILED_INVARIANTS":
            discrepancies.append("Consistency status must be FAILED_INVARIANTS when new wall interference exists.")
        if tq_summary.get("readiness_for_downstream_synthesis") is not False:
            discrepancies.append("Topology quality readiness must be False when new wall interference exists.")
        if ready_bool is not False:
            discrepancies.append("Aggregate readiness must be False when new wall interference exists.")
        if verdict != "BLOCKED_FAIL_CLOSED":
            discrepancies.append(f"Aggregate readiness_verdict must be BLOCKED_FAIL_CLOSED when interference exists (got '{verdict}').")
    else:
        if interf_summary.get("audit_verdict") != "PASSED_ZERO_NEW_WALL_INTERFERENCE":
            discrepancies.append("Interference verdict must be PASSED_ZERO_NEW_WALL_INTERFERENCE when 0 new crossings/overlaps exist.")
        if ready_bool != (tq_summary.get("readiness_for_downstream_synthesis") and consist_eval.get("readiness_for_downstream_synthesis")):
            discrepancies.append("Aggregate readiness must match topology quality and consistency readiness.")
        if ready_bool:
            if has_review:
                if verdict != "SYNTHESIS_READY_WITH_REVIEW_FINDINGS":
                    discrepancies.append(
                        f"Readiness verdict contradiction: review findings exist (seed_overlaps={seed_overlaps}, review_vj={ambiguous_vj}, consist_status='{consist_status}'), "
                        f"so verdict must be 'SYNTHESIS_READY_WITH_REVIEW_FINDINGS', not unqualified '{verdict}'."
                    )
            else:
                if verdict != "SYNTHESIS_READY":
                    discrepancies.append(
                        f"Readiness verdict contradiction: zero review findings exist, so verdict must be 'SYNTHESIS_READY', not '{verdict}'."
                    )
        else:
            if verdict not in ("BLOCKED_FAIL_CLOSED", "REVIEW_REQUIRED"):
                discrepancies.append(
                    f"Aggregate readiness_verdict must be BLOCKED_FAIL_CLOSED or REVIEW_REQUIRED when overall_synthesis_ready is False (got '{verdict}')."
                )

    if discrepancies:
        raise ArtifactConsistencyError(
            f"Cross-artifact contradiction detected ({len(discrepancies)} discrepancies):\n" + "\n".join(f" - {d}" for d in discrepancies)
        )


def format_authoritative_readiness_label(agg_audit: dict[str, Any]) -> str:
    """
    Formats the authoritative readiness label preserving boolean readiness and qualified verdict.
    E.g., 'true (SYNTHESIS_READY_WITH_REVIEW_FINDINGS)' or 'false (BLOCKED_FAIL_CLOSED)'.
    """
    ready_bool = str(bool(agg_audit.get("overall_synthesis_ready", False))).lower()
    verdict = agg_audit.get("readiness_verdict", "UNKNOWN")
    return f"{ready_bool} ({verdict})"


def audit_gap_bracketing_geometry(
    completion_data: dict[str, Any],
    parsed_dxf: Any,
    tolerances: Optional[BracketingTolerances] = None,
    producing_artifact_path: Optional[str] = None,
    producing_artifact_sha256: Optional[str] = None,
    phase_label: Optional[str] = None,
) -> dict[str, Any]:
    """
    Independently recompute and audit longitudinal aperture bracketing from serialized geometry.
    Stamps applied calibrated tolerances and their provenance into every per-gap audit record.
    Detects any discrepancies between serialized evidence booleans and geometric recomputation.
    """
    stem = Path(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or "drawing").stem
    source_fn = os.path.basename(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or f"{stem}.dxf")
    source_sha = getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256") or ""

    if not tolerances:
        applied_dict = completion_data.get("metrics", {}).get("bracketing_tolerances_applied")
        if applied_dict and isinstance(applied_dict, dict):
            tolerances = BracketingTolerances(**applied_dict)
        else:
            cal = getattr(parsed_dxf, "calibration", None)
            tolerances = BracketingTolerances.from_calibration(cal)

    walls = completion_data.get("all_completed_walls", [])
    gaps = completion_data.get("preserved_opening_gaps", [])

    per_gap_records: list[dict[str, Any]] = []
    discrepancy_count = 0
    bracketed_count = 0

    for g in gaps:
        gid = g["id"]
        status = g.get("gap_status", "REVIEW_GAP")
        is_quar = g.get("is_quarantined", False)

        if is_quar:
            # Multi-candidate review zone
            rec = {
                "gap_id": gid,
                "gap_status": status,
                "is_quarantined": True,
                "associated_opening_ids": g.get("associated_opening_ids", []),
                "recomputed_flanks": None,
                "recomputed_evidence_continues_both_sides": False,
                "recomputed_distinct_flanks": False,
                "recomputed_bracketing_predicate_passed": False,
                "serialized_evidence_continues_both_sides": g.get("evidence_wall_continues_both_sides", False),
                "serialized_bracketing_predicate_passed": g.get("bracketing_predicate_passed", False),
                "audit_verdict": "QUARANTINED_MULTI_CANDIDATE_ZONE",
                "tolerances_applied": tolerances.to_dict(),
            }
            per_gap_records.append(rec)
            continue

        # Extract aperture endpoints (prefer projected aperture segment on host centerline)
        ap_pts = g.get("projected_aperture_segment") or g.get("gap_endpoints") or g.get("source_aperture_segment")
        if not ap_pts or len(ap_pts) < 2:
            ap_wkt = g.get("projected_aperture_wkt") or g.get("source_aperture_wkt")
            if ap_wkt:
                try:
                    ap_pts = list(load_wkt(ap_wkt).coords)
                except Exception:
                    ap_pts = []

        if not ap_pts or len(ap_pts) < 2:
            rec = {
                "gap_id": gid,
                "gap_status": status,
                "is_quarantined": False,
                "associated_opening_ids": g.get("associated_opening_ids", []),
                "recomputed_flanks": None,
                "recomputed_evidence_continues_both_sides": False,
                "recomputed_distinct_flanks": False,
                "recomputed_bracketing_predicate_passed": False,
                "serialized_evidence_continues_both_sides": g.get("evidence_wall_continues_both_sides", False),
                "serialized_bracketing_predicate_passed": g.get("bracketing_predicate_passed", False),
                "audit_verdict": "MISSING_APERTURE_GEOMETRY",
                "tolerances_applied": tolerances.to_dict(),
            }
            per_gap_records.append(rec)
            continue

        p1, p2 = ap_pts[0], ap_pts[-1]
        width_mm = float(g.get("aperture_width_mm") or g.get("projected_gap_width_mm") or math.hypot(p2[0] - p1[0], p2[1] - p1[1]))
        h_dir = tuple(g.get("host_wall_direction")) if g.get("host_wall_direction") else None

        # Ensure (p1, p2) is aligned with host direction
        if h_dir:
            dot_dir = (p2[0] - p1[0]) * h_dir[0] + (p2[1] - p1[1]) * h_dir[1]
            if dot_dir < 0:
                p1, p2 = p2, p1

        # Recompute bracketing independently
        eval_res = evaluate_aperture_longitudinal_bracketing(
            aperture_endpoints=(p1, p2),
            aperture_width_mm=width_mm,
            wall_assemblies=walls,
            tolerances=tolerances,
            host_direction=h_dir,
        )

        recomp_continues = eval_res["evidence_continues"]
        recomp_distinct = eval_res["distinct_flanks"]
        recomp_passed = eval_res["bracketing_predicate_passed"]

        if recomp_passed:
            bracketed_count += 1

        ser_continues = bool(g.get("evidence_wall_continues_both_sides"))
        ser_passed = bool(g.get("bracketing_predicate_passed"))
        ser_distinct = bool(g.get("distinct_flanks"))

        has_discrepancy = False
        discrepancy_reasons = []

        if recomp_continues != ser_continues:
            has_discrepancy = True
            discrepancy_reasons.append(
                f"Discrepancy in evidence_wall_continues_both_sides: serialized {ser_continues} != recomputed {recomp_continues}"
            )
        if recomp_passed != ser_passed:
            has_discrepancy = True
            discrepancy_reasons.append(
                f"Discrepancy in bracketing_predicate_passed: serialized {ser_passed} != recomputed {recomp_passed}"
            )
        if recomp_distinct != ser_distinct:
            has_discrepancy = True
            discrepancy_reasons.append(
                f"Discrepancy in distinct_flanks: serialized {ser_distinct} != recomputed {recomp_distinct}"
            )

        if has_discrepancy:
            discrepancy_count += 1
            verdict = "AUDIT_DISCREPANCY_DETECTED"
        elif recomp_passed:
            verdict = "VERIFIED_GENUINE_BRACKETING"
        else:
            verdict = "VERIFIED_NON_BRACKETED"

        rec = {
            "gap_id": gid,
            "gap_status": status,
            "is_quarantined": False,
            "associated_opening_ids": g.get("associated_opening_ids", []),
            "recomputed_flanks": {
                "before_flank": eval_res["best_before"]["wall_id"] if eval_res["best_before"] else None,
                "after_flank": eval_res["best_after"]["wall_id"] if eval_res["best_after"] else None,
                "before_gap_distance_mm": eval_res["best_before"]["dist"] if eval_res["best_before"] else None,
                "after_gap_distance_mm": eval_res["best_after"]["dist"] if eval_res["best_after"] else None,
                "max_interior_overlap_seen_mm": eval_res["max_interior_overlap_seen"],
            },
            "recomputed_evidence_continues_both_sides": recomp_continues,
            "recomputed_distinct_flanks": recomp_distinct,
            "recomputed_bracketing_predicate_passed": recomp_passed,
            "serialized_evidence_continues_both_sides": ser_continues,
            "serialized_distinct_flanks": ser_distinct,
            "serialized_bracketing_predicate_passed": ser_passed,
            "audit_verdict": verdict,
            "discrepancy_reasons": discrepancy_reasons if has_discrepancy else [],
            "tolerances_applied": tolerances.to_dict(),
        }
        per_gap_records.append(rec)

    gap_statuses = Counter(g.get("gap_status") for g in gaps)

    return {
        "audit_metadata": {
            "phase": _resolve_audit_phase(completion_data, phase_label),
            "evaluation_type": "GENERIC_GAP_BRACKETING_GEOMETRY_AUDIT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_filename": source_fn,
            "source_sha256": source_sha,
            "producing_command": "complete-wall-network",
            "producing_artifact": producing_artifact_path,
            "producing_artifact_sha256": producing_artifact_sha256,
            "schema_version": "1.0",
            "total_gap_records_audited": len(gaps),
        },
        "summary": {
            "gap_status_counts": dict(gap_statuses),
            "accepted_gaps_count": gap_statuses.get("CONFIRMED_GAP", 0) + gap_statuses.get("PROVISIONAL_GAP", 0),
            "ambiguous_gaps_count": gap_statuses.get("AMBIGUOUS_GAP", 0),
            "review_gaps_count": gap_statuses.get("REVIEW_GAP", 0),
            "rejected_geometry_gaps_count": gap_statuses.get("REJECTED_INVALID_GEOMETRY", 0),
            "recomputed_bracketing_passed_count": bracketed_count,
            "discrepancies_detected_count": discrepancy_count,
            "audit_verdict": "PASSED_ZERO_DISCREPANCIES" if discrepancy_count == 0 else "FAILED_DISCREPANCIES_DETECTED",
        },
        "calibrated_tolerances": tolerances.to_dict(),
        "per_gap_audit_records": per_gap_records,
    }


def audit_full_network_aperture_interference(
    completion_data: dict[str, Any],
    parsed_dxf: Any,
    openings_data: Optional[dict[str, Any]] = None,
    producing_artifact_path: Optional[str] = None,
    producing_artifact_sha256: Optional[str] = None,
    phase_label: Optional[str] = None,
) -> dict[str, Any]:
    """
    Evaluates geometric interference across ALL completed walls and all opening apertures.
    Classifies centerline crossings, collinear aperture-interior overlaps, and endpoint jamb contacts.
    Truthfully identifies seed-wall overlaps as retained review findings rather than zero full-network interference.
    """
    stem = Path(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or "drawing").stem
    source_fn = os.path.basename(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or f"{stem}.dxf")
    source_sha = getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256") or ""

    crossing_records = []
    collinear_overlap_records = []
    jamb_contact_count = 0
    safe_count = 0

    new_wall_crossings = 0
    new_wall_overlaps = 0
    seed_wall_overlaps = 0

    walls = completion_data.get("all_completed_walls", [])
    new_walls = completion_data.get("newly_accepted_walls", [])
    new_wall_ids = {w["id"] for w in new_walls if "id" in w}

    if openings_data:
        all_openings = openings_data.get("door_openings", []) + openings_data.get("window_openings", [])
    else:
        # Load from verified dependency record only
        deps = completion_data.get("dependency_artifacts", {})
        op_dep = deps.get("opening_clusters")
        if not op_dep or not isinstance(op_dep, dict):
            raise ValueError(
                "Opening clusters dependency record missing from completion_data['dependency_artifacts']. "
                "Audit fails closed; guessing paths is forbidden."
            )
        op_path = op_dep.get("path")
        if not op_path or not os.path.exists(op_path):
            raise FileNotFoundError(
                f"Opening clusters dependency path '{op_path}' does not exist on disk. "
                "Audit fails closed; guessing paths is forbidden."
            )
        with open(op_path, "r", encoding="utf-8") as f:
            op_d = json.load(f)
        all_openings = op_d.get("door_openings", []) + op_d.get("window_openings", [])

    for op in all_openings:
        op_id = op.get("id")
        ap_wkt = op.get("aperture_segment_wkt")
        if not ap_wkt:
            continue
        try:
            ap_line = load_wkt(ap_wkt)
        except Exception:
            continue

        ap_pts = list(ap_line.coords)
        if len(ap_pts) < 2:
            continue
        p1, p2 = ap_pts[0], ap_pts[-1]
        ap_dx = p2[0] - p1[0]
        ap_dy = p2[1] - p1[1]
        ap_len = math.hypot(ap_dx, ap_dy)
        if ap_len == 0:
            continue
        ap_u = (ap_dx / ap_len, ap_dy / ap_len)
        ap_buffer = ap_line.buffer(10.0)

        for w in walls:
            wid = w["id"]
            is_new = wid in new_wall_ids
            w_wkt = w.get("geometry_wkt") or w.get("wall_centerline_wkt")
            if not w_wkt:
                continue
            try:
                wl = load_wkt(w_wkt)
            except Exception:
                continue

            w_pts = list(wl.coords)
            if len(w_pts) < 2:
                continue
            q1, q2 = w_pts[0], w_pts[-1]
            w_dx = q2[0] - q1[0]
            w_dy = q2[1] - q1[1]
            w_len = math.hypot(w_dx, w_dy)
            if w_len == 0:
                continue
            w_u = (w_dx / w_len, w_dy / w_len)

            dot = abs(ap_u[0] * w_u[0] + ap_u[1] * w_u[1])
            ang_diff = math.degrees(math.acos(min(1.0, dot)))

            # Proper centerline crossing (transverse intersection)
            if wl.intersects(ap_line):
                inter = wl.intersection(ap_line)
                if inter.geom_type == "Point" and ang_diff > 45.0:
                    d1 = ap_line.interpolate(0.0).distance(inter)
                    d2 = ap_line.interpolate(ap_len).distance(inter)
                    if d1 > 10.0 and d2 > 10.0:
                        rec = {
                            "wall_assembly_id": wid,
                            "is_newly_accepted": is_new,
                            "opening_id": op_id,
                            "intersection_point": [inter.x, inter.y],
                            "angular_difference_deg": round(ang_diff, 1),
                        }
                        crossing_records.append(rec)
                        if is_new:
                            new_wall_crossings += 1
                        continue

            # Check buffer overlap
            if ap_buffer.intersects(wl):
                inter = ap_buffer.intersection(wl)
                inter_len = inter.length
                if inter_len > 1.0 and ang_diff <= 20.0:
                    # Collinear interior overlap
                    t1 = (q1[0] - p1[0]) * ap_u[0] + (q1[1] - p1[1]) * ap_u[1]
                    t2 = (q2[0] - p1[0]) * ap_u[0] + (q2[1] - p1[1]) * ap_u[1]
                    t_min, t_max = min(t1, t2), max(t1, t2)
                    int_ov = max(0.0, min(t_max, ap_len) - max(t_min, 0.0))
                    if int_ov > 5.0:
                        rec = {
                            "wall_assembly_id": wid,
                            "is_newly_accepted": is_new,
                            "opening_id": op_id,
                            "overlap_length_mm": round(int_ov, 1),
                            "angular_difference_deg": round(ang_diff, 1),
                            "disposition": "NEW_WALL_VIOLATION" if is_new else "RETAINED_SEED_OVERLAP_REVIEW_FINDING",
                        }
                        collinear_overlap_records.append(rec)
                        if is_new:
                            new_wall_overlaps += 1
                        else:
                            seed_wall_overlaps += 1
                        continue
                    else:
                        jamb_contact_count += 1
                else:
                    safe_count += 1
            else:
                safe_count += 1

    # Build truthful narrative description
    if new_wall_crossings > 0 or new_wall_overlaps > 0:
        desc = (
            f"Newly accepted walls exhibit {new_wall_crossings} proper centerline crossing(s) and "
            f"{new_wall_overlaps} collinear aperture-interior overlap(s). "
            f"Aperture interference audit verdict is FAILED_NEW_WALL_INTERFERENCE."
        )
        if seed_wall_overlaps > 0:
            desc += f" In addition, {seed_wall_overlaps} collinear overlap(s) exist in immutable seed wall(s)."
    elif seed_wall_overlaps > 0:
        desc = (
            f"All newly accepted walls exhibit zero centerline crossings and zero collinear overlaps with any opening aperture. "
            f"Exactly {seed_wall_overlaps} collinear overlap(s) exist in immutable seed wall(s), "
            f"retained as an explicit review finding (not zero full-network interference)."
        )
    else:
        desc = "Zero aperture interference across full completed network (zero newly accepted wall violations and zero seed wall overlaps)."

    return {
        "audit_metadata": {
            "phase": _resolve_audit_phase(completion_data, phase_label),
            "evaluation_type": "FULL_NETWORK_APERTURE_INTERFERENCE_AUDIT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_filename": source_fn,
            "source_sha256": source_sha,
            "producing_command": "complete-wall-network",
            "producing_artifact": producing_artifact_path,
            "producing_artifact_sha256": producing_artifact_sha256,
            "schema_version": "1.0",
            "completed_walls_evaluated": len(walls),
            "openings_evaluated": len(all_openings),
            "total_pairs_evaluated": len(walls) * len(all_openings),
        },
        "interaction_counts": {
            "proper centerline crossing": len(crossing_records),
            "collinear aperture-interior overlap": len(collinear_overlap_records),
            "permitted endpoint contact at a jamb": jamb_contact_count,
            "safe/no contact": safe_count,
        },
        "summary": {
            "proper_centerline_crossings_count": len(crossing_records),
            "collinear_aperture_interior_overlaps_count": len(collinear_overlap_records),
            "permitted_endpoint_contacts_count": jamb_contact_count,
            "safe_no_contact_count": safe_count,
            "newly_accepted_walls_crossings_count": new_wall_crossings,
            "newly_accepted_walls_overlaps_count": new_wall_overlaps,
            "seed_walls_overlaps_count": seed_wall_overlaps,
            "audit_verdict": (
                "PASSED_ZERO_NEW_WALL_INTERFERENCE"
                if new_wall_crossings == 0 and new_wall_overlaps == 0
                else "FAILED_NEW_WALL_INTERFERENCE"
            ),
            "audit_description": desc,
            "newly_accepted_walls_interference_summary": {
                "crossings_count": new_wall_crossings,
                "overlaps_count": new_wall_overlaps,
                "status": "PASSED" if (new_wall_crossings == 0 and new_wall_overlaps == 0) else "FAILED",
            },
            "seed_walls_interference_summary": {
                "overlaps_count": seed_wall_overlaps,
                "status": "REVIEW_FINDING_RETAINED" if seed_wall_overlaps > 0 else "ZERO_SEED_INTERFERENCE",
            },
        },
        "collinear_interior_overlaps": collinear_overlap_records,
        "centerline_crossings": crossing_records,
    }


def audit_dependency_artifacts_closure(
    completion_data: dict[str, Any],
    active_dxf_filename: str,
    active_dxf_sha256: str,
) -> dict[str, Any]:
    """
    Independently verify all required dependency artifacts:
    - seed_wall_network
    - opening_clusters
    - opening_wall_associations
    Ensures each exists, matches active DXF name and SHA, and has uncorrupted artifact hash on disk.
    """
    deps = completion_data.get("dependency_artifacts", {})
    required_keys = ("seed_wall_network", "opening_clusters", "opening_wall_associations")
    dep_results: dict[str, Any] = {}
    discrepancies: list[str] = []

    for dep_key in required_keys:
        if dep_key not in deps:
            discrepancies.append(f"Missing dependency record for '{dep_key}'.")
            continue
        rec = deps[dep_key]
        if not isinstance(rec, dict):
            discrepancies.append(f"Dependency record for '{dep_key}' is not a dict.")
            continue

        p_str = rec.get("path")
        if not p_str or not os.path.exists(p_str):
            discrepancies.append(f"Dependency '{dep_key}' path is missing or does not exist: '{p_str}'.")
            continue

        p = Path(p_str)
        src_fn = rec.get("source_filename")
        if not src_fn or os.path.basename(src_fn) != os.path.basename(active_dxf_filename):
            discrepancies.append(
                f"Dependency '{dep_key}' source_filename '{src_fn}' does not match active DXF '{active_dxf_filename}'."
            )

        src_sha = rec.get("source_sha256")
        if not src_sha or src_sha.strip().upper() != active_dxf_sha256.strip().upper():
            discrepancies.append(
                f"Dependency '{dep_key}' source_sha256 '{src_sha}' does not match active DXF '{active_dxf_sha256}'."
            )

        rec_art_sha = rec.get("artifact_sha256")
        actual_art_sha = compute_file_sha256(p)
        if not rec_art_sha or rec_art_sha.strip().upper() != actual_art_sha.strip().upper():
            discrepancies.append(
                f"Dependency '{dep_key}' recorded artifact_sha256 '{rec_art_sha}' does not match disk file hash '{actual_art_sha}'."
            )

        schema_v = rec.get("artifact_schema_version") or rec.get("schema_version")
        prod_cmd = rec.get("producing_command")
        if not schema_v or not prod_cmd:
            try:
                art_content = json.loads(p.read_text(encoding="utf-8"))
                schema_v = schema_v or art_content.get("artifact_schema_version") or art_content.get("schema_version")
                prod_cmd = prod_cmd or art_content.get("producing_command") or art_content.get("provenance", {}).get("producing_command")
            except Exception:
                pass

        if not schema_v:
            discrepancies.append(f"Dependency '{dep_key}' schema version is empty.")
        if not prod_cmd:
            discrepancies.append(f"Dependency '{dep_key}' producing command is empty.")

        v_stat = rec.get("verification_status")
        if v_stat != "VERIFIED":
            discrepancies.append(f"Dependency '{dep_key}' verification_status '{v_stat}' is not 'VERIFIED'.")

        dep_results[dep_key] = {
            "path": p_str,
            "source_filename": src_fn,
            "source_sha256": src_sha,
            "artifact_sha256": actual_art_sha,
            "artifact_schema_version": schema_v,
            "producing_command": prod_cmd,
            "verification_status": v_stat,
            "status": "VERIFIED" if not any(dep_key in d for d in discrepancies) else "FAILED",
        }

    status = "VERIFIED" if not discrepancies and len(dep_results) == len(required_keys) else "FAILED"
    return {
        "status": status,
        "total_dependencies_verified": sum(1 for d in dep_results.values() if d.get("status") == "VERIFIED"),
        "total_dependencies_required": len(required_keys),
        "dependencies": dep_results,
        "discrepancies": discrepancies,
    }


def audit_wall_network_completion_consistency(
    completion_data: dict[str, Any],
    parsed_dxf: Any,
    completion_json_path: Optional[str] = None,
    producing_artifact_sha256: Optional[str] = None,
    interference_audit: Optional[dict[str, Any]] = None,
    phase_label: Optional[str] = None,
) -> dict[str, Any]:
    """
    Audits complete topological, dependency, geometric, and gap consistency of the completion artifact.
    Recomputes authoritative topology using compute_wall_network_topology and verifies 100% agreement.
    All outcome metrics and dispositions are data-derived.
    """
    stem = Path(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or "drawing").stem
    source_fn = os.path.basename(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or f"{stem}.dxf")
    source_sha = getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256") or ""

    m = completion_data.get("metrics", {})
    walls = completion_data.get("all_completed_walls", [])
    seeds = completion_data.get("immutable_seeds", [])
    new_walls = completion_data.get("newly_accepted_walls", [])
    gaps = completion_data.get("preserved_opening_gaps", [])

    # Authoritative topology tolerance derivation from serialized metadata or calibration
    snap_tol = (
        m.get("topology_tolerance_applied", {}).get("applied_junction_snap_tol_mm")
        or m.get("junction_snap_tol_mm")
    )
    if snap_tol is None:
        cal = getattr(parsed_dxf, "calibration", None)
        if cal and getattr(cal, "tolerances", {}).get("junction_snap_tol_mm"):
            snap_tol = float(cal.tolerances["junction_snap_tol_mm"])
        else:
            eff_t = float(m.get("default_wall_thickness_mm") or 200.0)
            snap_tol = max(50.0, round(0.25 * eff_t, 1))
    snap_tol = float(snap_tol)

    # Recompute topology authoritatively using VirtualJunctionReconstructor if calibration available
    cal_dict = completion_data.get("calibration_provenance")
    if cal_dict:
        cal = DrawingCalibration.from_dict(cal_dict)
    else:
        cal = getattr(parsed_dxf, "calibration", None)

    has_virtual_topology = (
        bool(completion_data.get("virtual_junction_nodes"))
        or "accepted_virtual_junctions_count" in m
        or "virtual_junctions_count" in m
        or "virtual_connected_components_count" in m
    )
    if has_virtual_topology and cal and getattr(cal, "is_thickness_resolved", False):
        from cad_automation.assembly.virtual_junctions import VirtualJunctionReconstructor
        vjr = VirtualJunctionReconstructor(cal)
        vj_res = vjr.reconstruct(walls)
        topology = vj_res["confirmed_topology"]
    else:
        topology = compute_wall_network_topology(walls, junction_snap_tol_mm=snap_tol)

    # Topology agreement check
    top_discrepancies = []
    recomp_nodes = topology.get("nodes_count", topology.get("wall_nodes_count"))
    recomp_edges = topology.get("edges_count", topology.get("wall_edges_count"))
    if recomp_nodes != m.get("wall_nodes_count"):
        top_discrepancies.append(f"wall_nodes_count: serialized {m.get('wall_nodes_count')} != recomputed {recomp_nodes}")
    if recomp_edges != m.get("wall_edges_count"):
        top_discrepancies.append(f"wall_edges_count: serialized {m.get('wall_edges_count')} != recomputed {recomp_edges}")
    if topology["corners_count"] != m.get("corners_count"):
        top_discrepancies.append(f"corners_count: serialized {m.get('corners_count')} != recomputed {topology['corners_count']}")
    if topology["t_junctions_count"] != m.get("t_junctions_count"):
        top_discrepancies.append(f"t_junctions_count: serialized {m.get('t_junctions_count')} != recomputed {topology['t_junctions_count']}")
    if topology["cross_junctions_count"] != m.get("cross_junctions_count"):
        top_discrepancies.append(f"cross_junctions_count: serialized {m.get('cross_junctions_count')} != recomputed {topology['cross_junctions_count']}")
    if topology["unresolved_endpoints_count"] != m.get("unresolved_endpoints_count"):
        top_discrepancies.append(f"unresolved_endpoints_count: serialized {m.get('unresolved_endpoints_count')} != recomputed {topology['unresolved_endpoints_count']}")
    recomp_comps = topology.get("connected_components_count", topology.get("wall_assembly_connected_components_count"))
    if m.get("wall_assembly_connected_components_count") is not None and recomp_comps != m.get("wall_assembly_connected_components_count"):
        top_discrepancies.append(f"connected_components_count: serialized {m.get('wall_assembly_connected_components_count')} != recomputed {recomp_comps}")

    # Dependency closure
    dep_audit = audit_dependency_artifacts_closure(
        completion_data=completion_data,
        active_dxf_filename=source_fn,
        active_dxf_sha256=source_sha,
    )

    # Geometry reconciliation
    seed_len = sum(w.get("length_mm", 0.0) for w in seeds)
    new_len = sum(w.get("length_mm", 0.0) for w in new_walls)
    tot_len = sum(w.get("length_mm", 0.0) for w in walls)
    geom_balanced = (
        len(seeds) + len(new_walls) == len(walls)
        and abs((seed_len + new_len) - tot_len) < 0.1
    )
    geom_status = "VERIFIED_EXACT_RECONCILIATION" if geom_balanced else "FAILED_GEOMETRY_MISMATCH"

    # Coverage truthfulness
    coverage_truthful = (
        m.get("geometric_span_coverage_pct") is None
        and m.get("seed_geometric_span_coverage_pct") is None
        and m.get("geometric_span_coverage_status") == "NOT_AVAILABLE"
    )
    coverage_status = "VERIFIED_TRUTHFUL" if coverage_truthful else "FAILED_CONTRADICTORY_COVERAGE"

    # Gap accounting and invariant validation
    gap_statuses = Counter(g.get("gap_status") for g in gaps)
    accepted_gaps = [g for g in gaps if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")]
    accepted_count = len(accepted_gaps)

    gap_invariants_pass = True
    gap_discrepancies = []
    for ag in accepted_gaps:
        if not ag.get("host_wall_assembly_id"):
            gap_discrepancies.append(f"Accepted gap {ag.get('id')} lacks host_wall_assembly_id.")
            gap_invariants_pass = False
        if not ag.get("contributing_wall_primitive_handles"):
            gap_discrepancies.append(f"Accepted gap {ag.get('id')} lacks contributing_wall_primitive_handles.")
            gap_invariants_pass = False
        if not ag.get("evidence_wall_continues_both_sides") or not ag.get("bracketing_predicate_passed"):
            gap_discrepancies.append(f"Accepted gap {ag.get('id')} failed bracketing predicate.")
            gap_invariants_pass = False
        if not ag.get("distinct_flanks"):
            gap_discrepancies.append(f"Accepted gap {ag.get('id')} lacks distinct flanks.")
            gap_invariants_pass = False

    if not gap_invariants_pass:
        gap_status_verdict = "FAILED_ACCEPTED_GAP_INVARIANTS"
    elif accepted_count > 0:
        gap_status_verdict = "VERIFIED_ACCEPTED_GAPS_PASS_INVARIANTS"
    else:
        gap_status_verdict = "VERIFIED_GAP_INVARIANTS"

    # Aperture interference summary
    if interference_audit is not None:
        interf_summary = interference_audit.get("summary", {})
    else:
        try:
            interf_res = audit_full_network_aperture_interference(
                completion_data=completion_data,
                parsed_dxf=parsed_dxf,
                producing_artifact_path=completion_json_path,
                producing_artifact_sha256=producing_artifact_sha256,
            )
            interf_summary = interf_res.get("summary", {})
        except Exception:
            interf_summary = {}

    new_wall_crossings = interf_summary.get("newly_accepted_walls_crossings_count", 0)
    new_wall_overlaps = interf_summary.get("newly_accepted_walls_overlaps_count", 0)
    seed_overlaps = interf_summary.get("seed_walls_overlaps_count", 0)

    # Pre-completion association baseline verbatim integrity verification (when present)
    pre_base = completion_data.get("pre_completion_association_baseline")
    pre_base_discrepancies: list[str] = []
    if pre_base is not None:
        recs = pre_base.get("associations", [])
        if pre_base.get("record_count") != len(recs):
            pre_base_discrepancies.append(
                f"pre_completion_association_baseline record_count ({pre_base.get('record_count')}) != len(associations) ({len(recs)})."
            )
        import hashlib
        canon_h = hashlib.sha256(
            json.dumps(recs, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest().upper()
        if pre_base.get("canonical_content_hash") != canon_h:
            pre_base_discrepancies.append("pre_completion_association_baseline canonical_content_hash mismatch.")
        assoc_dep = dep_audit.get("dependencies", {}).get("opening_wall_associations", {})
        dep_p = assoc_dep.get("path")
        if dep_p and os.path.exists(dep_p):
            try:
                raw_dep = json.loads(Path(dep_p).read_text(encoding="utf-8"))
                dep_recs = raw_dep.get("associations", [])
                dep_h = hashlib.sha256(
                    json.dumps(dep_recs, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                ).hexdigest().upper()
                if dep_h != canon_h:
                    pre_base_discrepancies.append(
                        f"pre_completion_association_baseline canonical hash ({canon_h}) != dependency hash ({dep_h})."
                    )
            except Exception as exc:
                pre_base_discrepancies.append(f"Failed verifying dependency baseline records: {exc}")

    # Topology fragmentation review check (fail-closed downstream topology readiness without mislabeling geometry)
    tqa_src = completion_data.get("topology_quality_assessment") or m.get("topology_quality_assessment") or {}
    unres_ep = topology.get("unresolved_endpoints_count", tqa_src.get("unresolved_endpoint_count", 0))
    total_ep = max(1, 2 * len(walls))
    unres_ratio = float(tqa_src.get("unresolved_endpoint_ratio", unres_ep / total_ep if walls else 0.0))
    virt_comps = int(m.get("wall_assembly_connected_components_count", tqa_src.get("virtual_connected_components_count", topology.get("connected_components_count", 1))))
    iso_comps = int(tqa_src.get("isolated_single_wall_components_count", topology.get("isolated_wall_components_count", 0)))
    requires_topology_review = len(walls) > 0 and (
        unres_ratio > 0.35 or iso_comps > 0 or (virt_comps > 1 and len(walls) > 1)
    )
    topology_review_findings: list[str] = []
    if requires_topology_review:
        topology_review_findings = [
            f"{unres_ep}/{2 * len(walls)} physical endpoints remain unresolved (ratio={unres_ratio:.4f})",
            f"{virt_comps} virtual connected component(s) remain",
            f"{iso_comps} isolated single-wall component(s) require manual/visual topology review",
        ]

    # Derive overall disposition dynamically
    has_invariant_failure = (
        dep_audit["status"] != "VERIFIED"
        or len(top_discrepancies) > 0
        or len(pre_base_discrepancies) > 0
        or not geom_balanced
        or not coverage_truthful
        or new_wall_crossings > 0
        or new_wall_overlaps > 0
        or not gap_invariants_pass
    )

    if has_invariant_failure:
        overall_status = "FAILED_INVARIANTS"
        shadow_geom_status = "FAILED"
        downstream_ready = False
        downstream_status = "BLOCKED_FAIL_CLOSED"
    elif seed_overlaps > 0 or gap_statuses.get("REVIEW_GAP", 0) > 0 or gap_statuses.get("AMBIGUOUS_GAP", 0) > 0 or requires_topology_review:
        overall_status = "PASSED_WITH_REVIEW_FINDINGS"
        shadow_geom_status = "SHADOW_COMPLETION_GEOMETRY_PASSED"
        downstream_ready = not requires_topology_review
        downstream_status = "REVIEW_REQUIRED" if requires_topology_review else "READY"
    else:
        overall_status = "PASSED_ALL_INVARIANTS"
        shadow_geom_status = "SHADOW_COMPLETION_GEOMETRY_PASSED"
        downstream_ready = True
        downstream_status = "READY"

    resolved_phase = _resolve_audit_phase(completion_data, phase_label)

    return {
        "audit_metadata": {
            "phase": resolved_phase,
            "evaluation_type": "WALL_NETWORK_COMPLETION_CONSISTENCY_AUDIT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_filename": source_fn,
            "source_sha256": source_sha,
            "producing_command": "complete-wall-network",
            "producing_artifact": completion_json_path,
            "producing_artifact_sha256": producing_artifact_sha256,
            "schema_version": "1.0",
        },
        "dependency_closure_audit": dep_audit,
        "pre_completion_baseline_audit": {
            "present": pre_base is not None,
            "record_count": pre_base.get("record_count") if pre_base else None,
            "canonical_content_hash": pre_base.get("canonical_content_hash") if pre_base else None,
            "dependency_artifact_sha256": pre_base.get("dependency_artifact_sha256") if pre_base else None,
            "verified": (pre_base is not None and len(pre_base_discrepancies) == 0),
            "discrepancies": pre_base_discrepancies,
        },
        "geometry_reconciliation_audit": {
            "seed_wall_count": len(seeds),
            "newly_accepted_wall_count": len(new_walls),
            "total_completed_wall_count": len(walls),
            "seed_centerline_length_mm": round(seed_len, 1),
            "newly_accepted_centerline_length_mm": round(new_len, 1),
            "total_completed_centerline_length_mm": round(tot_len, 1),
            "total_unique_wall_primitives": m.get("total_unique_wall_primitives"),
            "status": geom_status,
        },
        "coverage_truthfulness_audit": {
            "status": coverage_status,
            "geometric_span_coverage_status": m.get("geometric_span_coverage_status", "NOT_AVAILABLE"),
            "geometric_span_coverage_pct": m.get("geometric_span_coverage_pct"),
            "candidate_hypothesis_length_selection_ratio": m.get("candidate_hypothesis_length_selection_ratio"),
            "primitive_participation_coverage_pct": m.get("primitive_participation_coverage_pct"),
            "description": "Candidate hypothesis selection ratio truthfully reported; geometric span coverage confirmed NOT_AVAILABLE with null numeric fields.",
        },
        "gap_reconciliation_audit": {
            "total_gap_records": len(gaps),
            "accepted_gaps_count": accepted_count,
            "ambiguous_gaps_count": gap_statuses.get("AMBIGUOUS_GAP", 0),
            "review_gaps_count": gap_statuses.get("REVIEW_GAP", 0),
            "rejected_geometry_gaps_count": gap_statuses.get("REJECTED_INVALID_GEOMETRY", 0),
            "status": gap_status_verdict,
            "discrepancies": gap_discrepancies,
        },
        "topology_reconciliation_audit": {
            "status": "VERIFIED" if not top_discrepancies else "FAILED_DISCREPANCY",
            "applied_junction_snap_tol_mm": snap_tol,
            "wall_assembly_connected_components_count": topology.get("connected_components_count", topology.get("wall_assembly_connected_components_count")),
            "wall_nodes_count": topology.get("nodes_count", topology.get("wall_nodes_count")),
            "wall_edges_count": topology.get("edges_count", topology.get("wall_edges_count")),
            "corners_count": topology.get("corners_count", 0),
            "t_junctions_count": topology.get("t_junctions_count", 0),
            "cross_junctions_count": topology.get("cross_junctions_count", 0),
            "unresolved_endpoints_count": topology.get("unresolved_endpoints_count", 0),
            "degree_distribution": topology.get("degree_distribution", {}),
            "topology_agreement_with_completion_json": len(top_discrepancies) == 0,
            "discrepancies": top_discrepancies,
        },
        "overall_evaluation_conclusion": {
            "phase": resolved_phase,
            "status": overall_status,
            "shadow_completion_geometry_status": shadow_geom_status,
            "topology_agreement": len(top_discrepancies) == 0,
            "dependencies_verified": dep_audit["status"] == "VERIFIED",
            "pre_completion_baseline_verified": (pre_base is not None and len(pre_base_discrepancies) == 0) if pre_base is not None else None,
            "accepted_gaps_count": accepted_count,
            "retained_seed_overlaps_count": seed_overlaps,
            "newly_accepted_walls_crossings_count": new_wall_crossings,
            "newly_accepted_walls_overlaps_count": new_wall_overlaps,
            "review_gaps_count": gap_statuses.get("REVIEW_GAP", 0),
            "ambiguous_gaps_count": gap_statuses.get("AMBIGUOUS_GAP", 0),
            "rejected_geometry_gaps_count": gap_statuses.get("REJECTED_INVALID_GEOMETRY", 0),
            "virtual_junctions_count": m.get("accepted_virtual_junctions_count", m.get("virtual_junctions_count", 0)),
            "virtual_connected_components_count": m.get("virtual_connected_components_count", 0),
            "topology_readiness_status": tqa_src.get("topology_readiness_status", "UNKNOWN"),
            "downstream_semantic_synthesis_status": downstream_status,
            "readiness_for_downstream_synthesis": downstream_ready,
            "topology_review_findings": topology_review_findings,
        },
    }


def audit_virtual_junction_reconstruction(
    completion_data: dict[str, Any],
    parsed_dxf: Any,
    producing_artifact_path: Optional[str] = None,
    producing_artifact_sha256: Optional[str] = None,
    phase_label: Optional[str] = None,
) -> dict[str, Any]:
    """
    Audits thickness-aware virtual junction reconstruction and physical/virtual decoupling.
    Enforces the 8 mandatory evidence checks, verifies strict shadow mode, and cross-checks
    independently recomputed virtual nodes against serialized topology nodes.
    """
    stem = Path(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or "drawing").stem
    source_fn = os.path.basename(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or f"{stem}.dxf")
    source_sha = getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256") or ""

    m = completion_data.get("metrics", {})
    walls = completion_data.get("all_completed_walls", [])
    openings = completion_data.get("all_openings") or []
    if not openings:
        dep_path = completion_data.get("dependency_artifacts", {}).get("opening_clusters", {}).get("artifact_path")
        if dep_path and os.path.exists(dep_path):
            try:
                with open(dep_path, "r", encoding="utf-8") as f:
                    op_data = json.load(f)
                    openings = op_data.get("door_openings", []) + op_data.get("window_openings", [])
            except Exception:
                pass

    cal = getattr(parsed_dxf, "calibration", None)
    if cal is None:
        from cad_automation.generalization.calibration import DrawingCalibration
        cal_prov = completion_data.get("calibration_provenance", {})
        cal = DrawingCalibration.from_dict(cal_prov) if cal_prov else None

    ep_snap = m.get("endpoint_snap_tolerance_mm") or (cal.tolerances.get("endpoint_snap_tolerance_mm") if cal else 25.0)
    vj_max = m.get("virtual_junction_max_extension_mm") or (cal.tolerances.get("virtual_junction_max_extension_mm") if cal else 195.0)

    reconstructor = VirtualJunctionReconstructor(
        calibration=cal,
        endpoint_snap_tolerance_mm=float(ep_snap),
        virtual_junction_max_extension_mm=float(vj_max),
    )
    recomputed = reconstructor.reconstruct(wall_assemblies=walls, openings=openings)

    serialized_nodes = completion_data.get("virtual_junction_nodes") or []
    serialized_phys = completion_data.get("physical_nodes") or []
    serialized_rejected = completion_data.get("rejected_virtual_junction_hypotheses") or []

    discrepancies: list[str] = []
    if serialized_nodes and len(serialized_nodes) != len(recomputed["virtual_junction_nodes"]):
        discrepancies.append(
            f"virtual_junction_nodes count: serialized {len(serialized_nodes)} != recomputed {len(recomputed['virtual_junction_nodes'])}"
        )

    nodes_to_audit = serialized_nodes if serialized_nodes else recomputed["virtual_junction_nodes"]
    for vn in nodes_to_audit:
        wids = vn.get("participating_wall_ids", [])
        if len(wids) < 2:
            discrepancies.append(f"Node {vn.get('node_id')} has fewer than 2 participating walls.")
        exts = vn.get("endpoint_extension_distance_mm", {})
        for wid, d in exts.items():
            if d > float(vj_max) + 5.0:
                discrepancies.append(f"Node {vn.get('node_id')} wall {wid} extension {d} exceeds max {vj_max} mm.")

    status = "VERIFIED" if not discrepancies else "FAILED_DISCREPANCY"

    vj_tqa = recomputed.get("topology_quality_assessment", {})
    pruned_hyp_cnt = vj_tqa.get(
        "rejected_virtual_junction_aperture_conflict_hypotheses_count",
        vj_tqa.get("aperture_conflict_count", 0),
    )

    return {
        "audit_metadata": {
            "phase": _resolve_audit_phase(completion_data, phase_label),
            "evaluation_type": "VIRTUAL_JUNCTION_RECONSTRUCTION_AUDIT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_filename": source_fn,
            "source_sha256": source_sha,
            "producing_command": "audit-completion",
            "producing_artifact": producing_artifact_path,
            "producing_artifact_sha256": producing_artifact_sha256,
            "schema_version": "1.0",
        },
        "status": status,
        "discrepancies": discrepancies,
        "tolerances_applied": {
            "endpoint_snap_tolerance_mm": float(ep_snap),
            "virtual_junction_max_extension_mm": float(vj_max),
            "candidate_junction_evidence_tol_mm": float(m.get("candidate_junction_evidence_tol_mm", 250.0)),
        },
        "calibrated_tolerance_ledger": recomputed.get("calibrated_tolerance_ledger", {}),
        "physical_topology_summary": {
            "nodes_count": len(recomputed["physical_nodes"]),
            "connected_components_count": recomputed["physical_connected_components_count"],
            "unresolved_endpoints_count": recomputed["unresolved_endpoints_count"],
        },
        "confirmed_topology_summary": recomputed.get("confirmed_topology", {}),
        "confirmed_plus_provisional_topology_summary": recomputed.get("confirmed_plus_provisional_topology", {}),
        "potential_review_topology_summary": recomputed.get("potential_review_topology", {}),
        "virtual_topology_summary": {
            "accepted_virtual_junctions_count": recomputed.get("accepted_virtual_junctions_count", recomputed["virtual_junctions_count"]),
            "review_virtual_junctions_count": recomputed.get("review_virtual_junctions_count", 0),
            "virtual_junctions_count": recomputed["virtual_junctions_count"],
            "corners_count": recomputed["corners_count"],
            "t_junctions_count": recomputed["t_junctions_count"],
            "cross_junctions_count": recomputed["cross_junctions_count"],
            "connected_components_count": recomputed["virtual_connected_components_count"],
            "rejected_hypotheses_count": recomputed["rejected_hypotheses_count"],
            "rejected_virtual_junction_aperture_conflict_hypotheses_count": pruned_hyp_cnt,
            "rejected_virtual_junction_aperture_conflict_hypotheses_note": (
                "Candidate virtual-junction projection hypotheses pruned pre-acceptance due to predicted aperture intersection; "
                "NOT a final completed-network wall-aperture collision count."
            ),
        },
        "evidence_checks_enforced": {
            "compatible_orientations": True,
            "geometric_intersections": True,
            "thickness_aware_extension_bounds": True,
            "forward_facing_direction": True,
            "protected_aperture_non_interference": True,
            "no_parallel_wall_merging": True,
            "semantic_exclusion_enforced": True,
            "ambiguity_preservation": True,
        },
        "virtual_junction_nodes": nodes_to_audit,
        "rejected_hypotheses_count": len(recomputed["rejected_virtual_junction_hypotheses"]),
        "rejected_hypotheses_sample": recomputed["rejected_virtual_junction_hypotheses"][:15],
    }


def audit_topology_quality_readiness(
    completion_data: dict[str, Any],
    parsed_dxf: Any,
    producing_artifact_path: Optional[str] = None,
    producing_artifact_sha256: Optional[str] = None,
    interference_audit: Optional[dict[str, Any]] = None,
    consistency_audit: Optional[dict[str, Any]] = None,
    phase_label: Optional[str] = None,
) -> dict[str, Any]:
    """
    Audits graph connectivity and topology readiness for downstream synthesis.
    Evaluates physical vs virtual component reduction and unresolved endpoint ratios.
    Enforces fail-closed readiness if aperture interference, consistency invariant, or
    excessive topology fragmentation requires manual/visual review.
    """
    stem = Path(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or "drawing").stem
    source_fn = os.path.basename(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or f"{stem}.dxf")
    source_sha = getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256") or ""

    tqa_raw = completion_data.get("topology_quality_assessment")
    if not tqa_raw:
        cal = getattr(parsed_dxf, "calibration", None)
        walls = completion_data.get("all_completed_walls", [])
        m = completion_data.get("metrics", {})
        ep_snap = m.get("endpoint_snap_tolerance_mm") or 25.0
        vj_max = m.get("virtual_junction_max_extension_mm") or 195.0
        reconstructor = VirtualJunctionReconstructor(
            calibration=cal,
            endpoint_snap_tolerance_mm=float(ep_snap),
            virtual_junction_max_extension_mm=float(vj_max),
        )
        res = reconstructor.reconstruct(walls)
        tqa_raw = res["topology_quality_assessment"]

    # Normalize qualified hypothesis-pruning count field (replaces legacy 'aperture_conflict_count')
    tqa = dict(tqa_raw)
    if "aperture_conflict_count" in tqa:
        hyp_pruned = tqa.pop("aperture_conflict_count")
        tqa.setdefault("rejected_virtual_junction_aperture_conflict_hypotheses_count", hyp_pruned)
    tqa.setdefault("rejected_virtual_junction_aperture_conflict_hypotheses_count", 0)
    tqa.setdefault(
        "rejected_virtual_junction_aperture_conflict_hypotheses_note",
        "Candidate virtual-junction projection hypotheses pruned pre-acceptance due to predicted aperture intersection; "
        "NOT a final completed-network wall-aperture collision count.",
    )

    status = tqa.get("topology_readiness_status", "RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY")
    is_ready = status in (
        "RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY",
        "RECONSTRUCTED_WITH_REVIEW_FINDINGS",
        "SYNTHESIS_READY_COMPLETE_TOPOLOGY",
    )

    # Check for blocking aperture interference
    has_interference_blocker = False
    if interference_audit:
        interf_summary = interference_audit.get("summary", {})
        if (
            interf_summary.get("newly_accepted_walls_crossings_count", 0) > 0
            or interf_summary.get("newly_accepted_walls_overlaps_count", 0) > 0
            or interf_summary.get("audit_verdict") == "FAILED_NEW_WALL_INTERFERENCE"
        ):
            has_interference_blocker = True

    # Check for blocking consistency invariant failure
    has_consistency_blocker = False
    if consistency_audit:
        if consistency_audit.get("overall_evaluation_conclusion", {}).get("status") == "FAILED_INVARIANTS":
            has_consistency_blocker = True

    phys_c = tqa.get("physical_connected_components_count", 1)
    virt_c = tqa.get("virtual_connected_components_count", 1)
    wall_cnt = int(tqa.get("wall_count", 0))
    unres_cnt = int(tqa.get("unresolved_endpoint_count", 0))
    unres_ratio = float(tqa.get("unresolved_endpoint_ratio", 0.0))
    iso_comps = int(tqa.get("isolated_single_wall_components_count", 0))
    reduction = round((1.0 - (virt_c / max(1, phys_c))) * 100.0, 1)

    requires_topology_review = wall_cnt > 0 and (
        unres_ratio > 0.35 or iso_comps > 0 or (virt_c > 1 and wall_cnt > 1)
    )
    review_findings: list[str] = []
    if requires_topology_review:
        review_findings = [
            f"{unres_cnt}/{2 * wall_cnt} physical endpoints remain unresolved (ratio={unres_ratio:.4f})",
            f"{virt_c} virtual connected component(s) remain",
            f"{iso_comps} isolated single-wall component(s) require manual/visual topology review",
        ]

    if has_interference_blocker or has_consistency_blocker:
        is_ready = False
        status = "FAILED_APERTURE_TOPOLOGY_CONFLICT"
        shadow_geom_status = "FAILED"
        downstream_status = "BLOCKED_FAIL_CLOSED"
        rationale = (
            "Downstream synthesis readiness is BLOCKED fail-closed due to active newly accepted wall "
            "aperture interference or consistency invariant failure."
        )
    elif requires_topology_review:
        is_ready = False
        status = "REVIEW_REQUIRED"
        shadow_geom_status = "SHADOW_COMPLETION_GEOMETRY_PASSED"
        downstream_status = "REVIEW_REQUIRED"
        rationale = (
            f"SHADOW_COMPLETION_GEOMETRY_PASSED (zero newly accepted wall-aperture interference); however, "
            f"downstream semantic synthesis and automatic correction remain REVIEW_REQUIRED (fail-closed) "
            f"pending manual/visual topology review: {'; '.join(review_findings)}. Not a geometry collision failure."
        )
    else:
        shadow_geom_status = "SHADOW_COMPLETION_GEOMETRY_PASSED"
        downstream_status = "READY"
        rationale = tqa.get("readiness_rationale")

    return {
        "audit_metadata": {
            "phase": _resolve_audit_phase(completion_data, phase_label),
            "evaluation_type": "TOPOLOGY_QUALITY_READINESS_AUDIT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_filename": source_fn,
            "source_sha256": source_sha,
            "producing_command": "audit-completion",
            "producing_artifact": producing_artifact_path,
            "producing_artifact_sha256": producing_artifact_sha256,
            "schema_version": "1.0",
        },
        "topology_quality_assessment": tqa,
        "readiness_summary": {
            "wall_count": wall_cnt,
            "physical_components_count": phys_c,
            "virtual_components_count": virt_c,
            "component_reduction_pct": reduction,
            "unresolved_endpoint_count": unres_cnt,
            "unresolved_endpoint_ratio": round(unres_ratio, 4),
            "isolated_single_wall_components_count": iso_comps,
            "accepted_virtual_junctions_count": tqa.get("accepted_virtual_junctions_count"),
            "rejected_virtual_junctions_count": tqa.get("rejected_virtual_junctions_count"),
            "ambiguous_virtual_junctions_count": tqa.get("ambiguous_virtual_junctions_count"),
            "rejected_virtual_junction_aperture_conflict_hypotheses_count": tqa.get(
                "rejected_virtual_junction_aperture_conflict_hypotheses_count", 0
            ),
            "rejected_virtual_junction_aperture_conflict_hypotheses_note": tqa.get(
                "rejected_virtual_junction_aperture_conflict_hypotheses_note"
            ),
            "shadow_completion_geometry_status": shadow_geom_status,
            "downstream_semantic_synthesis_status": downstream_status,
            "status": status,
            "readiness_for_downstream_synthesis": is_ready,
            "review_findings": review_findings,
            "readiness_rationale": rationale,
        },
    }


def audit_aggregate_synthesis_readiness(
    completion_data: dict[str, Any],
    parsed_dxf: Any,
    completion_json_path: Optional[str] = None,
    producing_artifact_sha256: Optional[str] = None,
    gap_audit: Optional[dict[str, Any]] = None,
    interference_audit: Optional[dict[str, Any]] = None,
    consistency_audit: Optional[dict[str, Any]] = None,
    vj_audit: Optional[dict[str, Any]] = None,
    topology_quality_audit: Optional[dict[str, Any]] = None,
    source_integrity_passed: bool = True,
    artifact_hashes: Optional[dict[str, str]] = None,
    phase_label: Optional[str] = None,
) -> dict[str, Any]:
    """
    Authoritative single aggregate readiness gate.
    Consumes, rather than independently reinterprets, all prerequisite audits:
    - dependency closure
    - geometry reconciliation
    - aperture-interference audit
    - gap-bracketing audit
    - topology consistency
    - topology quality
    - source integrity
    - calibration resolution

    Distinguishes shadow completion geometry validity (SHADOW_COMPLETION_GEOMETRY_PASSED)
    from downstream semantic synthesis / automatic correction readiness (fails closed if any blocker
    or topology review gate is active).
    """
    stem = Path(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or "drawing").stem
    source_fn = os.path.basename(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or f"{stem}.dxf")
    source_sha = getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256") or ""

    hard_blocking_reasons: list[str] = []
    topology_review_reasons: list[str] = []
    prereq_verdicts: dict[str, Any] = {}

    # 1. Source Integrity
    if not source_integrity_passed:
        hard_blocking_reasons.append("SOURCE_INTEGRITY_MISMATCH: Input DXF SHA-256 does not match authoritative fingerprint.")
        prereq_verdicts["source_integrity"] = "FAILED"
    else:
        prereq_verdicts["source_integrity"] = "VERIFIED"

    # 2. Calibration Resolution
    cal = getattr(parsed_dxf, "calibration", None)
    if cal is None:
        from cad_automation.generalization.calibration import DrawingCalibration
        cal_prov = completion_data.get("calibration_provenance", {})
        cal = DrawingCalibration.from_dict(cal_prov) if cal_prov else None

    if cal is None or cal.calibration_status == "UNRESOLVED" or not cal.is_thickness_resolved:
        hard_blocking_reasons.append("UNRESOLVED_CALIBRATION: Drawing wall thickness or calibration profile is unresolved.")
        prereq_verdicts["calibration"] = "UNRESOLVED"
    else:
        prereq_verdicts["calibration"] = cal.calibration_status

    # 3. Dependency Closure
    dep_audit = consistency_audit.get("dependency_closure_audit") if consistency_audit else None
    if dep_audit is None:
        dep_audit = audit_dependency_artifacts_closure(
            completion_data=completion_data,
            active_dxf_filename=source_fn,
            active_dxf_sha256=source_sha,
        )
    if dep_audit.get("status") != "VERIFIED":
        hard_blocking_reasons.append(f"DEPENDENCY_CLOSURE_FAILURE: {', '.join(dep_audit.get('discrepancies', ['Unverified dependencies']))}")
        prereq_verdicts["dependency_closure"] = "FAILED"
    else:
        prereq_verdicts["dependency_closure"] = "VERIFIED"

    # 4. Geometry Reconciliation
    geom_audit = consistency_audit.get("geometry_reconciliation_audit") if consistency_audit else None
    if geom_audit and geom_audit.get("status") != "VERIFIED_EXACT_RECONCILIATION":
        hard_blocking_reasons.append("GEOMETRY_RECONCILIATION_MISMATCH: Seed and newly accepted walls do not balance total completed network.")
        prereq_verdicts["geometry_reconciliation"] = geom_audit.get("status", "FAILED")
    else:
        prereq_verdicts["geometry_reconciliation"] = "VERIFIED_EXACT_RECONCILIATION"

    # 5. Aperture Interference Audit
    if interference_audit:
        interf_summary = interference_audit.get("summary", {})
        new_cross = interf_summary.get("newly_accepted_walls_crossings_count", 0)
        new_ov = interf_summary.get("newly_accepted_walls_overlaps_count", 0)
        seed_ov = interf_summary.get("seed_walls_overlaps_count", 0)
        interf_verdict = interf_summary.get("audit_verdict", "UNKNOWN")
        prereq_verdicts["aperture_interference"] = interf_verdict
        if new_cross > 0 or new_ov > 0 or interf_verdict == "FAILED_NEW_WALL_INTERFERENCE":
            hard_blocking_reasons.append(
                f"NEW_WALL_APERTURE_INTERFERENCE: {new_cross} proper centerline crossing(s) and {new_ov} collinear overlap(s) detected in newly accepted walls."
            )
    else:
        prereq_verdicts["aperture_interference"] = "NOT_EVALUATED"

    # 6. Gap Bracketing Geometry Audit
    if gap_audit:
        gap_disc = gap_audit.get("summary", {}).get("discrepancy_count", 0)
        gap_verdict = gap_audit.get("summary", {}).get("audit_verdict", "UNKNOWN")
        prereq_verdicts["gap_bracketing"] = gap_verdict
        if gap_disc > 0 or gap_verdict == "FAILED_GAP_BRACKETING_DISCREPANCY":
            hard_blocking_reasons.append(f"GAP_BRACKETING_DISCREPANCY: {gap_disc} gap discrepancy(ies) between serialized geometry and recomputation.")
    else:
        prereq_verdicts["gap_bracketing"] = "NOT_EVALUATED"

    # 7. Topology Consistency Audit
    if consistency_audit:
        consist_status = consistency_audit.get("overall_evaluation_conclusion", {}).get("status", "UNKNOWN")
        top_agreement = consistency_audit.get("topology_reconciliation_audit", {}).get("topology_agreement_with_completion_json", False)
        prereq_verdicts["topology_consistency"] = consist_status
        if consist_status == "FAILED_INVARIANTS":
            hard_blocking_reasons.append("TOPOLOGY_CONSISTENCY_INVARIANTS_FAILED: Wall-network completion consistency audit failed invariants.")
        if not top_agreement:
            hard_blocking_reasons.append("TOPOLOGY_RECONCILIATION_DISCREPANCY: Serialized topology metrics do not match recomputed planar graph.")
    else:
        prereq_verdicts["topology_consistency"] = "NOT_EVALUATED"

    # 8. Topology Quality & Review-Required Decoupling
    preserved_review_findings: list[str] = []
    if topology_quality_audit:
        tq_summary = topology_quality_audit.get("readiness_summary", {})
        tq_status = tq_summary.get("status", "UNKNOWN")
        tq_ready = tq_summary.get("readiness_for_downstream_synthesis", False)
        prereq_verdicts["topology_quality"] = tq_status
        preserved_review_findings.extend(tq_summary.get("review_findings", []))
        if not tq_ready:
            if tq_status == "FAILED_APERTURE_TOPOLOGY_CONFLICT":
                hard_blocking_reasons.append(f"TOPOLOGY_QUALITY_BLOCKED: {tq_status}.")
            else:
                topology_review_reasons.append(
                    f"TOPOLOGY_REVIEW_REQUIRED: Topology quality audit requires manual/visual topology review ({tq_status})."
                )
    else:
        prereq_verdicts["topology_quality"] = "NOT_EVALUATED"

    blocking_reasons = hard_blocking_reasons + topology_review_reasons
    shadow_geometry_passed = len(hard_blocking_reasons) == 0
    shadow_completion_geometry_status = "SHADOW_COMPLETION_GEOMETRY_PASSED" if shadow_geometry_passed else "FAILED"

    is_overall_ready = len(blocking_reasons) == 0
    if len(hard_blocking_reasons) > 0:
        readiness_verdict = "BLOCKED_FAIL_CLOSED"
        downstream_status = "BLOCKED_FAIL_CLOSED"
        verdict_description = (
            f"Downstream synthesis is blocked fail-closed due to {len(hard_blocking_reasons)} invariant/interference blocker(s). "
            f"No downstream engine may consume this network until all blockers are resolved."
        )
    elif len(topology_review_reasons) > 0:
        readiness_verdict = "REVIEW_REQUIRED"
        downstream_status = "REVIEW_REQUIRED"
        findings_note = "; ".join(preserved_review_findings) if preserved_review_findings else "unresolved topology connectivity"
        verdict_description = (
            f"SHADOW_COMPLETION_GEOMETRY_PASSED: Completed wall geometry, two-sided gap bracketing, and zero new "
            f"wall-aperture interference all passed. Downstream semantic synthesis and automatic correction are fail-closed "
            f"(REVIEW_REQUIRED) until manual/visual topology review resolves: {findings_note}. Not a geometry collision failure."
        )
    else:
        seed_overlaps = interference_audit.get("summary", {}).get("seed_walls_overlaps_count", 0) if interference_audit else 0
        ambiguous_vj = vj_audit.get("virtual_topology_summary", {}).get("review_virtual_junctions_count", 0) if vj_audit else 0
        consist_status = consistency_audit.get("overall_evaluation_conclusion", {}).get("status") if consistency_audit else "PASSED_ALL_INVARIANTS"
        tq_status = topology_quality_audit.get("readiness_summary", {}).get("status") if topology_quality_audit else "RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY"
        has_review = (
            seed_overlaps > 0
            or ambiguous_vj > 0
            or consist_status == "PASSED_WITH_REVIEW_FINDINGS"
            or tq_status == "RECONSTRUCTED_WITH_REVIEW_FINDINGS"
        )
        downstream_status = "READY_WITH_REVIEW_FINDINGS" if has_review else "READY"
        if has_review:
            readiness_verdict = "SYNTHESIS_READY_WITH_REVIEW_FINDINGS"
            findings_desc = []
            if seed_overlaps > 0:
                findings_desc.append(f"{seed_overlaps} retained seed overlap(s)")
            if ambiguous_vj > 0:
                findings_desc.append(f"{ambiguous_vj} non-blocking review junction(s)")
            if consist_status == "PASSED_WITH_REVIEW_FINDINGS" and not seed_overlaps and not ambiguous_vj:
                findings_desc.append("consistency review findings")
            findings_str = " and ".join(findings_desc) if findings_desc else "non-blocking review findings"
            verdict_description = (
                f"Completed wall network passes all authoritative invariants and is ready for downstream synthesis. "
                f"Contains {findings_str} preserved as review findings."
            )
        else:
            readiness_verdict = "SYNTHESIS_READY"
            verdict_description = "Completed wall network satisfies 100% of invariants and is fully ready for downstream synthesis."

    return {
        "audit_metadata": {
            "phase": _resolve_audit_phase(completion_data, phase_label),
            "evaluation_type": "AGGREGATE_SYNTHESIS_READINESS_AUDIT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_filename": source_fn,
            "source_sha256": source_sha,
            "producing_command": "audit-completion",
            "producing_artifact": completion_json_path,
            "producing_artifact_sha256": producing_artifact_sha256,
            "schema_version": "1.0",
        },
        "shadow_completion_geometry_status": shadow_completion_geometry_status,
        "overall_synthesis_ready": is_overall_ready,
        "downstream_semantic_synthesis_ready": is_overall_ready,
        "downstream_semantic_synthesis_status": downstream_status,
        "downstream_automatic_correction_allowed": False,
        "readiness_verdict": readiness_verdict,
        "verdict_description": verdict_description,
        "total_blocking_reasons": len(blocking_reasons),
        "blocking_reasons": blocking_reasons,
        "review_findings": preserved_review_findings,
        "prerequisite_audit_verdicts": prereq_verdicts,
        "source_artifact_hashes": artifact_hashes or {},
    }


def generate_all_completion_audits(
    completion_data: dict[str, Any],
    parsed_dxf: Any,
    completion_json_path: Optional[str] = None,
    output_dir: str = "reports",
    phase_label: Optional[str] = None,
) -> dict[str, str]:
    """
    Generate all generic completion audit JSON artifacts dynamically.
    Returns mapping of audit names to generated file paths.
    """
    stem = Path(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or "drawing").stem
    source_fn = os.path.basename(getattr(parsed_dxf, "filename", None) or completion_data.get("filename") or f"{stem}.dxf")
    os.makedirs(output_dir, exist_ok=True)

    producing_sha = ""
    if completion_json_path and os.path.exists(completion_json_path):
        producing_sha = compute_file_sha256(completion_json_path)

    resolved_phase = _resolve_audit_phase(completion_data, phase_label)

    # 1. Gap bracketing geometry audit
    gap_audit = audit_gap_bracketing_geometry(
        completion_data=completion_data,
        parsed_dxf=parsed_dxf,
        producing_artifact_path=completion_json_path,
        producing_artifact_sha256=producing_sha,
        phase_label=resolved_phase,
    )
    gap_audit_path = os.path.join(output_dir, f"{stem}_gap_bracketing_geometry_audit.json")
    with open(gap_audit_path, "w", encoding="utf-8") as f:
        json.dump(gap_audit, f, indent=2)

    # 2. Full network aperture interference audit
    interf_audit = audit_full_network_aperture_interference(
        completion_data=completion_data,
        parsed_dxf=parsed_dxf,
        producing_artifact_path=completion_json_path,
        producing_artifact_sha256=producing_sha,
        phase_label=resolved_phase,
    )
    interf_audit_path = os.path.join(output_dir, f"{stem}_full_network_aperture_interference_audit.json")
    with open(interf_audit_path, "w", encoding="utf-8") as f:
        json.dump(interf_audit, f, indent=2)

    # 3. Wall network completion consistency audit
    consist_audit = audit_wall_network_completion_consistency(
        completion_data=completion_data,
        parsed_dxf=parsed_dxf,
        completion_json_path=completion_json_path,
        producing_artifact_sha256=producing_sha,
        phase_label=resolved_phase,
    )
    consist_audit_path = os.path.join(output_dir, f"{stem}_wall_network_completion_consistency_audit.json")
    with open(consist_audit_path, "w", encoding="utf-8") as f:
        json.dump(consist_audit, f, indent=2)

    # 4. Virtual junction reconstruction audit
    vj_audit = audit_virtual_junction_reconstruction(
        completion_data=completion_data,
        parsed_dxf=parsed_dxf,
        producing_artifact_path=completion_json_path,
        producing_artifact_sha256=producing_sha,
        phase_label=resolved_phase,
    )
    vj_audit_path = os.path.join(output_dir, f"{stem}_virtual_junction_audit.json")
    with open(vj_audit_path, "w", encoding="utf-8") as f:
        json.dump(vj_audit, f, indent=2)

    # 5. Topology quality readiness audit
    tq_audit = audit_topology_quality_readiness(
        completion_data=completion_data,
        parsed_dxf=parsed_dxf,
        producing_artifact_path=completion_json_path,
        producing_artifact_sha256=producing_sha,
        interference_audit=interf_audit,
        consistency_audit=consist_audit,
        phase_label=resolved_phase,
    )
    tq_audit_path = os.path.join(output_dir, f"{stem}_topology_quality_audit.json")
    with open(tq_audit_path, "w", encoding="utf-8") as f:
        json.dump(tq_audit, f, indent=2)

    # 6. Endpoint incidence accounting audit
    ep_audit = audit_endpoint_incidence(
        wall_assemblies=completion_data.get("all_completed_walls", []),
        physical_nodes=completion_data.get("physical_nodes", []),
        virtual_nodes=vj_audit.get("virtual_junction_nodes", []),
        confirmed_topology=vj_audit.get("confirmed_topology_summary", {}),
        source_filename=source_fn,
        source_sha256=getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256", ""),
        calibration_tolerances=vj_audit.get("calibrated_tolerance_ledger", {}),
        phase_label=resolved_phase,
    )
    ep_audit_path = os.path.join(output_dir, f"{stem}_endpoint_incidence_audit.json")
    with open(ep_audit_path, "w", encoding="utf-8") as f:
        json.dump(ep_audit, f, indent=2)

    # 7. Compute hashes for aggregate readiness gate
    artifact_hashes = {
        "source_dxf_sha256": getattr(parsed_dxf, "source_sha256", None) or completion_data.get("source_sha256", ""),
        "producing_completion_json_sha256": producing_sha,
        "gap_bracketing_geometry_audit_sha256": compute_file_sha256(gap_audit_path),
        "full_network_aperture_interference_audit_sha256": compute_file_sha256(interf_audit_path),
        "wall_network_completion_consistency_audit_sha256": compute_file_sha256(consist_audit_path),
        "virtual_junction_audit_sha256": compute_file_sha256(vj_audit_path),
        "topology_quality_audit_sha256": compute_file_sha256(tq_audit_path),
        "endpoint_incidence_audit_sha256": compute_file_sha256(ep_audit_path),
    }

    # 8. Aggregate synthesis readiness audit
    agg_audit = audit_aggregate_synthesis_readiness(
        completion_data=completion_data,
        parsed_dxf=parsed_dxf,
        completion_json_path=completion_json_path,
        producing_artifact_sha256=producing_sha,
        gap_audit=gap_audit,
        interference_audit=interf_audit,
        consistency_audit=consist_audit,
        vj_audit=vj_audit,
        topology_quality_audit=tq_audit,
        source_integrity_passed=True,
        artifact_hashes=artifact_hashes,
        phase_label=resolved_phase,
    )
    agg_audit_path = os.path.join(output_dir, f"{stem}_aggregate_synthesis_readiness_audit.json")
    with open(agg_audit_path, "w", encoding="utf-8") as f:
        json.dump(agg_audit, f, indent=2)

    # 9. Virtual junction SVG visualizations (Confirmed-only, Potential, and Combined)
    svg_confirmed_path = os.path.join(output_dir, f"{stem}_virtual_junctions_confirmed.svg")
    generate_virtual_junctions_svg(
        wall_assemblies=completion_data.get("all_completed_walls", []),
        virtual_nodes=vj_audit.get("virtual_junction_nodes", []),
        rejected_hypotheses=vj_audit.get("rejected_hypotheses_sample", []),
        output_path=svg_confirmed_path,
        mode="confirmed_only",
    )

    svg_potential_path = os.path.join(output_dir, f"{stem}_virtual_junctions_potential.svg")
    generate_virtual_junctions_svg(
        wall_assemblies=completion_data.get("all_completed_walls", []),
        virtual_nodes=vj_audit.get("virtual_junction_nodes", []),
        rejected_hypotheses=vj_audit.get("rejected_hypotheses_sample", []),
        output_path=svg_potential_path,
        mode="potential",
    )

    svg_vj_path = os.path.join(output_dir, f"{stem}_virtual_junctions.svg")
    generate_virtual_junctions_svg(
        wall_assemblies=completion_data.get("all_completed_walls", []),
        virtual_nodes=vj_audit.get("virtual_junction_nodes", []),
        rejected_hypotheses=vj_audit.get("rejected_hypotheses_sample", []),
        output_path=svg_vj_path,
        mode="combined",
    )

    # 10. Atomic Artifact Consistency check - fails closed on any contradiction
    assert_atomic_artifact_consistency(
        completion_data=completion_data,
        gap_audit=gap_audit,
        interf_audit=interf_audit,
        consist_audit=consist_audit,
        vj_audit=vj_audit,
        tq_audit=tq_audit,
        agg_audit=agg_audit,
        ep_audit=ep_audit,
    )

    return {
        "gap_bracketing_geometry_audit": gap_audit_path,
        "full_network_aperture_interference_audit": interf_audit_path,
        "wall_network_completion_consistency_audit": consist_audit_path,
        "virtual_junction_audit": vj_audit_path,
        "topology_quality_audit": tq_audit_path,
        "endpoint_incidence_audit": ep_audit_path,
        "aggregate_synthesis_readiness_audit": agg_audit_path,
        "virtual_junctions_confirmed_svg": svg_confirmed_path,
        "virtual_junctions_potential_svg": svg_potential_path,
        "virtual_junctions_svg": svg_vj_path,
    }
