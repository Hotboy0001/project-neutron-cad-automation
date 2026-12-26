from __future__ import annotations

"""Explicitly opt-in generic shadow annotator for two-flank window gaps.

Evaluates window openings with AMBIGUOUS_HOST / null single-host associations using
calibrated non-circular longitudinal bracketing (`evaluate_aperture_longitudinal_bracketing`)
and full-network interference checks.

Properties guaranteed:
- Zero geometry or graph-edge creation (`creates_wall_or_graph_edge = False`).
- Single-host association status (`AMBIGUOUS_HOST`) and `host_wall_id = None` remain
  strictly untouched; pre-completion baseline & preserved gaps remain unmodified.
- Fails closed on missing/non-distinct flanks, out-of-tolerance intrusion, full-network
  aperture crossings/overlaps, sub-threshold opening width, asymmetric directional behavior,
  or competing flank pairs on the same side.
"""

import math
from typing import Any, Optional

import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.assembly.wall_network_completion import (
    BracketingTolerances,
    evaluate_aperture_longitudinal_bracketing,
)
from cad_automation.generalization.calibration import (
    DrawingCalibration,
    UnresolvedCalibrationError,
)


class TwoFlankWindowGapAnnotator:
    """Generic shadow annotator for two-flank window gaps with null single host."""

    def __init__(self, calibration: DrawingCalibration):
        if (
            calibration is None
            or getattr(calibration, "calibration_status", None) == "UNRESOLVED"
            or not getattr(calibration, "is_thickness_resolved", False)
            or not getattr(calibration, "default_wall_thickness_mm", None)
        ):
            raise UnresolvedCalibrationError(
                "Drawing calibration is missing or unresolved; cannot annotate two-flank window gaps."
            )
        self.calibration = calibration
        self.tolerances = BracketingTolerances.from_calibration(calibration)
        self.min_opening_width_mm = float(
            getattr(calibration, "tolerances", {}).get("min_opening_width_mm", 500.0)
        )

    def annotate_window_gaps(
        self,
        openings: list[dict[str, Any]],
        associations: list[Any],
        wall_assemblies: list[dict[str, Any]],
        preserved_gaps: Optional[list[dict[str, Any]]] = None,
        exclude_existing_gap_statuses: tuple[str, ...] = ("CONFIRMED_GAP", "PROVISIONAL_GAP", "AMBIGUOUS_GAP"),
        target_opening_ids: Optional[set[str]] = None,
    ) -> dict[str, Any]:
        """Evaluate ambiguous window openings and emit fail-closed shadow gap annotations."""
        preserved_gaps = preserved_gaps or []
        excluded_op_ids: set[str] = set()
        for g in preserved_gaps:
            is_protected_status = g.get("gap_status") in exclude_existing_gap_statuses
            is_quarantined_gap = bool(g.get("is_quarantined", False))
            if is_protected_status or is_quarantined_gap:
                oid_single = g.get("associated_opening_id")
                if oid_single:
                    excluded_op_ids.add(str(oid_single))
                oid_plural = g.get("associated_opening_ids") or []
                if isinstance(oid_plural, (list, tuple, set)):
                    for item in oid_plural:
                        if item:
                            excluded_op_ids.add(str(item))

        def _enum_str(val: Any) -> str:
            if hasattr(val, "value"):
                return str(val.value)
            s = str(val or "")
            return s.split(".")[-1] if "." in s else s

        assoc_by_op: dict[str, dict[str, Any]] = {}
        for a in associations:
            if isinstance(a, dict):
                oid = str(a.get("opening_id", ""))
                st = _enum_str(a.get("association_status", ""))
                hwid = a.get("host_wall_id")
                cands = a.get("host_candidate_evaluations", [])
                meta = a.get("metadata") or {}
                is_quar = bool(a.get("is_quarantined", False) or meta.get("is_quarantined", False))
            else:
                oid = str(getattr(a, "opening_id", ""))
                st = _enum_str(getattr(a, "association_status", ""))
                hwid = getattr(a, "host_wall_id", None)
                cands = getattr(a, "host_candidate_evaluations", [])
                meta = getattr(a, "metadata", None) or {}
                is_quar = bool(
                    getattr(a, "is_quarantined", False)
                    or (isinstance(meta, dict) and meta.get("is_quarantined", False))
                )
            assoc_by_op[oid] = {
                "opening_id": oid,
                "status": st,
                "host_wall_id": hwid,
                "candidates": cands,
                "is_quarantined": is_quar,
            }

        annotations: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []

        for op in openings:
            oid = str(op.get("id", ""))
            if target_opening_ids is not None and oid not in target_opening_ids:
                continue
            op_type = _enum_str(op.get("opening_type", "")).upper()
            if op_type != "WINDOW":
                continue

            if oid in excluded_op_ids:
                continue
            assoc_info = assoc_by_op.get(oid)
            if assoc_info is None:
                continue
            if (
                assoc_info["status"] != "AMBIGUOUS_HOST"
                or assoc_info["host_wall_id"] is not None
                or assoc_info["is_quarantined"]
            ):
                continue

            record = self._evaluate_single_window(
                op=op,
                assoc_info=assoc_info,
                wall_assemblies=wall_assemblies,
            )
            if record["shadow_gap_status"] == "SUPPORTED_TWO_FLANK_WINDOW_GAP":
                annotations.append(record)
            else:
                rejected.append(record)

        return {
            "mode": "SHADOW_ONLY",
            "creates_wall_or_graph_edge": False,
            "single_host_associations_modified": False,
            "tolerances": self.tolerances.to_dict(),
            "accepted_annotations": annotations,
            "rejected_annotations": rejected,
            "summary": {
                "evaluated_count": len(annotations) + len(rejected),
                "accepted_count": len(annotations),
                "rejected_count": len(rejected),
            },
        }

    def _evaluate_single_window(
        self,
        op: dict[str, Any],
        assoc_info: dict[str, Any],
        wall_assemblies: list[dict[str, Any]],
    ) -> dict[str, Any]:
        oid = str(op.get("id", ""))
        ap_wkt = op.get("aperture_segment_wkt")
        op_prims = [str(p.get("handle") if isinstance(p, dict) else p) for p in op.get("primitives", [])]

        base: dict[str, Any] = {
            "opening_id": oid,
            "opening_primitive_handles": op_prims,
            "aperture_endpoints": [],
            "aperture_width_mm": float(op.get("width_mm") or 0.0),
            "shadow_gap_status": "REJECTED_INVALID_APERTURE",
            "rejection_reason": None,
            "single_host_wall_id": assoc_info["host_wall_id"],
            "single_host_association_status": assoc_info["status"],
            "before_flank": None,
            "after_flank": None,
            "max_aperture_overlap_mm": None,
            "creates_wall_or_graph_edge": False,
            "reversal_direction_invariant": False,
        }

        if assoc_info["host_wall_id"] is not None:
            base["shadow_gap_status"] = "REJECTED_NON_NULL_SINGLE_HOST"
            base["rejection_reason"] = "Single-host association is non-null; ambiguous null-host annotation requires null single host"
            return base

        if not ap_wkt:
            base["rejection_reason"] = "Missing aperture_segment_wkt"
            return base

        raw_width = op.get("width_mm")
        if raw_width is not None:
            try:
                width_val = float(raw_width)
            except Exception:
                base["rejection_reason"] = "Non-numeric aperture width_mm"
                return base
            if not math.isfinite(width_val) or width_val <= 0:
                base["rejection_reason"] = "Non-finite or non-positive aperture width_mm"
                return base

        try:
            ap_line = load_wkt(ap_wkt)
        except Exception:
            base["rejection_reason"] = "Unparseable aperture geometry"
            return base

        if ap_line.is_empty or ap_line.geom_type != "LineString":
            base["rejection_reason"] = f"Unsupported aperture geometry type: {ap_line.geom_type}"
            return base

        ap_pts = list(ap_line.coords)
        if len(ap_pts) != 2:
            base["rejection_reason"] = f"Unsupported multi-vertex or degenerate aperture coordinate count: {len(ap_pts)}"
            return base
        if any(len(pt) < 2 or not (math.isfinite(pt[0]) and math.isfinite(pt[1])) for pt in ap_pts):
            base["rejection_reason"] = "Non-finite aperture coordinates"
            return base
        if ap_line.length <= 0 or not math.isfinite(ap_line.length):
            base["rejection_reason"] = "Degenerate aperture geometry"
            return base
        if raw_width is not None:
            tol_width = max(self.tolerances.aperture_interior_overlap_tolerance_mm, 0.05 * ap_line.length)
            if abs(float(raw_width) - ap_line.length) > tol_width:
                base["rejection_reason"] = (
                    f"Aperture width_mm ({float(raw_width):.1f}mm) disagrees with segment length ({ap_line.length:.1f}mm)"
                )
                return base

        p1 = (float(ap_pts[0][0]), float(ap_pts[0][1]))
        p2 = (float(ap_pts[-1][0]), float(ap_pts[-1][1]))
        width_mm = float(op.get("width_mm") or ap_line.length)
        base["aperture_endpoints"] = [[round(p1[0], 2), round(p1[1], 2)], [round(p2[0], 2), round(p2[1], 2)]]
        base["aperture_width_mm"] = round(width_mm, 1)

        if width_mm < self.min_opening_width_mm:
            base["shadow_gap_status"] = "REJECTED_SUB_THRESHOLD_NARROW_APERTURE"
            base["rejection_reason"] = f"Aperture width {width_mm:.1f}mm < calibrated min_opening_width_mm {self.min_opening_width_mm:.1f}mm"
            return base

        # 1. Fail closed on malformed/unsupported wall geometry & scan full-network interference
        wall_geoms: list[tuple[dict[str, Any], sg.LineString, tuple[float, float], tuple[float, float]]] = []
        for w in wall_assemblies:
            wl, pts, geom_err = self._extract_normalized_wall_centerline(w)
            if geom_err is not None:
                base["shadow_gap_status"] = "REJECTED_INVALID_WALL_GEOMETRY"
                base["rejection_reason"] = geom_err
                return base
            wall_geoms.append((w, wl, pts[0], pts[-1]))

        ap_conflict = self._scan_full_network_interference(p1, p2, ap_line, width_mm, wall_geoms)
        if ap_conflict is not None:
            base["shadow_gap_status"] = "REJECTED_APERTURE_INTERFERENCE"
            base["rejection_reason"] = ap_conflict
            return base

        # 2. Calibrated non-circular longitudinal bracketing (forward orientation)
        fwd = evaluate_aperture_longitudinal_bracketing(
            aperture_endpoints=(p1, p2),
            aperture_width_mm=width_mm,
            wall_assemblies=wall_assemblies,
            tolerances=self.tolerances,
        )
        bb = fwd.get("best_before")
        ba = fwd.get("best_after")
        max_ov = float(fwd.get("max_interior_overlap_seen", 0.0))
        base["max_aperture_overlap_mm"] = round(max_ov, 2)

        if max_ov > self.tolerances.aperture_interior_overlap_tolerance_mm:
            base["shadow_gap_status"] = "REJECTED_OUT_OF_TOLERANCE_INTRUSION"
            base["rejection_reason"] = (
                f"Interior overlap {max_ov:.1f}mm exceeds calibrated limit {self.tolerances.aperture_interior_overlap_tolerance_mm:.1f}mm"
            )
            return base

        if bb is None or ba is None:
            base["shadow_gap_status"] = "REJECTED_MISSING_FLANK"
            base["rejection_reason"] = fwd.get("evidence_description") or "Missing longitudinal flanking wall"
            return base

        if not fwd.get("distinct_flanks") or bb["wall_id"] == ba["wall_id"]:
            base["shadow_gap_status"] = "REJECTED_NON_DISTINCT_FLANKS"
            base["rejection_reason"] = "Flanking candidates do not resolve cleanly to distinct separated walls"
            return base

        if not fwd.get("bracketing_predicate_passed"):
            base["shadow_gap_status"] = "REJECTED_BRACKETING_FAILED"
            base["rejection_reason"] = fwd.get("evidence_description")
            return base

        # 3. Inspect competing flank pairs on the same side within calibrated corridor & endpoint proximity
        competing_err = self._check_competing_flank_pairs(p1, p2, width_mm, wall_geoms)
        if competing_err is not None:
            base["shadow_gap_status"] = "REJECTED_COMPETING_FLANK_PAIRS"
            base["rejection_reason"] = competing_err
            return base

        # 4. Reversed-orientation invariance check: reversing aperture (p2, p1) must pass and swap flanks
        rev = evaluate_aperture_longitudinal_bracketing(
            aperture_endpoints=(p2, p1),
            aperture_width_mm=width_mm,
            wall_assemblies=wall_assemblies,
            tolerances=self.tolerances,
        )
        rev_bb = rev.get("best_before")
        rev_ba = rev.get("best_after")
        rev_ok = bool(
            rev.get("bracketing_predicate_passed")
            and rev.get("distinct_flanks")
            and rev_bb is not None
            and rev_ba is not None
            and rev_bb["wall_id"] == ba["wall_id"]
            and rev_ba["wall_id"] == bb["wall_id"]
        )
        if not rev_ok:
            base["shadow_gap_status"] = "REJECTED_DIRECTIONAL_ASYMMETRY"
            base["rejection_reason"] = "Bracketing is not invariant under reversed aperture orientation"
            return base

        def _flank_rec(f: dict[str, Any]) -> dict[str, Any]:
            return {
                "wall_id": f["wall_id"],
                "primitive_handles": [str(p.get("handle") if isinstance(p, dict) else p) for p in f["w"].get("primitives", [])],
                "projected_interval_mm": [round(f["interval"][0], 2), round(f["interval"][1], 2)],
                "distance_to_jamb_mm": round(f["dist"], 2),
                "normal_offset_mm": round(f["normal_offset"], 2),
                "angular_difference_deg": round(f["ang_diff"], 2),
            }

        base["shadow_gap_status"] = "SUPPORTED_TWO_FLANK_WINDOW_GAP"
        base["before_flank"] = _flank_rec(bb)
        base["after_flank"] = _flank_rec(ba)
        base["reversal_direction_invariant"] = True
        return base

    @staticmethod
    def _extract_normalized_wall_centerline(
        w: dict[str, Any],
    ) -> tuple[Optional[sg.LineString], Optional[list[tuple[float, float]]], Optional[str]]:
        """Extract normalized wall centerline matching evaluate_aperture_longitudinal_bracketing."""
        wid = w.get("id", "<unknown>")
        cc = (w.get("metadata") or {}).get("centerline_coords")
        if cc is not None and cc != []:
            if not isinstance(cc, (list, tuple)) or len(cc) != 2:
                return None, None, f"Wall {wid} has unsupported centerline_coords length"
            pts: list[tuple[float, float]] = []
            for pt in cc:
                if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                    return None, None, f"Wall {wid} has malformed centerline_coords entry"
                try:
                    x, y = float(pt[0]), float(pt[1])
                except Exception:
                    return None, None, f"Wall {wid} has non-numeric centerline_coords"
                if not (math.isfinite(x) and math.isfinite(y)):
                    return None, None, f"Wall {wid} has non-finite centerline_coords"
                pts.append((x, y))
            wl = sg.LineString(pts)
            if wl.is_empty or wl.length <= 0 or not math.isfinite(wl.length):
                return None, None, f"Wall {wid} has degenerate centerline_coords"
            return wl, pts, None

        w_wkt = w.get("geometry_wkt") or w.get("wall_centerline_wkt")
        if not w_wkt:
            return None, None, f"Wall {wid} is missing centerline geometry"
        try:
            wl = load_wkt(w_wkt)
        except Exception:
            return None, None, f"Wall {wid} has unparseable centerline WKT"
        if wl.is_empty or wl.geom_type != "LineString":
            return None, None, f"Wall {wid} has unsupported centerline geometry type: {wl.geom_type}"
        raw_pts = list(wl.coords)
        if len(raw_pts) != 2:
            return None, None, f"Wall {wid} has unsupported centerline vertex count: {len(raw_pts)}"
        pts = [(float(raw_pts[0][0]), float(raw_pts[0][1])), (float(raw_pts[1][0]), float(raw_pts[1][1]))]
        if any(not (math.isfinite(x) and math.isfinite(y)) for x, y in pts) or wl.length <= 0:
            return None, None, f"Wall {wid} has non-finite or zero-length centerline"
        return wl, pts, None

    def _scan_full_network_interference(
        self,
        p1: tuple[float, float],
        p2: tuple[float, float],
        ap_line: sg.LineString,
        width_mm: float,
        wall_geoms: list[tuple[dict[str, Any], sg.LineString, tuple[float, float], tuple[float, float]]],
    ) -> Optional[str]:
        ap_len = ap_line.length
        ap_u = ((p2[0] - p1[0]) / ap_len, (p2[1] - p1[1]) / ap_len)
        jamb_tol = float(self.tolerances.aperture_interior_overlap_tolerance_mm)
        ap_buf = ap_line.buffer(jamb_tol)

        def _check_inter_part(wid: str, ang_diff: float, part: Any) -> Optional[str]:
            if part.is_empty:
                return None
            if part.geom_type == "Point":
                d1 = math.hypot(part.x - p1[0], part.y - p1[1])
                d2 = math.hypot(part.x - p2[0], part.y - p2[1])
                if d1 > jamb_tol and d2 > jamb_tol:
                    return f"Wall {wid} crosses aperture interior at {ang_diff:.1f}deg (dist from jambs {min(d1, d2):.1f}mm > {jamb_tol:.1f}mm)"
                return None
            if part.geom_type == "LineString":
                c = list(part.coords)
                t_vals = [((pt[0] - p1[0]) * ap_u[0] + (pt[1] - p1[1]) * ap_u[1]) for pt in c]
                tmin, tmax = min(t_vals), max(t_vals)
                if part.length > jamb_tol or (tmin > jamb_tol and tmax < ap_len - jamb_tol):
                    return f"Wall {wid} overlaps aperture interior segment [{tmin:.1f}, {tmax:.1f}]mm (len {part.length:.1f}mm)"
                return None
            if hasattr(part, "geoms"):
                for sub in part.geoms:
                    err = _check_inter_part(wid, ang_diff, sub)
                    if err is not None:
                        return err
                return None
            return f"Wall {wid} produced unsupported aperture intersection geometry {part.geom_type}"

        for w, wl, q1, q2 in wall_geoms:
            wid = str(w.get("id", ""))
            w_u = ((q2[0] - q1[0]) / wl.length, (q2[1] - q1[1]) / wl.length)
            ang_diff = math.degrees(math.acos(min(1.0, abs(ap_u[0] * w_u[0] + ap_u[1] * w_u[1]))))

            if wl.intersects(ap_line):
                inter = wl.intersection(ap_line)
                err = _check_inter_part(wid, ang_diff, inter)
                if err is not None:
                    return err

            if ap_buf.intersects(wl) and ang_diff <= 20.0:
                t1 = (q1[0] - p1[0]) * ap_u[0] + (q1[1] - p1[1]) * ap_u[1]
                t2 = (q2[0] - p1[0]) * ap_u[0] + (q2[1] - p1[1]) * ap_u[1]
                int_ov = max(0.0, min(max(t1, t2), ap_len) - max(min(t1, t2), 0.0))
                if int_ov > jamb_tol:
                    return f"Wall {wid} overlaps aperture interior by {int_ov:.1f}mm"
        return None

    def _check_competing_flank_pairs(
        self,
        p1: tuple[float, float],
        p2: tuple[float, float],
        width_mm: float,
        wall_geoms: list[tuple[dict[str, Any], sg.LineString, tuple[float, float], tuple[float, float]]],
    ) -> Optional[str]:
        """Reject when multiple distinct aligned walls compete closely on the same jamb side."""
        ap_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        w_u = ((p2[0] - p1[0]) / ap_len, (p2[1] - p1[1]) / ap_len)
        n_u = (-w_u[1], w_u[0])

        before_cands: list[tuple[str, float]] = []
        after_cands: list[tuple[str, float]] = []

        for w, wl, q1, q2 in wall_geoms:
            if wl.length < self.tolerances.min_usable_flank_length_mm:
                continue
            wu = ((q2[0] - q1[0]) / wl.length, (q2[1] - q1[1]) / wl.length)
            ang = math.degrees(math.acos(min(1.0, abs(w_u[0] * wu[0] + w_u[1] * wu[1]))))
            if ang > self.tolerances.angular_tolerance_deg:
                continue
            off1 = abs((q1[0] - p1[0]) * n_u[0] + (q1[1] - p1[1]) * n_u[1])
            off2 = abs((q2[0] - p1[0]) * n_u[0] + (q2[1] - p1[1]) * n_u[1])
            if max(off1, off2) > self.tolerances.host_corridor_tolerance_mm:
                continue
            t1 = (q1[0] - p1[0]) * w_u[0] + (q1[1] - p1[1]) * w_u[1]
            t2 = (q2[0] - p1[0]) * w_u[0] + (q2[1] - p1[1]) * w_u[1]
            tmin, tmax = min(t1, t2), max(t1, t2)
            ov = max(0.0, min(tmax, width_mm) - max(tmin, 0.0))
            if ov > self.tolerances.aperture_interior_overlap_tolerance_mm:
                continue
            if tmax <= self.tolerances.aperture_interior_overlap_tolerance_mm and abs(tmax) <= self.tolerances.max_flank_endpoint_distance_mm:
                before_cands.append((w["id"], abs(tmax)))
            if tmin >= width_mm - self.tolerances.aperture_interior_overlap_tolerance_mm and abs(tmin - width_mm) <= self.tolerances.max_flank_endpoint_distance_mm:
                after_cands.append((w["id"], abs(tmin - width_mm)))

        if len(before_cands) > 1:
            return f"Multiple competing before-side flank walls detected: {[c[0] for c in before_cands]}"
        if len(after_cands) > 1:
            return f"Multiple competing after-side flank walls detected: {[c[0] for c in after_cands]}"
        return None
