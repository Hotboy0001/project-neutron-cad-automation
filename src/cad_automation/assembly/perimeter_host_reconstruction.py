from __future__ import annotations

"""Generic local perimeter host span reconstruction across T-junction mouths.

Evaluates unresolved wall endpoints terminating at T-junction mouths opposite continuous
exterior boundary faces. Reconstructs only locally evidenced perimeter host piers backed by:
- calibrated thickness band compatibility,
- unbroken outer boundary face continuity with zero exterior obstructions,
- two-sided split inner-face evidence independently accounting for the T-mouth interruption,
- strict primitive ownership exclusivity (no seed/assigned/opening/duplicate conflicts), and
- verified zero aperture crossing or collinear interior overlap.

Uncertain, duplicate, stubby, interior, or aperture-interfering spans are explicitly flagged
rather than accepted.
"""

from dataclasses import dataclass
import math
from typing import Any, Optional

import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyMethod,
    generate_deterministic_object_id,
)
from cad_automation.generalization.calibration import (
    DrawingCalibration,
    UnresolvedCalibrationError,
)


EXCLUDED_LAYER_PATTERNS = (
    "DIM", "TEXT", "ANNO", "HATCH", "GRID", "FURN", "FIXT", "EQUIP",
    "AXIS", "LABEL", "SYMBOL", "DOOR", "WINDOW", "GLAZ", "FRAME", "SILL",
    "THRESHOLD", "SWING", "OPENING",
)


@dataclass
class _LinearPrimitive:
    handle: str
    layer: str
    p1: tuple[float, float]
    p2: tuple[float, float]
    ux: float
    uy: float
    length_mm: float
    semantic_type: str = "UNKNOWN"
    classification_confidence: float = 0.0
    entity_type: str = "LINE"


class PerimeterHostSpanReconstructor:
    """Reconstruct locally evidenced perimeter host wall spans across T-junction mouths."""

    def __init__(self, calibration: DrawingCalibration):
        if (
            calibration is None
            or getattr(calibration, "calibration_status", None) == "UNRESOLVED"
            or not getattr(calibration, "is_thickness_resolved", False)
            or not getattr(calibration, "default_wall_thickness_mm", None)
        ):
            raise UnresolvedCalibrationError(
                "Drawing calibration is missing or unresolved; cannot reconstruct perimeter host spans."
            )
        self.calibration = calibration
        eff_t = float(calibration.default_wall_thickness_mm)
        tols = getattr(calibration, "tolerances", {}) or {}
        self.angle_tol_deg = float(tols.get("collinear_angle_tolerance_deg", 2.0))
        self.lateral_tol_mm = max(12.0, float(tols.get("collinear_lateral_tolerance_mm", 15.0)))
        self.endpoint_snap_tol_mm = float(
            tols.get("endpoint_snap_tolerance_mm", max(15.0, min(25.0, round(0.08 * eff_t, 1))))
        )
        self.drafting_margin_mm = float(
            tols.get("virtual_junction_drafting_margin_mm", max(20.0, min(50.0, round(0.15 * eff_t + 2.0, 1))))
        )
        self.max_wall_thickness_mm = max(450.0, round(eff_t * 2.2, 1))
        self.min_aspect_ratio = 3.0
        self.min_flank_thickness_factor = 1.5
        self.aperture_collinear_overlap_tol_mm = 5.0
        self.aperture_crossing_end_tol_mm = 10.0

    def evaluate_and_reconstruct(
        self,
        existing_walls: list[dict[str, Any]],
        parsed_dxf: Optional[Any] = None,
        primitive_entities: Optional[list[dict[str, Any]]] = None,
        openings: Optional[list[dict[str, Any]]] = None,
        excluded_handles: Optional[set[str]] = None,
        unresolved_endpoints: Optional[list[dict[str, Any]]] = None,
        target_wall_ids: Optional[set[str]] = None,
    ) -> dict[str, Any]:
        """Evaluate unresolved T-mouth stems and reconstruct locally evidenced perimeter host piers."""
        openings = openings or []
        excluded_handles = set(excluded_handles or set())

        # Exclude all primitive handles owned by existing walls or classified openings
        assigned_handles: set[str] = set()
        wall_centerlines: list[tuple[str, sg.LineString, float]] = []
        wall_by_id: dict[str, dict[str, Any]] = {}
        for w in existing_walls:
            wid = w["id"]
            wall_by_id[wid] = w
            for p in w.get("primitives", []):
                h = p.get("handle") if isinstance(p, dict) else str(p)
                if h:
                    assigned_handles.add(str(h))
            wkt = w.get("wall_centerline_wkt") or w.get("geometry_wkt")
            if wkt:
                try:
                    line = load_wkt(wkt)
                    if isinstance(line, sg.LineString) and line.length > 0:
                        wall_centerlines.append((wid, line, float(w.get("thickness_mm") or 0.0)))
                except Exception:
                    pass

        for op in openings:
            for p in op.get("primitives", []):
                h = p.get("handle") if isinstance(p, dict) else str(p)
                if h:
                    excluded_handles.add(str(h))

        aperture_lines: list[tuple[str, sg.LineString]] = []
        for op in openings:
            ap_wkt = op.get("aperture_segment_wkt")
            if not ap_wkt:
                continue
            try:
                al = load_wkt(ap_wkt)
                if isinstance(al, sg.LineString) and al.length > 0:
                    aperture_lines.append((str(op.get("id", "")), al))
            except Exception:
                continue

        # Build pool of eligible unassigned linear primitives
        eligible_prims = self._collect_eligible_primitives(
            parsed_dxf=parsed_dxf,
            primitive_entities=primitive_entities,
            assigned_handles=assigned_handles,
            excluded_handles=excluded_handles,
        )

        # Determine unresolved physical endpoints if not provided explicitly
        if unresolved_endpoints is None:
            from cad_automation.assembly.virtual_junctions import VirtualJunctionReconstructor

            vjr = VirtualJunctionReconstructor(self.calibration)
            vj_res = vjr.reconstruct(
                wall_assemblies=existing_walls,
                openings=openings,
                excluded_handles=excluded_handles,
                parsed_dxf=parsed_dxf,
            )
            unresolved_endpoints = vj_res["confirmed_topology"].get("unresolved_endpoint_records", [])

        candidate_records: list[dict[str, Any]] = []
        for rec in unresolved_endpoints:
            wid = rec.get("wall_id")
            role = rec.get("endpoint_role") or rec.get("endpoint")
            if not wid or wid not in wall_by_id or role not in ("START", "END"):
                continue
            if target_wall_ids is not None and wid not in target_wall_ids:
                continue

            eval_rec = self._evaluate_endpoint_candidate(
                wall=wall_by_id[wid],
                endpoint_role=role,
                eligible_prims=eligible_prims,
                wall_centerlines=wall_centerlines,
                aperture_lines=aperture_lines,
                assigned_handles=assigned_handles,
            )
            if eval_rec is not None:
                candidate_records.append(eval_rec)

        # Resolve any mutual handle or geometric conflicts deterministically across accepted candidates
        eligible_accepted = [c for c in candidate_records if c["status"] == "ACCEPTED_LOCAL_HOST_SPAN"]
        eligible_accepted.sort(
            key=lambda c: (c["confidence"], c["span_length_mm"], c["outer_handle"]),
            reverse=True,
        )

        accepted_walls: list[dict[str, Any]] = []
        claimed_handles: set[str] = set(assigned_handles)
        claimed_centerlines: list[tuple[str, sg.LineString]] = []
        prim_by_handle = {p.handle: p for p in eligible_prims}

        for cand in eligible_accepted:
            cand_handles = set(cand["all_handles"])
            overlap_handles = sorted(cand_handles & claimed_handles)
            if overlap_handles:
                cand["status"] = "REJECTED_PRIMITIVE_CONFLICT"
                cand["reason"] = f"Primitive exclusivity conflict with already-claimed handles {overlap_handles}"
                continue

            cl_pts = cand["centerline_coords"]
            c_line = sg.LineString(cl_pts)
            if self._overlaps_existing_centerline(c_line, claimed_centerlines):
                cand["status"] = "REJECTED_DUPLICATE_HOST_SPAN"
                cand["reason"] = "Host span duplicates or overlaps an already-reconstructed host wall"
                continue

            wa = self._build_wall_assembly_dict(cand, prim_by_handle)
            accepted_walls.append(wa)
            cand["reconstructed_wall_id"] = wa["id"]
            claimed_handles.update(cand_handles)
            claimed_centerlines.append((wa["id"], c_line))
            wall_centerlines.append((wa["id"], c_line, cand["thickness_mm"]))

        uncertain_or_rejected = [c for c in candidate_records if c["status"] != "ACCEPTED_LOCAL_HOST_SPAN"]
        return {
            "accepted_host_walls": accepted_walls,
            "completed_walls": list(existing_walls) + accepted_walls,
            "candidate_records": candidate_records,
            "uncertain_or_rejected_candidates": uncertain_or_rejected,
            "summary": {
                "evaluated_candidates_count": len(candidate_records),
                "accepted_count": len(accepted_walls),
                "uncertain_flagged_count": sum(
                    1 for c in candidate_records if c["status"].startswith("UNCERTAIN_")
                ),
                "rejected_count": sum(
                    1 for c in candidate_records if c["status"].startswith("REJECTED_")
                ),
                "newly_assigned_handles_count": sum(len(w["primitives"]) for w in accepted_walls),
                "newly_added_length_mm": round(sum(w["length_mm"] for w in accepted_walls), 1),
            },
        }

    def _collect_eligible_primitives(
        self,
        parsed_dxf: Optional[Any],
        primitive_entities: Optional[list[dict[str, Any]]],
        assigned_handles: set[str],
        excluded_handles: set[str],
    ) -> list[_LinearPrimitive]:
        prims: list[_LinearPrimitive] = []
        if primitive_entities is not None:
            for item in primitive_entities:
                h = str(item.get("handle", ""))
                if not h or h in assigned_handles or h in excluded_handles:
                    continue
                lay = str(item.get("layer", "0") or "0")
                if any(pat in lay.upper() for pat in EXCLUDED_LAYER_PATTERNS):
                    continue
                p1 = (float(item["start"][0]), float(item["start"][1]))
                p2 = (float(item["end"][0]), float(item["end"][1]))
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                L = math.hypot(dx, dy)
                if L < 10.0:
                    continue
                prims.append(
                    _LinearPrimitive(
                        handle=h,
                        layer=lay,
                        p1=p1,
                        p2=p2,
                        ux=dx / L,
                        uy=dy / L,
                        length_mm=L,
                        semantic_type=str(item.get("semantic_type", "UNKNOWN")),
                        classification_confidence=float(item.get("classification_confidence", 0.0)),
                    )
                )
            return prims

        if parsed_dxf is not None:
            for e in getattr(parsed_dxf, "entities", []):
                h = str(e.handle)
                if h in assigned_handles or h in excluded_handles:
                    continue
                geom = getattr(e, "normalized_geometry", None)
                if (
                    geom is None
                    or getattr(geom, "geom_type", None) != "LineString"
                    or len(list(geom.coords)) != 2
                ):
                    continue
                lay = str(getattr(e, "original_layer", "0") or "0")
                if any(pat in lay.upper() for pat in EXCLUDED_LAYER_PATTERNS):
                    continue
                coords = list(geom.coords)
                p1 = (float(coords[0][0]), float(coords[0][1]))
                p2 = (float(coords[1][0]), float(coords[1][1]))
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                L = math.hypot(dx, dy)
                if L < 10.0:
                    continue
                sem = getattr(getattr(e, "semantic_type", None), "value", "UNKNOWN")
                prims.append(
                    _LinearPrimitive(
                        handle=h,
                        layer=lay,
                        p1=p1,
                        p2=p2,
                        ux=dx / L,
                        uy=dy / L,
                        length_mm=L,
                        semantic_type=str(sem),
                        classification_confidence=float(getattr(e, "classification_confidence", 0.0)),
                        entity_type=str(getattr(e, "entity_type", "LINE")),
                    )
                )
        return prims

    def _evaluate_endpoint_candidate(
        self,
        wall: dict[str, Any],
        endpoint_role: str,
        eligible_prims: list[_LinearPrimitive],
        wall_centerlines: list[tuple[str, sg.LineString, float]],
        aperture_lines: list[tuple[str, sg.LineString]],
        assigned_handles: set[str],
    ) -> Optional[dict[str, Any]]:
        wkt = wall.get("wall_centerline_wkt") or wall.get("geometry_wkt")
        if not wkt:
            return None
        line = load_wkt(wkt)
        pts = list(line.coords)
        if len(pts) < 2:
            return None
        p1, p2 = pts[0], pts[-1]
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        L = math.hypot(dx, dy)
        if L <= 0:
            return None
        u_stem = (-dx / L, -dy / L) if endpoint_role == "START" else (dx / L, dy / L)
        t_hat = (-u_stem[1], u_stem[0])
        pt = (float(p1[0]), float(p1[1])) if endpoint_role == "START" else (float(p2[0]), float(p2[1]))
        stem_thick = float(wall.get("thickness_mm") or self.calibration.default_wall_thickness_mm or 0.0)
        perp_sin_max = math.sin(math.radians(self.angle_tol_deg))

        # Locate continuous outer-face lines perpendicular to u_stem ahead of pt
        outer_candidates: list[tuple[_LinearPrimitive, float, float, float]] = []
        for prim in eligible_prims:
            if abs(prim.ux * u_stem[0] + prim.uy * u_stem[1]) > perp_sin_max:
                continue
            # Signed distance from pt to prim along u_stem
            signed_dist = (prim.p1[0] - pt[0]) * u_stem[0] + (prim.p1[1] - pt[1]) * u_stem[1]
            if not (0.0 < signed_dist <= self.max_wall_thickness_mm):
                continue
            pa = (prim.p1[0] - pt[0]) * t_hat[0] + (prim.p1[1] - pt[1]) * t_hat[1]
            pb = (prim.p2[0] - pt[0]) * t_hat[0] + (prim.p2[1] - pt[1]) * t_hat[1]
            s_min, s_max = min(pa, pb), max(pa, pb)
            # Outer boundary must span strictly across both sides of the T-mouth
            half_mouth = 0.5 * stem_thick
            if s_min < -(half_mouth + self.endpoint_snap_tol_mm) and s_max > (half_mouth + self.endpoint_snap_tol_mm):
                outer_candidates.append((prim, signed_dist, s_min, s_max))

        if not outer_candidates:
            return None

        # Choose nearest plausible outer boundary line (smallest positive distance matching calibrated wall band)
        outer_candidates.sort(key=lambda item: (item[1], -item[0].length_mm))
        outer_prim, d_outer, out_min, out_max = outer_candidates[0]

        base: dict[str, Any] = {
            "stem_wall_id": wall["id"],
            "endpoint_role": endpoint_role,
            "endpoint_coordinate": [round(pt[0], 2), round(pt[1], 2)],
            "stem_thickness_mm": round(stem_thick, 1),
            "outer_handle": outer_prim.handle,
            "outer_length_mm": round(outer_prim.length_mm, 1),
            "measured_thickness_mm": round(d_outer, 1),
            "span_length_mm": round(out_max - out_min, 1),
            "inner_handles_neg": [],
            "inner_handles_pos": [],
            "all_handles": [outer_prim.handle],
            "centerline_coords": [],
            "thickness_mm": round(d_outer, 1),
            "confidence": 0.0,
            "status": "UNCERTAIN_UNCLASSIFIED",
            "reason": "",
            "mouth_interruption_accounting": {},
        }

        # 1. Calibrated thickness validation
        matched_band = self.calibration.get_matching_band(d_outer)
        if matched_band is None or getattr(matched_band, "eligibility_status", "ELIGIBLE") != "ELIGIBLE":
            base["status"] = "REJECTED_THICKNESS_MISMATCH"
            base["reason"] = f"Outer face separation {d_outer:.1f}mm does not match an eligible calibrated wall band"
            return base
        base["matched_band_id"] = matched_band.band_id
        base["cluster_support_count"] = matched_band.support_count

        # 2. Duplicate/contested outer face check
        for other_prim, other_dist, o_min, o_max in outer_candidates[1:]:
            if abs(other_dist - d_outer) <= self.lateral_tol_mm:
                ov = max(0.0, min(out_max, o_max) - max(out_min, o_min))
                if ov > self.endpoint_snap_tol_mm:
                    base["status"] = "UNCERTAIN_DUPLICATE_OUTER_FACES"
                    base["reason"] = f"Duplicate/overlapping outer face lines ({outer_prim.handle}, {other_prim.handle})"
                    return base

        # 3. Exterior perimeter envelope check along the local span corridor
        if not self._is_exterior_perimeter_corridor(
            pt=pt,
            u_out=u_stem,
            t_hat=t_hat,
            d_outer=d_outer,
            s_min=out_min,
            s_max=out_max,
            wall_centerlines=wall_centerlines,
            aperture_lines=aperture_lines,
        ):
            base["status"] = "UNCERTAIN_NON_PERIMETER_INTERIOR"
            base["reason"] = "Candidate outer face has existing structural walls or openings on both sides (interior partition)"
            return base

        # 4. Collect and partition parallel unassigned inner face primitives near signed_dist ~ 0
        neg_inners: list[tuple[_LinearPrimitive, float, float]] = []
        pos_inners: list[tuple[_LinearPrimitive, float, float]] = []
        crossing_inners: list[str] = []
        half_mouth = 0.5 * stem_thick
        span_pad = self.drafting_margin_mm

        for prim in eligible_prims:
            if prim.handle == outer_prim.handle:
                continue
            if abs(prim.ux * u_stem[0] + prim.uy * u_stem[1]) > perp_sin_max:
                continue
            signed_in = (prim.p1[0] - pt[0]) * u_stem[0] + (prim.p1[1] - pt[1]) * u_stem[1]
            if abs(signed_in) > self.lateral_tol_mm:
                continue
            pa = (prim.p1[0] - pt[0]) * t_hat[0] + (prim.p1[1] - pt[1]) * t_hat[1]
            pb = (prim.p2[0] - pt[0]) * t_hat[0] + (prim.p2[1] - pt[1]) * t_hat[1]
            ia, ib = min(pa, pb), max(pa, pb)
            # Only evaluate inner segments overlapping the local pier window
            if ib < out_min - span_pad or ia > out_max + span_pad:
                continue
            if ia < -(self.endpoint_snap_tol_mm) and ib > self.endpoint_snap_tol_mm:
                crossing_inners.append(prim.handle)
            elif ib <= -(half_mouth - self.endpoint_snap_tol_mm):
                neg_inners.append((prim, ia, ib))
            elif ia >= (half_mouth - self.endpoint_snap_tol_mm):
                pos_inners.append((prim, ia, ib))

        if crossing_inners:
            base["status"] = "UNCERTAIN_UNINTERRUPTED_INNER_FACE"
            base["reason"] = f"Inner face {crossing_inners} crosses stem mouth interior unexpectedly"
            return base

        if not neg_inners or not pos_inners:
            base["status"] = "UNCERTAIN_MISSING_TWO_SIDED_INNER_EVIDENCE"
            base["reason"] = "Lacks independent paired inner-face segments on both sides of the T-junction mouth"
            return base

        # Detect duplicate/overlapping inner primitives on either flank
        if self._has_duplicate_overlap(neg_inners) or self._has_duplicate_overlap(pos_inners):
            base["status"] = "UNCERTAIN_DUPLICATE_INNER_FACES"
            base["reason"] = "Contested or duplicate collinear inner-face segments detected on flank"
            return base

        # Restrict each flank cleanly to its local pier span (if an inner line overshoots far past out_min/out_max, flag)
        neg_inners.sort(key=lambda x: x[1])
        pos_inners.sort(key=lambda x: x[1])
        neg_start = neg_inners[0][1]
        neg_end = max(x[2] for x in neg_inners)
        pos_start = min(x[1] for x in pos_inners)
        pos_end = pos_inners[-1][2]

        base["inner_handles_neg"] = [x[0].handle for x in neg_inners]
        base["inner_handles_pos"] = [x[0].handle for x in pos_inners]
        base["all_handles"] = sorted(
            [outer_prim.handle] + base["inner_handles_neg"] + base["inner_handles_pos"]
        )

        # Independent accounting of inner-face termination & mouth width
        mouth_gap = pos_start - neg_end
        neg_len = sum(x[2] - x[1] for x in neg_inners)
        pos_len = sum(x[2] - x[1] for x in pos_inners)
        neg_end_diff = abs(neg_start - out_min)
        pos_end_diff = abs(pos_end - out_max)

        base["mouth_interruption_accounting"] = {
            "neg_flank_length_mm": round(neg_len, 1),
            "pos_flank_length_mm": round(pos_len, 1),
            "mouth_gap_mm": round(mouth_gap, 1),
            "expected_stem_thickness_mm": round(stem_thick, 1),
            "outer_inner_start_delta_mm": round(neg_end_diff, 1),
            "outer_inner_end_delta_mm": round(pos_end_diff, 1),
        }

        if abs(mouth_gap - stem_thick) > self.drafting_margin_mm:
            base["status"] = "UNCERTAIN_MOUTH_GAP_MISMATCH"
            base["reason"] = f"Inner-face mouth interruption {mouth_gap:.1f}mm deviates from stem thickness {stem_thick:.1f}mm"
            return base

        if neg_end_diff > self.drafting_margin_mm or pos_end_diff > self.drafting_margin_mm:
            base["status"] = "UNCERTAIN_OUTER_INNER_END_MISALIGNMENT"
            base["reason"] = "Inner-face pier bounds do not align cleanly with outer continuous boundary ends"
            return base

        # Non-stub flank & overall aspect ratio gate
        min_flank_required = self.min_flank_thickness_factor * d_outer
        aspect_ratio = outer_prim.length_mm / max(d_outer, 1.0)
        if aspect_ratio < self.min_aspect_ratio or min(neg_len, pos_len) < min_flank_required:
            base["status"] = "UNCERTAIN_SHORT_FLANK_STUB"
            base["reason"] = (
                f"Span aspect ratio ({aspect_ratio:.2f}) or minimum flank ({min(neg_len, pos_len):.1f}mm < {min_flank_required:.1f}mm) "
                "below calibrated elongation threshold"
            )
            return base

        # Construct candidate centerline centered midway between inner (d=0) and outer (d=d_outer) lines along [out_min, out_max]
        c_shift = 0.5 * d_outer
        c_p1 = (
            pt[0] + c_shift * u_stem[0] + out_min * t_hat[0],
            pt[1] + c_shift * u_stem[1] + out_min * t_hat[1],
        )
        c_p2 = (
            pt[0] + c_shift * u_stem[0] + out_max * t_hat[0],
            pt[1] + c_shift * u_stem[1] + out_max * t_hat[1],
        )
        base["centerline_coords"] = [[round(c_p1[0], 2), round(c_p1[1], 2)], [round(c_p2[0], 2), round(c_p2[1], 2)]]
        c_line = sg.LineString([c_p1, c_p2])

        # 5. Existing completed wall centerline overlap & handle exclusivity check
        if any(h in assigned_handles for h in base["all_handles"]):
            base["status"] = "REJECTED_PRIMITIVE_CONFLICT"
            base["reason"] = "Candidate claims handle already assigned to an existing wall assembly"
            return base

        existing_lines = [(wid, wl) for wid, wl, _ in wall_centerlines]
        if self._overlaps_existing_centerline(c_line, existing_lines):
            base["status"] = "REJECTED_EXISTING_WALL_OVERLAP"
            base["reason"] = "Candidate host centerline overlaps an existing wall assembly"
            return base

        # 6. Proven aperture clearance check
        ap_violation = self._check_aperture_clearance(c_line, aperture_lines)
        if ap_violation is not None:
            base["status"] = "REJECTED_APERTURE_INTERFERENCE"
            base["reason"] = ap_violation
            return base

        base["status"] = "ACCEPTED_LOCAL_HOST_SPAN"
        base["confidence"] = round(min(0.85, 0.55 + 0.02 * min(15.0, aspect_ratio)), 3)
        base["reason"] = (
            f"Continuous exterior boundary {outer_prim.handle} paired with two-sided inner flanks "
            f"({base['inner_handles_neg']}, {base['inner_handles_pos']}) across {stem_thick:.1f}mm T-mouth "
            f"with proven aperture clearance"
        )
        return base

    def _has_duplicate_overlap(self, segs: list[tuple[_LinearPrimitive, float, float]]) -> bool:
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                ov = max(0.0, min(segs[i][2], segs[j][2]) - max(segs[i][1], segs[j][1]))
                if ov > self.endpoint_snap_tol_mm:
                    return True
        return False

    def _is_exterior_perimeter_corridor(
        self,
        pt: tuple[float, float],
        u_out: tuple[float, float],
        t_hat: tuple[float, float],
        d_outer: float,
        s_min: float,
        s_max: float,
        wall_centerlines: list[tuple[str, sg.LineString, float]],
        aperture_lines: list[tuple[str, sg.LineString]],
    ) -> bool:
        """Verify zero walls or openings exist strictly exterior to the outer face within its lateral corridor."""
        clearance_beyond = d_outer + self.endpoint_snap_tol_mm
        lat_min = s_min - self.endpoint_snap_tol_mm
        lat_max = s_max + self.endpoint_snap_tol_mm

        for _, geom in [(wid, wl) for wid, wl, _ in wall_centerlines] + aperture_lines:
            coords = list(geom.coords)
            for idx in range(len(coords) - 1):
                q0, q1 = coords[idx], coords[idx + 1]
                n0 = (q0[0] - pt[0]) * u_out[0] + (q0[1] - pt[1]) * u_out[1]
                t0 = (q0[0] - pt[0]) * t_hat[0] + (q0[1] - pt[1]) * t_hat[1]
                n1 = (q1[0] - pt[0]) * u_out[0] + (q1[1] - pt[1]) * u_out[1]
                t1 = (q1[0] - pt[0]) * t_hat[0] + (q1[1] - pt[1]) * t_hat[1]

                if max(n0, n1) <= clearance_beyond:
                    continue
                if max(t0, t1) < lat_min or min(t0, t1) > lat_max:
                    continue
                if min(n0, n1) > clearance_beyond:
                    return False
                # Segment crosses clearance_beyond line; check if clipped exterior sub-segment hits [lat_min, lat_max]
                dn = n1 - n0
                if abs(dn) > 1e-9:
                    alpha = (clearance_beyond - n0) / dn
                    t_at_bound = t0 + alpha * (t1 - t0)
                    t_ext_end = t1 if n1 > clearance_beyond else t0
                    if max(t_at_bound, t_ext_end) >= lat_min and min(t_at_bound, t_ext_end) <= lat_max:
                        return False
        return True

    def _overlaps_existing_centerline(
        self,
        c_line: sg.LineString,
        existing: list[tuple[str, sg.LineString]],
    ) -> bool:
        pts = list(c_line.coords)
        p1, p2 = pts[0], pts[-1]
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        L = math.hypot(dx, dy)
        if L <= 0:
            return False
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux
        ang_cos = math.cos(math.radians(20.0))

        for _, wl in existing:
            wpts = list(wl.coords)
            if len(wpts) < 2:
                continue
            q1, q2 = wpts[0], wpts[-1]
            wdx, wdy = q2[0] - q1[0], q2[1] - q1[1]
            wlen = math.hypot(wdx, wdy)
            if wlen <= 0:
                continue
            if abs((wdx / wlen) * ux + (wdy / wlen) * uy) < ang_cos:
                continue
            lat = abs((q1[0] - p1[0]) * nx + (q1[1] - p1[1]) * ny)
            if lat > self.lateral_tol_mm * 2.0:
                continue
            t1 = (q1[0] - p1[0]) * ux + (q1[1] - p1[1]) * uy
            t2 = (q2[0] - p1[0]) * ux + (q2[1] - p1[1]) * uy
            ov = max(0.0, min(max(t1, t2), L) - max(min(t1, t2), 0.0))
            if ov > self.endpoint_snap_tol_mm:
                return True
        return False

    def _check_aperture_clearance(
        self,
        c_line: sg.LineString,
        aperture_lines: list[tuple[str, sg.LineString]],
    ) -> Optional[str]:
        pts = list(c_line.coords)
        q1, q2 = pts[0], pts[-1]
        wdx, wdy = q2[0] - q1[0], q2[1] - q1[1]
        wlen = math.hypot(wdx, wdy)
        if wlen <= 0:
            return "Degenerate host centerline"
        wu = (wdx / wlen, wdy / wlen)

        for op_id, ap_line in aperture_lines:
            ap_pts = list(ap_line.coords)
            if len(ap_pts) < 2:
                continue
            p1, p2 = ap_pts[0], ap_pts[-1]
            ap_dx, ap_dy = p2[0] - p1[0], p2[1] - p1[1]
            ap_len = math.hypot(ap_dx, ap_dy)
            if ap_len <= 0:
                continue
            ap_u = (ap_dx / ap_len, ap_dy / ap_len)
            dot = abs(ap_u[0] * wu[0] + ap_u[1] * wu[1])
            ang_diff = math.degrees(math.acos(min(1.0, dot)))

            if c_line.intersects(ap_line):
                inter = c_line.intersection(ap_line)
                if inter.geom_type == "Point" and ang_diff > 45.0:
                    d1 = ap_line.interpolate(0.0).distance(inter)
                    d2 = ap_line.interpolate(ap_len).distance(inter)
                    if d1 > self.aperture_crossing_end_tol_mm and d2 > self.aperture_crossing_end_tol_mm:
                        return f"Centerline transversely crosses protected aperture {op_id}"

            if ap_line.buffer(10.0).intersects(c_line) and ang_diff <= 20.0:
                t1 = (q1[0] - p1[0]) * ap_u[0] + (q1[1] - p1[1]) * ap_u[1]
                t2 = (q2[0] - p1[0]) * ap_u[0] + (q2[1] - p1[1]) * ap_u[1]
                int_ov = max(0.0, min(max(t1, t2), ap_len) - max(min(t1, t2), 0.0))
                if int_ov > self.aperture_collinear_overlap_tol_mm:
                    return f"Centerline overlaps interior of protected aperture {op_id} by {int_ov:.1f}mm"

        return None

    def _build_wall_assembly_dict(
        self,
        cand: dict[str, Any],
        prim_by_handle: dict[str, _LinearPrimitive],
    ) -> dict[str, Any]:
        p1, p2 = cand["centerline_coords"][0], cand["centerline_coords"][1]
        handles = list(cand["all_handles"])
        obj_id = generate_deterministic_object_id(
            ArchitecturalObjectType.WALL,
            handles,
            AssemblyMethod.GEOMETRIC_INFERENCE,
            prefix="WALL",
        )
        c_wkt = f"LINESTRING ({p1[0]:.1f} {p1[1]:.1f}, {p2[0]:.1f} {p2[1]:.1f})"
        layers = sorted({prim_by_handle[h].layer for h in handles if h in prim_by_handle}) or ["0"]
        length_mm = round(math.hypot(p2[0] - p1[0], p2[1] - p1[1]), 1)
        thick_mm = round(float(cand["thickness_mm"]), 1)
        aspect_ratio = round(length_mm / max(thick_mm, 1.0), 2)

        return {
            "id": obj_id,
            "object_type": "WALL",
            "primitives": [
                {
                    "handle": h,
                    "entity_type": prim_by_handle[h].entity_type if h in prim_by_handle else "LINE",
                    "source_layer": prim_by_handle[h].layer if h in prim_by_handle else layers[0],
                    "source_semantic_type": prim_by_handle[h].semantic_type if h in prim_by_handle else "UNKNOWN",
                    "source_classification_confidence": prim_by_handle[h].classification_confidence if h in prim_by_handle else 0.0,
                    "proposed_network_role": "WALL_FACE",
                    "proposal_confidence": cand["confidence"],
                    "primitive_semantic_type": prim_by_handle[h].semantic_type if h in prim_by_handle else "UNKNOWN",
                    "classification_confidence": prim_by_handle[h].classification_confidence if h in prim_by_handle else 0.0,
                }
                for h in handles
            ],
            "source_layers": layers,
            "source_dxf_types": ["LINE"],
            "assembly_method": "GEOMETRIC_INFERENCE",
            "classification_confidence": cand["confidence"],
            "bounding_box": [min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])],
            "geometry_wkt": c_wkt,
            "wall_centerline_wkt": c_wkt,
            "thickness_mm": thick_mm,
            "length_mm": length_mm,
            "metadata": {
                "is_seed": False,
                "proposal_classification": "ACCEPTED_PROVISIONAL",
                "reconstruction_rule": "LOCAL_PERIMETER_HOST_SPAN_SHADOW_REPAIR",
                "handles_face_outer": [cand["outer_handle"]],
                "handles_face_inner_neg": cand["inner_handles_neg"],
                "handles_face_inner_pos": cand["inner_handles_pos"],
                "trigger_stem_wall_id": cand["stem_wall_id"],
                "trigger_endpoint_role": cand["endpoint_role"],
                "mouth_interruption_accounting": cand["mouth_interruption_accounting"],
                "matched_recurring_offset_cluster": cand.get("matched_band_id", "PRIMARY_WALL"),
                "cluster_support_count": cand.get("cluster_support_count", 0),
                "longitudinal_aspect_ratio": aspect_ratio,
                "proposal_confidence": cand["confidence"],
                "final_acceptance_reason": cand["reason"],
                "original_seed_primitives": [],
                "newly_added_primitives": handles,
                "centerline_coords": cand["centerline_coords"],
            },
        }
