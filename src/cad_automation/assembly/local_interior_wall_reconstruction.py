from __future__ import annotations

"""Explicitly opt-in generic local interior paired-face wall reconstruction.

Identifies unrepresented local interior wall piers strictly from:
1. Direct longitudinal overlap of two parallel, unassigned CAD face primitives at
   calibrated wall-band spacing (with minimum elongation & overlap ratio bounds).
2. Independent side-specific CAD source return turns/mouth contacts on existing
   wall assemblies at BOTH ends of the local pier (corner turn or T-mouth), with
   at least one end resolving an existing unattached virtual wall endpoint.
3. Strict primitive exclusivity (never pulls in distant collinear handles,
   quarantined handles, or opening/assigned handles), zero duplicate collinear
   competition, and full aperture clearance along both pier body and virtual
   junction extensions.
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
from cad_automation.assembly.perimeter_host_reconstruction import EXCLUDED_LAYER_PATTERNS
from cad_automation.generalization.calibration import (
    DrawingCalibration,
    UnresolvedCalibrationError,
)


@dataclass
class _FacePrimitive:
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


class LocalInteriorWallReconstructor:
    """Generic explicitly opt-in reconstructor for locally corroborated interior piers."""

    def __init__(self, calibration: DrawingCalibration):
        if (
            calibration is None
            or getattr(calibration, "calibration_status", None) == "UNRESOLVED"
            or not getattr(calibration, "is_thickness_resolved", False)
            or not getattr(calibration, "default_wall_thickness_mm", None)
        ):
            raise UnresolvedCalibrationError(
                "Drawing calibration is missing or unresolved; cannot reconstruct local interior walls."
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
        self.max_ext_mm = float(
            tols.get("virtual_junction_max_extension_mm", max(120.0, round(0.75 * eff_t + 25.0, 1)))
        )
        self.aperture_clearance_mm = float(
            tols.get("virtual_junction_aperture_clearance_mm", max(3.0, min(10.0, round(0.025 * eff_t, 1))))
        )
        self.min_wall_length_mm = float(tols.get("min_wall_length_mm", 200.0))
        self.max_wall_thickness_mm = float(tols.get("max_wall_thickness_mm", max(450.0, round(eff_t * 2.2, 1))))
        self.min_aspect_ratio = 3.0
        self.min_overlap_ratio_short_face = 0.70
        self.aperture_collinear_overlap_tol_mm = 5.0
        self.aperture_crossing_end_tol_mm = 10.0

    def evaluate_and_reconstruct(
        self,
        existing_walls: list[dict[str, Any]],
        parsed_dxf: Optional[Any] = None,
        primitive_entities: Optional[list[dict[str, Any]]] = None,
        openings: Optional[list[dict[str, Any]]] = None,
        excluded_handles: Optional[set[str]] = None,
    ) -> dict[str, Any]:
        """Discover and validate local paired-face interior wall candidates from source evidence."""
        openings = openings or []
        excluded_handles = set(excluded_handles or set())

        assigned_handles: set[str] = set()
        wall_records: list[dict[str, Any]] = []
        for w in existing_walls:
            wid = w["id"]
            prims = [str(p.get("handle") if isinstance(p, dict) else p) for p in w.get("primitives", [])]
            assigned_handles.update(h for h in prims if h)
            wkt = w.get("wall_centerline_wkt") or w.get("geometry_wkt")
            if not wkt:
                continue
            try:
                line = load_wkt(wkt)
                pts = list(line.coords)
                if len(pts) < 2:
                    continue
                p1, p2 = (float(pts[0][0]), float(pts[0][1])), (float(pts[-1][0]), float(pts[-1][1]))
                L = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                if L <= 0:
                    continue
                wall_records.append({
                    "id": wid,
                    "p1": p1,
                    "p2": p2,
                    "dir": ((p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L),
                    "length_mm": L,
                    "thickness_mm": float(w.get("thickness_mm") or self.calibration.default_wall_thickness_mm),
                    "primitives": prims,
                    "line": line,
                })
            except Exception:
                continue

        for op in openings:
            for p in op.get("primitives", []):
                h = p.get("handle") if isinstance(p, dict) else str(p)
                if h:
                    excluded_handles.add(str(h))

        aperture_lines: list[tuple[str, sg.LineString, sg.Polygon]] = []
        for op in openings:
            ap_wkt = op.get("aperture_segment_wkt")
            if not ap_wkt:
                continue
            try:
                al = load_wkt(ap_wkt)
                if isinstance(al, sg.LineString) and al.length > 0:
                    aperture_lines.append((str(op.get("id", "")), al, al.buffer(self.aperture_clearance_mm)))
            except Exception:
                continue

        all_prim_map, eligible_prims = self._extract_primitives(
            parsed_dxf=parsed_dxf,
            primitive_entities=primitive_entities,
            assigned_handles=assigned_handles,
            excluded_handles=excluded_handles,
        )

        # Compute baseline unresolved virtual endpoints so at least one end bridges an unresolved wall end
        from cad_automation.assembly.virtual_junctions import VirtualJunctionReconstructor

        vj_base = VirtualJunctionReconstructor(self.calibration).reconstruct(
            wall_assemblies=existing_walls,
            openings=openings,
            excluded_handles=excluded_handles,
            parsed_dxf=parsed_dxf,
        )
        unresolved_ep_set = {
            (r["wall_id"], r["endpoint_role"])
            for r in vj_base["confirmed_topology"].get("unresolved_endpoint_records", [])
        }

        ang_cos = math.cos(math.radians(self.angle_tol_deg))
        candidates: list[dict[str, Any]] = []

        for i in range(len(eligible_prims)):
            f1 = eligible_prims[i]
            for j in range(i + 1, len(eligible_prims)):
                f2 = eligible_prims[j]
                if f1.length_mm < self.min_wall_length_mm or f2.length_mm < self.min_wall_length_mm:
                    continue
                if abs(f1.ux * f2.ux + f1.uy * f2.uy) < ang_cos:
                    continue

                nx, ny = -f1.uy, f1.ux
                signed_sep = (f2.p1[0] - f1.p1[0]) * nx + (f2.p1[1] - f1.p1[1]) * ny
                sep = abs(signed_sep)
                if sep <= self.lateral_tol_mm or sep > self.max_wall_thickness_mm:
                    continue

                matched_band = self.calibration.get_matching_band(sep)
                if matched_band is None or getattr(matched_band, "eligibility_status", "ELIGIBLE") != "ELIGIBLE":
                    continue

                # Compute longitudinal overlap along f1.dir
                t1a, t1b = 0.0, f1.length_mm
                t2a = (f2.p1[0] - f1.p1[0]) * f1.ux + (f2.p1[1] - f1.p1[1]) * f1.uy
                t2b = (f2.p2[0] - f1.p1[0]) * f1.ux + (f2.p2[1] - f1.p1[1]) * f1.uy
                min2, max2 = min(t2a, t2b), max(t2a, t2b)
                ov_start = max(t1a, min2)
                ov_end = min(t1b, max2)
                ov_len = ov_end - ov_start
                if ov_len < max(self.min_wall_length_mm, self.min_aspect_ratio * sep):
                    continue
                if ov_len < self.min_overlap_ratio_short_face * min(f1.length_mm, f2.length_mm):
                    continue

                # Midline between f1 and f2 over direct overlap [ov_start, ov_end]
                half_off_x = 0.5 * signed_sep * nx
                half_off_y = 0.5 * signed_sep * ny
                c_p1 = (f1.p1[0] + ov_start * f1.ux + half_off_x, f1.p1[1] + ov_start * f1.uy + half_off_y)
                c_p2 = (f1.p1[0] + ov_end * f1.ux + half_off_x, f1.p1[1] + ov_end * f1.uy + half_off_y)
                cand = self._evaluate_paired_face_candidate(
                    f1=f1,
                    f2=f2,
                    c_p1=c_p1,
                    c_p2=c_p2,
                    ov_len=ov_len,
                    sep=sep,
                    matched_band=matched_band,
                    wall_records=wall_records,
                    all_prim_map=all_prim_map,
                    eligible_prims=eligible_prims,
                    aperture_lines=aperture_lines,
                    unresolved_ep_set=unresolved_ep_set,
                    assigned_handles=assigned_handles,
                    excluded_handles=excluded_handles,
                )
                if cand is not None:
                    candidates.append(cand)

        # Deterministic selection with strict primitive and geometry exclusivity
        candidates.sort(key=lambda c: (1 if c["status"] == "ACCEPTED_LOCAL_INTERIOR_WALL" else 0, c["length_mm"], tuple(c["primitive_handles"])), reverse=True)
        accepted_walls: list[dict[str, Any]] = []
        claimed_handles = set(assigned_handles)
        claimed_lines: list[sg.LineString] = [w["line"] for w in wall_records]
        prim_by_handle = {p.handle: p for p in eligible_prims}

        for cand in candidates:
            if cand["status"] != "ACCEPTED_LOCAL_INTERIOR_WALL":
                continue
            hs = set(cand["primitive_handles"])
            if hs & claimed_handles:
                cand["status"] = "REJECTED_PRIMITIVE_CONFLICT"
                cand["reason"] = "Overlaps already claimed wall primitive handle"
                continue
            c_line = sg.LineString(cand["centerline_coords"])
            if self._overlaps_any_wall(c_line, claimed_lines):
                cand["status"] = "REJECTED_EXISTING_WALL_OVERLAP"
                cand["reason"] = "Centerline overlaps existing or already reconstructed wall"
                continue

            wa = self._build_wall_dict(cand, prim_by_handle)
            cand["reconstructed_wall_id"] = wa["id"]
            accepted_walls.append(wa)
            claimed_handles.update(hs)
            claimed_lines.append(c_line)

        return {
            "accepted_interior_walls": accepted_walls,
            "completed_walls": list(existing_walls) + accepted_walls,
            "candidate_records": candidates,
            "rejected_or_uncertain_candidates": [c for c in candidates if c["status"] != "ACCEPTED_LOCAL_INTERIOR_WALL"],
            "summary": {
                "evaluated_candidates_count": len(candidates),
                "accepted_count": len(accepted_walls),
                "rejected_or_uncertain_count": sum(1 for c in candidates if c["status"] != "ACCEPTED_LOCAL_INTERIOR_WALL"),
                "newly_assigned_handles": sorted(list({h for w in accepted_walls for h in w["metadata"]["newly_added_primitives"]})),
                "newly_added_length_mm": round(sum(w["length_mm"] for w in accepted_walls), 1),
            },
        }

    def _extract_primitives(
        self,
        parsed_dxf: Optional[Any],
        primitive_entities: Optional[list[dict[str, Any]]],
        assigned_handles: set[str],
        excluded_handles: set[str],
    ) -> tuple[dict[str, _FacePrimitive], list[_FacePrimitive]]:
        all_map: dict[str, _FacePrimitive] = {}
        eligible: list[_FacePrimitive] = []

        if primitive_entities is not None:
            for item in primitive_entities:
                h = str(item.get("handle", ""))
                if not h:
                    continue
                lay = str(item.get("layer", "0") or "0")
                if any(pat in lay.upper() for pat in EXCLUDED_LAYER_PATTERNS):
                    continue
                p1 = (float(item["start"][0]), float(item["start"][1]))
                p2 = (float(item["end"][0]), float(item["end"][1]))
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                L = math.hypot(dx, dy)
                if L < 5.0:
                    continue
                fp = _FacePrimitive(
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
                all_map[h] = fp
                if h not in assigned_handles and h not in excluded_handles:
                    eligible.append(fp)
            return all_map, eligible

        if parsed_dxf is not None:
            for e in getattr(parsed_dxf, "entities", []):
                geom = getattr(e, "normalized_geometry", None)
                if geom is None or getattr(geom, "geom_type", None) != "LineString" or len(list(geom.coords)) != 2:
                    continue
                h = str(e.handle)
                lay = str(getattr(e, "original_layer", "0") or "0")
                if any(pat in lay.upper() for pat in EXCLUDED_LAYER_PATTERNS):
                    continue
                coords = list(geom.coords)
                p1 = (float(coords[0][0]), float(coords[0][1]))
                p2 = (float(coords[1][0]), float(coords[1][1]))
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                L = math.hypot(dx, dy)
                if L < 5.0:
                    continue
                sem = getattr(getattr(e, "semantic_type", None), "value", "UNKNOWN")
                fp = _FacePrimitive(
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
                all_map[h] = fp
                if h not in assigned_handles and h not in excluded_handles:
                    eligible.append(fp)
        return all_map, eligible

    def _evaluate_paired_face_candidate(
        self,
        f1: _FacePrimitive,
        f2: _FacePrimitive,
        c_p1: tuple[float, float],
        c_p2: tuple[float, float],
        ov_len: float,
        sep: float,
        matched_band: Any,
        wall_records: list[dict[str, Any]],
        all_prim_map: dict[str, _FacePrimitive],
        eligible_prims: list[_FacePrimitive],
        aperture_lines: list[tuple[str, sg.LineString, sg.Polygon]],
        unresolved_ep_set: set[tuple[str, str]],
        assigned_handles: set[str],
        excluded_handles: set[str],
    ) -> Optional[dict[str, Any]]:
        u_dir = ((c_p2[0] - c_p1[0]) / ov_len, (c_p2[1] - c_p1[1]) / ov_len)
        handles = sorted([f1.handle, f2.handle])

        # Find two-end attachment + side-specific returns evidence BEFORE recording if completely unanchored
        att_start = self._find_end_attachment_and_returns(
            end_pt=c_p1,
            out_dir=(-u_dir[0], -u_dir[1]),
            f1=f1,
            f2=f2,
            wall_records=wall_records,
            all_prim_map=all_prim_map,
        )
        att_end = self._find_end_attachment_and_returns(
            end_pt=c_p2,
            out_dir=u_dir,
            f1=f1,
            f2=f2,
            wall_records=wall_records,
            all_prim_map=all_prim_map,
        )

        # Skip unrelated floating pairs that do not touch any existing wall attachment on either side
        if att_start["matched_wall_id"] is None and att_end["matched_wall_id"] is None:
            return None

        rec: dict[str, Any] = {
            "primitive_handles": handles,
            "face_1_handle": f1.handle,
            "face_2_handle": f2.handle,
            "thickness_mm": round(sep, 1),
            "length_mm": round(ov_len, 1),
            "aspect_ratio": round(ov_len / max(sep, 1.0), 2),
            "matched_band_id": matched_band.band_id,
            "cluster_support_count": matched_band.support_count,
            "centerline_coords": [[round(c_p1[0], 2), round(c_p1[1], 2)], [round(c_p2[0], 2), round(c_p2[1], 2)]],
            "start_attachment_evidence": att_start,
            "end_attachment_evidence": att_end,
            "status": "REJECTED_UNCORROBORATED",
            "reason": "",
        }

        # 1. Exclusivity & duplicate overlapping face checks
        if any(h in assigned_handles or h in excluded_handles for h in handles):
            rec["status"] = "REJECTED_PRIMITIVE_CONFLICT"
            rec["reason"] = "Paired face handle belongs to existing wall, opening, or quarantined set"
            return rec

        if self._has_collinear_competing_face(f1, c_p1, u_dir, ov_len, eligible_prims, exclude={f1.handle, f2.handle}) or self._has_collinear_competing_face(f2, c_p1, u_dir, ov_len, eligible_prims, exclude={f1.handle, f2.handle}):
            rec["status"] = "REJECTED_COMPETING_DUPLICATE_FACE"
            rec["reason"] = "Duplicate or competing unassigned collinear face overlaps candidate span"
            return rec

        # 2. Both ends must be anchored with independent side-specific returns on existing walls
        if not (att_start["valid_returns"] and att_end["valid_returns"]):
            rec["status"] = "REJECTED_MISSING_SIDE_SPECIFIC_RETURNS"
            rec["reason"] = (
                "Requires existing attachment and independent side-specific source returns on both faces at both ends "
                f"(start_ok={att_start['valid_returns']}, end_ok={att_end['valid_returns']})"
            )
            return rec

        # 3. Require at least one end to resolve an existing unresolved wall endpoint
        resolves_unresolved = False
        for att in (att_start, att_end):
            if att["junction_role"] in ("START_ENDPOINT", "END_ENDPOINT"):
                ep_role = "START" if att["junction_role"] == "START_ENDPOINT" else "END"
                if (att["matched_wall_id"], ep_role) in unresolved_ep_set:
                    resolves_unresolved = True
        if not resolves_unresolved:
            rec["status"] = "REJECTED_NO_UNRESOLVED_ENDPOINT_ANCHOR"
            rec["reason"] = "Neither end resolves an existing unattached wall endpoint"
            return rec

        # 4. Existing wall overlap check
        c_line = sg.LineString([c_p1, c_p2])
        if self._overlaps_any_wall(c_line, [w["line"] for w in wall_records]):
            rec["status"] = "REJECTED_EXISTING_WALL_OVERLAP"
            rec["reason"] = "Candidate overlaps an existing wall centerline"
            return rec

        # 5. Full aperture & quarantined clearance on body and both virtual extension segments
        ap_err = self._check_aperture_safety(c_line, c_p1, att_start["intersection_pt"], c_p2, att_end["intersection_pt"], aperture_lines)
        if ap_err is not None:
            rec["status"] = "REJECTED_APERTURE_INTERFERENCE"
            rec["reason"] = ap_err
            return rec

        rec["status"] = "ACCEPTED_LOCAL_INTERIOR_WALL"
        rec["reason"] = (
            f"Paired unassigned faces {handles} ({ov_len:.1f}mm direct overlap at {sep:.1f}mm spacing) "
            f"corroborated by two-end attachments and independent side-specific CAD returns "
            f"({att_start['return_handles']} at {att_start['matched_wall_id'][-8:]}, "
            f"{att_end['return_handles']} at {att_end['matched_wall_id'][-8:]})"
        )
        return rec

    def _find_end_attachment_and_returns(
        self,
        end_pt: tuple[float, float],
        out_dir: tuple[float, float],
        f1: _FacePrimitive,
        f2: _FacePrimitive,
        wall_records: list[dict[str, Any]],
        all_prim_map: dict[str, _FacePrimitive],
    ) -> dict[str, Any]:
        face_snap = max(10.0, self.endpoint_snap_tol_mm)
        best: Optional[dict[str, Any]] = None

        for w in wall_records:
            det = out_dir[0] * w["dir"][1] - out_dir[1] * w["dir"][0]
            sin_t = abs(det)
            if sin_t < 0.70:
                continue
            dp = (w["p1"][0] - end_pt[0], w["p1"][1] - end_pt[1])
            ext_d = (dp[0] * w["dir"][1] - dp[1] * w["dir"][0]) / det
            proj_w = (dp[0] * out_dir[1] - dp[1] * out_dir[0]) / det
            max_ext = min(self.max_ext_mm, (w["thickness_mm"] / (2.0 * max(0.2, sin_t))) + self.drafting_margin_mm)
            if not (-face_snap <= ext_d <= max_ext):
                continue
            ix = end_pt[0] + ext_d * out_dir[0]
            iy = end_pt[1] + ext_d * out_dir[1]

            # Check corner attachment vs strictly interior T-junction on w
            d_w_start = math.hypot(ix - w["p1"][0], iy - w["p1"][1])
            d_w_end = math.hypot(ix - w["p2"][0], iy - w["p2"][1])
            max_w_ext = min(self.max_ext_mm, (w["thickness_mm"] / (2.0 * max(0.2, sin_t))) + self.drafting_margin_mm)

            j_role: Optional[str] = None
            j_type: Optional[str] = None
            if d_w_start <= max_w_ext:
                j_role = "START_ENDPOINT"
                j_type = "CORNER_L"
            elif d_w_end <= max_w_ext:
                j_role = "END_ENDPOINT"
                j_type = "CORNER_L"
            elif self.drafting_margin_mm < proj_w < (w["length_mm"] - self.drafting_margin_mm):
                j_role = "SEGMENT_INTERIOR"
                j_type = "T_JUNCTION"
            else:
                continue

            # Check independent side-specific CAD return lines on w meeting f1 & f2 endpoints cleanly
            ret1 = self._match_face_to_wall_return(f1, end_pt, out_dir, w["primitives"], all_prim_map, face_snap)
            ret2 = self._match_face_to_wall_return(f2, end_pt, out_dir, w["primitives"], all_prim_map, face_snap)
            valid_ret = (ret1 is not None and ret2 is not None and ret1 != ret2)

            cand = {
                "matched_wall_id": w["id"],
                "junction_role": j_role,
                "junction_type": j_type,
                "extension_distance_mm": round(max(0.0, ext_d), 2),
                "intersection_pt": [round(ix, 2), round(iy, 2)],
                "face_1_return_handle": ret1,
                "face_2_return_handle": ret2,
                "return_handles": [h for h in (ret1, ret2) if h],
                "valid_returns": valid_ret,
            }
            if best is None or (cand["valid_returns"] and not best["valid_returns"]) or (
                cand["valid_returns"] == best["valid_returns"] and cand["extension_distance_mm"] < best["extension_distance_mm"]
            ):
                best = cand

        if best is not None:
            return best
        return {
            "matched_wall_id": None,
            "junction_role": None,
            "junction_type": None,
            "extension_distance_mm": None,
            "intersection_pt": None,
            "face_1_return_handle": None,
            "face_2_return_handle": None,
            "return_handles": [],
            "valid_returns": False,
        }

    def _match_face_to_wall_return(
        self,
        face: _FacePrimitive,
        end_pt: tuple[float, float],
        out_dir: tuple[float, float],
        wall_prim_handles: list[str],
        all_prim_map: dict[str, _FacePrimitive],
        face_snap: float,
    ) -> Optional[str]:
        """Verify face's endpoint on the end_pt side meets an endpoint of a perpendicular return on w."""
        # Pick the endpoint of `face` situated at the `out_dir` end (never the opposite pier end)
        p1_proj = (face.p1[0] - end_pt[0]) * out_dir[0] + (face.p1[1] - end_pt[1]) * out_dir[1]
        p2_proj = (face.p2[0] - end_pt[0]) * out_dir[0] + (face.p2[1] - end_pt[1]) * out_dir[1]
        f_end = face.p1 if p1_proj >= p2_proj else face.p2

        for wh in wall_prim_handles:
            rp = all_prim_map.get(wh)
            if rp is None:
                continue
            # Return segment must intersect at substantial angle (non-parallel to pier)
            if abs(rp.ux * out_dir[0] + rp.uy * out_dir[1]) > 0.35:
                continue
            d_end = min(
                math.hypot(f_end[0] - rp.p1[0], f_end[1] - rp.p1[1]),
                math.hypot(f_end[0] - rp.p2[0], f_end[1] - rp.p2[1]),
            )
            if d_end <= face_snap:
                return rp.handle
        return None

    def _has_collinear_competing_face(
        self,
        face: _FacePrimitive,
        ref_pt: tuple[float, float],
        u_dir: tuple[float, float],
        ov_len: float,
        eligible_prims: list[_FacePrimitive],
        exclude: set[str],
    ) -> bool:
        nx, ny = -u_dir[1], u_dir[0]
        face_lat = (face.p1[0] - ref_pt[0]) * nx + (face.p1[1] - ref_pt[1]) * ny
        ang_cos = math.cos(math.radians(self.angle_tol_deg))
        for p in eligible_prims:
            if p.handle in exclude:
                continue
            if abs(p.ux * u_dir[0] + p.uy * u_dir[1]) < ang_cos:
                continue
            p_lat = (p.p1[0] - ref_pt[0]) * nx + (p.p1[1] - ref_pt[1]) * ny
            if abs(p_lat - face_lat) > self.lateral_tol_mm:
                continue
            pa = (p.p1[0] - ref_pt[0]) * u_dir[0] + (p.p1[1] - ref_pt[1]) * u_dir[1]
            pb = (p.p2[0] - ref_pt[0]) * u_dir[0] + (p.p2[1] - ref_pt[1]) * u_dir[1]
            ov = max(0.0, min(max(pa, pb), ov_len) - max(min(pa, pb), 0.0))
            if ov > self.endpoint_snap_tol_mm:
                return True
        return False

    def _overlaps_any_wall(self, c_line: sg.LineString, existing_lines: list[sg.LineString]) -> bool:
        pts = list(c_line.coords)
        p1, p2 = pts[0], pts[-1]
        L = c_line.length
        if L <= 0:
            return False
        ux, uy = (p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L
        nx, ny = -uy, ux
        ang_cos = math.cos(math.radians(20.0))

        for wl in existing_lines:
            wpts = list(wl.coords)
            if len(wpts) < 2:
                continue
            q1, q2 = wpts[0], wpts[-1]
            wlen = wl.length
            if wlen <= 0:
                continue
            if abs(((q2[0] - q1[0]) / wlen) * ux + ((q2[1] - q1[1]) / wlen) * uy) < ang_cos:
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

    def _check_aperture_safety(
        self,
        c_line: sg.LineString,
        c_p1: tuple[float, float],
        ext_p1: Optional[list[float]],
        c_p2: tuple[float, float],
        ext_p2: Optional[list[float]],
        aperture_lines: list[tuple[str, sg.LineString, sg.Polygon]],
    ) -> Optional[str]:
        pts = list(c_line.coords)
        q1, q2 = pts[0], pts[-1]
        wlen = c_line.length
        wu = ((q2[0] - q1[0]) / wlen, (q2[1] - q1[1]) / wlen)

        ext_segs: list[sg.LineString] = []
        if ext_p1 is not None and math.hypot(ext_p1[0] - c_p1[0], ext_p1[1] - c_p1[1]) > self.aperture_clearance_mm:
            ext_segs.append(sg.LineString([c_p1, tuple(ext_p1)]))
        if ext_p2 is not None and math.hypot(ext_p2[0] - c_p2[0], ext_p2[1] - c_p2[1]) > self.aperture_clearance_mm:
            ext_segs.append(sg.LineString([c_p2, tuple(ext_p2)]))

        for op_id, ap_line, ap_buf in aperture_lines:
            ap_pts = list(ap_line.coords)
            p1, p2 = ap_pts[0], ap_pts[-1]
            ap_len = ap_line.length
            ap_u = ((p2[0] - p1[0]) / ap_len, (p2[1] - p1[1]) / ap_len)
            dot = abs(ap_u[0] * wu[0] + ap_u[1] * wu[1])
            ang_diff = math.degrees(math.acos(min(1.0, dot)))

            if c_line.intersects(ap_line):
                inter = c_line.intersection(ap_line)
                if inter.geom_type == "Point" and ang_diff > 45.0:
                    d1 = ap_line.interpolate(0.0).distance(inter)
                    d2 = ap_line.interpolate(ap_len).distance(inter)
                    if d1 > self.aperture_crossing_end_tol_mm and d2 > self.aperture_crossing_end_tol_mm:
                        return f"Wall centerline transversely crosses protected aperture {op_id}"

            if ap_line.buffer(10.0).intersects(c_line) and ang_diff <= 20.0:
                t1 = (q1[0] - p1[0]) * ap_u[0] + (q1[1] - p1[1]) * ap_u[1]
                t2 = (q2[0] - p1[0]) * ap_u[0] + (q2[1] - p1[1]) * ap_u[1]
                ov = max(0.0, min(max(t1, t2), ap_len) - max(min(t1, t2), 0.0))
                if ov > self.aperture_collinear_overlap_tol_mm:
                    return f"Wall centerline overlaps protected aperture {op_id} by {ov:.1f}mm"

            for seg in ext_segs:
                if seg.crosses(ap_line) or seg.intersects(ap_buf):
                    return f"Junction extension path interferes with protected aperture {op_id}"

        return None

    def _build_wall_dict(self, cand: dict[str, Any], prim_by_handle: dict[str, _FacePrimitive]) -> dict[str, Any]:
        handles = list(cand["primitive_handles"])
        p1, p2 = cand["centerline_coords"][0], cand["centerline_coords"][1]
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
                    "proposal_confidence": 0.72,
                    "primitive_semantic_type": prim_by_handle[h].semantic_type if h in prim_by_handle else "UNKNOWN",
                    "classification_confidence": prim_by_handle[h].classification_confidence if h in prim_by_handle else 0.0,
                }
                for h in handles
            ],
            "source_layers": layers,
            "source_dxf_types": ["LINE"],
            "assembly_method": "GEOMETRIC_INFERENCE",
            "classification_confidence": 0.72,
            "bounding_box": [min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])],
            "geometry_wkt": c_wkt,
            "wall_centerline_wkt": c_wkt,
            "thickness_mm": thick_mm,
            "length_mm": length_mm,
            "metadata": {
                "is_seed": False,
                "proposal_classification": "ACCEPTED_PROVISIONAL",
                "reconstruction_rule": "LOCAL_INTERIOR_PAIRED_FACE_SHADOW_RULE",
                "handles_face_1": [cand["face_1_handle"]],
                "handles_face_2": [cand["face_2_handle"]],
                "matched_recurring_offset_cluster": cand["matched_band_id"],
                "cluster_support_count": cand["cluster_support_count"],
                "longitudinal_aspect_ratio": cand["aspect_ratio"],
                "start_attachment_evidence": cand["start_attachment_evidence"],
                "end_attachment_evidence": cand["end_attachment_evidence"],
                "proposal_confidence": 0.72,
                "final_acceptance_reason": cand["reason"],
                "original_seed_primitives": [],
                "newly_added_primitives": handles,
                "centerline_coords": cand["centerline_coords"],
            },
        }
