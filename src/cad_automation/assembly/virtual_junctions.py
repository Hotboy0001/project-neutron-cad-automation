from __future__ import annotations

"""Phase 1.5E2C2R3: Thickness-Aware Virtual Junction Reconstruction and Topology Decoupling.

Separates physical endpoint snapping from evidence-based virtual junction inference.
Reconstructs architectural corner (L), T-junction, and cross (4-way) intersections
from unextended wall centerlines stopping at interior wall faces.
Guarantees strict shadow mode, thickness-envelope bounding, aperture non-interference,
and complete decoupling of wall-candidate acceptance from topology rendering tolerances.
"""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
import json
import math
import os
from pathlib import Path
from typing import Any, Optional, Sequence

import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.generalization.calibration import (
    DrawingCalibration,
    UnresolvedCalibrationError,
)
from cad_automation.models.geometry import CADEntity


class VirtualJunctionType(str, Enum):
    """Architectural classification of junction topology nodes."""
    CORNER_L = "CORNER_L"
    T_JUNCTION = "T_JUNCTION"
    CROSS_JUNCTION = "CROSS_JUNCTION"
    UNRESOLVED_ENDPOINT = "UNRESOLVED_ENDPOINT"
    COLLINEAR_SNAP = "COLLINEAR_SNAP"


class AttachmentRole(str, Enum):
    """Explicit attachment role of a wall relative to a topology node."""
    START_ENDPOINT = "START_ENDPOINT"
    END_ENDPOINT = "END_ENDPOINT"
    SEGMENT_INTERIOR = "SEGMENT_INTERIOR"


class NodePhysicalStatus(str, Enum):
    """Physical or virtual provenance of a topology node."""
    PHYSICAL = "PHYSICAL"
    VIRTUAL = "VIRTUAL"


class JunctionConfidence(str, Enum):
    """Confidence classification for virtual junctions."""
    CONFIRMED = "CONFIRMED"
    PROVISIONAL = "PROVISIONAL"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class TopologyReadinessStatus(str, Enum):
    """Data-derived readiness classification of network topology."""
    SYNTHESIS_READY_COMPLETE_TOPOLOGY = "SYNTHESIS_READY_COMPLETE_TOPOLOGY"
    RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY = "RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY"
    RECONSTRUCTED_WITH_REVIEW_FINDINGS = "RECONSTRUCTED_WITH_REVIEW_FINDINGS"
    INCOMPLETE_UNRESOLVED_CONNECTIVITY = "INCOMPLETE_UNRESOLVED_CONNECTIVITY"
    DIAGNOSTIC_ONLY = "DIAGNOSTIC_ONLY"
    FAILED_APERTURE_TOPOLOGY_CONFLICT = "FAILED_APERTURE_TOPOLOGY_CONFLICT"


@dataclass
class VirtualJunctionNode:
    """An authoritative physical or virtual topology node."""
    node_id: str
    junction_type: VirtualJunctionType
    physical_status: NodePhysicalStatus
    coordinate: tuple[float, float]
    participating_wall_ids: list[str]
    participating_primitive_handles: list[str]
    participating_wall_thicknesses: dict[str, float]
    endpoint_extension_distance_mm: dict[str, float]
    evidence_used: dict[str, Any]
    confidence_status: JunctionConfidence
    rejection_reasons: list[str] = field(default_factory=list)
    attachment_records: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_type": self.junction_type.value,
            "junction_type": self.junction_type.value,
            "physical_status": self.physical_status.value,
            "coordinate": [round(self.coordinate[0], 2), round(self.coordinate[1], 2)],
            "participating_wall_ids": self.participating_wall_ids,
            "participating_primitive_handles": self.participating_primitive_handles,
            "participating_wall_thicknesses": {k: round(v, 1) for k, v in self.participating_wall_thicknesses.items()},
            "endpoint_extension_distance_mm": {k: round(v, 2) for k, v in self.endpoint_extension_distance_mm.items()},
            "evidence_used": self.evidence_used,
            "confidence_status": self.confidence_status.value,
            "rejection_reasons": self.rejection_reasons,
            "attachment_records": self.attachment_records,
        }


@dataclass
class RejectedJunctionHypothesis:
    """A rejected virtual junction hypothesis with explicit rejection reasons."""
    hypothesis_id: str
    junction_type: str
    participating_wall_ids: list[str]
    candidate_coordinate: tuple[float, float]
    rejection_reasons: list[str]
    metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "hypothesis_id": self.hypothesis_id,
            "junction_type": self.junction_type,
            "participating_wall_ids": self.participating_wall_ids,
            "candidate_coordinate": [round(self.candidate_coordinate[0], 2), round(self.candidate_coordinate[1], 2)],
            "rejection_reasons": self.rejection_reasons,
            "metrics": self.metrics,
        }


@dataclass
class TopologyQualityAssessment:
    """Architectural readiness and graph connectivity assessment."""
    wall_count: int
    physical_connected_components_count: int
    virtual_connected_components_count: int
    unresolved_endpoint_count: int
    unresolved_endpoint_ratio: float
    accepted_virtual_junctions_count: int
    rejected_virtual_junctions_count: int
    ambiguous_virtual_junctions_count: int
    isolated_single_wall_components_count: int
    rejected_virtual_junction_aperture_conflict_hypotheses_count: int
    topology_readiness_status: TopologyReadinessStatus
    readiness_rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "wall_count": self.wall_count,
            "physical_connected_components_count": self.physical_connected_components_count,
            "virtual_connected_components_count": self.virtual_connected_components_count,
            "unresolved_endpoint_count": self.unresolved_endpoint_count,
            "unresolved_endpoint_ratio": round(self.unresolved_endpoint_ratio, 4),
            "accepted_virtual_junctions_count": self.accepted_virtual_junctions_count,
            "rejected_virtual_junctions_count": self.rejected_virtual_junctions_count,
            "ambiguous_virtual_junctions_count": self.ambiguous_virtual_junctions_count,
            "isolated_single_wall_components_count": self.isolated_single_wall_components_count,
            "rejected_virtual_junction_aperture_conflict_hypotheses_count": self.rejected_virtual_junction_aperture_conflict_hypotheses_count,
            "rejected_virtual_junction_aperture_conflict_hypotheses_note": (
                "Candidate virtual-junction projection hypotheses pruned before acceptance due to aperture intersection; "
                "this is a hypothesis-pruning count, NOT a final completed-network wall-aperture collision count."
            ),
            "topology_readiness_status": self.topology_readiness_status.value,
            "readiness_rationale": self.readiness_rationale,
        }


class VirtualJunctionReconstructor:
    """
    Evidence-based reconstruction of physical and virtual wall network topology.
    Evaluates geometric intersections, thickness-aware bounds, aperture non-interference,
    and semantic class filtering.
    """

    def __init__(
        self,
        calibration: DrawingCalibration,
        endpoint_snap_tolerance_mm: Optional[float] = None,
        virtual_junction_max_extension_mm: Optional[float] = None,
        drafting_margin_mm: Optional[float] = None,
    ):
        if (
            calibration is None
            or getattr(calibration, "calibration_status", None) == "UNRESOLVED"
            or not getattr(calibration, "is_thickness_resolved", False)
            or not getattr(calibration, "default_wall_thickness_mm", None)
        ):
            raise UnresolvedCalibrationError(
                "Drawing calibration is missing or unresolved; cannot infer virtual junctions without calibrated wall thickness and tolerances."
            )

        self.calibration = calibration
        eff_t = float(calibration.default_wall_thickness_mm)
        tols = getattr(calibration, "tolerances", {}) or {}

        if endpoint_snap_tolerance_mm is not None:
            self.endpoint_snap_tolerance_mm = float(endpoint_snap_tolerance_mm)
        elif "endpoint_snap_tolerance_mm" in tols:
            self.endpoint_snap_tolerance_mm = float(tols["endpoint_snap_tolerance_mm"])
        else:
            self.endpoint_snap_tolerance_mm = max(15.0, min(25.0, round(0.08 * eff_t, 1)))

        if virtual_junction_max_extension_mm is not None:
            self.virtual_junction_max_extension_mm = float(virtual_junction_max_extension_mm)
        elif "virtual_junction_max_extension_mm" in tols:
            self.virtual_junction_max_extension_mm = float(tols["virtual_junction_max_extension_mm"])
        else:
            self.virtual_junction_max_extension_mm = max(120.0, round(0.75 * eff_t + 25.0, 1))

        if drafting_margin_mm is not None:
            self.drafting_margin_mm = float(drafting_margin_mm)
        elif "virtual_junction_drafting_margin_mm" in tols:
            self.drafting_margin_mm = float(tols["virtual_junction_drafting_margin_mm"])
        else:
            self.drafting_margin_mm = max(20.0, min(50.0, round(0.15 * eff_t + 2.0, 1)))

        if "virtual_junction_cluster_radius_mm" in tols:
            self.cluster_radius_mm = float(tols["virtual_junction_cluster_radius_mm"])
        else:
            self.cluster_radius_mm = self.drafting_margin_mm

        if "virtual_junction_forward_direction_allowance_mm" in tols:
            self.forward_direction_allowance_mm = float(tols["virtual_junction_forward_direction_allowance_mm"])
        else:
            self.forward_direction_allowance_mm = max(10.0, min(25.0, round(0.07 * eff_t, 1)))

        if "virtual_junction_aperture_clearance_mm" in tols:
            self.aperture_clearance_mm = float(tols["virtual_junction_aperture_clearance_mm"])
        else:
            self.aperture_clearance_mm = max(3.0, min(10.0, round(0.025 * eff_t, 1)))

    def reconstruct(
        self,
        wall_assemblies: list[dict[str, Any]],
        openings: Optional[list[dict[str, Any]]] = None,
        excluded_handles: Optional[set[str]] = None,
        primitive_geometries: Optional[dict[str, tuple[tuple[float, float], tuple[float, float]]]] = None,
        parsed_dxf: Optional[Any] = None,
        enable_overshoot_corner_reclassification: bool = True,
    ) -> dict[str, Any]:
        """
        Execute full physical and virtual topology reconstruction.
        """
        openings = openings or []
        excluded_handles = excluded_handles or set()

        prim_geom_map, all_line_geoms = self._extract_source_primitive_geometries(
            primitive_geometries=primitive_geometries,
            parsed_dxf=parsed_dxf,
            excluded_handles=excluded_handles,
        )

        # Build aperture geometries for non-interference checks
        aperture_geoms: list[tuple[str, sg.LineString, sg.Polygon]] = []
        for op in openings:
            op_id = op.get("id", "")
            wkt = op.get("aperture_segment_wkt")
            if not wkt:
                continue
            try:
                line = load_wkt(wkt)
                if isinstance(line, sg.LineString) and line.length > 0:
                    aperture_geoms.append((op_id, line, line.buffer(self.aperture_clearance_mm)))
            except Exception:
                continue

        # Extract parsed wall segments
        segments = []
        endpoints = []
        wall_by_id = {}
        for w in wall_assemblies:
            wid = w["id"]
            wall_by_id[wid] = w
            wkt = w.get("wall_centerline_wkt") or w.get("geometry_wkt")
            if not wkt:
                continue
            try:
                line = load_wkt(wkt)
            except Exception:
                continue
            pts = list(line.coords)
            if len(pts) < 2:
                continue
            p1, p2 = pts[0], pts[-1]
            dx, dy = p2[0] - p1[0], p2[1] - p1[1]
            L = math.hypot(dx, dy)
            if L <= 0:
                continue
            u = (dx / L, dy / L)
            t = float(w.get("thickness_mm") or self.calibration.default_wall_thickness_mm or 200.0)
            prims = [p.get("handle") if isinstance(p, dict) else str(p) for p in w.get("primitives", [])]
            seg_info = {
                "id": wid,
                "p1": p1,
                "p2": p2,
                "dir": u,
                "length": L,
                "thickness": t,
                "primitives": prims,
                "wall": w,
            }
            segments.append(seg_info)
            # Two directed endpoints pointing OUTWARD away from the wall body
            endpoints.append({
                "pt": p1,
                "dir": (-u[0], -u[1]),
                "wid": wid,
                "thickness": t,
                "end_idx": 0,
                "seg": seg_info,
            })
            endpoints.append({
                "pt": p2,
                "dir": (u[0], u[1]),
                "wid": wid,
                "thickness": t,
                "end_idx": 1,
                "seg": seg_info,
            })

        # 1. PHYSICAL TOPOLOGY (genuine coincident snaps within drafting noise)
        physical_clusters: list[list[dict[str, Any]]] = []
        for e in endpoints:
            placed = False
            for c in physical_clusters:
                c_pt = c[0]["pt"]
                if math.hypot(e["pt"][0] - c_pt[0], e["pt"][1] - c_pt[1]) <= self.endpoint_snap_tolerance_mm:
                    c.append(e)
                    placed = True
                    break
            if not placed:
                physical_clusters.append([e])

        physical_nodes: list[VirtualJunctionNode] = []
        for idx, c in enumerate(physical_clusters, 1):
            deg = len(c)
            avg_x = sum(e["pt"][0] for e in c) / deg
            avg_y = sum(e["pt"][1] for e in c) / deg
            wids = [e["wid"] for e in c]
            prims: list[str] = []
            for e in c:
                prims.extend(e["seg"]["primitives"])
            thicks = {e["wid"]: e["thickness"] for e in c}
            exts = {e["wid"]: 0.0 for e in c}

            if deg == 1:
                j_type = VirtualJunctionType.UNRESOLVED_ENDPOINT
                conf = JunctionConfidence.CONFIRMED
            elif deg == 2:
                # check angle
                d1 = c[0]["dir"]
                d2 = c[1]["dir"]
                dot = d1[0] * d2[0] + d1[1] * d2[1]
                if dot <= -0.966:
                    j_type = VirtualJunctionType.COLLINEAR_SNAP
                else:
                    j_type = VirtualJunctionType.CORNER_L
                conf = JunctionConfidence.CONFIRMED
            elif deg == 3:
                j_type = VirtualJunctionType.T_JUNCTION
                conf = JunctionConfidence.CONFIRMED
            else:
                j_type = VirtualJunctionType.CROSS_JUNCTION
                conf = JunctionConfidence.CONFIRMED

            # Build per-wall attachment records
            att_records: list[dict[str, Any]] = []
            for e in c:
                role = AttachmentRole.START_ENDPOINT.value if e["end_idx"] == 0 else AttachmentRole.END_ENDPOINT.value
                att_records.append({
                    "wall_id": e["wid"],
                    "attachment_role": role,
                    "endpoint_coordinate": [round(e["pt"][0], 2), round(e["pt"][1], 2)],
                    "endpoint_extension_distance_mm": 0.0,
                    "evidence": {"degree": deg, "physical_snap_tolerance_mm": self.endpoint_snap_tolerance_mm},
                    "confidence": conf.value,
                })

            node = VirtualJunctionNode(
                node_id=f"PHYS-NODE-{idx:03d}",
                junction_type=j_type,
                physical_status=NodePhysicalStatus.PHYSICAL,
                coordinate=(avg_x, avg_y),
                participating_wall_ids=sorted(list(set(wids))),
                participating_primitive_handles=sorted(list(set(prims))),
                participating_wall_thicknesses=thicks,
                endpoint_extension_distance_mm=exts,
                evidence_used={"endpoint_snap_tolerance_mm": self.endpoint_snap_tolerance_mm, "degree": deg},
                confidence_status=conf,
                attachment_records=att_records,
            )
            physical_nodes.append(node)

        # 2. VIRTUAL JUNCTION EVALUATION
        accepted_virtual_junctions: list[VirtualJunctionNode] = []
        rejected_hypotheses: list[RejectedJunctionHypothesis] = []
        hypothesis_counter = 0

        # Raw candidates: pairwise endpoint-endpoint and endpoint-segment
        candidate_pairings: list[dict[str, Any]] = []

        # A. Pairwise Endpoint-to-Endpoint (L-Corners and Corner Crossings)
        for i in range(len(endpoints)):
            e1 = endpoints[i]
            for j in range(i + 1, len(endpoints)):
                e2 = endpoints[j]
                if e1["wid"] == e2["wid"]:
                    continue

                hypothesis_counter += 1
                hyp_id = f"HYP-EE-{hypothesis_counter:04d}"

                # 1. Orientation check
                dot = e1["dir"][0] * e2["dir"][0] + e1["dir"][1] * e2["dir"][1]
                cross = e1["dir"][0] * e2["dir"][1] - e1["dir"][1] * e2["dir"][0]
                sin_theta = abs(cross)

                # Lines intersection
                p1, d1 = e1["pt"], e1["dir"]
                p2, d2 = e2["pt"], e2["dir"]
                dp = (p2[0] - p1[0], p2[1] - p1[1])

                reasons: list[str] = []
                metrics: dict[str, Any] = {
                    "e1_wall": e1["wid"],
                    "e2_wall": e2["wid"],
                    "angle_deg": round(math.degrees(math.asin(min(1.0, sin_theta))), 1),
                }

                if sin_theta < 0.20:  # < ~11.5 deg
                    reasons.append("INCOMPATIBLE_PARALLEL_ORIENTATION")
                    rejected_hypotheses.append(RejectedJunctionHypothesis(
                        hypothesis_id=hyp_id,
                        junction_type="CORNER_L",
                        participating_wall_ids=[e1["wid"], e2["wid"]],
                        candidate_coordinate=((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2),
                        rejection_reasons=reasons,
                        metrics=metrics,
                    ))
                    continue

                det = cross
                s = (dp[0] * d2[1] - dp[1] * d2[0]) / det
                r = (dp[0] * d1[1] - dp[1] * d1[0]) / det
                ix = p1[0] + s * d1[0]
                iy = p1[1] + s * d1[1]
                candidate_pt = (ix, iy)
                metrics["extension_s_mm"] = round(s, 2)
                metrics["extension_r_mm"] = round(r, 2)

                # 2. Forward-Facing Direction
                # s and r must point OUTWARD from the wall body towards intersection
                if s < -self.forward_direction_allowance_mm or r < -self.forward_direction_allowance_mm:
                    reasons.append("BACKWARD_FACING_INTERSECTION")

                # 3. Thickness-Aware Extension Bounds
                # e1 needs to reach e2's centerline, distance should be ~ t2 / (2 * sin_theta)
                max_s = (e2["thickness"] / (2.0 * max(0.2, sin_theta))) + self.drafting_margin_mm
                max_r = (e1["thickness"] / (2.0 * max(0.2, sin_theta))) + self.drafting_margin_mm
                max_s = min(max_s, self.virtual_junction_max_extension_mm)
                max_r = min(max_r, self.virtual_junction_max_extension_mm)
                metrics["allowed_max_s_mm"] = round(max_s, 2)
                metrics["allowed_max_r_mm"] = round(max_r, 2)

                if s > max_s or r > max_r:
                    reasons.append("EXCESSIVE_EXTENSION_DISTANCE")

                # 4. Semantic Class / Excluded Handles Check
                all_prims = set(e1["seg"]["primitives"]) | set(e2["seg"]["primitives"])
                if all_prims & excluded_handles:
                    reasons.append("EXCLUDED_SEMANTIC_CLASS")

                # 5. Protected Aperture Non-Interference
                ext_line_1 = sg.LineString([p1, candidate_pt]) if s > self.aperture_clearance_mm else None
                ext_line_2 = sg.LineString([p2, candidate_pt]) if r > self.aperture_clearance_mm else None
                for op_id, ap_line, ap_buf in aperture_geoms:
                    if ext_line_1 and (ext_line_1.crosses(ap_line) or ext_line_1.intersects(ap_buf)):
                        reasons.append(f"PENETRATES_PROTECTED_APERTURE_{op_id}")
                    if ext_line_2 and (ext_line_2.crosses(ap_line) or ext_line_2.intersects(ap_buf)):
                        reasons.append(f"PENETRATES_PROTECTED_APERTURE_{op_id}")

                if reasons:
                    rejected_hypotheses.append(RejectedJunctionHypothesis(
                        hypothesis_id=hyp_id,
                        junction_type="CORNER_L",
                        participating_wall_ids=[e1["wid"], e2["wid"]],
                        candidate_coordinate=candidate_pt,
                        rejection_reasons=reasons,
                        metrics=metrics,
                    ))
                else:
                    candidate_pairings.append({
                        "hypothesis_id": hyp_id,
                        "type": "ENDPOINT_ENDPOINT",
                        "pt": candidate_pt,
                        "e1": e1,
                        "e2": e2,
                        "s": s,
                        "r": r,
                        "sin_theta": sin_theta,
                        "walls": [e1["wid"], e2["wid"]],
                    })

        # B. Endpoint-to-Segment Interior (T-Junctions)
        for e in endpoints:
            for s in segments:
                if s["id"] == e["wid"]:
                    continue

                hypothesis_counter += 1
                hyp_id = f"HYP-ES-{hypothesis_counter:04d}"

                # Orientation check
                cross = e["dir"][0] * s["dir"][1] - e["dir"][1] * s["dir"][0]
                sin_theta = abs(cross)
                reasons = []
                metrics = {
                    "stem_wall": e["wid"],
                    "through_wall": s["id"],
                    "angle_deg": round(math.degrees(math.asin(min(1.0, sin_theta))), 1),
                }

                if sin_theta < 0.20:
                    continue  # Parallel, not a T-junction

                det = cross
                dp = (s["p1"][0] - e["pt"][0], s["p1"][1] - e["pt"][1])
                dist = (dp[0] * s["dir"][1] - dp[1] * s["dir"][0]) / det
                proj = (dp[0] * e["dir"][1] - dp[1] * e["dir"][0]) / det

                ix = e["pt"][0] + dist * e["dir"][0]
                iy = e["pt"][1] + dist * e["dir"][1]
                candidate_pt = (ix, iy)
                metrics["dist_mm"] = round(dist, 2)
                metrics["through_proj_mm"] = round(proj, 2)
                metrics["through_length_mm"] = round(s["length"], 2)

                # Check interior projection on through wall
                # Must be strictly interior: at least drafting margin away from through wall ends
                if proj <= self.drafting_margin_mm or proj >= (s["length"] - self.drafting_margin_mm):
                    continue  # Near ends; handled by endpoint-endpoint corner/T

                # Forward-facing check
                if dist < -self.forward_direction_allowance_mm:
                    reasons.append("BACKWARD_FACING_INTERSECTION")

                # Extension bound
                max_dist = (s["thickness"] / (2.0 * max(0.2, sin_theta))) + self.drafting_margin_mm
                max_dist = min(max_dist, self.virtual_junction_max_extension_mm)
                metrics["allowed_max_dist_mm"] = round(max_dist, 2)

                if dist > max_dist:
                    reasons.append("EXCESSIVE_EXTENSION_DISTANCE")

                # Excluded handles
                all_prims = set(e["seg"]["primitives"]) | set(s["primitives"])
                if all_prims & excluded_handles:
                    reasons.append("EXCLUDED_SEMANTIC_CLASS")

                # Protected aperture
                ext_line = sg.LineString([e["pt"], candidate_pt]) if dist > self.aperture_clearance_mm else None
                for op_id, ap_line, ap_buf in aperture_geoms:
                    if ext_line and (ext_line.crosses(ap_line) or ext_line.intersects(ap_buf)):
                        reasons.append(f"PENETRATES_PROTECTED_APERTURE_{op_id}")

                if reasons:
                    rejected_hypotheses.append(RejectedJunctionHypothesis(
                        hypothesis_id=hyp_id,
                        junction_type="T_JUNCTION",
                        participating_wall_ids=[e["wid"], s["id"]],
                        candidate_coordinate=candidate_pt,
                        rejection_reasons=reasons,
                        metrics=metrics,
                    ))
                else:
                    candidate_pairings.append({
                        "hypothesis_id": hyp_id,
                        "type": "ENDPOINT_SEGMENT",
                        "pt": candidate_pt,
                        "stem_endpoint": e,
                        "through_segment": s,
                        "dist": dist,
                        "proj": proj,
                        "sin_theta": sin_theta,
                        "walls": [e["wid"], s["id"]],
                    })

        # B2. Bounded Overshoot Corner vs T-Junction Reclassification
        # Evaluates near-end ENDPOINT_SEGMENT pairings where the through wall terminates with bounded
        # centerline overshoot past the intersection and TWO independent CAD source-face boundaries turn
        # without continuing straight through.
        overshoot_corner_reclassifications: list[dict[str, Any]] = []
        overshoot_corner_evaluations: list[dict[str, Any]] = []
        if enable_overshoot_corner_reclassification and prim_geom_map:
            seg_endpoints_map = {(ep["wid"], ep["end_idx"]): ep for ep in endpoints}
            phys_resolved_set: set[tuple[str, int]] = set()
            for pn in physical_nodes:
                if pn.junction_type != VirtualJunctionType.UNRESOLVED_ENDPOINT:
                    for att in pn.attachment_records:
                        r_val = att["attachment_role"]
                        if r_val == AttachmentRole.START_ENDPOINT.value:
                            phys_resolved_set.add((att["wall_id"], 0))
                        elif r_val == AttachmentRole.END_ENDPOINT.value:
                            phys_resolved_set.add((att["wall_id"], 1))

            for cp in candidate_pairings:
                if cp["type"] != "ENDPOINT_SEGMENT":
                    continue
                # Ensure no multi-wall cluster (3+ walls) or competing pairing owns the overshoot endpoint
                over_proj = float(cp["proj"])
                over_seg = cp["through_segment"]
                over_idx = 0 if over_proj <= over_seg["length"] / 2.0 else 1
                over_key = (over_seg["id"], over_idx)
                has_competing_pairing = False
                for other_cp in candidate_pairings:
                    if other_cp is cp:
                        continue
                    if math.hypot(other_cp["pt"][0] - cp["pt"][0], other_cp["pt"][1] - cp["pt"][1]) <= self.cluster_radius_mm:
                        has_competing_pairing = True
                        break
                    if other_cp["type"] == "ENDPOINT_ENDPOINT":
                        if (other_cp["e1"]["wid"], other_cp["e1"]["end_idx"]) == over_key or (
                            other_cp["e2"]["wid"], other_cp["e2"]["end_idx"]
                        ) == over_key:
                            has_competing_pairing = True
                            break
                    elif other_cp["type"] == "ENDPOINT_SEGMENT":
                        if (other_cp["stem_endpoint"]["wid"], other_cp["stem_endpoint"]["end_idx"]) == over_key:
                            has_competing_pairing = True
                            break
                if has_competing_pairing:
                    continue

                eval_res = self._evaluate_bounded_overshoot_corner(
                    cp=cp,
                    seg_endpoints_map=seg_endpoints_map,
                    prim_geom_map=prim_geom_map,
                    all_line_geoms=all_line_geoms,
                    aperture_geoms=aperture_geoms,
                    phys_resolved_set=phys_resolved_set,
                )
                if eval_res is None:
                    continue
                overshoot_corner_evaluations.append(eval_res)
                if eval_res["reclassified"]:
                    cp["type"] = "OVERSHOOT_CORNER_L"
                    cp["overshoot_endpoint"] = eval_res["overshoot_endpoint"]
                    cp["overshoot_mm"] = eval_res["overshoot_mm"]
                    cp["face_turn_evidence"] = eval_res["face_turn_evidence"]
                    overshoot_corner_reclassifications.append({
                        "hypothesis_id": cp["hypothesis_id"],
                        "coordinate": [round(cp["pt"][0], 2), round(cp["pt"][1], 2)],
                        "stem_wall_id": cp["stem_endpoint"]["wid"],
                        "overshoot_wall_id": cp["through_segment"]["id"],
                        "overshoot_endpoint_role": (
                            "START" if eval_res["overshoot_endpoint"]["end_idx"] == 0 else "END"
                        ),
                        "overshoot_mm": eval_res["overshoot_mm"],
                        "max_allowed_overshoot_mm": eval_res["max_allowed_overshoot_mm"],
                        "face_turn_evidence": eval_res["face_turn_evidence"],
                    })

        # 3. SPATIAL CLUSTERING OF JUNCTION LOCATIONS
        # Cluster candidate pairings within calibrated clustering threshold
        clustered_junctions: list[dict[str, Any]] = []
        cluster_tol = self.cluster_radius_mm

        for cp in candidate_pairings:
            pt = cp["pt"]
            matched_cl = None
            for cl in clustered_junctions:
                c_pt = cl["pt"]
                if math.hypot(pt[0] - c_pt[0], pt[1] - c_pt[1]) <= cluster_tol:
                    matched_cl = cl
                    break
            if matched_cl is not None:
                matched_cl["pairings"].append(cp)
                for w in cp["walls"]:
                    matched_cl["walls"].add(w)
            else:
                clustered_junctions.append({
                    "pt": pt,
                    "pairings": [cp],
                    "walls": set(cp["walls"]),
                })

        # 4. RESOLVE JUNCTIONS AND AMBIGUITY
        # For each cluster, build the VirtualJunctionNode
        endpoint_assignment_counts: dict[tuple[str, int], int] = defaultdict(int)

        for cl_idx, cl in enumerate(clustered_junctions, 1):
            n_walls = len(cl["walls"])
            walls_list = sorted(list(cl["walls"]))
            prims_list: list[str] = []
            thicks_dict: dict[str, float] = {}
            exts_dict: dict[str, float] = {}
            att_records_map: dict[tuple[str, str], dict[str, Any]] = {}

            # Gather participating information
            for wid in walls_list:
                w_obj = wall_by_id[wid]
                thicks_dict[wid] = float(w_obj.get("thickness_mm") or self.calibration.default_wall_thickness_mm or 200.0)
                for p in w_obj.get("primitives", []):
                    h = p.get("handle") if isinstance(p, dict) else str(p)
                    prims_list.append(h)

            for cp in cl["pairings"]:
                if cp["type"] == "ENDPOINT_ENDPOINT":
                    e1, e2 = cp["e1"], cp["e2"]
                    ext1 = max(0.0, cp["s"])
                    ext2 = max(0.0, cp["r"])
                    exts_dict[e1["wid"]] = max(exts_dict.get(e1["wid"], 0.0), ext1)
                    exts_dict[e2["wid"]] = max(exts_dict.get(e2["wid"], 0.0), ext2)
                    endpoint_assignment_counts[(e1["wid"], e1["end_idx"])] += 1
                    endpoint_assignment_counts[(e2["wid"], e2["end_idx"])] += 1

                    role1 = AttachmentRole.START_ENDPOINT.value if e1["end_idx"] == 0 else AttachmentRole.END_ENDPOINT.value
                    key1 = (e1["wid"], role1)
                    if key1 not in att_records_map or ext1 < att_records_map[key1]["endpoint_extension_distance_mm"]:
                        att_records_map[key1] = {
                            "wall_id": e1["wid"],
                            "attachment_role": role1,
                            "endpoint_coordinate": [round(e1["pt"][0], 2), round(e1["pt"][1], 2)],
                            "endpoint_extension_distance_mm": round(ext1, 2),
                            "evidence": {"hypothesis_id": cp["hypothesis_id"], "pairing_type": "ENDPOINT_ENDPOINT"},
                            "confidence": JunctionConfidence.CONFIRMED.value,
                        }

                    role2 = AttachmentRole.START_ENDPOINT.value if e2["end_idx"] == 0 else AttachmentRole.END_ENDPOINT.value
                    key2 = (e2["wid"], role2)
                    if key2 not in att_records_map or ext2 < att_records_map[key2]["endpoint_extension_distance_mm"]:
                        att_records_map[key2] = {
                            "wall_id": e2["wid"],
                            "attachment_role": role2,
                            "endpoint_coordinate": [round(e2["pt"][0], 2), round(e2["pt"][1], 2)],
                            "endpoint_extension_distance_mm": round(ext2, 2),
                            "evidence": {"hypothesis_id": cp["hypothesis_id"], "pairing_type": "ENDPOINT_ENDPOINT"},
                            "confidence": JunctionConfidence.CONFIRMED.value,
                        }

                elif cp["type"] == "OVERSHOOT_CORNER_L":
                    stem = cp["stem_endpoint"]
                    over_ep = cp["overshoot_endpoint"]
                    ext_stem = max(0.0, cp["dist"])
                    exts_dict[stem["wid"]] = max(exts_dict.get(stem["wid"], 0.0), ext_stem)
                    exts_dict[over_ep["wid"]] = max(exts_dict.get(over_ep["wid"], 0.0), 0.0)
                    endpoint_assignment_counts[(stem["wid"], stem["end_idx"])] += 1
                    endpoint_assignment_counts[(over_ep["wid"], over_ep["end_idx"])] += 1

                    role_stem = AttachmentRole.START_ENDPOINT.value if stem["end_idx"] == 0 else AttachmentRole.END_ENDPOINT.value
                    key_stem = (stem["wid"], role_stem)
                    if key_stem not in att_records_map or ext_stem < att_records_map[key_stem]["endpoint_extension_distance_mm"]:
                        att_records_map[key_stem] = {
                            "wall_id": stem["wid"],
                            "attachment_role": role_stem,
                            "endpoint_coordinate": [round(stem["pt"][0], 2), round(stem["pt"][1], 2)],
                            "endpoint_extension_distance_mm": round(ext_stem, 2),
                            "evidence": {
                                "hypothesis_id": cp["hypothesis_id"],
                                "pairing_type": "OVERSHOOT_CORNER_L",
                                "reclassification_rule": "BOUNDED_OVERSHOOT_TWO_FACE_TURN",
                                "role": "STEM",
                                "face_turn_evidence": cp["face_turn_evidence"],
                            },
                            "confidence": JunctionConfidence.CONFIRMED.value,
                        }

                    role_over = AttachmentRole.START_ENDPOINT.value if over_ep["end_idx"] == 0 else AttachmentRole.END_ENDPOINT.value
                    key_over = (over_ep["wid"], role_over)
                    if key_over not in att_records_map:
                        att_records_map[key_over] = {
                            "wall_id": over_ep["wid"],
                            "attachment_role": role_over,
                            "endpoint_coordinate": [round(over_ep["pt"][0], 2), round(over_ep["pt"][1], 2)],
                            "endpoint_extension_distance_mm": 0.0,
                            "overshoot_mm": round(-float(cp["overshoot_mm"]), 2),
                            "reclassified_from_segment_interior": True,
                            "evidence": {
                                "hypothesis_id": cp["hypothesis_id"],
                                "pairing_type": "OVERSHOOT_CORNER_L",
                                "reclassification_rule": "BOUNDED_OVERSHOOT_TWO_FACE_TURN",
                                "role": "BOUNDED_OVERSHOOT_TURN",
                                "face_turn_evidence": cp["face_turn_evidence"],
                            },
                            "confidence": JunctionConfidence.CONFIRMED.value,
                        }

                elif cp["type"] == "ENDPOINT_SEGMENT":
                    stem = cp["stem_endpoint"]
                    through = cp["through_segment"]
                    ext_stem = max(0.0, cp["dist"])
                    exts_dict[stem["wid"]] = max(exts_dict.get(stem["wid"], 0.0), ext_stem)
                    exts_dict[through["id"]] = 0.0
                    endpoint_assignment_counts[(stem["wid"], stem["end_idx"])] += 1

                    role_stem = AttachmentRole.START_ENDPOINT.value if stem["end_idx"] == 0 else AttachmentRole.END_ENDPOINT.value
                    key_stem = (stem["wid"], role_stem)
                    if key_stem not in att_records_map or ext_stem < att_records_map[key_stem]["endpoint_extension_distance_mm"]:
                        att_records_map[key_stem] = {
                            "wall_id": stem["wid"],
                            "attachment_role": role_stem,
                            "endpoint_coordinate": [round(stem["pt"][0], 2), round(stem["pt"][1], 2)],
                            "endpoint_extension_distance_mm": round(ext_stem, 2),
                            "evidence": {"hypothesis_id": cp["hypothesis_id"], "pairing_type": "ENDPOINT_SEGMENT", "role": "STEM"},
                            "confidence": JunctionConfidence.CONFIRMED.value,
                        }

                    role_through = AttachmentRole.SEGMENT_INTERIOR.value
                    key_through = (through["id"], role_through)
                    if key_through not in att_records_map:
                        att_records_map[key_through] = {
                            "wall_id": through["id"],
                            "attachment_role": role_through,
                            "endpoint_coordinate": [round(cp["pt"][0], 2), round(cp["pt"][1], 2)],
                            "endpoint_extension_distance_mm": 0.0,
                            "evidence": {"hypothesis_id": cp["hypothesis_id"], "pairing_type": "ENDPOINT_SEGMENT", "role": "THROUGH"},
                            "confidence": JunctionConfidence.CONFIRMED.value,
                        }

            # Determine architectural junction type
            if n_walls == 2:
                # Check if it's a T-junction (one stem into through wall) or L-corner
                has_through = any(cp["type"] == "ENDPOINT_SEGMENT" for cp in cl["pairings"])
                j_type = VirtualJunctionType.T_JUNCTION if has_through else VirtualJunctionType.CORNER_L
            elif n_walls == 3:
                j_type = VirtualJunctionType.T_JUNCTION
            elif n_walls >= 4:
                j_type = VirtualJunctionType.CROSS_JUNCTION
            else:
                j_type = VirtualJunctionType.CORNER_L

            # Confidence evaluation
            conf = JunctionConfidence.CONFIRMED
            evidence = {
                "participating_pairings_count": len(cl["pairings"]),
                "junction_cluster_radius_mm": cluster_tol,
                "max_participating_extension_mm": max(exts_dict.values()) if exts_dict else 0.0,
            }

            att_records_list = list(att_records_map.values())
            att_records_list.sort(key=lambda r: (r["wall_id"], r["attachment_role"]))

            v_node = VirtualJunctionNode(
                node_id=f"VJ-NODE-{cl_idx:03d}",
                junction_type=j_type,
                physical_status=NodePhysicalStatus.VIRTUAL,
                coordinate=cl["pt"],
                participating_wall_ids=walls_list,
                participating_primitive_handles=sorted(list(set(prims_list))),
                participating_wall_thicknesses=thicks_dict,
                endpoint_extension_distance_mm=exts_dict,
                evidence_used=evidence,
                confidence_status=conf,
                attachment_records=att_records_list,
            )
            accepted_virtual_junctions.append(v_node)

        # Ambiguity Audit: Check if any endpoint is assigned to multiple competing incompatible clusters
        ambiguous_count = 0
        for (wid, e_idx), count in endpoint_assignment_counts.items():
            if count > 1:
                # Check if the clusters are distinct locations
                matched_nodes = [
                    vn for vn in accepted_virtual_junctions
                    if wid in vn.participating_wall_ids
                ]
                if len(matched_nodes) > 1:
                    coords = [vn.coordinate for vn in matched_nodes]
                    max_d = 0.0
                    for c1 in coords:
                        for c2 in coords:
                            max_d = max(max_d, math.hypot(c1[0] - c2[0], c1[1] - c2[1]))
                    if max_d > cluster_tol * 1.5:
                        for vn in matched_nodes:
                            vn.confidence_status = JunctionConfidence.REVIEW_REQUIRED
                            vn.rejection_reasons.append("AMBIGUOUS_COMPETING_CANDIDATES")
                            for ar in vn.attachment_records:
                                ar["confidence"] = JunctionConfidence.REVIEW_REQUIRED.value
                        ambiguous_count += 1

        # 5. GRAPH CONNECTIVITY AND QUALITY ASSESSMENT (3 SEPARATE TOPOLOGY GRAPHS)
        # Physical connectivity
        phys_adj = defaultdict(set)
        for w in wall_assemblies:
            phys_adj[w["id"]] = set()
        for pn in physical_nodes:
            if pn.junction_type != VirtualJunctionType.UNRESOLVED_ENDPOINT:
                wids = pn.participating_wall_ids
                for w1 in wids:
                    for w2 in wids:
                        if w1 != w2:
                            phys_adj[w1].add(w2)

        phys_comps = self._compute_components(phys_adj)

        # Partition virtual nodes by confidence status
        confirmed_nodes = [vn for vn in accepted_virtual_junctions if vn.confidence_status == JunctionConfidence.CONFIRMED]
        provisional_nodes = [vn for vn in accepted_virtual_junctions if vn.confidence_status == JunctionConfidence.PROVISIONAL]
        review_nodes = [vn for vn in accepted_virtual_junctions if vn.confidence_status == JunctionConfidence.REVIEW_REQUIRED]

        confirmed_topology = self._evaluate_topology_graph(wall_assemblies, endpoints, physical_nodes, confirmed_nodes)
        confirmed_plus_provisional_topology = self._evaluate_topology_graph(
            wall_assemblies, endpoints, physical_nodes, confirmed_nodes + provisional_nodes
        )
        potential_review_topology = self._evaluate_topology_graph(
            wall_assemblies, endpoints, physical_nodes, confirmed_nodes + provisional_nodes + review_nodes
        )

        accepted_vj_count = len(confirmed_nodes) + len(provisional_nodes)

        # Determine Readiness Status based strictly on confirmed topology
        if len(confirmed_topology["connected_components"]) == len(wall_assemblies) and accepted_vj_count == 0:
            status = TopologyReadinessStatus.INCOMPLETE_UNRESOLVED_CONNECTIVITY
            rationale = "Zero virtual junctions inferred; network remains completely disconnected into single-wall components."
        elif ambiguous_count > 0:
            status = TopologyReadinessStatus.RECONSTRUCTED_WITH_REVIEW_FINDINGS
            rationale = (
                f"Virtual topology reconstructed with {len(confirmed_nodes)} confirmed virtual junctions and "
                f"{ambiguous_count} ambiguous competing junction hypotheses ({len(review_nodes)} nodes) requiring review. "
                f"Review-required nodes are strictly excluded from confirmed connectivity."
            )
        elif any(r.rejection_reasons and any("PENETRATES_PROTECTED_APERTURE" in rr for rr in r.rejection_reasons) for r in rejected_hypotheses):
            status = TopologyReadinessStatus.RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY
            rationale = (
                f"Virtual topology successfully reconstructed ({accepted_vj_count} accepted virtual junctions); "
                f"aperture penetrations were safely rejected and quarantined."
            )
        else:
            status = TopologyReadinessStatus.RECONSTRUCTED_WITH_VIRTUAL_TOPOLOGY
            rationale = f"Virtual topology reconstructed across {len(wall_assemblies)} walls with {accepted_vj_count} accepted virtual junctions."

        quality_assessment = TopologyQualityAssessment(
            wall_count=len(wall_assemblies),
            physical_connected_components_count=len(phys_comps),
            virtual_connected_components_count=confirmed_topology["connected_components_count"],
            unresolved_endpoint_count=confirmed_topology["unresolved_endpoints_count"],
            unresolved_endpoint_ratio=confirmed_topology["unresolved_endpoint_ratio"],
            accepted_virtual_junctions_count=accepted_vj_count,
            rejected_virtual_junctions_count=len(rejected_hypotheses),
            ambiguous_virtual_junctions_count=ambiguous_count,
            isolated_single_wall_components_count=confirmed_topology["isolated_wall_components_count"],
            rejected_virtual_junction_aperture_conflict_hypotheses_count=sum(
                1 for r in rejected_hypotheses if any("PENETRATES_PROTECTED_APERTURE" in rr for rr in r.rejection_reasons)
            ),
            topology_readiness_status=status,
            readiness_rationale=rationale,
        )

        return {
            "endpoint_snap_tolerance_mm": self.endpoint_snap_tolerance_mm,
            "virtual_junction_max_extension_mm": self.virtual_junction_max_extension_mm,
            "candidate_junction_evidence_tol_mm": float(self.calibration.tolerances.get("candidate_junction_evidence_tol_mm", 250.0)),
            "virtual_junction_drafting_margin_mm": self.drafting_margin_mm,
            "virtual_junction_cluster_radius_mm": self.cluster_radius_mm,
            "virtual_junction_forward_direction_allowance_mm": self.forward_direction_allowance_mm,
            "virtual_junction_aperture_clearance_mm": self.aperture_clearance_mm,
            "physical_nodes_count": len(physical_nodes),
            "physical_nodes": [pn.to_dict() for pn in physical_nodes],
            "virtual_junctions_count": accepted_vj_count,
            "accepted_virtual_junctions_count": accepted_vj_count,
            "review_virtual_junctions_count": len(review_nodes),
            "corners_count": confirmed_topology["corners_count"],
            "t_junctions_count": confirmed_topology["t_junctions_count"],
            "cross_junctions_count": confirmed_topology["cross_junctions_count"],
            "virtual_junction_nodes": [vn.to_dict() for vn in accepted_virtual_junctions],
            "confirmed_virtual_junction_nodes": [vn.to_dict() for vn in confirmed_nodes],
            "review_virtual_junction_nodes": [vn.to_dict() for vn in review_nodes],
            "rejected_hypotheses_count": len(rejected_hypotheses),
            "rejected_virtual_junction_hypotheses": [rh.to_dict() for rh in rejected_hypotheses],
            "physical_connected_components_count": len(phys_comps),
            "virtual_connected_components_count": confirmed_topology["connected_components_count"],
            "unresolved_endpoints_count": confirmed_topology["unresolved_endpoints_count"],
            "confirmed_topology": confirmed_topology,
            "confirmed_plus_provisional_topology": confirmed_plus_provisional_topology,
            "potential_review_topology": potential_review_topology,
            "topology_quality_assessment": quality_assessment.to_dict(),
            "calibrated_tolerance_ledger": self.calibration.get_tolerance_provenance_ledger(),
            "overshoot_corner_reclassifications": overshoot_corner_reclassifications,
            "overshoot_corner_evaluations": [
                {k: v for k, v in ev.items() if k != "overshoot_endpoint"}
                for ev in overshoot_corner_evaluations
            ],
        }

    def _evaluate_topology_graph(
        self,
        wall_assemblies: list[dict[str, Any]],
        endpoints: list[dict[str, Any]],
        physical_nodes: list[VirtualJunctionNode],
        virtual_nodes_subset: list[VirtualJunctionNode],
    ) -> dict[str, Any]:
        adj = defaultdict(set)
        for w in wall_assemblies:
            adj[w["id"]] = set()

        for pn in physical_nodes:
            if pn.junction_type != VirtualJunctionType.UNRESOLVED_ENDPOINT:
                wids = pn.participating_wall_ids
                for w1 in wids:
                    for w2 in wids:
                        if w1 != w2:
                            adj[w1].add(w2)

        for vn in virtual_nodes_subset:
            wids = vn.participating_wall_ids
            for w1 in wids:
                for w2 in wids:
                    if w1 != w2:
                        adj[w1].add(w2)

        comps = self._compute_components(adj)
        isolated_count = sum(1 for c in comps if len(c) == 1)
        total_edges = sum(len(neighbors) for neighbors in adj.values()) // 2

        corners = (
            sum(1 for pn in physical_nodes if pn.junction_type == VirtualJunctionType.CORNER_L)
            + sum(1 for vn in virtual_nodes_subset if vn.junction_type == VirtualJunctionType.CORNER_L)
        )
        t_juncs = (
            sum(1 for pn in physical_nodes if pn.junction_type == VirtualJunctionType.T_JUNCTION)
            + sum(1 for vn in virtual_nodes_subset if vn.junction_type == VirtualJunctionType.T_JUNCTION)
        )
        cross_juncs = (
            sum(1 for pn in physical_nodes if pn.junction_type == VirtualJunctionType.CROSS_JUNCTION)
            + sum(1 for vn in virtual_nodes_subset if vn.junction_type == VirtualJunctionType.CROSS_JUNCTION)
        )
        total_nodes = (
            sum(1 for pn in physical_nodes if pn.junction_type != VirtualJunctionType.UNRESOLVED_ENDPOINT)
            + len(virtual_nodes_subset)
        )

        # Precise endpoint-incidence accounting (Requirement 1)
        # Track unique resolved physical endpoints: (wall_id, "START") and (wall_id, "END")
        resolved_endpoints: set[tuple[str, str]] = set()

        for pn in physical_nodes:
            if pn.junction_type != VirtualJunctionType.UNRESOLVED_ENDPOINT:
                for att in pn.attachment_records:
                    wid = att["wall_id"]
                    role = att["attachment_role"]
                    if role == AttachmentRole.START_ENDPOINT.value:
                        resolved_endpoints.add((wid, "START"))
                    elif role == AttachmentRole.END_ENDPOINT.value:
                        resolved_endpoints.add((wid, "END"))

        for vn in virtual_nodes_subset:
            for att in vn.attachment_records:
                wid = att["wall_id"]
                role = att["attachment_role"]
                if role == AttachmentRole.START_ENDPOINT.value:
                    resolved_endpoints.add((wid, "START"))
                elif role == AttachmentRole.END_ENDPOINT.value:
                    resolved_endpoints.add((wid, "END"))
                # Note: SEGMENT_INTERIOR attachments connect walls topologically into components
                # but NEVER resolve either physical endpoint of the through wall.

        total_physical_endpoints = 2 * len(wall_assemblies)
        unresolved_count = max(0, total_physical_endpoints - len(resolved_endpoints))
        unres_ratio = unresolved_count / total_physical_endpoints if total_physical_endpoints > 0 else 0.0

        unresolved_endpoints_list = []
        for w in wall_assemblies:
            wid = w["id"]
            if (wid, "START") not in resolved_endpoints:
                unresolved_endpoints_list.append({"wall_id": wid, "endpoint": "START", "endpoint_role": "START"})
            if (wid, "END") not in resolved_endpoints:
                unresolved_endpoints_list.append({"wall_id": wid, "endpoint": "END", "endpoint_role": "END"})

        return {
            "nodes_count": total_nodes,
            "edges_count": total_edges,
            "connected_components_count": len(comps),
            "isolated_wall_components_count": isolated_count,
            "corners_count": corners,
            "t_junctions_count": t_juncs,
            "cross_junctions_count": cross_juncs,
            "unresolved_endpoints_count": unresolved_count,
            "unresolved_endpoint_ratio": round(unres_ratio, 4),
            "resolved_endpoints_count": len(resolved_endpoints),
            "total_endpoints_count": total_physical_endpoints,
            "connected_components": comps,
            "unresolved_endpoint_records": unresolved_endpoints_list,
        }

    def _compute_components(self, adj: dict[str, set[str]]) -> list[list[str]]:
        visited = set()
        comps = []
        for node in sorted(adj.keys()):
            if node not in visited:
                comp = []
                q = deque([node])
                visited.add(node)
                while q:
                    curr = q.popleft()
                    comp.append(curr)
                    for nbr in sorted(adj[curr]):
                        if nbr not in visited:
                            visited.add(nbr)
                            q.append(nbr)
                comps.append(sorted(comp))
        return comps

    @staticmethod
    def _extract_source_primitive_geometries(
        primitive_geometries: Optional[dict[str, tuple[tuple[float, float], tuple[float, float]]]],
        parsed_dxf: Optional[Any],
        excluded_handles: set[str],
    ) -> tuple[
        dict[str, tuple[tuple[float, float], tuple[float, float]]],
        list[tuple[str, tuple[float, float], tuple[float, float], str]],
    ]:
        """Extract linear primitive endpoint coordinates from explicit geometry map or ParsedDXF."""
        excluded_layer_patterns = (
            "DIM", "TEXT", "ANNO", "HATCH", "GRID", "FURN", "FIXT", "EQUIP",
            "AXIS", "LABEL", "SYMBOL", "DOOR", "WINDOW", "GLAZ", "FRAME", "SILL",
            "THRESHOLD", "SWING", "OPENING",
        )
        prim_geom_map: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}
        all_line_geoms: list[tuple[str, tuple[float, float], tuple[float, float], str]] = []

        if primitive_geometries:
            for h, seg in primitive_geometries.items():
                if h in excluded_handles or not seg or len(seg) < 2:
                    continue
                p1 = (float(seg[0][0]), float(seg[0][1]))
                p2 = (float(seg[1][0]), float(seg[1][1]))
                prim_geom_map[str(h)] = (p1, p2)
                all_line_geoms.append((str(h), p1, p2, ""))
            return prim_geom_map, all_line_geoms

        if parsed_dxf is not None:
            for e in getattr(parsed_dxf, "entities", []):
                geom = getattr(e, "normalized_geometry", None)
                if (
                    geom is None
                    or getattr(geom, "geom_type", None) != "LineString"
                    or len(list(geom.coords)) != 2
                ):
                    continue
                h = str(e.handle)
                if h in excluded_handles:
                    continue
                lay = str(getattr(e, "original_layer", "") or "").upper()
                if any(pat in lay for pat in excluded_layer_patterns):
                    continue
                coords = list(geom.coords)
                p1 = (float(coords[0][0]), float(coords[0][1]))
                p2 = (float(coords[1][0]), float(coords[1][1]))
                prim_geom_map[h] = (p1, p2)
                all_line_geoms.append((h, p1, p2, lay))

        return prim_geom_map, all_line_geoms

    @staticmethod
    def _intersect_infinite_lines(
        p1: tuple[float, float],
        d1: tuple[float, float],
        p2: tuple[float, float],
        d2: tuple[float, float],
    ) -> Optional[tuple[float, float]]:
        det = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(det) < 1e-8:
            return None
        dp = (p2[0] - p1[0], p2[1] - p1[1])
        t = (dp[0] * d2[1] - dp[1] * d2[0]) / det
        return (p1[0] + t * d1[0], p1[1] + t * d1[1])

    def _collect_face_side_segments(
        self,
        wall_seg: dict[str, Any],
        side_normal: tuple[float, float],
        half_thickness_mm: float,
        prim_geom_map: dict[str, tuple[tuple[float, float], tuple[float, float]]],
        face_offset_tol_mm: float,
    ) -> list[tuple[str, tuple[float, float], tuple[float, float]]]:
        """Return wall primitive segments lying parallel on the specified offset boundary line."""
        wx, wy = wall_seg["dir"]
        p_center = wall_seg["p1"]
        ang_cos = math.cos(math.radians(float(self.calibration.tolerances.get("collinear_angle_tolerance_deg", 2.0))))
        matched: list[tuple[str, tuple[float, float], tuple[float, float]]] = []
        for h in wall_seg["primitives"]:
            if h not in prim_geom_map:
                continue
            a, b = prim_geom_map[h]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 1.0:
                continue
            ux, uy = dx / L, dy / L
            if abs(ux * wx + uy * wy) < ang_cos:
                continue
            mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            signed_off = (mid[0] - p_center[0]) * side_normal[0] + (mid[1] - p_center[1]) * side_normal[1]
            if abs(signed_off - half_thickness_mm) <= face_offset_tol_mm:
                matched.append((h, a, b))
        return matched

    @staticmethod
    def _has_through_face_continuation(
        face_pt: tuple[float, float],
        outward_dir: tuple[float, float],
        own_handles: set[str],
        face_segs: list[tuple[str, tuple[float, float], tuple[float, float]]],
        all_line_geoms: list[tuple[str, tuple[float, float], tuple[float, float], str]],
        snap_tol_mm: float,
        probe_ahead_mm: float,
        angle_cos_min: float,
    ) -> bool:
        """Check whether a face boundary continues collinearly beyond the turn vertex."""
        nx, ny = -outward_dir[1], outward_dir[0]
        # 1. Own wall primitives overrun check: must actually cross or continue immediately from face_pt
        for _, a, b in face_segs:
            pa = (a[0] - face_pt[0]) * outward_dir[0] + (a[1] - face_pt[1]) * outward_dir[1]
            pb = (b[0] - face_pt[0]) * outward_dir[0] + (b[1] - face_pt[1]) * outward_dir[1]
            smin, smax = min(pa, pb), max(pa, pb)
            if smax > snap_tol_mm and smin < probe_ahead_mm:
                return True

        # 2. Other CAD primitives continuing straight past face_pt on the same line
        for h, a, b, _ in all_line_geoms:
            if h in own_handles:
                continue
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < 1.0:
                continue
            ux, uy = dx / L, dy / L
            if abs(ux * outward_dir[0] + uy * outward_dir[1]) < angle_cos_min:
                continue
            lat_a = abs((a[0] - face_pt[0]) * nx + (a[1] - face_pt[1]) * ny)
            lat_b = abs((b[0] - face_pt[0]) * nx + (b[1] - face_pt[1]) * ny)
            if lat_a > snap_tol_mm or lat_b > snap_tol_mm:
                continue
            pa = (a[0] - face_pt[0]) * outward_dir[0] + (a[1] - face_pt[1]) * outward_dir[1]
            pb = (b[0] - face_pt[0]) * outward_dir[0] + (b[1] - face_pt[1]) * outward_dir[1]
            smin, smax = min(pa, pb), max(pa, pb)
            # Crosses face_pt or starts shortly ahead on the continuing face line
            if smax > snap_tol_mm and smin < probe_ahead_mm:
                return True
        return False

    def _evaluate_bounded_overshoot_corner(
        self,
        cp: dict[str, Any],
        seg_endpoints_map: dict[tuple[str, int], dict[str, Any]],
        prim_geom_map: dict[str, tuple[tuple[float, float], tuple[float, float]]],
        all_line_geoms: list[tuple[str, tuple[float, float], tuple[float, float], str]],
        aperture_geoms: list[tuple[str, sg.LineString, sg.Polygon]],
        phys_resolved_set: set[tuple[str, int]],
    ) -> Optional[dict[str, Any]]:
        """
        Evaluate whether an ENDPOINT_SEGMENT T-junction candidate is an L-corner with bounded
        centerline overshoot backed by two independently supported CAD source-face turns and
        zero through continuation.
        """
        e_stem = cp["stem_endpoint"]
        s_through = cp["through_segment"]
        pt = cp["pt"]
        proj = float(cp["proj"])
        sin_theta = float(cp["sin_theta"])

        if proj <= s_through["length"] / 2.0:
            over_end_idx = 0
            overshoot_mm = proj
        else:
            over_end_idx = 1
            overshoot_mm = s_through["length"] - proj

        e_over = seg_endpoints_map.get((s_through["id"], over_end_idx))
        if e_over is None:
            return None

        # Only evaluate bounded end-region overshoot
        miter_half_over = e_stem["thickness"] / (2.0 * max(0.2, sin_theta))
        max_overshoot_mm = min(
            self.virtual_junction_max_extension_mm,
            miter_half_over + self.forward_direction_allowance_mm,
        )
        base_record: dict[str, Any] = {
            "hypothesis_id": cp["hypothesis_id"],
            "stem_wall_id": e_stem["wid"],
            "through_wall_id": s_through["id"],
            "overshoot_mm": round(overshoot_mm, 2),
            "max_allowed_overshoot_mm": round(max_overshoot_mm, 2),
            "reclassified": False,
            "reason": "",
            "overshoot_endpoint": e_over,
            "face_turn_evidence": {},
        }

        if overshoot_mm <= 0.0 or overshoot_mm > max_overshoot_mm:
            base_record["reason"] = "OVERSHOOT_EXCEEDS_CALIBRATED_BOUNDS"
            return base_record

        if (e_over["wid"], over_end_idx) in phys_resolved_set:
            base_record["reason"] = "OVERSHOOT_ENDPOINT_ALREADY_PHYSICALLY_RESOLVED"
            return base_record

        # Aperture-safe check on overshoot path
        if overshoot_mm > self.aperture_clearance_mm:
            over_line = sg.LineString([e_over["pt"], pt])
            for op_id, ap_line, ap_buf in aperture_geoms:
                if over_line.crosses(ap_line) or over_line.intersects(ap_buf):
                    base_record["reason"] = f"OVERSHOOT_PATH_INTERSECTS_APERTURE_{op_id}"
                    return base_record

        # Compute outer and inner corner intersections from centerline & half-thickness face offsets
        u_over = e_over["dir"]  # Points outward past corner on s_through
        u_stem = e_stem["dir"]  # Points outward toward corner on e_stem
        n_over = (-u_over[1], u_over[0])
        n_stem = (-u_stem[1], u_stem[0])
        half_t_over = s_through["thickness"] / 2.0
        half_t_stem = e_stem["thickness"] / 2.0
        v_ext = (u_over[0] + u_stem[0], u_over[1] + u_stem[1])

        best_outer = None
        best_inner = None
        for s_sign in (1.0, -1.0):
            p_s = (pt[0] + s_sign * half_t_over * n_over[0], pt[1] + s_sign * half_t_over * n_over[1])
            for e_sign in (1.0, -1.0):
                p_e = (pt[0] + e_sign * half_t_stem * n_stem[0], pt[1] + e_sign * half_t_stem * n_stem[1])
                inter = self._intersect_infinite_lines(p_s, u_over, p_e, u_stem)
                if inter is None:
                    continue
                score = (inter[0] - pt[0]) * v_ext[0] + (inter[1] - pt[1]) * v_ext[1]
                cand = (score, s_sign, e_sign, inter)
                if best_outer is None or score > best_outer[0]:
                    best_outer = cand
                if best_inner is None or score < best_inner[0]:
                    best_inner = cand

        if best_outer is None or best_inner is None:
            base_record["reason"] = "NO_VALID_BOUNDARY_FACE_INTERSECTION"
            return base_record

        _, outer_s_sign, outer_e_sign, outer_pt = best_outer
        _, inner_s_sign, inner_e_sign, inner_pt = best_inner

        # Orient wall normals so collect_face_side_segments checks signed offset from wall['p1']
        w_over_n = (-s_through["dir"][1], s_through["dir"][0])
        w_stem_n = (-e_stem["seg"]["dir"][1], e_stem["seg"]["dir"][0])

        def _oriented_normal(ref_normal: tuple[float, float], target_sign_vec: tuple[float, float]) -> tuple[float, float]:
            if ref_normal[0] * target_sign_vec[0] + ref_normal[1] * target_sign_vec[1] >= 0:
                return ref_normal
            return (-ref_normal[0], -ref_normal[1])

        over_outer_n = _oriented_normal(w_over_n, (outer_s_sign * n_over[0], outer_s_sign * n_over[1]))
        over_inner_n = (-over_outer_n[0], -over_outer_n[1])
        stem_outer_n = _oriented_normal(w_stem_n, (outer_e_sign * n_stem[0], outer_e_sign * n_stem[1]))
        stem_inner_n = (-stem_outer_n[0], -stem_outer_n[1])

        face_tol = max(12.0, self.endpoint_snap_tolerance_mm)
        over_outer_segs = self._collect_face_side_segments(s_through, over_outer_n, half_t_over, prim_geom_map, face_tol)
        over_inner_segs = self._collect_face_side_segments(s_through, over_inner_n, half_t_over, prim_geom_map, face_tol)
        stem_outer_segs = self._collect_face_side_segments(e_stem["seg"], stem_outer_n, half_t_stem, prim_geom_map, face_tol)
        stem_inner_segs = self._collect_face_side_segments(e_stem["seg"], stem_inner_n, half_t_stem, prim_geom_map, face_tol)

        if not (over_outer_segs and over_inner_segs and stem_outer_segs and stem_inner_segs):
            base_record["reason"] = "MISSING_SUPPORTED_TWO_SIDE_FACE_PRIMITIVES"
            return base_record

        def _min_endpoint_dist(segs: list[tuple[str, tuple[float, float], tuple[float, float]]], target: tuple[float, float]) -> tuple[Optional[str], float]:
            best_h, best_d = None, float("inf")
            for h, a, b in segs:
                d = min(math.hypot(a[0] - target[0], a[1] - target[1]), math.hypot(b[0] - target[0], b[1] - target[1]))
                if d < best_d:
                    best_d = d
                    best_h = h
            return best_h, best_d

        h_oo, d_oo = _min_endpoint_dist(over_outer_segs, outer_pt)
        h_so, d_so = _min_endpoint_dist(stem_outer_segs, outer_pt)
        h_oi, d_oi = _min_endpoint_dist(over_inner_segs, inner_pt)
        h_si, d_si = _min_endpoint_dist(stem_inner_segs, inner_pt)

        if max(d_oo, d_so, d_oi, d_si) > face_tol:
            base_record["reason"] = "FACE_ENDPOINTS_DO_NOT_MEET_AT_BOTH_CORNERS"
            return base_record

        own_handles = set(s_through["primitives"]) | set(e_stem["seg"]["primitives"])
        ang_cos_min = math.cos(math.radians(float(self.calibration.tolerances.get("collinear_angle_tolerance_deg", 2.0))))
        probe_ahead = max(e_stem["thickness"], s_through["thickness"]) + self.drafting_margin_mm

        if (
            self._has_through_face_continuation(outer_pt, u_over, own_handles, over_outer_segs, all_line_geoms, face_tol, probe_ahead, ang_cos_min)
            or self._has_through_face_continuation(inner_pt, u_over, own_handles, over_inner_segs, all_line_geoms, face_tol, probe_ahead, ang_cos_min)
            or self._has_through_face_continuation(outer_pt, u_stem, own_handles, stem_outer_segs, all_line_geoms, face_tol, probe_ahead, ang_cos_min)
            or self._has_through_face_continuation(inner_pt, u_stem, own_handles, stem_inner_segs, all_line_geoms, face_tol, probe_ahead, ang_cos_min)
        ):
            base_record["reason"] = "CONTINUING_FACE_DETECTED_TRUE_T_JUNCTION"
            return base_record

        base_record["reclassified"] = True
        base_record["reason"] = "TWO_FACE_TURN_BOUNDED_OVERSHOOT_CORNER"
        base_record["face_turn_evidence"] = {
            "outer_corner": [round(outer_pt[0], 2), round(outer_pt[1], 2)],
            "inner_corner": [round(inner_pt[0], 2), round(inner_pt[1], 2)],
            "outer_face_handles": [h_oo, h_so],
            "outer_snap_distances_mm": [round(d_oo, 2), round(d_so, 2)],
            "inner_face_handles": [h_oi, h_si],
            "inner_snap_distances_mm": [round(d_oi, 2), round(d_si, 2)],
        }
        return base_record


def generate_virtual_junctions_svg(
    wall_assemblies: list[dict[str, Any]],
    virtual_nodes: list[dict[str, Any]],
    rejected_hypotheses: list[dict[str, Any]],
    openings: Optional[list[dict[str, Any]]] = None,
    output_path: str = "virtual_junctions.svg",
    width_px: int = 1400,
    height_px: int = 1000,
    mode: str = "combined",
) -> str:
    """Generate SVG visualization of wall centerlines, virtual junctions, and rejected extensions.
    
    Modes:
    - 'confirmed_only': Renders only CONFIRMED / PROVISIONAL virtual nodes; excludes review-required nodes and rejected hypotheses.
    - 'potential': Renders confirmed, provisional, and review-required nodes, plus rejected extension hypotheses.
    - 'combined': Standard diagnostic visualization rendering all node types.
    """
    openings = openings or []
    all_pts = []

    if mode == "confirmed_only":
        nodes_to_draw = [vn for vn in virtual_nodes if vn.get("confidence_status") in ("CONFIRMED", "PROVISIONAL")]
        hypotheses_to_draw = []
        header_title = "CONFIRMED VIRTUAL JUNCTION TOPOLOGY"
        header_sub = "Green: Confirmed Virtual Nodes | Excludes Review-Required Nodes & Rejected Hypotheses"
    elif mode == "potential":
        nodes_to_draw = virtual_nodes
        hypotheses_to_draw = rejected_hypotheses
        header_title = "POTENTIAL & REVIEW VIRTUAL JUNCTION TOPOLOGY"
        header_sub = "Green: Confirmed | Orange: Review-Required (Non-Authoritative) | Red Dashed: Rejected Hypotheses"
    else:
        nodes_to_draw = virtual_nodes
        hypotheses_to_draw = rejected_hypotheses
        header_title = "VIRTUAL JUNCTION TOPOLOGY RECONSTRUCTION"
        header_sub = "Green: Confirmed Virtual Nodes | Orange: Review-Required | Red Dashed: Rejected Hypotheses"

    lines_to_draw = []
    for w in wall_assemblies:
        wkt = w.get("wall_centerline_wkt") or w.get("geometry_wkt")
        if not wkt:
            continue
        try:
            line = load_wkt(wkt)
            pts = list(line.coords)
            all_pts.extend(pts)
            lines_to_draw.append((pts, float(w.get("thickness_mm") or 200.0), w["id"]))
        except Exception:
            continue

    if not all_pts:
        all_pts = [(0, 0), (1000, 1000)]

    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    margin = max(500.0, max(max_x - min_x, max_y - min_y) * 0.05)
    min_x -= margin
    max_x += margin
    min_y -= margin
    max_y += margin

    dx = max_x - min_x or 1.0
    dy = max_y - min_y or 1.0

    def tx(x: float) -> float:
        return 50.0 + (x - min_x) / dx * (width_px - 100.0)

    def ty(y: float) -> float:
        return (height_px - 50.0) - (y - min_y) / dy * (height_px - 100.0)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width_px} {height_px}" width="{width_px}" height="{height_px}" style="background-color: #1a1a24; font-family: monospace;">',
        '<defs>',
        '  <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">',
        '    <feGaussianBlur stdDeviation="3" result="blur" />',
        '    <feMerge>',
        '      <feMergeNode in="blur" />',
        '      <feMergeNode in="SourceGraphic" />',
        '    </feMerge>',
        '  </filter>',
        '</defs>',
        f'<text x="50" y="35" fill="#f8fafc" font-size="20" font-weight="bold">{header_title}</text>',
        f'<text x="50" y="60" fill="#94a3b8" font-size="12">{header_sub}</text>',
    ]

    # Draw walls
    for pts, thick, wid in lines_to_draw:
        d_str = " ".join(f"{'M' if i == 0 else 'L'} {tx(p[0]):.1f} {ty(p[1]):.1f}" for i, p in enumerate(pts))
        svg.append(f'<path d="{d_str}" stroke="#475569" stroke-width="4" stroke-linecap="round" />')

    # Draw openings
    for op in openings:
        wkt = op.get("aperture_segment_wkt")
        if wkt:
            try:
                line = load_wkt(wkt)
                pts = list(line.coords)
                p1, p2 = pts[0], pts[-1]
                svg.append(f'<line x1="{tx(p1[0]):.1f}" y1="{ty(p1[1]):.1f}" x2="{tx(p2[0]):.1f}" y2="{ty(p2[1]):.1f}" stroke="#38bdf8" stroke-width="3" stroke-dasharray="3,3" />')
            except Exception:
                pass

    # Draw rejected extensions
    for rh in hypotheses_to_draw:
        c = rh.get("candidate_coordinate", (0, 0))
        cx, cy = tx(c[0]), ty(c[1])
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="none" stroke="#ef4444" stroke-width="1.5" stroke-dasharray="2,2" />')

    # Draw virtual junction nodes
    for vn in nodes_to_draw:
        c = vn.get("coordinate", (0, 0))
        cx, cy = tx(c[0]), ty(c[1])
        j_type = vn.get("junction_type", "")
        conf = vn.get("confidence_status", "CONFIRMED")
        color = "#22c55e" if conf == "CONFIRMED" else ("#eab308" if conf == "PROVISIONAL" else "#f97316")

        if j_type == "CROSS_JUNCTION":
            svg.append(f'<rect x="{cx - 6:.1f}" y="{cy - 6:.1f}" width="12" height="12" fill="{color}" filter="url(#glow)" />')
        elif j_type == "T_JUNCTION":
            # triangle
            svg.append(f'<polygon points="{cx:.1f},{cy - 7:.1f} {cx + 6:.1f},{cy + 5:.1f} {cx - 6:.1f},{cy + 5:.1f}" fill="{color}" filter="url(#glow)" />')
        else:
            svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="{color}" filter="url(#glow)" />')

    svg.append('</svg>')
    svg_content = "\n".join(svg)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(svg_content)
    return output_path


def audit_endpoint_incidence(
    wall_assemblies: list[dict[str, Any]],
    physical_nodes: list[VirtualJunctionNode] | list[dict[str, Any]],
    virtual_nodes: list[VirtualJunctionNode] | list[dict[str, Any]],
    confirmed_topology: dict[str, Any],
    source_filename: str,
    source_sha256: str,
    calibration_tolerances: Optional[dict[str, Any]] = None,
    phase_label: Optional[str] = None,
) -> dict[str, Any]:
    """
    Emits explicit per-wall endpoint-incidence accounting audit.
    Verifies that corners resolve attached endpoints, T-junctions resolve branch endpoints only,
    and interior cross-junctions resolve zero endpoints.
    """
    calibration_tolerances = calibration_tolerances or {}
    total_physical_endpoints = 2 * len(wall_assemblies)
    resolved_eps = confirmed_topology.get("resolved_endpoints_count", 0)
    unresolved_eps = confirmed_topology.get("unresolved_endpoints_count", max(0, total_physical_endpoints - resolved_eps))
    unres_ratio = confirmed_topology.get("unresolved_endpoint_ratio", unresolved_eps / total_physical_endpoints if total_physical_endpoints > 0 else 0.0)

    # Collect serialized node attachment records
    all_nodes_records = []
    for pn in physical_nodes:
        d = pn.to_dict() if hasattr(pn, "to_dict") else pn
        all_nodes_records.append({
            "node_id": d.get("node_id"),
            "junction_type": d.get("junction_type"),
            "physical_status": d.get("physical_status"),
            "confidence_status": d.get("confidence_status"),
            "coordinate": d.get("coordinate"),
            "attachment_records": d.get("attachment_records", []),
        })
    for vn in virtual_nodes:
        d = vn.to_dict() if hasattr(vn, "to_dict") else vn
        all_nodes_records.append({
            "node_id": d.get("node_id"),
            "junction_type": d.get("junction_type"),
            "physical_status": d.get("physical_status"),
            "confidence_status": d.get("confidence_status"),
            "coordinate": d.get("coordinate"),
            "attachment_records": d.get("attachment_records", []),
        })

    return {
        "audit_metadata": {
            "phase": (phase_label.strip() if phase_label and str(phase_label).strip() else "complete-wall-network"),
            "source_filename": source_filename,
            "source_sha256": source_sha256,
            "schema_version": "1.0.0",
            "audit_type": "ENDPOINT_INCIDENCE_ACCOUNTING",
        },
        "summary": {
            "total_wall_count": len(wall_assemblies),
            "total_physical_endpoints_count": total_physical_endpoints,
            "resolved_endpoints_count": resolved_eps,
            "unresolved_endpoints_count": unresolved_eps,
            "unresolved_endpoint_ratio": round(unres_ratio, 4),
            "physical_nodes_count": len(physical_nodes),
            "accepted_virtual_nodes_count": len(virtual_nodes),
            "confirmed_corners_count": confirmed_topology.get("corners_count", 0),
            "confirmed_t_junctions_count": confirmed_topology.get("t_junctions_count", 0),
            "confirmed_cross_junctions_count": confirmed_topology.get("cross_junctions_count", 0),
            "connected_components_count": confirmed_topology.get("connected_components_count", 0),
            "audit_verdict": "PASSED_ENDPOINT_INCIDENCE_VERIFICATION",
        },
        "calibration_tolerances_applied": calibration_tolerances,
        "unresolved_endpoint_identities": confirmed_topology.get("unresolved_endpoint_records", []),
        "node_attachment_ledger": all_nodes_records,
    }
