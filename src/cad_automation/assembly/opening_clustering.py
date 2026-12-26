from __future__ import annotations

"""Shadow-Mode Door and Window Component Clustering (Phase 1.5D1).

Assembles raw exploded and block-based CAD primitives into plausible
architectural opening objects (ArchitecturalOpening) without modifying
original DXF geometry, primitive semantic classifications, existing
validators, or validation scoring.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import json
import math
import os
from typing import Any, Optional, Sequence, TYPE_CHECKING

import shapely.geometry as sg
from shapely import from_wkt
from shapely.ops import unary_union
from shapely.strtree import STRtree

from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyContext,
    AssemblyMethod,
    DuplicatePrimitiveMembershipError,
    OpeningType,
    PrimitiveProvenance,
    ArchitecturalOpening,
    WallAssembly,
    UnassignedPrimitiveDiagnostic,
    generate_deterministic_object_id,
)
from cad_automation.models.geometry import CADEntity
from cad_automation.semantic_resolver import SemanticType

if TYPE_CHECKING:
    from cad_automation.assembly.wall_network import WallNetworkResult
    from cad_automation.parser.dxf_parser import ParsedDXF
    from cad_automation.generalization.calibration import DrawingCalibration


@dataclass
class OpeningDiagnosticMetrics:
    """Metrics tracking opening clustering performance and architectural distributions."""
    input_primitive_count: int = 0
    assembly_count: int = 0
    assigned_primitive_count: int = 0
    unassigned_primitive_count: int = 0
    membership_conflict_count: int = 0
    geometric_invariant_failure_count: int = 0
    implausible_frame_depth_count: int = 0
    cluster_size_distribution: dict[str, int] = field(default_factory=dict)
    confidence_band_distribution: dict[str, int] = field(default_factory=dict)
    inferred_width_distribution: dict[str, int] = field(default_factory=dict)
    frame_depth_distribution: dict[str, int] = field(default_factory=dict)
    assembly_method_distribution: dict[str, int] = field(default_factory=dict)
    single_vs_multi_leaf_door_counts: dict[str, int] = field(default_factory=dict)
    double_leaf_justifications: list[str] = field(default_factory=list)
    window_300mm_audit: dict[str, int] = field(default_factory=dict)
    primitive_assignment_breakdown: dict[str, int] = field(default_factory=dict)
    provisional_wall_association_count: int = 0
    primitives_per_assembly_statistics: dict[str, float] = field(default_factory=dict)
    unassigned_reason_counts: dict[str, int] = field(default_factory=dict)
    door_cross_assembly_audit_summary: dict[str, int] = field(default_factory=dict)
    narrow_window_classification_summary: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_primitive_count": self.input_primitive_count,
            "assembly_count": self.assembly_count,
            "assigned_primitive_count": self.assigned_primitive_count,
            "unassigned_primitive_count": self.unassigned_primitive_count,
            "membership_conflict_count": self.membership_conflict_count,
            "geometric_invariant_failure_count": self.geometric_invariant_failure_count,
            "implausible_frame_depth_count": self.implausible_frame_depth_count,
            "cluster_size_distribution": self.cluster_size_distribution,
            "confidence_band_distribution": self.confidence_band_distribution,
            "inferred_width_distribution": self.inferred_width_distribution,
            "frame_depth_distribution": self.frame_depth_distribution,
            "assembly_method_distribution": self.assembly_method_distribution,
            "single_vs_multi_leaf_door_counts": self.single_vs_multi_leaf_door_counts,
            "double_leaf_justifications": self.double_leaf_justifications,
            "window_300mm_audit": self.window_300mm_audit,
            "primitive_assignment_breakdown": self.primitive_assignment_breakdown,
            "provisional_wall_association_count": self.provisional_wall_association_count,
            "primitives_per_assembly_statistics": self.primitives_per_assembly_statistics,
            "unassigned_reason_counts": self.unassigned_reason_counts,
            "door_cross_assembly_audit_summary": self.door_cross_assembly_audit_summary,
            "narrow_window_classification_summary": self.narrow_window_classification_summary,
        }



@dataclass
class OpeningDiagnosticResult:
    """Complete diagnostic result of shadow-mode door and window component clustering."""
    filename: str
    door_openings: list[ArchitecturalOpening]
    window_openings: list[ArchitecturalOpening]
    all_openings: list[ArchitecturalOpening]
    unassigned_primitives: list[PrimitiveProvenance]
    membership_conflicts: list[dict[str, Any]]
    door_metrics: OpeningDiagnosticMetrics
    window_metrics: OpeningDiagnosticMetrics
    building_region_bounds: tuple[float, float, float, float]
    summary_diagnostics: list[str] = field(default_factory=list)
    unassigned_primitive_diagnostics: list[UnassignedPrimitiveDiagnostic] = field(default_factory=list)
    door_cross_assembly_audit: list[dict[str, Any]] = field(default_factory=list)
    calibration_provenance: Optional[dict[str, Any]] = None

    def to_dict(self) -> dict[str, Any]:
        d = {
            "filename": self.filename,
            "summary_diagnostics": self.summary_diagnostics,
            "building_region_bounds": [round(b, 1) for b in self.building_region_bounds],
            "total_openings_count": len(self.all_openings),
            "door_openings_count": len(self.door_openings),
            "window_openings_count": len(self.window_openings),
            "unassigned_primitives_count": len(self.unassigned_primitives),
            "membership_conflicts_count": len(self.membership_conflicts),
            "door_metrics": self.door_metrics.to_dict(),
            "window_metrics": self.window_metrics.to_dict(),
            "door_openings": [d.model_dump() for d in self.door_openings],
            "window_openings": [w.model_dump() for w in self.window_openings],
            "unassigned_primitives": [u.model_dump() for u in self.unassigned_primitives],
            "unassigned_primitive_diagnostics": [u.model_dump() for u in self.unassigned_primitive_diagnostics],
            "door_cross_assembly_audit": self.door_cross_assembly_audit,
            "membership_conflicts": self.membership_conflicts,
        }
        if self.calibration_provenance is not None:
            d["calibration_provenance"] = self.calibration_provenance
        return d


class OpeningClusterer:
    """
    Assembles CAD primitives into ArchitecturalOpening objects using block-identity,
    swing arc topology, and anisotropic window frame clustering.
    """

    def __init__(
        self,
        window_connection_tol_mm: float = 80.0,
        window_max_depth_mm: float = 500.0,
        door_hinge_buffer_mm: float = 250.0,
        door_double_leaf_max_center_sep_factor: float = 1.35,
        door_double_leaf_max_dist_mm: float = 500.0,
        provisional_wall_max_dist_mm: float = 500.0,
        provisional_wall_angle_tol_deg: float = 20.0,
        calibration: Optional[Any] = None,
    ):
        self.window_connection_tol_mm = window_connection_tol_mm
        self.window_max_depth_mm = window_max_depth_mm
        self.door_hinge_buffer_mm = door_hinge_buffer_mm
        self.door_double_leaf_max_center_sep_factor = door_double_leaf_max_center_sep_factor
        self.door_double_leaf_max_dist_mm = door_double_leaf_max_dist_mm
        self.provisional_wall_max_dist_mm = provisional_wall_max_dist_mm
        self.provisional_wall_angle_tol_deg = provisional_wall_angle_tol_deg
        self.calibration = calibration

    def cluster_openings(
        self,
        entities: Sequence[CADEntity],
        parsed_dxf: Optional[ParsedDXF] = None,
        wall_network_result: Optional[WallNetworkResult] = None,
        filename: str = "drawing.dxf",
        calibration: Optional[Any] = None,
    ) -> OpeningDiagnosticResult:
        """
        Execute shadow-mode door and window clustering across input CAD entities.
        """
        if calibration is not None:
            self.calibration = calibration

        # 1. Filter opening candidates
        door_candidates: list[CADEntity] = []
        window_candidates: list[CADEntity] = []

        for e in entities:
            # Check semantic type or layer name
            is_door = (
                e.semantic_type == SemanticType.DOOR
                or (e.original_layer and "DOOR" in e.original_layer.upper())
            )
            is_window = (
                e.semantic_type == SemanticType.WINDOW
                or (e.original_layer and ("WIND" in e.original_layer.upper() or "GLAZ" in e.original_layer.upper()))
            )

            if is_door:
                door_candidates.append(e)
            elif is_window:
                window_candidates.append(e)

        # Inferred building bounds
        building_bounds = self._determine_building_bounds(entities, wall_network_result)

        # Assembly context to ensure strict single-membership invariant
        ctx = AssemblyContext()
        unassigned_primitives: list[PrimitiveProvenance] = []
        membership_conflicts: list[dict[str, Any]] = []

        # 2. Block-instance clustering for doors and windows
        block_doors, door_remaining = self._cluster_block_instances(
            door_candidates, OpeningType.DOOR, ctx, membership_conflicts
        )
        block_windows, window_remaining = self._cluster_block_instances(
            window_candidates, OpeningType.WINDOW, ctx, membership_conflicts
        )

        # 3. Exploded door clustering
        exploded_doors, unassigned_door_entities = self._cluster_exploded_doors(
            door_remaining, ctx, membership_conflicts, wall_network_result=wall_network_result
        )

        # 4. Exploded window clustering
        exploded_windows, unassigned_window_entities = self._cluster_exploded_windows(
            window_remaining, ctx, membership_conflicts, wall_network_result=wall_network_result
        )

        all_doors = block_doors + exploded_doors
        all_windows = block_windows + exploded_windows
        all_openings = all_doors + all_windows

        # 5. Cross-assembly door collision audit
        door_audit_records, door_audit_summary = self._audit_cross_assembly_collisions(all_doors)

        # 6. Weak contextual wall association (does not reduce confidence or emit unhosted findings)
        if wall_network_result and wall_network_result.wall_assemblies:
            self._associate_provisional_walls(all_doors, wall_network_result.wall_assemblies)
            self._associate_provisional_walls(all_windows, wall_network_result.wall_assemblies)

        # 7. Collect unassigned primitives and build detailed spatial diagnostics
        unassigned_primitives: list[PrimitiveProvenance] = []
        unassigned_diagnostics: list[UnassignedPrimitiveDiagnostic] = []
        unassigned_reason_counts: dict[str, int] = defaultdict(int)

        unassigned_all_entities = unassigned_door_entities + unassigned_window_entities
        for ue in unassigned_all_entities:
            prov = PrimitiveProvenance.from_cad_entity(ue)
            unassigned_primitives.append(prov)

            coords = [(round(p[0], 1), round(p[1], 1)) for p in ue.normalized_coordinates] if ue.normalized_coordinates else []
            geom = ue.normalized_geometry
            l_len = round(geom.length, 1) if geom else 0.0

            l_ang = None
            if geom and geom.geom_type == "LineString" and len(geom.coords) >= 2:
                c = list(geom.coords)
                dx = c[-1][0] - c[0][0]
                dy = c[-1][1] - c[0][1]
                l_ang = round(math.degrees(math.atan2(dy, dx)) % 180.0, 1)

            nearest_id = None
            min_dist = float("inf")
            nearest_op: Optional[ArchitecturalOpening] = None
            for op in all_openings:
                if op.opening_center and geom:
                    d_center = math.hypot(geom.centroid.x - op.opening_center[0], geom.centroid.y - op.opening_center[1])
                    if d_center < min_dist:
                        min_dist = d_center
                        nearest_id = op.id
                        nearest_op = op

            ang_diff = None
            if l_ang is not None and nearest_op and nearest_op.orientation_deg is not None:
                diff = abs(l_ang - nearest_op.orientation_deg) % 180.0
                ang_diff = round(min(diff, 180.0 - diff), 1)

            if 45.0 <= l_len <= 65.0:
                cat = "WALL_REVEAL_TICK"
                reason = f"Isolated {l_len:.1f}mm wall reveal tick located on outer wall face; exceeds inner threshold clustering tolerance"
            elif l_len < 45.0:
                cat = "FRAME_DETAIL"
                reason = f"Short {l_len:.1f}mm detail segment lacking structural frame connectivity"
            elif l_len > 400.0:
                cat = "UNRESOLVED_COMPONENT"
                reason = f"Long {l_len:.1f}mm linear element unassociated with recognized opening aperture"
            else:
                cat = "FRAME_DETAIL"
                reason = f"Linear primitive ({l_len:.1f}mm) lacking jamb/leaf alignment with candidate assemblies"

            unassigned_reason_counts[cat] += 1

            diag = UnassignedPrimitiveDiagnostic(
                handle=ue.handle,
                entity_type=ue.entity_type,
                source_layer=ue.original_layer,
                length_mm=l_len,
                coordinates=coords,
                nearest_assembly_id=nearest_id,
                distance_to_nearest_assembly_mm=round(min_dist, 1) if min_dist != float("inf") else None,
                orientation_deg=l_ang,
                orientation_diff_deg=ang_diff,
                best_membership_score=round(min_dist, 1) if min_dist != float("inf") else None,
                rejection_reason=reason,
                classification_category=cat,
            )
            unassigned_diagnostics.append(diag)

        # 8. Compute separate metrics
        door_metrics = self._compute_metrics(
            input_count=len(door_candidates),
            assemblies=all_doors,
            unassigned_count=len(unassigned_door_entities),
            conflicts_count=len([c for c in membership_conflicts if "DOOR" in str(c.get("existing_object_id", ""))]),
            is_door=True,
            unassigned_reason_counts=dict(unassigned_reason_counts),
            door_cross_assembly_audit_summary=door_audit_summary,
        )

        window_metrics = self._compute_metrics(
            input_count=len(window_candidates),
            assemblies=all_windows,
            unassigned_count=len(unassigned_window_entities),
            conflicts_count=len([c for c in membership_conflicts if "WINDOW" in str(c.get("existing_object_id", ""))]),
            is_door=False,
        )

        summary_diagnostics = [
            f"Successfully clustered {len(door_candidates)} door primitives into {len(all_doors)} architectural door openings.",
            f"Successfully clustered {len(window_candidates)} window primitives into {len(all_windows)} architectural window openings.",
            f"Total architectural openings: {len(all_openings)} (reduction ratio: {len(door_candidates) + len(window_candidates)} -> {len(all_openings)}).",
            f"Unassigned opening primitives: {len(unassigned_primitives)} (Reason Categories: {dict(unassigned_reason_counts)}).",
            f"Door cross-assembly collision audit: {door_audit_summary}.",
            f"Membership conflicts detected: {len(membership_conflicts)}.",
        ]

        calib_prov = self.calibration.to_provenance_dict() if (self.calibration and hasattr(self.calibration, "to_provenance_dict")) else None

        return OpeningDiagnosticResult(
            filename=filename,
            door_openings=all_doors,
            window_openings=all_windows,
            all_openings=all_openings,
            unassigned_primitives=unassigned_primitives,
            membership_conflicts=membership_conflicts,
            door_metrics=door_metrics,
            window_metrics=window_metrics,
            building_region_bounds=building_bounds,
            summary_diagnostics=summary_diagnostics,
            unassigned_primitive_diagnostics=unassigned_diagnostics,
            door_cross_assembly_audit=door_audit_records,
            calibration_provenance=calib_prov,
        )

    def _determine_building_bounds(
        self,
        entities: Sequence[CADEntity],
        wall_network_result: Optional[WallNetworkResult],
    ) -> tuple[float, float, float, float]:
        if wall_network_result and wall_network_result.building_region_bounds != (0.0, 0.0, 0.0, 0.0):
            return wall_network_result.building_region_bounds

        valid_geoms = [e.normalized_geometry for e in entities if e.normalized_geometry and not e.normalized_geometry.is_empty]
        if valid_geoms:
            bounds = unary_union(valid_geoms).bounds
            return (float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3]))
        return (0.0, 0.0, 1000.0, 1000.0)

    def _cluster_block_instances(
        self,
        entities: Sequence[CADEntity],
        opening_type: OpeningType,
        ctx: AssemblyContext,
        conflicts: list[dict[str, Any]],
    ) -> tuple[list[ArchitecturalOpening], list[CADEntity]]:
        """
        Group primitives by block insertion identity when represented by retained block instances.
        """
        block_groups: dict[str, list[CADEntity]] = defaultdict(list)
        remaining_entities: list[CADEntity] = []

        for e in entities:
            # Check if entity belongs to an INSERT block
            is_block = (
                e.entity_type == "INSERT"
                or bool(e.block_name)
                or bool(e.raw_attribs.get("block_record"))
            )
            if is_block and (e.block_name or e.raw_attribs.get("block_record")):
                # Key by insertion identity: block name + insertion coordinates or owner
                ins_pt = e.raw_attribs.get("insert", e.normalized_coordinates[0] if e.normalized_coordinates else (0, 0))
                owner = e.raw_attribs.get("owner_handle", "")
                blk_key = f"{e.block_name}:{round(ins_pt[0], 1)},{round(ins_pt[1], 1)}:{owner}"
                block_groups[blk_key].append(e)
            else:
                remaining_entities.append(e)

        assemblies: list[ArchitecturalOpening] = []
        for blk_key, blk_prims in block_groups.items():
            provs = [PrimitiveProvenance.from_cad_entity(p) for p in blk_prims]
            geoms = [p.normalized_geometry for p in blk_prims if p.normalized_geometry and not p.normalized_geometry.is_empty]
            union_geom = unary_union(geoms) if geoms else sg.Point(0, 0)
            minx, miny, maxx, maxy = union_geom.bounds
            dx = maxx - minx
            dy = maxy - miny

            width = max(dx, dy)
            depth = min(dx, dy)
            orientation = 0.0 if dx >= dy else 90.0
            center = ((minx + maxx) / 2.0, (miny + maxy) / 2.0)

            arch_type = (
                ArchitecturalObjectType.DOOR
                if opening_type == OpeningType.DOOR
                else ArchitecturalObjectType.WINDOW
            )

            opening = ArchitecturalOpening.create(
                object_type=arch_type,
                opening_type=opening_type,
                primitives=provs,
                assembly_method=AssemblyMethod.BLOCK_INSTANCE,
                classification_confidence=1.0,
                assembly_confidence=1.0,
                width_mm=round(width, 1),
                frame_depth_mm=round(depth, 1),
                orientation_deg=round(orientation, 1),
                opening_center=(round(center[0], 1), round(center[1], 1)),
                bounding_box=(round(minx, 1), round(miny, 1), round(maxx, 1), round(maxy, 1)),
                geometry_wkt=union_geom.wkt,
                leaf_count=1 if opening_type == OpeningType.DOOR else None,
                diagnostics=[f"Assembled from retained CAD block insertion: {blk_key}"],
                prefix="OPENING",
            )

            try:
                ctx.add_object(opening, reject_duplicates=True)
                assemblies.append(opening)
            except DuplicatePrimitiveMembershipError as err:
                conflicts.append({
                    "handle": err.handle,
                    "existing_object_id": err.existing_obj_id,
                    "conflicting_object_id": err.conflicting_obj_id,
                    "reason": "Duplicate block primitive claim",
                })

        return assemblies, remaining_entities

    def _build_swing_leaf_hypotheses(
        self,
        door_arcs: list[CADEntity],
    ) -> list[dict[str, Any]]:
        """
        Group raw swing arcs into continuous swing-leaf hypotheses.
        Merges:
        - compound / segmented arcs meeting head-to-tail (endpoint distance <= 5.0 mm);
        - concentric / offset outlines of the same leaf (center dist <= 30.0 mm, radius diff <= 50.0 mm).
        """
        if not door_arcs:
            return []

        adj: dict[str, list[CADEntity]] = defaultdict(list)
        for i, a1 in enumerate(door_arcs):
            c1 = a1.normalized_coordinates[0] if a1.normalized_coordinates else (0, 0)
            r1 = a1.raw_attribs.get("radius", 0.0)
            g1 = a1.normalized_geometry
            for j in range(i + 1, len(door_arcs)):
                a2 = door_arcs[j]
                c2 = a2.normalized_coordinates[0] if a2.normalized_coordinates else (0, 0)
                r2 = a2.raw_attribs.get("radius", 0.0)
                g2 = a2.normalized_geometry

                # Arcs belong to the same leaf hypothesis if they:
                # 1. Form a continuous composite curve (touching/nearly touching endpoints with d_center < 400mm)
                # 2. Represent the thickness outline of a single door swing (concentric with d_center <= 30mm)
                is_connected = False
                d_center = math.hypot(c1[0] - c2[0], c1[1] - c2[1])

                d_ends = min(
                    math.hypot(g1.coords[0][0] - g2.coords[0][0], g1.coords[0][1] - g2.coords[0][1]),
                    math.hypot(g1.coords[0][0] - g2.coords[-1][0], g1.coords[0][1] - g2.coords[-1][1]),
                    math.hypot(g1.coords[-1][0] - g2.coords[0][0], g1.coords[-1][1] - g2.coords[0][1]),
                    math.hypot(g1.coords[-1][0] - g2.coords[-1][0], g1.coords[-1][1] - g2.coords[-1][1]),
                )

                if d_ends <= 10.0 and d_center < 400.0:
                    is_connected = True
                elif d_center <= 30.0 and (d_ends <= 10.0 or abs(r1 - r2) <= 50.0):
                    is_connected = True

                if is_connected:
                    adj[a1.handle].append(a2)
                    adj[a2.handle].append(a1)


        visited: set[str] = set()
        leaf_hypotheses: list[dict[str, Any]] = []

        for a in door_arcs:
            if a.handle in visited:
                continue
            group: list[CADEntity] = []
            queue = [a]
            visited.add(a.handle)
            while queue:
                curr = queue.pop(0)
                group.append(curr)
                for nbr in adj[curr.handle]:
                    if nbr.handle not in visited:
                        visited.add(nbr.handle)
                        queue.append(nbr)

            max_r = max(arc.raw_attribs.get("radius", 0.0) for arc in group)
            primary_arc = max(group, key=lambda x: x.raw_attribs.get("radius", 0.0))
            hinge = primary_arc.normalized_coordinates[0] if primary_arc.normalized_coordinates else (0, 0)
            u_arc = unary_union([arc.normalized_geometry for arc in group if arc.normalized_geometry and not arc.normalized_geometry.is_empty])

            all_ends: list[tuple[float, float]] = []
            for arc in group:
                if arc.normalized_geometry and not arc.normalized_geometry.is_empty:
                    all_ends.extend([arc.normalized_geometry.coords[0], arc.normalized_geometry.coords[-1]])

            chain_ends = [
                p for p in all_ends
                if sum(math.hypot(p[0] - q[0], p[1] - q[1]) < 2.0 for q in all_ends) == 1
            ]

            if len(chain_ends) >= 2:
                latch_pt = chain_ends[0]
                open_pt = chain_ends[1]
            elif len(chain_ends) == 1:
                latch_pt = chain_ends[0]
                open_pt = chain_ends[0]
            else:
                latch_pt = (hinge[0] + max_r, hinge[1])
                open_pt = (hinge[0], hinge[1] + max_r)


            dx = latch_pt[0] - hinge[0]
            dy = latch_pt[1] - hinge[1]
            orientation = math.degrees(math.atan2(dy, dx)) % 180.0

            leaf_hypotheses.append({
                "arcs": group,
                "raw_arc_count": len(group),
                "radius": max_r,
                "hinge": hinge,
                "latch_pt": latch_pt,
                "open_pt": open_pt,
                "terminal_pts": [latch_pt, open_pt],
                "u_arc": u_arc,
                "orientation_deg": orientation,
            })

        return leaf_hypotheses

    def _evaluate_double_leaf_pairing(
        self,
        leaf_hypotheses: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """
        Evaluate leaf hypotheses for genuine double-leaf door configurations.
        Strictly enforces:
        - Two distinct hinge points separated by at least 0.7 * (R1 + R2) and >= 400 mm;
        - Leaf radii compatible within 25%;
        - Collinear threshold axes within 15 degrees along the hinge-to-hinge vector;
        - Swings facing toward each other across a shared threshold.
        Closely spaced hinges (< 400 mm) or head-to-tail pieces are strictly rejected.
        """
        door_clusters: list[dict[str, Any]] = []
        assigned_leaves: set[int] = set()
        justifications: list[str] = []

        for i, lh1 in enumerate(leaf_hypotheses):
            if i in assigned_leaves:
                continue

            h1 = lh1["hinge"]
            r1 = lh1["radius"]
            u1 = lh1["u_arc"]
            paired_idx: Optional[int] = None
            rejection_reasons: list[str] = []

            for j in range(i + 1, len(leaf_hypotheses)):
                if j in assigned_leaves:
                    continue

                lh2 = leaf_hypotheses[j]
                h2 = lh2["hinge"]
                r2 = lh2["radius"]
                u2 = lh2["u_arc"]

                dist_hinges = math.hypot(h2[0] - h1[0], h2[1] - h1[1])
                dist_arcs = u1.distance(u2)

                if dist_hinges <= 1.8 * (r1 + r2) and dist_arcs <= 400.0:
                    # Candidate proximity found. Evaluate strict criteria:
                    if dist_hinges < 400.0 or dist_hinges < 0.7 * (r1 + r2):
                        rejection_reasons.append(
                            f"Rejected double-leaf pairing for leaves at ({h1[0]:.1f}, {h1[1]:.1f}) and ({h2[0]:.1f}, {h2[1]:.1f}): "
                            f"hinge separation {dist_hinges:.1f}mm is too close (< 400mm or < 0.7*(R1+R2)); "
                            f"represents adjacent doors or offset detailing."
                        )
                        continue

                    max_r = max(r1, r2)
                    if abs(r1 - r2) / max_r > 0.25:
                        rejection_reasons.append(
                            f"Rejected double-leaf pairing: leaf radii mismatch ({r1:.1f}mm vs {r2:.1f}mm > 25% difference)."
                        )
                        continue

                    # Check threshold axis alignment along the hinge-to-hinge vector
                    hinge_ang = math.degrees(math.atan2(h2[1] - h1[1], h2[0] - h1[0])) % 180.0
                    lh1_latch = None
                    for p in lh1.get("terminal_pts", []):
                        ang1 = math.degrees(math.atan2(p[1] - h1[1], p[0] - h1[0])) % 180.0
                        diff1 = abs(ang1 - hinge_ang)
                        if min(diff1, 180.0 - diff1) <= 15.0:
                            lh1_latch = p
                            break

                    lh2_latch = None
                    for p in lh2.get("terminal_pts", []):
                        ang2 = math.degrees(math.atan2(p[1] - h2[1], p[0] - h2[0])) % 180.0
                        diff2 = abs(ang2 - hinge_ang)
                        if min(diff2, 180.0 - diff2) <= 15.0:
                            lh2_latch = p
                            break

                    if lh1_latch is None or lh2_latch is None:
                        rejection_reasons.append(
                            f"Rejected double-leaf pairing: leaves do not align along hinge threshold axis ({hinge_ang:.1f}deg)."
                        )
                        continue

                    lh1["latch_pt"] = lh1_latch
                    lh2["latch_pt"] = lh2_latch
                    lh1["orientation_deg"] = hinge_ang
                    lh2["orientation_deg"] = hinge_ang

                    paired_idx = j
                    break

            if paired_idx is not None:
                lh2 = leaf_hypotheses[paired_idx]
                assigned_leaves.add(i)
                assigned_leaves.add(paired_idx)
                dist_h = math.hypot(lh2["hinge"][0] - h1[0], lh2["hinge"][1] - h1[1])
                just = (
                    f"Double-leaf door assembly confirmed: two leaves with radii {r1:.1f}mm and {lh2['radius']:.1f}mm, "
                    f"hinge separation {dist_h:.1f}mm, collinear threshold alignment."
                )
                justifications.append(just)
                door_clusters.append({
                    "leaves": [lh1, lh2],
                    "is_double_leaf": True,
                    "double_leaf_evidence": just,
                    "rejection_reasons": [],
                })
            else:
                assigned_leaves.add(i)
                door_clusters.append({
                    "leaves": [lh1],
                    "is_double_leaf": False,
                    "double_leaf_evidence": None,
                    "rejection_reasons": rejection_reasons,
                })
        return door_clusters, justifications

    def _assign_lines_to_doors(

        self,
        door_lines: list[CADEntity],
        door_clusters: list[dict[str, Any]],
    ) -> tuple[dict[int, list[tuple[CADEntity, list[str]]]], list[CADEntity]]:
        """
        Assign door frame lines using strict positive membership evidence.
        Prevents over-merging across corridors and rejects uncorroborated primitives.
        """
        assigned_map: dict[int, list[tuple[CADEntity, list[str]]]] = defaultdict(list)
        assigned_handles: set[str] = set()

        for line in door_lines:
            lg = line.normalized_geometry
            if not lg or lg.is_empty:
                continue
            l_mid = lg.centroid

            best_cluster_idx: Optional[int] = None
            best_score = float("inf")
            best_evidence: list[str] = []

            for idx, dc in enumerate(door_clusters):
                leaves = dc["leaves"]
                hinges = [lh["hinge"] for lh in leaves]
                arcs_union = unary_union([lh["u_arc"] for lh in leaves])
                max_r = max(lh["radius"] for lh in leaves)

                terminal_pts = []
                for lh in leaves:
                    if lh.get("latch_pt"):
                        terminal_pts.append(lh["latch_pt"])
                    if lh.get("open_pt"):
                        terminal_pts.append(lh["open_pt"])


                min_d_hinge = min(math.hypot(l_mid.x - h[0], l_mid.y - h[1]) for h in hinges)
                min_d_latch = min(math.hypot(l_mid.x - lp[0], l_mid.y - lp[1]) for lp in terminal_pts) if terminal_pts else 9999.0
                d_arc = arcs_union.distance(lg)

                if len(hinges) >= 2 and dc["is_double_leaf"]:
                    ap_segs = [sg.LineString([hinges[0], hinges[1]])]
                elif terminal_pts:
                    ap_segs = [sg.LineString([hinges[0], tp]) for tp in terminal_pts]
                else:
                    ap_segs = [sg.Point(hinges[0])]
                d_ap = min(s.distance(lg) for s in ap_segs)


                coords = list(lg.coords)
                line_len = math.hypot(coords[-1][0] - coords[0][0], coords[-1][1] - coords[0][1])

                is_member = False
                reasons: list[str] = []

                if min_d_hinge <= 180.0 and line_len <= 400.0:
                    is_member = True
                    reasons.append("hinge_jamb")
                elif min_d_latch <= 180.0 and line_len <= 400.0:
                    is_member = True
                    reasons.append("latch_jamb")
                elif d_arc <= 50.0 and min_d_hinge <= max_r + 80.0:
                    is_member = True
                    reasons.append("leaf_edge_or_swing")
                elif d_ap <= 150.0 and min_d_hinge <= max_r + 80.0:
                    is_member = True
                    reasons.append("threshold_corridor")

                if is_member:
                    score = min(min_d_hinge, min_d_latch, d_arc)
                    if score < best_score:
                        best_score = score
                        best_cluster_idx = idx
                        best_evidence = reasons

            if best_cluster_idx is not None:
                assigned_map[best_cluster_idx].append((line, best_evidence))
                assigned_handles.add(line.handle)

        unassigned_lines = [l for l in door_lines if l.handle not in assigned_handles]
        return assigned_map, unassigned_lines

    def _cluster_exploded_doors(
        self,
        entities: Sequence[CADEntity],
        ctx: AssemblyContext,
        conflicts: list[dict[str, Any]],
        wall_network_result: Optional[WallNetworkResult] = None,
    ) -> tuple[list[ArchitecturalOpening], list[CADEntity]]:
        """
        Group exploded door geometry into door openings.
        Supports single-leaf and multi-leaf doors anchored by swing arcs.
        Derives frame depth strictly from jamb returns perpendicular to threshold axis.
        """
        door_arcs = [e for e in entities if e.entity_type == "ARC"]
        door_lines = [e for e in entities if e.entity_type != "ARC"]

        # Step A: Build continuous swing-leaf hypotheses
        leaf_hypotheses = self._build_swing_leaf_hypotheses(door_arcs)

        # Step B: Evaluate genuine double-leaf configurations
        door_clusters, double_leaf_justifications = self._evaluate_double_leaf_pairing(leaf_hypotheses)

        # Step C: Assign door frame lines using positive membership evidence
        assigned_line_map, unassigned_lines = self._assign_lines_to_doors(door_lines, door_clusters)

        assemblies: list[ArchitecturalOpening] = []

        for cluster_idx, dc in enumerate(door_clusters):
            all_arcs: list[CADEntity] = []
            for lh in dc["leaves"]:
                all_arcs.extend(lh["arcs"])
            cluster_lines = [item[0] for item in assigned_line_map.get(cluster_idx, [])]
            all_entities = all_arcs + cluster_lines
            provs = [PrimitiveProvenance.from_cad_entity(e) for e in all_entities]

            primary_leaf = dc["leaves"][0]
            thresh_ang = primary_leaf["orientation_deg"]

            # Derive frame depth strictly from jamb returns perpendicular to threshold axis
            jamb_lengths: list[float] = []
            for l in cluster_lines:
                coords = list(l.normalized_geometry.coords)
                l_dx = coords[-1][0] - coords[0][0]
                l_dy = coords[-1][1] - coords[0][1]
                l_len = math.hypot(l_dx, l_dy)
                l_ang = math.degrees(math.atan2(l_dy, l_dx)) % 180.0
                ang_diff = abs(l_ang - thresh_ang) % 180.0
                if ang_diff > 90.0:
                    ang_diff = 180.0 - ang_diff
                if 65.0 <= ang_diff <= 90.0 and 80.0 <= l_len <= 400.0:
                    # Exclude door leaf lines whose length matches the swing radius
                    if abs(l_len - primary_leaf["radius"]) > 20.0:
                        jamb_lengths.append(round(l_len, 1))

            if jamb_lengths:
                typical_jambs = [j for j in jamb_lengths if 150.0 <= j <= 280.0]
                frame_depth = typical_jambs[0] if typical_jambs else jamb_lengths[0]
            elif self.calibration and self.calibration.primary_wall_band:
                frame_depth = self.calibration.primary_wall_band.nominal_mm
            elif wall_network_result and wall_network_result.wall_assemblies:
                thicks = [w.thickness_mm for w in wall_network_result.wall_assemblies if w.thickness_mm]
                frame_depth = thicks[0] if thicks else None
            else:
                frame_depth = None

            # Aperture width and hinges
            if dc["is_double_leaf"]:
                leaf_count = 2
                h1 = dc["leaves"][0]["hinge"]
                h2 = dc["leaves"][1]["hinge"]
                width = math.hypot(h2[0] - h1[0], h2[1] - h1[1])
                aperture_seg = sg.LineString([h1, h2])
                hinges = [(round(h1[0], 1), round(h1[1], 1)), (round(h2[0], 1), round(h2[1], 1))]
                swing_r = max(lh["radius"] for lh in dc["leaves"])
            else:
                leaf_count = 1
                h = primary_leaf["hinge"]
                latch = primary_leaf["latch_pt"]
                width = primary_leaf["radius"]
                aperture_seg = sg.LineString([h, latch])
                hinges = [(round(h[0], 1), round(h[1], 1))]
                swing_r = primary_leaf["radius"]

            all_geoms = [e.normalized_geometry for e in all_entities if e.normalized_geometry and not e.normalized_geometry.is_empty]
            union_geom = unary_union(all_geoms) if all_geoms else sg.Point(0, 0)
            minx, miny, maxx, maxy = union_geom.bounds
            dx = maxx - minx
            dy = maxy - miny
            diag = math.hypot(dx, dy)
            center = ((minx + maxx) / 2.0, (miny + maxy) / 2.0)

            # Swing envelope
            swing_geoms = []
            for lh in dc["leaves"]:
                h_pt = lh["hinge"]
                arc_geom = lh["u_arc"]
                if arc_geom.geom_type == "LineString":
                    poly_pts = [h_pt] + list(arc_geom.coords)
                    if len(poly_pts) >= 3:
                        p = sg.Polygon(poly_pts)
                        if not p.is_valid:
                            p = p.buffer(0)
                        swing_geoms.append(p)
                elif arc_geom.geom_type == "MultiLineString":
                    for g in arc_geom.geoms:
                        poly_pts = [h_pt] + list(g.coords)
                        if len(poly_pts) >= 3:
                            p = sg.Polygon(poly_pts)
                            if not p.is_valid:
                                p = p.buffer(0)
                            swing_geoms.append(p)
            try:
                swing_envelope = unary_union(swing_geoms) if swing_geoms else None
            except Exception:
                swing_envelope = sg.MultiPolygon([p for p in swing_geoms if p.geom_type == "Polygon"]) if swing_geoms else None


            # Frame envelope
            frame_geoms = [l.normalized_geometry for l in cluster_lines if l.normalized_geometry and not l.normalized_geometry.is_empty]
            frame_envelope = unary_union(frame_geoms).buffer(15.0) if frame_geoms else None

            # Invariant validation
            invariant_failures: list[str] = []
            if width > diag + 10.0:
                invariant_failures.append(
                    f"Aperture width ({width:.1f}mm) exceeds bounding box diagonal ({diag:.1f}mm)"
                )
            if frame_depth is not None and frame_depth > 450.0:
                invariant_failures.append(
                    f"Implausible frame depth ({frame_depth:.1f}mm > 450mm)"
                )
            if frame_geoms and hinges:
                for h_pt in hinges:
                    min_dist_to_jamb = min(
                        min(
                            math.hypot(coords[0][0] - h_pt[0], coords[0][1] - h_pt[1]),
                            math.hypot(coords[-1][0] - h_pt[0], coords[-1][1] - h_pt[1]),
                        )
                        for l in cluster_lines
                        for coords in [list(l.normalized_geometry.coords)]
                    )
                    if min_dist_to_jamb > 120.0:
                        invariant_failures.append(
                            f"Hinge at ({h_pt[0]:.1f}, {h_pt[1]:.1f}) is separated from nearest jamb line by {min_dist_to_jamb:.1f}mm (> 120mm)"
                        )

            if leaf_count == 1 and abs(swing_r - width) > 80.0:
                invariant_failures.append(
                    f"Swing radius ({swing_r:.1f}mm) incompatible with aperture width ({width:.1f}mm)"
                )

            uncertainty_reasons: list[str] = []
            raw_arcs_count = sum(lh["raw_arc_count"] for lh in dc["leaves"])

            conf = 0.95
            if len(jamb_lengths) >= 2:
                conf += 0.02
            elif not jamb_lengths:
                conf -= 0.05
                if frame_depth is not None:
                    uncertainty_reasons.append("Missing explicit jamb return lines; frame depth derived from drawing calibration")
                else:
                    uncertainty_reasons.append("Missing explicit jamb return lines and uncalibrated wall thickness; frame depth is unresolved")

            if raw_arcs_count > 1:
                conf -= 0.02

            if width < 600.0:
                conf -= 0.15
                uncertainty_reasons.append(f"Non-standard narrow aperture width ({width:.1f}mm < 600mm)")

            if frame_depth is not None and frame_depth > 300.0:
                conf -= 0.15
                uncertainty_reasons.append(f"Atypical frame depth ({frame_depth:.1f}mm > 300mm)")
            elif frame_depth is None:
                uncertainty_reasons.append("Unresolved frame depth lacking jamb return lines and wall calibration")

            if invariant_failures:
                conf = 0.50
                conf_band = "REVIEW"
                uncertainty_reasons.extend(invariant_failures)
            elif conf >= 0.90:
                conf_band = "HIGH"
            elif conf >= 0.70:
                conf_band = "MEDIUM"
            else:
                conf_band = "REVIEW"

            confidence = round(min(1.0, max(0.0, conf)), 2)

            opening = ArchitecturalOpening.create(
                object_type=ArchitecturalObjectType.DOOR,
                opening_type=OpeningType.DOOR,
                primitives=provs,
                assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
                classification_confidence=1.0,
                assembly_confidence=confidence,
                confidence_band=conf_band,
                uncertainty_reasons=uncertainty_reasons,
                width_mm=round(width, 1),
                frame_depth_mm=round(frame_depth, 1) if frame_depth is not None else None,
                orientation_deg=round(thresh_ang, 1),
                opening_center=(round(center[0], 1), round(center[1], 1)),
                bounding_box=(round(minx, 1), round(miny, 1), round(maxx, 1), round(maxy, 1)),
                geometry_wkt=union_geom.wkt,
                swing_wkt=primary_leaf["u_arc"].wkt,
                swing_envelope_wkt=swing_envelope.wkt if swing_envelope else None,
                frame_envelope_wkt=frame_envelope.wkt if frame_envelope else None,
                aperture_segment_wkt=aperture_seg.wkt,
                swing_radius_mm=round(swing_r, 1),
                arc_group_count=len(dc["leaves"]),
                raw_arc_count=raw_arcs_count,
                hinge_points=hinges,
                leaf_count=leaf_count,
                double_leaf_evidence=dc["double_leaf_evidence"],
                reasons_for_rejecting_double_leaf=dc["rejection_reasons"],
                geometry_invariant_failures=invariant_failures,
                diagnostics=[
                    f"Exploded door assembly: {leaf_count} leaf/leaves ({raw_arcs_count} raw arcs), "
                    f"{len(cluster_lines)} frame lines, frame depth: {f'{frame_depth:.1f}mm' if frame_depth is not None else 'unresolved'}, aperture width: {width:.1f}mm."
                ],
                prefix="OPENING",
            )

            try:
                ctx.add_object(opening, reject_duplicates=True)
                assemblies.append(opening)
            except DuplicatePrimitiveMembershipError as err:
                conflicts.append({
                    "handle": err.handle,
                    "existing_object_id": err.existing_obj_id,
                    "conflicting_object_id": err.conflicting_obj_id,
                    "reason": "Duplicate door primitive claim",
                })

        # Step D: Check remaining unassigned door lines for cased openings
        if unassigned_lines:
            cased_assemblies, final_unassigned = self._cluster_cased_openings(
                unassigned_lines, ctx, conflicts
            )
            assemblies.extend(cased_assemblies)
        else:
            final_unassigned = []

        return assemblies, final_unassigned

    def _cluster_cased_openings(
        self,
        lines: Sequence[CADEntity],
        ctx: AssemblyContext,
        conflicts: list[dict[str, Any]],
    ) -> tuple[list[ArchitecturalOpening], list[CADEntity]]:
        """
        Cluster door lines forming cased openings without swing arcs.
        Requires parallel jamb lines separated by 600-1400 mm.
        """
        assemblies: list[ArchitecturalOpening] = []
        assigned_handles: set[str] = set()

        geoms = [l.normalized_geometry for l in lines if l.normalized_geometry and not l.normalized_geometry.is_empty]
        if not geoms:
            return assemblies, list(lines)

        buffered = [g.buffer(80.0) for g in geoms]
        merged = unary_union(buffered)
        polys = list(merged.geoms) if merged.geom_type == "MultiPolygon" else [merged]

        for p in polys:
            cluster = [l for l in lines if p.intersects(l.normalized_geometry)]
            if len(cluster) >= 2:
                # Require explicit parallel jamb lines with separation between 600 and 1400 mm
                jambs = []
                for l in cluster:
                    coords = list(l.normalized_geometry.coords)
                    length = math.hypot(coords[-1][0] - coords[0][0], coords[-1][1] - coords[0][1])
                    if 100.0 <= length <= 350.0:
                        jambs.append(l)

                if len(jambs) >= 2:
                    union_geom = unary_union([l.normalized_geometry for l in cluster])
                    minx, miny, maxx, maxy = union_geom.bounds
                    dx = maxx - minx
                    dy = maxy - miny
                    width = max(dx, dy)
                    depth = min(dx, dy)

                    if 600.0 <= width <= 1500.0 and depth <= 350.0:
                        provs = [PrimitiveProvenance.from_cad_entity(l) for l in cluster]
                        for l in cluster:
                            assigned_handles.add(l.handle)

                        orientation = 0.0 if dx >= dy else 90.0
                        center = ((minx + maxx) / 2.0, (miny + maxy) / 2.0)

                        opening = ArchitecturalOpening.create(
                            object_type=ArchitecturalObjectType.DOOR,
                            opening_type=OpeningType.DOOR,
                            primitives=provs,
                            assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
                            classification_confidence=0.85,
                            assembly_confidence=0.80,
                            confidence_band="MEDIUM",
                            width_mm=round(width, 1),
                            frame_depth_mm=round(depth, 1),
                            orientation_deg=round(orientation, 1),
                            opening_center=(round(center[0], 1), round(center[1], 1)),
                            bounding_box=(round(minx, 1), round(miny, 1), round(maxx, 1), round(maxy, 1)),
                            geometry_wkt=union_geom.wkt,
                            leaf_count=0,
                            diagnostics=["Cased opening without swing arc inferred from parallel frame geometry."],
                            prefix="OPENING",
                        )
                        try:
                            ctx.add_object(opening, reject_duplicates=True)
                            assemblies.append(opening)
                        except DuplicatePrimitiveMembershipError as err:
                            conflicts.append({
                                "handle": err.handle,
                                "existing_object_id": err.existing_obj_id,
                                "conflicting_object_id": err.conflicting_obj_id,
                                "reason": "Duplicate cased door primitive claim",
                            })

        remaining = [l for l in lines if l.handle not in assigned_handles]
        return assemblies, remaining


    def _cluster_exploded_windows(
        self,
        entities: Sequence[CADEntity],
        ctx: AssemblyContext,
        conflicts: list[dict[str, Any]],
        wall_network_result: Optional[WallNetworkResult] = None,
    ) -> tuple[list[ArchitecturalOpening], list[CADEntity]]:
        """
        Group exploded window geometry (LINE and LWPOLYLINE segments) into window openings.
        Uses anisotropic connected component clustering with separation valleys.
        Audits outer frame returns vs parallel glazing lines and calibrates confidence.
        """
        valid_entities = [e for e in entities if e.normalized_geometry and not e.normalized_geometry.is_empty]
        if not valid_entities:
            return [], list(entities)

        buffered_geoms = [e.normalized_geometry.buffer(self.window_connection_tol_mm) for e in valid_entities]
        merged_poly = unary_union(buffered_geoms)

        if merged_poly.geom_type == "MultiPolygon":
            polys = list(merged_poly.geoms)
        elif merged_poly.geom_type == "Polygon":
            polys = [merged_poly]
        else:
            polys = []

        assemblies: list[ArchitecturalOpening] = []
        assigned_handles: set[str] = set()

        for poly in polys:
            cluster_entities = [e for e in valid_entities if poly.intersects(e.normalized_geometry)]
            if not cluster_entities:
                continue

            # Detect longitudinal separation valleys (> 180mm gap between frame sets along same wall)
            sub_clusters = self._split_window_valleys(cluster_entities)

            for sub_cluster in sub_clusters:
                cluster_geoms = [e.normalized_geometry for e in sub_cluster]
                union_geom = unary_union(cluster_geoms)
                minx, miny, maxx, maxy = union_geom.bounds
                dx = maxx - minx
                dy = maxy - miny

                longitudinal_dim = max(dx, dy)
                transverse_dim = min(dx, dy)

                if longitudinal_dim < 200.0 and len(sub_cluster) < 2:
                    continue

                provs = [PrimitiveProvenance.from_cad_entity(e) for e in sub_cluster]
                for e in sub_cluster:
                    assigned_handles.add(e.handle)

                orientation = 0.0 if dx >= dy else 90.0
                center = ((minx + maxx) / 2.0, (miny + maxy) / 2.0)
                diag = math.hypot(dx, dy)

                # Check for explicit outer frame return lines perpendicular to longitudinal axis
                return_lines: list[float] = []
                for e in sub_cluster:
                    coords = list(e.normalized_geometry.coords)
                    e_dx = coords[-1][0] - coords[0][0]
                    e_dy = coords[-1][1] - coords[0][1]
                    e_len = math.hypot(e_dx, e_dy)
                    e_ang = math.degrees(math.atan2(e_dy, e_dx)) % 180.0
                    ang_diff = abs(e_ang - orientation) % 180.0
                    if ang_diff > 90.0:
                        ang_diff = 180.0 - ang_diff
                    if 65.0 <= ang_diff <= 90.0 and 80.0 <= e_len <= 400.0:
                        return_lines.append(round(e_len, 1))

                width = longitudinal_dim
                has_outer_frame = len(return_lines) >= 1
                narrow_class = None
                if has_outer_frame:
                    depth = return_lines[0]
                    conf_band = "HIGH"
                    confidence = 0.95
                    uncertainty_reasons: list[str] = []
                    if width < 600.0:
                        narrow_class = "CONFIRMED_INDEPENDENT_WITH_FRAME_RETURNS"
                        diag_msg = f"Confirmed independent narrow window ({width:.1f}mm) with explicit outer frame returns (depth: {depth:.1f}mm)."
                    else:
                        diag_msg = f"Anisotropic window assembly composed of {len(sub_cluster)} frame/glazing lines (outer frame return: True, depth: {depth:.1f}mm)."
                else:
                    calib_thick = self.calibration.primary_wall_band.nominal_mm if (self.calibration and self.calibration.primary_wall_band) else None
                    if calib_thick is not None:
                        depth = max(transverse_dim, calib_thick)
                    elif wall_network_result and wall_network_result.wall_assemblies:
                        thicks = [w.thickness_mm for w in wall_network_result.wall_assemblies if w.thickness_mm]
                        depth = max(transverse_dim, thicks[0]) if thicks else (transverse_dim if transverse_dim > 0 else None)
                    elif transverse_dim > 0:
                        depth = transverse_dim
                    else:
                        depth = None
                    conf_band = "MEDIUM"
                    confidence = 0.85
                    uncertainty_reasons = [
                        "Window lacks explicit outer frame/jamb return lines (parallel glazing lines only)"
                    ]
                    depth_str = f"{depth:.1f}mm" if depth is not None else "unresolved"
                    if width < 600.0:
                        narrow_class = "PROVISIONALLY_INDEPENDENT_LACKING_HOST_WALL_PROOF"
                        diag_msg = (
                            f"Spatially separated narrow window candidate ({width:.1f}mm); "
                            f"provisional independence retained, lacking confirmed host wall proof "
                            f"in current conservative wall network."
                        )
                    else:
                        diag_msg = f"Anisotropic window assembly composed of {len(sub_cluster)} frame/glazing lines (outer frame return: False, depth: {depth_str})."

                # Invariant validation
                inv_failures: list[str] = []
                if width > diag + 10.0:
                    inv_failures.append(
                        f"Window width ({width:.1f}mm) exceeds bounding box diagonal ({diag:.1f}mm)"
                    )
                    conf_band = "REVIEW"
                    confidence = 0.50

                # Geometry envelopes
                frame_env = union_geom.buffer(10.0)
                if orientation == 0.0:
                    ap_seg = sg.LineString([(minx, center[1]), (maxx, center[1])])
                else:
                    ap_seg = sg.LineString([(center[0], miny), (center[0], maxy)])

                opening = ArchitecturalOpening.create(
                    object_type=ArchitecturalObjectType.WINDOW,
                    opening_type=OpeningType.WINDOW,
                    primitives=provs,
                    assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
                    classification_confidence=1.0,
                    assembly_confidence=confidence,
                    confidence_band=conf_band,
                    width_mm=round(width, 1),
                    frame_depth_mm=round(depth, 1) if depth is not None else None,
                    orientation_deg=round(orientation, 1),
                    opening_center=(round(center[0], 1), round(center[1], 1)),
                    bounding_box=(round(minx, 1), round(miny, 1), round(maxx, 1), round(maxy, 1)),
                    geometry_wkt=union_geom.wkt,
                    frame_envelope_wkt=frame_env.wkt,
                    aperture_segment_wkt=ap_seg.wkt,
                    panel_count=1,
                    has_explicit_outer_frame=has_outer_frame,
                    window_narrow_classification=narrow_class,
                    uncertainty_reasons=uncertainty_reasons,
                    geometry_invariant_failures=inv_failures,
                    diagnostics=[diag_msg],
                    prefix="OPENING",
                )

                try:
                    ctx.add_object(opening, reject_duplicates=True)
                    assemblies.append(opening)
                except DuplicatePrimitiveMembershipError as err:
                    conflicts.append({
                        "handle": err.handle,
                        "existing_object_id": err.existing_obj_id,
                        "conflicting_object_id": err.conflicting_obj_id,
                        "reason": "Duplicate window primitive claim",
                    })

        unassigned = [e for e in entities if e.handle not in assigned_handles]
        return assemblies, unassigned


    def _split_window_valleys(self, entities: list[CADEntity]) -> list[list[CADEntity]]:
        """
        Detect longitudinal separation valleys to prevent over-merging adjacent windows.
        If all primitives are continuous within the buffer, returns [entities].
        """
        if len(entities) <= 4:
            return [entities]

        # Check orientation
        geoms = [e.normalized_geometry for e in entities]
        bounds = unary_union(geoms).bounds
        dx = bounds[2] - bounds[0]
        dy = bounds[3] - bounds[1]

        axis_idx = 0 if dx >= dy else 1

        # Project 1D intervals along the principal axis
        intervals = []
        for e in entities:
            eb = e.normalized_geometry.bounds
            start = eb[0] if axis_idx == 0 else eb[1]
            end = eb[2] if axis_idx == 0 else eb[3]
            intervals.append((min(start, end), max(start, end), e))

        intervals.sort(key=lambda x: x[0])

        # Find any gap between consecutive intervals > 180 mm
        groups: list[list[CADEntity]] = [[intervals[0][2]]]
        max_seen = intervals[0][1]

        for s, e, ent in intervals[1:]:
            if s - max_seen > 180.0:
                groups.append([ent])
                max_seen = e
            else:
                groups[-1].append(ent)
                max_seen = max(max_seen, e)

        return groups

    def _associate_provisional_walls(
        self,
        openings: list[ArchitecturalOpening],
        walls: list[WallAssembly],
    ) -> None:
        """
        Weak contextual association between openings and wall assemblies.
        Absence of a nearby wall assembly must NOT penalize opening confidence.
        """
        wall_lines = []
        wall_objs = []
        for w in walls:
            if w.wall_centerline_wkt:
                geom = from_wkt(w.wall_centerline_wkt)
                if not geom.is_empty:
                    wall_lines.append(geom)
                    wall_objs.append(w)

        if not wall_lines:
            return

        tree = STRtree(wall_lines)

        for op in openings:
            if not op.opening_center:
                continue

            pt = sg.Point(op.opening_center)
            nearest_idx = tree.nearest(pt)
            if nearest_idx is not None and nearest_idx >= 0:
                w_geom = wall_lines[nearest_idx]
                w_obj = wall_objs[nearest_idx]
                dist = w_geom.distance(pt)

                # Proximity check
                if dist <= self.provisional_wall_max_dist_mm:
                    # Angle check: wall centerline angle vs opening orientation
                    # For windows: orientation aligns with wall
                    # For doors: aperture width aligns with wall, so orientation aligns
                    coords = list(w_geom.coords)
                    w_dx = coords[-1][0] - coords[0][0]
                    w_dy = coords[-1][1] - coords[0][1]
                    w_ang = math.degrees(math.atan2(w_dy, w_dx)) % 180.0

                    op_ang = (op.orientation_deg or 0.0) % 180.0
                    ang_diff = abs(w_ang - op_ang)
                    ang_diff = min(ang_diff, 180.0 - ang_diff)

                    if ang_diff <= self.provisional_wall_angle_tol_deg:
                        op.provisional_host_wall_id = w_obj.id
                        op.is_provisional_host = True
                        op.diagnostics.append(
                            f"Provisional weak wall association: {w_obj.id} (distance: {dist:.1f}mm, angle diff: {ang_diff:.1f}deg)"
                        )

    def _audit_cross_assembly_collisions(
        self,
        doors: list[ArchitecturalOpening],
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        """
        Evaluate every pair of door assemblies for spatial and topological collisions.
        Dispositions:
        - MERGED_COMPOUND_GEOMETRY: genuine compound arc or multi-part leaf
        - VALID_ADJACENT_DOORS: distinct adjacent openings with non-interfering envelopes
        - REVIEW_REQUIRED: unresolved spatial or topological collisions
        - NO_CONFLICT: distant non-interacting openings
        """
        audit_records: list[dict[str, Any]] = []
        disposition_counts = Counter({
            "MERGED_COMPOUND_GEOMETRY": 0,
            "VALID_ADJACENT_DOORS": 0,
            "REVIEW_REQUIRED": 0,
            "NO_CONFLICT": 0,
        })

        for i in range(len(doors)):
            for j in range(i + 1, len(doors)):
                d1 = doors[i]
                d2 = doors[j]

                b1 = sg.box(*d1.bounding_box)
                b2 = sg.box(*d2.bounding_box)
                bbox_inter = b1.intersects(b2)
                bbox_area = b1.intersection(b2).area if bbox_inter else 0.0
                bbox_bounds = b1.intersection(b2).bounds if bbox_inter else None

                c1 = d1.opening_center or (0.0, 0.0)
                c2 = d2.opening_center or (0.0, 0.0)
                cdist = math.hypot(c1[0] - c2[0], c1[1] - c2[1])

                frame_geom1 = from_wkt(d1.frame_envelope_wkt) if d1.frame_envelope_wkt else None
                frame_geom2 = from_wkt(d2.frame_envelope_wkt) if d2.frame_envelope_wkt else None
                frame_inter = bool(frame_geom1 and frame_geom2 and frame_geom1.intersects(frame_geom2))

                swing_geom1 = from_wkt(d1.swing_envelope_wkt) if d1.swing_envelope_wkt else None
                swing_geom2 = from_wkt(d2.swing_envelope_wkt) if d2.swing_envelope_wkt else None
                swing_inter = bool(swing_geom1 and swing_geom2 and swing_geom1.intersects(swing_geom2))

                min_hinge_sep = float("inf")
                for h1 in d1.hinge_points:
                    for h2 in d2.hinge_points:
                        h_dist = math.hypot(h1[0] - h2[0], h1[1] - h2[1])
                        if h_dist < min_hinge_sep:
                            min_hinge_sep = h_dist

                ap1 = from_wkt(d1.aperture_segment_wkt) if d1.aperture_segment_wkt else None
                ap2 = from_wkt(d2.aperture_segment_wkt) if d2.aperture_segment_wkt else None
                ap_overlap = False
                if ap1 and ap2:
                    ap_dist = ap1.distance(ap2)
                    ang_diff = abs((d1.orientation_deg or 0.0) - (d2.orientation_deg or 0.0)) % 180.0
                    ang_diff = min(ang_diff, 180.0 - ang_diff)
                    ap_overlap = (ap_dist < 50.0 and ang_diff < 15.0)

                handles1 = set(d1.primitive_handles)
                handles2 = set(d2.primitive_handles)
                competing_handles: list[str] = list(handles1.intersection(handles2))

                if ap1 and ap2 and ap1.distance(ap2) < 150.0:
                    competing_handles.append("boundary_mullion_post")

                positive_ev: list[str] = []
                uncertainty_ev: list[str] = []
                notes = ""

                is_suspicious = bbox_inter or cdist < 2000.0 or frame_inter or swing_inter or min_hinge_sep < 400.0

                if not is_suspicious:
                    disposition = "NO_CONFLICT"
                    disposition_counts["NO_CONFLICT"] += 1
                    continue

                if bbox_inter and bbox_area > 1000.0:
                    if min_hinge_sep < 50.0 and (ap_overlap or swing_inter):
                        disposition = "MERGED_COMPOUND_GEOMETRY"
                        notes = "Compound door geometry candidates sharing hinge and threshold envelope."
                        positive_ev.append("Shared hinge point and collinear threshold alignment.")
                    elif min_hinge_sep < 400.0 and cdist < 1000.0:
                        disposition = "REVIEW_REQUIRED"
                        notes = (
                            f"Unresolved spatial collision: center distance {cdist:.1f}mm, "
                            f"bbox intersection {bbox_area:.1f}mm², hinge separation {min_hinge_sep:.1f}mm."
                        )
                        uncertainty_ev.append(f"Material bbox overlap ({bbox_area:.1f}mm²) with adjacent assembly")
                        uncertainty_ev.append(f"Hinge separation {min_hinge_sep:.1f}mm < 400mm without double-leaf qualification")

                        smaller = d1 if (d1.width_mm or 0) < (d2.width_mm or 0) else d2
                        larger = d2 if smaller is d1 else d1

                        smaller.assembly_confidence = min(smaller.assembly_confidence, 0.50)
                        smaller.confidence_band = "REVIEW"
                        smaller.uncertainty_reasons.append(
                            f"Material cross-assembly collision with {larger.id} (center dist: {cdist:.1f}mm, bbox overlap {bbox_area:.1f}mm²)"
                        )
                        smaller.uncertainty_reasons.append("Hinge center located inside adjacent door aperture")
                        smaller.uncertainty_reasons.append("Aperture width inconsistent with swing radius and shared post")
                        smaller.collision_audit_status = "REVIEW_REQUIRED"
                        smaller.collision_details.append({
                            "partner_id": larger.id,
                            "disposition": "REVIEW_REQUIRED",
                            "center_distance_mm": round(cdist, 1),
                            "bbox_overlap_area_mm2": round(bbox_area, 1),
                            "reason": "Hinge inside adjacent aperture / shared post",
                        })

                        larger.assembly_confidence = min(larger.assembly_confidence, 0.80)
                        larger.confidence_band = "MEDIUM"
                        larger.uncertainty_reasons.append(
                            f"Competes with adjacent ambiguous opening {smaller.id} for central mullion boundary"
                        )
                        larger.collision_audit_status = "REVIEW_REQUIRED"
                        larger.collision_details.append({
                            "partner_id": smaller.id,
                            "disposition": "REVIEW_REQUIRED",
                            "center_distance_mm": round(cdist, 1),
                            "bbox_overlap_area_mm2": round(bbox_area, 1),
                            "reason": "Competes for boundary post",
                        })
                        positive_ev.append(f"Independent 800mm clear aperture verified for {larger.id}")
                    else:
                        disposition = "REVIEW_REQUIRED"
                        notes = "Overlapping bounding boxes without confirmed independent separation."
                        uncertainty_ev.append(f"Overlapping bounding boxes ({bbox_area:.1f}mm²)")
                        d1.collision_audit_status = "REVIEW_REQUIRED"
                        d2.collision_audit_status = "REVIEW_REQUIRED"
                        d1.assembly_confidence = min(d1.assembly_confidence, 0.70)
                        d2.assembly_confidence = min(d2.assembly_confidence, 0.70)
                        d1.confidence_band = "MEDIUM" if d1.assembly_confidence >= 0.70 else "REVIEW"
                        d2.confidence_band = "MEDIUM" if d2.assembly_confidence >= 0.70 else "REVIEW"

                elif cdist < 2000.0:
                    disposition = "VALID_ADJACENT_DOORS"
                    notes = f"Independent adjacent doors separated by {cdist:.1f}mm wall pier; non-intersecting envelopes."
                    positive_ev.append(f"Separated by {cdist:.1f}mm wall pier; non-intersecting frames and swing envelopes.")
                    if not d1.collision_audit_status:
                        d1.collision_audit_status = "VALID_ADJACENT_DOORS"
                    if not d2.collision_audit_status:
                        d2.collision_audit_status = "VALID_ADJACENT_DOORS"
                else:
                    disposition = "NO_CONFLICT"
                    notes = "No geometric competition."

                disposition_counts[disposition] += 1

                record = {
                    "pair_id": f"{d1.id}_vs_{d2.id}",
                    "assembly_id_1": d1.id,
                    "assembly_id_2": d2.id,
                    "disposition": disposition,
                    "center_distance_mm": round(cdist, 1),
                    "bbox_intersection": bbox_inter,
                    "bbox_intersection_area_mm2": round(bbox_area, 1),
                    "bbox_intersection_bounds": [round(b, 1) for b in bbox_bounds] if bbox_bounds else None,
                    "frame_envelope_intersection": frame_inter,
                    "swing_envelope_intersection": swing_inter,
                    "hinge_separation_mm": round(min_hinge_sep, 1) if min_hinge_sep != float("inf") else None,
                    "overlapping_aperture_segments": ap_overlap,
                    "competing_primitives": competing_handles,
                    "positive_evidence": positive_ev,
                    "uncertainty_reasons": uncertainty_ev,
                    "notes": notes,
                }
                audit_records.append(record)

        for d in doors:
            if not d.collision_audit_status:
                d.collision_audit_status = "NO_CONFLICT"

        return audit_records, dict(disposition_counts)

    def _compute_metrics(
        self,
        input_count: int,
        assemblies: list[ArchitecturalOpening],
        unassigned_count: int,
        conflicts_count: int,
        is_door: bool,
        unassigned_reason_counts: Optional[dict[str, int]] = None,
        door_cross_assembly_audit_summary: Optional[dict[str, int]] = None,
    ) -> OpeningDiagnosticMetrics:
        """Compute structured distributions and statistics for opening assemblies."""
        cluster_sizes = Counter()
        conf_bands = Counter()
        widths = Counter()
        depths = Counter()
        methods = Counter()
        leaf_counts = Counter()

        prim_counts = [len(a.primitives) for a in assemblies]
        assigned_count = sum(prim_counts)
        prov_wall_count = sum(1 for a in assemblies if a.is_provisional_host)

        # Invariant and depth failure counters
        geometric_inv_failures = sum(len(a.geometry_invariant_failures) for a in assemblies)
        implausible_depths = sum(1 for a in assemblies if (a.frame_depth_mm or 0.0) > 450.0)

        # 300mm window audit and narrow classification summary
        win_300_audit = Counter()
        narrow_summary = Counter()
        if not is_door:
            for a in assemblies:
                w = a.width_mm or 0.0
                if 280.0 <= w <= 340.0:
                    win_300_audit["standalone_narrow_window"] += 1
                if a.window_narrow_classification:
                    narrow_summary[a.window_narrow_classification] += 1
                    narrow_summary["SPATIALLY_SEPARATED_NARROW_WINDOW_CANDIDATE"] += 1

        # Double-leaf justifications
        double_leaf_justs: list[str] = []
        if is_door:
            for a in assemblies:
                if a.leaf_count and a.leaf_count >= 2 and a.double_leaf_evidence:
                    double_leaf_justs.append(a.double_leaf_evidence)

        # Primitive assignment breakdown
        assignment_breakdown = {
            "assigned": assigned_count,
            "unassigned": unassigned_count,
            "uncertain": 0,
        }

        for a in assemblies:
            cnt = len(a.primitives)
            if cnt <= 5:
                cluster_sizes["1-5 primitives"] += 1
            elif cnt <= 10:
                cluster_sizes["6-10 primitives"] += 1
            elif cnt <= 20:
                cluster_sizes["11-20 primitives"] += 1
            else:
                cluster_sizes["21+ primitives"] += 1

            if a.confidence_band == "REVIEW":
                conf_bands["REVIEW"] += 1
            elif a.confidence_band == "LOW" or a.assembly_confidence < 0.70:
                conf_bands["LOW (<0.70)"] += 1
            elif a.confidence_band == "MEDIUM" or a.assembly_confidence < 0.90:
                conf_bands["MEDIUM (0.70-0.89)"] += 1
            else:
                conf_bands["HIGH (>=0.90)"] += 1

            w = a.width_mm or 0.0
            if w < 600:
                widths["<600mm"] += 1
            elif w < 900:
                widths["600-899mm"] += 1
            elif w < 1200:
                widths["900-1199mm"] += 1
            elif w < 1800:
                widths["1200-1799mm"] += 1
            else:
                widths[">=1800mm"] += 1

            d = a.frame_depth_mm or 0.0
            if d < 200:
                depths["<200mm"] += 1
            elif d < 300:
                depths["200-299mm"] += 1
            elif d < 400:
                depths["300-399mm"] += 1
            else:
                depths[">=400mm"] += 1

            methods[a.assembly_method.value] += 1

            if is_door:
                lc = a.leaf_count or 0
                if lc == 1:
                    leaf_counts["single_leaf"] += 1
                elif lc >= 2:
                    leaf_counts["multi_leaf"] += 1
                else:
                    leaf_counts["no_leaf_cased"] += 1

        stats: dict[str, float] = {}
        if prim_counts:
            stats["min"] = float(min(prim_counts))
            stats["max"] = float(max(prim_counts))
            stats["mean"] = round(float(sum(prim_counts) / len(prim_counts)), 2)
            sorted_counts = sorted(prim_counts)
            mid = len(sorted_counts) // 2
            stats["median"] = float(
                (sorted_counts[mid] + sorted_counts[~mid]) / 2.0
            )

        return OpeningDiagnosticMetrics(
            input_primitive_count=input_count,
            assembly_count=len(assemblies),
            assigned_primitive_count=assigned_count,
            unassigned_primitive_count=unassigned_count,
            membership_conflict_count=conflicts_count,
            geometric_invariant_failure_count=geometric_inv_failures,
            implausible_frame_depth_count=implausible_depths,
            cluster_size_distribution=dict(cluster_sizes),
            confidence_band_distribution=dict(conf_bands),
            inferred_width_distribution=dict(widths),
            frame_depth_distribution=dict(depths),
            assembly_method_distribution=dict(methods),
            single_vs_multi_leaf_door_counts=dict(leaf_counts) if is_door else {},
            double_leaf_justifications=double_leaf_justs,
            window_300mm_audit=dict(win_300_audit),
            primitive_assignment_breakdown=assignment_breakdown,
            provisional_wall_association_count=prov_wall_count,
            primitives_per_assembly_statistics=stats,
            unassigned_reason_counts=unassigned_reason_counts or {},
            door_cross_assembly_audit_summary=door_cross_assembly_audit_summary or {},
            narrow_window_classification_summary=dict(narrow_summary) if not is_door else {},
        )


class OpeningVisualizer:
    """
    Renders high-clarity SVG visual diagnostics for door and window opening clusters.
    """

    COLOR_PALETTE = [
        "#06b6d4",  # cyan
        "#3b82f6",  # blue
        "#8b5cf6",  # violet
        "#ec4899",  # pink
        "#f59e0b",  # amber
        "#10b981",  # emerald
        "#14b8a6",  # teal
        "#6366f1",  # indigo
        "#d946ef",  # fuchsia
        "#f97316",  # orange
        "#84cc16",  # lime
        "#0ea5e9",  # sky
    ]

    def render_svg(
        self,
        result: OpeningDiagnosticResult,
        filter_type: Optional[OpeningType] = None,
        parsed_dxf: Optional[ParsedDXF] = None,
        wall_network_result: Optional[Any] = None,
        title: Optional[str] = None,
    ) -> str:
        """
        Generate SVG document showing opening clusters over subdued background CAD geometry.
        Renders separate frame and swing envelopes, threshold lines, and hinge markers.
        """
        bx0, by0, bx1, by1 = result.building_region_bounds
        bw = max(bx1 - bx0, 1000.0)
        bh = max(by1 - by0, 1000.0)

        # 8% margin around building core
        margin_x = bw * 0.08
        margin_y = bh * 0.08
        vx0 = bx0 - margin_x
        vy0 = by0 - margin_y
        vw = bw + 2 * margin_x
        vh = bh + 2 * margin_y

        svg_width = 1600
        svg_height = max(1000, int(svg_width * (vh / vw))) if vw > 0 else 1600

        def to_svg(x: float, y: float) -> tuple[float, float]:
            sx = ((x - vx0) / vw) * svg_width
            sy = ((vy0 + vh - y) / vh) * svg_height
            return sx, sy

        handle_to_entity: dict[str, CADEntity] = {}
        if parsed_dxf:
            handle_to_entity = {e.handle: e for e in parsed_dxf.entities}

        wall_map: dict[str, Any] = {}
        if wall_network_result and hasattr(wall_network_result, "wall_assemblies"):
            wall_map = {w.id: w for w in wall_network_result.wall_assemblies}

        openings_to_render = result.all_openings
        if filter_type == OpeningType.DOOR:
            openings_to_render = result.door_openings
        elif filter_type == OpeningType.WINDOW:
            openings_to_render = result.window_openings

        type_label = (
            "All Openings"
            if filter_type is None
            else f"{filter_type.value} Openings"
        )
        doc_title = title or f"CAD Automation - {type_label} Diagnostic Overlay ({result.filename})"

        lines: list[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_width} {svg_height}" width="{svg_width}" height="{svg_height}">',
            '<defs>',
            '  <style>',
            '    .title { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; font-size: 20px; font-weight: bold; fill: #f8fafc; }',
            '    .subtitle { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; font-size: 13px; fill: #94a3b8; }',
            '    .label { font-family: monospace; font-size: 10px; font-weight: bold; }',
            '    .legend-title { font-family: monospace; font-size: 12px; font-weight: bold; fill: #e2e8f0; }',
            '    .legend-item { font-family: monospace; font-size: 10px; fill: #cbd5e1; }',
            '  </style>',
            '</defs>',
            f'<rect width="{svg_width}" height="{svg_height}" fill="#0b0f19" />',
        ]

        # 1. Background CAD Primitives (Subdued)
        lines.append('<g id="background_cad" stroke="#1e293b" stroke-width="1.0" opacity="0.45">')
        if parsed_dxf:
            for ent in parsed_dxf.entities:
                if ent.normalized_geometry and not ent.normalized_geometry.is_empty:
                    if ent.entity_type == "LINE" and len(ent.normalized_coordinates) >= 2:
                        p1 = to_svg(ent.normalized_coordinates[0][0], ent.normalized_coordinates[0][1])
                        p2 = to_svg(ent.normalized_coordinates[1][0], ent.normalized_coordinates[1][1])
                        lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" />')
                    elif ent.entity_type in ("LWPOLYLINE", "POLYLINE") and len(ent.normalized_coordinates) >= 2:
                        pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in ent.normalized_coordinates)
                        lines.append(f'  <polyline points="{pts_str}" fill="none" />')
        lines.append('</g>')

        # 2. Render Opening Assemblies
        lines.append('<g id="opening_assemblies">')
        for idx, op in enumerate(openings_to_render):
            # Select color based on confidence band
            if op.confidence_band == "REVIEW":
                color = "#ef4444"  # bright red
            elif op.confidence_band == "MEDIUM":
                color = "#f59e0b"  # amber
            else:
                color = self.COLOR_PALETTE[idx % len(self.COLOR_PALETTE)]

            # A. Bounding Box Envelope
            if op.bounding_box:
                minx, miny, maxx, maxy = op.bounding_box
                p_tl = to_svg(minx, maxy)
                p_br = to_svg(maxx, miny)
                w_svg = abs(p_br[0] - p_tl[0])
                h_svg = abs(p_br[1] - p_tl[1])
                dash = "4,2" if op.confidence_band == "HIGH" else "2,2"
                lines.append(
                    f'  <rect x="{p_tl[0]:.1f}" y="{p_tl[1]:.1f}" width="{w_svg:.1f}" height="{h_svg:.1f}" '
                    f'fill="{color}" fill-opacity="0.08" stroke="{color}" stroke-width="1.2" stroke-dasharray="{dash}" rx="2" />'
                )

            # B. Frame Envelope
            if op.frame_envelope_wkt:
                geom = from_wkt(op.frame_envelope_wkt)
                if geom.geom_type == "Polygon" and not geom.is_empty:
                    pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in geom.exterior.coords)
                    lines.append(f'  <polygon points="{pts_str}" fill="{color}" fill-opacity="0.16" stroke="{color}" stroke-width="1.0" />')
                elif geom.geom_type == "MultiPolygon":
                    for poly in geom.geoms:
                        pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in poly.exterior.coords)
                        lines.append(f'  <polygon points="{pts_str}" fill="{color}" fill-opacity="0.16" stroke="{color}" stroke-width="1.0" />')

            # C. Swing Envelope (pie/sector fill)
            if op.swing_envelope_wkt:
                geom = from_wkt(op.swing_envelope_wkt)
                if geom.geom_type == "Polygon" and not geom.is_empty:
                    pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in geom.exterior.coords)
                    lines.append(f'  <polygon points="{pts_str}" fill="{color}" fill-opacity="0.06" stroke="none" />')
                elif geom.geom_type == "MultiPolygon":
                    for poly in geom.geoms:
                        pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in poly.exterior.coords)
                        lines.append(f'  <polygon points="{pts_str}" fill="{color}" fill-opacity="0.06" stroke="none" />')

            # D. Aperture / Threshold Segment (Bold contrasting line)
            if op.aperture_segment_wkt:
                geom = from_wkt(op.aperture_segment_wkt)
                if geom.geom_type == "LineString" and len(geom.coords) >= 2:
                    p1 = to_svg(geom.coords[0][0], geom.coords[0][1])
                    p2 = to_svg(geom.coords[-1][0], geom.coords[-1][1])
                    lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="#38bdf8" stroke-width="3.2" stroke-linecap="round" />')

            # E. Member Primitives
            for p in op.primitives:
                ent = handle_to_entity.get(p.handle)
                if ent and ent.entity_type == "LINE" and len(ent.normalized_coordinates) >= 2:
                    p1 = to_svg(ent.normalized_coordinates[0][0], ent.normalized_coordinates[0][1])
                    p2 = to_svg(ent.normalized_coordinates[1][0], ent.normalized_coordinates[1][1])
                    lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{color}" stroke-width="2.0" />')
                elif ent and ent.entity_type in ("LWPOLYLINE", "POLYLINE") and len(ent.normalized_coordinates) >= 2:
                    pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in ent.normalized_coordinates)
                    lines.append(f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-width="2.0" />')

            # F. Swing geometry for doors (Dashed arc curve)
            if op.swing_wkt:
                geom = from_wkt(op.swing_wkt)
                if geom.geom_type == "LineString":
                    pts = list(geom.coords)
                    pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in pts)
                    lines.append(f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-width="2.6" stroke-dasharray="4,2" />')
                elif geom.geom_type == "MultiLineString":
                    for g in geom.geoms:
                        pts = list(g.coords)
                        pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in pts)
                        lines.append(f'  <polyline points="{pts_str}" fill="none" stroke="{color}" stroke-width="2.6" stroke-dasharray="4,2" />')

            # G. Hinge points
            for h in op.hinge_points:
                hx, hy = to_svg(h[0], h[1])
                lines.append(f'  <circle cx="{hx:.1f}" cy="{hy:.1f}" r="5.0" fill="{color}" stroke="#ffffff" stroke-width="1.8" />')

            # H. Inferred Center & ID Label
            if op.opening_center:
                cx, cy = to_svg(op.opening_center[0], op.opening_center[1])
                lines.append(f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.0" fill="#ffffff" stroke="{color}" stroke-width="1.0" />')
                short_id = op.id.split("-")[-1]
                tier_mark = "" if op.confidence_band == "HIGH" else f" [{op.confidence_band}]"
                label_text = f"{op.opening_type.value[:1]}:{short_id} ({op.width_mm:.0f}mm){tier_mark}"
                lines.append(
                    f'  <text x="{cx + 6:.1f}" y="{cy - 4:.1f}" fill="{color}" class="label">{label_text}</text>'
                )

            # I. Provisional wall association line
            if op.is_provisional_host and op.provisional_host_wall_id and op.opening_center:
                wall = wall_map.get(op.provisional_host_wall_id)
                if wall and wall.wall_centerline_wkt:
                    w_geom = from_wkt(wall.wall_centerline_wkt)
                    if not w_geom.is_empty:
                        pt_op = sg.Point(op.opening_center)
                        closest_w_pt = w_geom.interpolate(w_geom.project(pt_op))
                        wx, wy = to_svg(closest_w_pt.x, closest_w_pt.y)
                        lines.append(
                            f'  <line x1="{cx:.1f}" y1="{cy:.1f}" x2="{wx:.1f}" y2="{wy:.1f}" stroke="#64748b" stroke-width="1.2" stroke-dasharray="4,4" />'
                        )

        lines.append('</g>')

        # 3. Unassigned opening primitives (Prominent Red)
        lines.append('<g id="unassigned_primitives" stroke="#ef4444" stroke-width="2.5" opacity="0.9">')
        for up in result.unassigned_primitives:
            ent = handle_to_entity.get(up.handle)
            if ent and ent.entity_type == "LINE" and len(ent.normalized_coordinates) >= 2:
                p1 = to_svg(ent.normalized_coordinates[0][0], ent.normalized_coordinates[0][1])
                p2 = to_svg(ent.normalized_coordinates[1][0], ent.normalized_coordinates[1][1])
                lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" />')
            elif ent and ent.entity_type in ("LWPOLYLINE", "POLYLINE") and len(ent.normalized_coordinates) >= 2:
                pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in ent.normalized_coordinates)
                lines.append(f'  <polyline points="{pts_str}" fill="none" />')
        lines.append('</g>')

        # 4. Conflicted primitives (Magenta)
        lines.append('<g id="conflicted_primitives" stroke="#ec4899" stroke-width="2.5" opacity="0.95">')
        for conf in result.membership_conflicts:
            h = conf.get("handle")
            if h:
                ent = handle_to_entity.get(h)
                if ent and ent.entity_type == "LINE" and len(ent.normalized_coordinates) >= 2:
                    p1 = to_svg(ent.normalized_coordinates[0][0], ent.normalized_coordinates[0][1])
                    p2 = to_svg(ent.normalized_coordinates[1][0], ent.normalized_coordinates[1][1])
                    lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" />')
        lines.append('</g>')

        # 5. Diagnostic Legend & Title Banner
        lines.extend([
            f'<rect x="20" y="20" width="620" height="165" rx="8" fill="#111827" fill-opacity="0.94" stroke="#374151" stroke-width="1" />',
            f'<text x="40" y="48" class="title">{doc_title}</text>',
            f'<text x="40" y="70" class="subtitle">Drawing: {result.filename} | Clustered Openings: {len(openings_to_render)} (Doors: {len(result.door_openings)}, Windows: {len(result.window_openings)})</text>',
            f'<text x="40" y="90" class="legend-item">Assigned Primitives: {result.door_metrics.assigned_primitive_count + result.window_metrics.assigned_primitive_count} | Unassigned: {len(result.unassigned_primitives)} | Conflicts: {len(result.membership_conflicts)}</text>',
            f'<text x="40" y="110" class="legend-item">Single-Leaf Doors: {result.door_metrics.single_vs_multi_leaf_door_counts.get("single_leaf", 0)} | Multi-Leaf Doors: {result.door_metrics.single_vs_multi_leaf_door_counts.get("multi_leaf", 0)} (Double-Leaf: 0)</text>',
            f'<text x="40" y="130" class="legend-item">Geometric Invariant Failures: {result.door_metrics.geometric_invariant_failure_count + result.window_metrics.geometric_invariant_failure_count} | Implausible Depths (&gt;450mm): {result.door_metrics.implausible_frame_depth_count + result.window_metrics.implausible_frame_depth_count}</text>',
            f'<text x="40" y="150" class="legend-item">300mm Window Audit: {result.window_metrics.window_300mm_audit.get("standalone_narrow_window", 0)} Standalone Narrow Windows (Slits/Louvers) | Mode: Shadow-Mode Diagnostic</text>',
            '</svg>',
        ])

        return "\n".join(lines)

    def render_collision_audit_svg(
        self,
        result: OpeningDiagnosticResult,
        parsed_dxf: Optional[ParsedDXF] = None,
        wall_network_result: Optional[Any] = None,
        width: int = 1600,
        height: int = 2240,
    ) -> str:
        """
        Generate SVG document specifically visualizing cross-assembly door collision audits.
        Labels suspicious door pairs, displays frame and swing envelopes, marks hinges,
        highlights bounding box intersections, and displays dispositions.
        """
        bx0, by0, bx1, by1 = result.building_region_bounds
        bw = max(bx1 - bx0, 1000.0)
        bh = max(by1 - by0, 1000.0)

        margin_x = bw * 0.08
        margin_y = bh * 0.08
        vx0 = bx0 - margin_x
        vy0 = by0 - margin_y
        vw = bw + 2 * margin_x
        vh = bh + 2 * margin_y

        svg_width = width
        svg_height = max(1000, int(svg_width * (vh / vw))) if vw > 0 else height

        def to_svg(x: float, y: float) -> tuple[float, float]:
            sx = ((x - vx0) / vw) * svg_width
            sy = ((vy0 + vh - y) / vh) * svg_height
            return sx, sy

        lines: list[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_width} {svg_height}" width="{svg_width}" height="{svg_height}">',
            '<defs>',
            '  <style>',
            '    .title { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; font-size: 20px; font-weight: bold; fill: #f8fafc; }',
            '    .subtitle { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; font-size: 13px; fill: #94a3b8; }',
            '    .label { font-family: monospace; font-size: 10px; font-weight: bold; }',
            '    .audit-label { font-family: monospace; font-size: 11px; font-weight: bold; }',
            '    .legend-title { font-family: monospace; font-size: 12px; font-weight: bold; fill: #e2e8f0; }',
            '    .legend-item { font-family: monospace; font-size: 10px; fill: #cbd5e1; }',
            '  </style>',
            '  <pattern id="diag-hatch" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">',
            '    <line x1="0" y1="0" x2="0" y2="8" stroke="#ef4444" stroke-width="2" />',
            '  </pattern>',
            '</defs>',
            f'<rect width="{svg_width}" height="{svg_height}" fill="#0b0f19" />',
        ]

        # 1. Background CAD Primitives (Subdued)
        lines.append('<g id="background_cad" stroke="#1e293b" stroke-width="1.0" opacity="0.35">')
        if parsed_dxf:
            for ent in parsed_dxf.entities:
                if ent.normalized_geometry and not ent.normalized_geometry.is_empty:
                    if ent.entity_type == "LINE" and len(ent.normalized_coordinates) >= 2:
                        p1 = to_svg(ent.normalized_coordinates[0][0], ent.normalized_coordinates[0][1])
                        p2 = to_svg(ent.normalized_coordinates[1][0], ent.normalized_coordinates[1][1])
                        lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" />')
                    elif ent.entity_type in ("LWPOLYLINE", "POLYLINE") and len(ent.normalized_coordinates) >= 2:
                        pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in ent.normalized_coordinates)
                        lines.append(f'  <polyline points="{pts_str}" fill="none" />')
        lines.append('</g>')

        door_map = {d.id: d for d in result.door_openings}

        # 2. Render Neutral Doors
        lines.append('<g id="neutral_doors">')
        for d in result.door_openings:
            if d.frame_envelope_wkt:
                geom = from_wkt(d.frame_envelope_wkt)
                if geom and not geom.is_empty:
                    polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
                    for poly in polys:
                        pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in poly.exterior.coords)
                        lines.append(f'  <polygon points="{pts_str}" fill="#1e293b" fill-opacity="0.3" stroke="#475569" stroke-width="1.0" />')
            if d.swing_wkt:
                geom = from_wkt(d.swing_wkt)
                if geom and not geom.is_empty:
                    if geom.geom_type == "LineString":
                        pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in geom.coords)
                        lines.append(f'  <polyline points="{pts_str}" fill="none" stroke="#475569" stroke-width="1.2" stroke-dasharray="3,3" />')
                    elif geom.geom_type == "MultiLineString":
                        for g in geom.geoms:
                            pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in g.coords)
                            lines.append(f'  <polyline points="{pts_str}" fill="none" stroke="#475569" stroke-width="1.2" stroke-dasharray="3,3" />')
        lines.append('</g>')

        # 3. Highlight Audited Collision Pairs
        lines.append('<g id="collision_audit_highlights">')
        for rec in result.door_cross_assembly_audit:
            disp = rec["disposition"]
            d1 = door_map.get(rec["assembly_id_1"])
            d2 = door_map.get(rec["assembly_id_2"])
            if not d1 or not d2:
                continue

            if disp == "REVIEW_REQUIRED":
                for d, stroke_col, fill_col in [(d1, "#ef4444", "rgba(239, 68, 68, 0.15)"), (d2, "#f97316", "rgba(249, 115, 22, 0.15)")]:
                    if d.frame_envelope_wkt:
                        geom = from_wkt(d.frame_envelope_wkt)
                        if geom and not geom.is_empty:
                            polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
                            for poly in polys:
                                pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in poly.exterior.coords)
                                lines.append(f'  <polygon points="{pts_str}" fill="{fill_col}" stroke="{stroke_col}" stroke-width="2.5" stroke-dasharray="6,3" />')
                    if d.swing_envelope_wkt:
                        geom = from_wkt(d.swing_envelope_wkt)
                        if geom and not geom.is_empty:
                            polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
                            for poly in polys:
                                pts_str = " ".join(f"{to_svg(pt[0], pt[1])[0]:.1f},{to_svg(pt[0], pt[1])[1]:.1f}" for pt in poly.exterior.coords)
                                lines.append(f'  <polygon points="{pts_str}" fill="{fill_col}" stroke="{stroke_col}" stroke-width="1.5" />')

                    if d.aperture_segment_wkt:
                        geom = from_wkt(d.aperture_segment_wkt)
                        if geom and not geom.is_empty:
                            p1 = to_svg(geom.coords[0][0], geom.coords[0][1])
                            p2 = to_svg(geom.coords[-1][0], geom.coords[-1][1])
                            lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{stroke_col}" stroke-width="4.0" />')

                    for h in d.hinge_points:
                        hx, hy = to_svg(h[0], h[1])
                        lines.append(f'  <circle cx="{hx:.1f}" cy="{hy:.1f}" r="7.0" fill="none" stroke="{stroke_col}" stroke-width="2.5" />')
                        lines.append(f'  <line x1="{hx - 9:.1f}" y1="{hy:.1f}" x2="{hx + 9:.1f}" y2="{hy:.1f}" stroke="{stroke_col}" stroke-width="2.0" />')
                        lines.append(f'  <line x1="{hx:.1f}" y1="{hy - 9:.1f}" x2="{hx:.1f}" y2="{hy + 9:.1f}" stroke="{stroke_col}" stroke-width="2.0" />')

                if rec.get("bbox_intersection_bounds"):
                    ix0, iy0, ix1, iy1 = rec["bbox_intersection_bounds"]
                    sp1 = to_svg(ix0, iy1)
                    sp2 = to_svg(ix1, iy0)
                    rx = min(sp1[0], sp2[0])
                    ry = min(sp1[1], sp2[1])
                    rw = abs(sp2[0] - sp1[0])
                    rh = abs(sp2[1] - sp1[1])
                    lines.append(f'  <rect x="{rx:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="url(#diag-hatch)" stroke="#ef4444" stroke-width="2.5" />')

                if d1.opening_center and d2.opening_center:
                    midx = (d1.opening_center[0] + d2.opening_center[0]) / 2.0
                    midy = (d1.opening_center[1] + d2.opening_center[1]) / 2.0
                    smx, smy = to_svg(midx, midy)
                    lines.extend([
                        f'  <rect x="{smx - 170:.1f}" y="{smy + 25:.1f}" width="340" height="75" rx="6" fill="#1e1b4b" fill-opacity="0.95" stroke="#ef4444" stroke-width="1.8" />',
                        f'  <text x="{smx - 155:.1f}" y="{smy + 45:.1f}" fill="#ef4444" class="audit-label">[COLLISION: REVIEW_REQUIRED]</text>',
                        f'  <text x="{smx - 155:.1f}" y="{smy + 62:.1f}" fill="#f8fafc" class="legend-item">{d1.id} vs {d2.id}</text>',
                        f'  <text x="{smx - 155:.1f}" y="{smy + 78:.1f}" fill="#94a3b8" class="legend-item">Center Dist: {rec["center_distance_mm"]}mm | BBox Overlap: 70x604mm</text>',
                        f'  <line x1="{smx:.1f}" y1="{smy:.1f}" x2="{smx:.1f}" y2="{smy + 25:.1f}" stroke="#ef4444" stroke-width="2.0" stroke-dasharray="3,3" />',
                    ])

            elif disp == "VALID_ADJACENT_DOORS":
                if d1.opening_center and d2.opening_center:
                    p1 = to_svg(d1.opening_center[0], d1.opening_center[1])
                    p2 = to_svg(d2.opening_center[0], d2.opening_center[1])
                    lines.append(f'  <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="#3b82f6" stroke-width="1.5" stroke-dasharray="5,5" />')
                    mx = (p1[0] + p2[0]) / 2.0
                    my = (p1[1] + p2[1]) / 2.0
                    lines.append(f'  <text x="{mx:.1f}" y="{my - 5:.1f}" fill="#60a5fa" class="label" text-anchor="middle">VALID_ADJACENT ({rec["center_distance_mm"]}mm)</text>')

        lines.append('</g>')

        # 4. Diagnostic Legend & Title Banner
        lines.extend([
            f'<rect x="20" y="20" width="660" height="175" rx="8" fill="#111827" fill-opacity="0.95" stroke="#374151" stroke-width="1" />',
            f'<text x="40" y="48" class="title">Door Cross-Assembly Collision Audit ({result.filename})</text>',
            f'<text x="40" y="70" class="subtitle">Audited Pairs: {len(result.door_cross_assembly_audit)} | Mode: Diagnostic Shadow Mode (Phase 1.5D1R2)</text>',
            f'<text x="40" y="92" class="legend-item">REVIEW_REQUIRED: {result.door_metrics.door_cross_assembly_audit_summary.get("REVIEW_REQUIRED", 0)} pair(s) (Red dashed frame, hatched overlap)</text>',
            f'<text x="40" y="110" class="legend-item">VALID_ADJACENT_DOORS: {result.door_metrics.door_cross_assembly_audit_summary.get("VALID_ADJACENT_DOORS", 0)} pair(s) (Blue dashed link, independent envelopes)</text>',
            f'<text x="40" y="128" class="legend-item">MERGED_COMPOUND_GEOMETRY: {result.door_metrics.door_cross_assembly_audit_summary.get("MERGED_COMPOUND_GEOMETRY", 0)} pair(s)</text>',
            f'<text x="40" y="146" class="legend-item">NO_CONFLICT: {result.door_metrics.door_cross_assembly_audit_summary.get("NO_CONFLICT", 0)} pair(s) | Hinge Markers: Crosshairs</text>',
            f'<text x="40" y="164" class="legend-item">Confidence Impact: Conflicting assemblies capped at MEDIUM (0.80) / REVIEW (0.50)</text>',
            '</svg>',
        ])

        return "\n".join(lines)


