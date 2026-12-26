from __future__ import annotations

"""Shadow-Mode Wall-Network Reconstruction (Phase 1.5C2).

Constructs a diagnostic wall network and WallAssembly objects using unambiguous
HIGH candidate seeds and corroborated topological extension, without modifying
the original DXF, semantic classifications, validators, or scoring.
"""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
import math
import os
from typing import Any, Optional, Sequence, TYPE_CHECKING

import shapely.geometry as sg
from shapely.strtree import STRtree

from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyContext,
    AssemblyMethod,
    DuplicatePrimitiveMembershipError,
    PrimitiveProvenance,
    WallAssembly,
    generate_deterministic_object_id,
)
from cad_automation.assembly.wall_candidate import (
    RecurringOffsetCluster,
    WallCandidate,
    WallCandidateDiagnosticResult,
    WallCandidateDiscovery,
)
from cad_automation.models.geometry import CADEntity

if TYPE_CHECKING:
    from cad_automation.parser.dxf_parser import ParsedDXF


class WallNodeType(str, Enum):
    """Classification of topological wall nodes."""
    CORNER = "CORNER"                      # 2 wall centerlines meeting at ~90 deg
    T_JUNCTION = "T_JUNCTION"              # 1 wall terminating against another wall
    CROSSING = "CROSSING"                  # 4-way intersection (connectivity verified)
    ENDPOINT = "ENDPOINT"                  # Wall termination / dead end
    OPENING_GAP = "OPENING_GAP"            # Endpoint facing an inferred architectural opening gap
    UNRESOLVED_JUNCTION = "UNRESOLVED_JUNCTION"  # Endpoint near candidate geometry or approaching wall with geometric ambiguity


def format_thickness_key(thickness_mm: float, clusters: Optional[Sequence[Any]] = None) -> str:
    """Format wall thickness key preserving calibrated and fractional band identities without nearest-5 distortion."""
    if clusters:
        for cl in clusters:
            target = getattr(cl, "target_thickness_mm", None) or getattr(cl, "thickness_mm", None)
            if target is not None and abs(thickness_mm - target) <= 15.0:
                return f"{target:.1f}mm"
    rounded_2_5 = round(thickness_mm / 2.5) * 2.5
    if abs(thickness_mm - rounded_2_5) <= 1.0:
        return f"{rounded_2_5:.1f}mm"
    return f"{round(thickness_mm, 1):.1f}mm"


@dataclass
class WallTopologyNode:
    """A topological junction or termination point in the wall centerline network."""
    id: str
    node_type: WallNodeType
    point: tuple[float, float]
    connected_assembly_ids: list[str]
    degree: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "node_type": self.node_type.value,
            "point": [round(self.point[0], 1), round(self.point[1], 1)],
            "connected_assembly_ids": sorted(self.connected_assembly_ids),
            "degree": self.degree,
            "metadata": self.metadata,
        }


@dataclass
class ProvisionalOpeningGap:
    """A gap between wall segments consistent with a door or window opening."""
    id: str
    wall_assembly_ids: list[str]
    start_point: tuple[float, float]
    end_point: tuple[float, float]
    gap_width_mm: float
    centerline_coords: list[tuple[float, float]]
    nearby_opening_primitive_handles: list[str] = field(default_factory=list)
    gap_direction: tuple[float, float] = (0.0, 0.0)
    supporting_wall_orientation_deg: float = 0.0
    wall_endpoints: dict[str, tuple[float, float]] = field(default_factory=dict)
    is_geometrically_consistent: bool = True
    consistency_error_mm: float = 0.0
    confidence: float = 0.85

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "wall_assembly_ids": sorted(self.wall_assembly_ids),
            "start_point": [round(self.start_point[0], 2), round(self.start_point[1], 2)],
            "end_point": [round(self.end_point[0], 2), round(self.end_point[1], 2)],
            "gap_width_mm": round(self.gap_width_mm, 2),
            "centerline_coords": [[round(c[0], 2), round(c[1], 2)] for c in self.centerline_coords],
            "gap_direction": [round(self.gap_direction[0], 4), round(self.gap_direction[1], 4)],
            "supporting_wall_orientation_deg": round(self.supporting_wall_orientation_deg, 2),
            "wall_endpoints": {k: [round(p[0], 2), round(p[1], 2)] for k, p in self.wall_endpoints.items()},
            "is_geometrically_consistent": self.is_geometrically_consistent,
            "consistency_error_mm": round(self.consistency_error_mm, 4),
            "nearby_opening_primitive_handles": self.nearby_opening_primitive_handles,
            "confidence": round(self.confidence, 3),
        }


@dataclass
class AcceptedExtensionRecord:
    """Audit record explaining why a non-HIGH candidate was corroborated into the network."""
    candidate_id: str
    original_confidence_band: str
    supporting_seed_ids: list[str]
    topology_evidence: str
    thickness_agreement_mm: float
    competing_candidates_rejected: list[str]
    acceptance_confidence: float
    acceptance_rationale: str
    thickness_relationship: str = "SAME_THICKNESS_BAND"
    supporting_thickness_mm: float = 0.0
    candidate_thickness_mm: float = 0.0
    within_same_band: bool = True
    cross_thickness_junction_evidence: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        d = {
            "candidate_id": self.candidate_id,
            "original_confidence_band": self.original_confidence_band,
            "supporting_seed_ids": sorted(self.supporting_seed_ids),
            "topology_evidence": self.topology_evidence,
            "thickness_agreement_mm": round(self.thickness_agreement_mm, 1),
            "thickness_relationship": self.thickness_relationship,
            "supporting_thickness_mm": round(self.supporting_thickness_mm, 1),
            "candidate_thickness_mm": round(self.candidate_thickness_mm, 1),
            "within_same_band": self.within_same_band,
            "competing_candidates_rejected": self.competing_candidates_rejected,
            "acceptance_confidence": round(self.acceptance_confidence, 3),
            "acceptance_rationale": self.acceptance_rationale,
        }
        if self.cross_thickness_junction_evidence is not None:
            d["cross_thickness_junction_evidence"] = self.cross_thickness_junction_evidence
        return d


@dataclass
class DemotedCandidateRecord:
    """Audit record documenting demotion of an ambiguous or weak candidate to review status."""
    candidate_id: str
    original_confidence_band: str
    length_mm: float
    thickness_mm: float
    demotion_reason: str
    supporting_assembly_id: Optional[str] = None
    disposition: str = "REVIEW_REQUIRED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "original_confidence_band": self.original_confidence_band,
            "length_mm": round(self.length_mm, 1),
            "thickness_mm": round(self.thickness_mm, 1),
            "demotion_reason": self.demotion_reason,
            "supporting_assembly_id": self.supporting_assembly_id,
            "disposition": self.disposition,
        }


@dataclass
class LongGapDecisionRecord:
    """Audit record documenting evaluation of a collinear candidate across a distance."""
    candidate_id: str
    target_assembly_id: str
    gap_distance_mm: float
    decision: str  # "ACCEPTED_LOCAL_CONTINUATION", "REJECTED_LARGE_GAP"
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "target_assembly_id": self.target_assembly_id,
            "gap_distance_mm": round(self.gap_distance_mm, 1),
            "decision": self.decision,
            "rationale": self.rationale,
        }


@dataclass
class WallNetworkResult:
    """Complete diagnostic result of shadow-mode wall-network reconstruction."""
    filename: str
    wall_assemblies: list[WallAssembly]
    nodes: list[WallTopologyNode]
    provisional_opening_gaps: list[ProvisionalOpeningGap]
    accepted_ambiguous_extensions: list[AcceptedExtensionRecord]
    long_gap_decisions: list[LongGapDecisionRecord]
    opening_gap_consistency_audit: dict[str, Any]
    coverage_diagnostics: dict[str, Any]
    connected_components: list[list[str]]
    metrics: dict[str, Any]
    building_region_bounds: tuple[float, float, float, float]
    demoted_candidates: list[DemotedCandidateRecord] = field(default_factory=list)
    topology_warnings: list[str] = field(default_factory=list)
    calibration_provenance: Optional[dict[str, Any]] = None

    def to_dict(self) -> dict[str, Any]:
        d = {
            "filename": self.filename,
            "metrics": self.metrics,
            "coverage_diagnostics": self.coverage_diagnostics,
            "opening_gap_consistency_audit": self.opening_gap_consistency_audit,
            "building_region_bounds": [round(b, 1) for b in self.building_region_bounds],
            "wall_assemblies": [wa.model_dump() for wa in self.wall_assemblies],
            "nodes": [n.to_dict() for n in self.nodes],
            "provisional_opening_gaps": [g.to_dict() for g in self.provisional_opening_gaps],
            "accepted_ambiguous_extensions": [e.to_dict() for e in self.accepted_ambiguous_extensions],
            "long_gap_decisions": [d.to_dict() for d in self.long_gap_decisions],
            "demoted_candidates": [dc.to_dict() for dc in self.demoted_candidates],
            "connected_components": self.connected_components,
            "topology_warnings": self.topology_warnings,
        }
        if self.calibration_provenance is not None:
            d["calibration_provenance"] = self.calibration_provenance
        return d


class WallNetworkReconstructor:
    """
    Reconstructs an architectural wall network from candidate seeds using
    topology continuity, collinear merging, and opening gap preservation.
    """

    def __init__(
        self,
        collinear_angle_tol_deg: float = 3.5,
        collinear_lateral_tol_mm: float = 25.0,
        collinear_merge_gap_tol_mm: float = 120.0,
        collinear_extension_max_gap_mm: float = 350.0,
        junction_snap_tol_mm: float = 250.0,
        thickness_tol_mm: float = 30.0,
        opening_gap_min_width_mm: float = 500.0,
        opening_gap_max_width_mm: float = 2800.0,
        geometric_tolerance_mm: float = 1.0,
        calibration: Optional[Any] = None,
    ):
        self.collinear_angle_tol_deg = collinear_angle_tol_deg
        self.collinear_lateral_tol_mm = collinear_lateral_tol_mm
        self.collinear_merge_gap_tol_mm = collinear_merge_gap_tol_mm
        self.collinear_extension_max_gap_mm = collinear_extension_max_gap_mm
        self.junction_snap_tol_mm = junction_snap_tol_mm
        self.thickness_tol_mm = thickness_tol_mm
        self.opening_gap_min_width_mm = opening_gap_min_width_mm
        self.opening_gap_max_width_mm = opening_gap_max_width_mm
        self.geometric_tolerance_mm = geometric_tolerance_mm
        self.calibration = calibration
        self.default_wall_thickness_mm = (
            calibration.default_wall_thickness_mm
            if (calibration and getattr(calibration, "is_thickness_resolved", False))
            else None
        )

    def reconstruct(
        self,
        parsed_dxf: ParsedDXF,
        candidate_result: Optional[WallCandidateDiagnosticResult] = None,
    ) -> WallNetworkResult:
        """Execute shadow-mode wall network reconstruction."""
        # 1. Obtain candidates if not passed
        if candidate_result is None:
            discovery = WallCandidateDiscovery()
            candidate_result = discovery.discover(parsed_dxf)

        all_candidates = candidate_result.candidates
        entity_map: dict[str, CADEntity] = {e.handle: e for e in parsed_dxf.entities}

        # 2. Extract Seeds (unambiguous HIGH candidates)
        high_seeds = [
            c for c in all_candidates
            if c.confidence_band == "HIGH" and c.is_unambiguous
        ]

        context = AssemblyContext()
        assigned_primitives: set[str] = set()
        assemblies_by_id: dict[str, WallAssembly] = {}
        rejected_candidate_ids: set[str] = set()

        # Track candidate provenance
        selected_candidates_by_band: dict[str, int] = defaultdict(int)

        for seed in high_seeds:
            if any(h in assigned_primitives for h in seed.primitive_handles):
                rejected_candidate_ids.add(seed.id)
                continue

            prims = [
                PrimitiveProvenance.from_cad_entity(entity_map[h])
                for h in seed.primitive_handles
                if h in entity_map
            ]
            if not prims:
                continue

            obj_id = generate_deterministic_object_id(
                ArchitecturalObjectType.WALL,
                seed.primitive_handles,
                AssemblyMethod.GEOMETRIC_INFERENCE,
                prefix="WALL",
            )

            cl_geom = sg.LineString(seed.centerline_coords)
            f1_geom = sg.LineString(seed.face1_coords)
            f2_geom = sg.LineString(seed.face2_coords)

            assembly = WallAssembly(
                id=obj_id,
                object_type=ArchitecturalObjectType.WALL,
                primitives=prims,
                source_layers=list(seed.source_layers),
                source_dxf_types=list(seed.source_dxf_types),
                assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
                classification_confidence=seed.confidence,
                bounding_box=cl_geom.buffer(seed.thickness_mm / 2.0).bounds,
                geometry_wkt=cl_geom.wkt,
                wall_centerline_wkt=cl_geom.wkt,
                wall_faces_wkt=[f1_geom.wkt, f2_geom.wkt],
                thickness_mm=seed.thickness_mm,
                length_mm=seed.length_mm,
                is_exterior=None,
                metadata={
                    "is_seed": True,
                    "contributing_candidate_ids": [seed.id],
                    "original_confidence_band": "HIGH",
                    "centerline_coords": seed.centerline_coords,
                    "thickness_mm": seed.thickness_mm,
                },
                diagnostics=[f"Network seed from unambiguous HIGH candidate {seed.id}"],
            )

            context.add_object(assembly, reject_duplicates=True)
            for h in seed.primitive_handles:
                assigned_primitives.add(h)
            assemblies_by_id[assembly.id] = assembly
            selected_candidates_by_band["HIGH"] += 1

        # 3. Seed-and-Grow: Extend network with corroborated MEDIUM & HIGH_AMBIGUOUS candidates
        accepted_extensions: list[AcceptedExtensionRecord] = []
        demoted_candidates: list[DemotedCandidateRecord] = []
        demoted_candidate_ids: set[str] = set()
        long_gap_decisions: list[LongGapDecisionRecord] = []
        recorded_decision_keys: set[tuple[str, str]] = set()

        growth_pool = [
            c for c in all_candidates
            if c.confidence_band in ("HIGH_AMBIGUOUS", "MEDIUM")
            and not c.is_transverse_or_end_cap
        ]
        growth_pool.sort(key=lambda c: (-c.confidence, -c.length_mm))

        made_progress = True
        while made_progress:
            made_progress = False
            for cand in growth_pool:
                if cand.id in [e.candidate_id for e in accepted_extensions] or cand.id in demoted_candidate_ids:
                    continue
                if any(h in assigned_primitives for h in cand.primitive_handles):
                    rejected_candidate_ids.add(cand.id)
                    continue

                corroborated, evidence_desc, supporting_id = self._test_candidate_continuity(
                    cand, list(assemblies_by_id.values()), long_gap_decisions, recorded_decision_keys
                )

                if corroborated and supporting_id:
                    supp_assembly = assemblies_by_id[supporting_id]
                    thick_diff = abs(cand.thickness_mm - supp_assembly.thickness_mm)
                    is_same_band = thick_diff <= self.thickness_tol_mm

                    # Conservative acceptance rule for cross-thickness junctions:
                    # If candidate is short (length <= 2.5 * thickness or length < 350mm),
                    # require corroboration on BOTH ends or two-sided face contact.
                    if not is_same_band and (cand.length_mm <= 2.5 * cand.thickness_mm or cand.length_mm < 350.0):
                        has_both_ends_support = self._test_both_ends_cross_thickness_support(
                            cand, supporting_id, list(assemblies_by_id.values())
                        )
                        if not has_both_ends_support:
                            demoted_record = DemotedCandidateRecord(
                                candidate_id=cand.id,
                                original_confidence_band=cand.confidence_band,
                                length_mm=cand.length_mm,
                                thickness_mm=cand.thickness_mm,
                                demotion_reason=(
                                    f"Short cross-thickness candidate (length={round(cand.length_mm, 1)}mm <= "
                                    f"2.5*t={round(2.5 * cand.thickness_mm, 1)}mm) lacks opposite-end corroboration "
                                    f"or two-sided contact with supporting assembly {supp_assembly.id}; demoted to REVIEW_REQUIRED"
                                ),
                                supporting_assembly_id=supp_assembly.id,
                                disposition="REVIEW_REQUIRED",
                            )
                            demoted_candidates.append(demoted_record)
                            demoted_candidate_ids.add(cand.id)
                            continue

                    rel_type = "SAME_THICKNESS_BAND" if is_same_band else "CROSS_THICKNESS_JUNCTION"
                    if is_same_band:
                        rationale = (
                            f"Corroborated by {evidence_desc} with assembly {supp_assembly.id} "
                            f"(thickness match: {round(cand.thickness_mm, 1)}mm vs {round(supp_assembly.thickness_mm, 1)}mm)"
                        )
                        cross_evidence = None
                    else:
                        rationale = (
                            f"Corroborated by {evidence_desc} with assembly {supp_assembly.id} "
                            f"(cross-thickness junction: {round(cand.thickness_mm, 1)}mm partition/wall meeting "
                            f"{round(supp_assembly.thickness_mm, 1)}mm assembly)"
                        )
                        cross_evidence = (
                            f"Cross-thickness junction: {round(cand.thickness_mm, 1)}mm candidate meeting "
                            f"{round(supp_assembly.thickness_mm, 1)}mm wall via {evidence_desc}"
                        )

                    record = AcceptedExtensionRecord(
                        candidate_id=cand.id,
                        original_confidence_band=cand.confidence_band,
                        supporting_seed_ids=[supp_assembly.id],
                        topology_evidence=evidence_desc,
                        thickness_agreement_mm=thick_diff,
                        competing_candidates_rejected=cand.competing_candidate_ids,
                        acceptance_confidence=round(cand.confidence, 3),
                        acceptance_rationale=rationale,
                        thickness_relationship=rel_type,
                        supporting_thickness_mm=supp_assembly.thickness_mm or 0.0,
                        candidate_thickness_mm=cand.thickness_mm,
                        within_same_band=is_same_band,
                        cross_thickness_junction_evidence=cross_evidence,
                    )
                    accepted_extensions.append(record)

                    prims = [
                        PrimitiveProvenance.from_cad_entity(entity_map[h])
                        for h in cand.primitive_handles
                        if h in entity_map
                    ]
                    obj_id = generate_deterministic_object_id(
                        ArchitecturalObjectType.WALL,
                        cand.primitive_handles,
                        AssemblyMethod.GEOMETRIC_INFERENCE,
                        prefix="WALL",
                    )

                    cl_geom = sg.LineString(cand.centerline_coords)
                    f1_geom = sg.LineString(cand.face1_coords)
                    f2_geom = sg.LineString(cand.face2_coords)

                    new_assembly = WallAssembly(
                        id=obj_id,
                        object_type=ArchitecturalObjectType.WALL,
                        primitives=prims,
                        source_layers=list(cand.source_layers),
                        source_dxf_types=list(cand.source_dxf_types),
                        assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
                        classification_confidence=cand.confidence,
                        bounding_box=cl_geom.buffer(cand.thickness_mm / 2.0).bounds,
                        geometry_wkt=cl_geom.wkt,
                        wall_centerline_wkt=cl_geom.wkt,
                        wall_faces_wkt=[f1_geom.wkt, f2_geom.wkt],
                        thickness_mm=cand.thickness_mm,
                        length_mm=cand.length_mm,
                        is_exterior=None,
                        metadata={
                            "is_seed": False,
                            "contributing_candidate_ids": [cand.id],
                            "original_confidence_band": cand.confidence_band,
                            "centerline_coords": cand.centerline_coords,
                            "thickness_mm": cand.thickness_mm,
                        },
                        diagnostics=[record.acceptance_rationale],
                    )

                    context.add_object(new_assembly, reject_duplicates=True)
                    for h in cand.primitive_handles:
                        assigned_primitives.add(h)
                    assemblies_by_id[new_assembly.id] = new_assembly
                    selected_candidates_by_band[cand.confidence_band] += 1
                    made_progress = True
                    break

        # 4. Collinear Merging & Provisional Opening Gaps
        merged_assemblies, opening_gaps, gap_audit = self._merge_and_extract_gaps(
            list(assemblies_by_id.values()), parsed_dxf.entities
        )

        # 5. Build Centerline Topology Graph
        nodes, components, warnings = self._build_topology_graph(
            merged_assemblies, opening_gaps, all_candidates, assigned_primitives
        )

        # 6. Compute Coverage Diagnostics
        coverage_diagnostics = self._compute_coverage_diagnostics(
            merged_assemblies, all_candidates, components, nodes, assigned_primitives, candidate_result.building_region_bounds
        )

        # 7. Compute Network Metrics
        total_length = sum(w.length_mm for w in merged_assemblies if w.length_mm is not None)
        thick_dist: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "total_length_mm": 0.0})
        clusters = getattr(candidate_result, "recurring_offset_clusters", None) if candidate_result else None
        for w in merged_assemblies:
            if w.thickness_mm is not None:
                key = format_thickness_key(w.thickness_mm, clusters)
                thick_dist[key]["count"] += 1
                thick_dist[key]["total_length_mm"] = round(thick_dist[key]["total_length_mm"] + (w.length_mm or 0.0), 1)

        node_counts = Counter(n.node_type.value for n in nodes)

        unassigned_high = sum(
            1 for c in all_candidates
            if c.confidence_band == "HIGH" and not any(h in assigned_primitives for h in c.primitive_handles)
        )
        unassigned_high_ambig = sum(
            1 for c in all_candidates
            if c.confidence_band == "HIGH_AMBIGUOUS" and not any(h in assigned_primitives for h in c.primitive_handles)
        )
        unassigned_med = sum(
            1 for c in all_candidates
            if c.confidence_band == "MEDIUM" and not any(h in assigned_primitives for h in c.primitive_handles)
        )

        all_competitor_ids = set()
        for ext in accepted_extensions:
            all_competitor_ids.update(ext.competing_candidates_rejected)

        metrics = {
            "wall_assembly_count": len(merged_assemblies),
            "selected_candidate_count_by_confidence_band": dict(selected_candidates_by_band),
            "total_primitives_used": len(assigned_primitives),
            "rejected_conflict_count": len(rejected_candidate_ids),
            "candidates_actually_rejected_by_selection": sorted(list(rejected_candidate_ids)),
            "competitor_ids_referenced_by_accepted": sorted(list(all_competitor_ids)),
            "competitor_ids_referenced_count": len(all_competitor_ids),
            "total_wall_centerline_length_mm": round(total_length, 1),
            "thickness_distribution": dict(thick_dist),
            "node_counts_by_type": dict(node_counts),
            "connected_component_count": len(components),
            "provisional_opening_gap_count": len(opening_gaps),
            "long_gap_decisions_count": len(long_gap_decisions),
            "demoted_candidates_count": len(demoted_candidates),
            "unassigned_candidates_by_band": {
                "HIGH": unassigned_high,
                "HIGH_AMBIGUOUS": unassigned_high_ambig,
                "MEDIUM": unassigned_med,
            },
            "network_coverage_diagnostics": {
                "seed_count": len(high_seeds),
                "corroborated_extension_count": len(accepted_extensions),
                "merge_reduction_count": len(assemblies_by_id) - len(merged_assemblies),
                "demoted_count": len(demoted_candidates),
            },
        }

        calib_prov = self.calibration.to_provenance_dict() if (self.calibration and hasattr(self.calibration, "to_provenance_dict")) else None

        return WallNetworkResult(
            filename=parsed_dxf.filename,
            wall_assemblies=merged_assemblies,
            nodes=nodes,
            provisional_opening_gaps=opening_gaps,
            accepted_ambiguous_extensions=accepted_extensions,
            long_gap_decisions=long_gap_decisions,
            opening_gap_consistency_audit=gap_audit,
            coverage_diagnostics=coverage_diagnostics,
            connected_components=components,
            metrics=metrics,
            building_region_bounds=candidate_result.building_region_bounds,
            demoted_candidates=demoted_candidates,
            topology_warnings=warnings,
            calibration_provenance=calib_prov,
        )

    def _test_candidate_continuity(
        self,
        cand: WallCandidate,
        existing_assemblies: list[WallAssembly],
        long_gap_decisions: list[LongGapDecisionRecord],
        recorded_decision_keys: set[tuple[str, str]],
    ) -> tuple[bool, str, Optional[str]]:
        """Test if a candidate has strong collinear or junction continuity with an existing assembly."""
        cp1, cp2 = cand.centerline_coords[0], cand.centerline_coords[1]
        c_dx, c_dy = cp2[0] - cp1[0], cp2[1] - cp1[1]
        c_len = math.hypot(c_dx, c_dy)
        if c_len < 1.0:
            return False, "", None
        c_ang = math.degrees(math.atan2(c_dy, c_dx)) % 180.0

        for asm in existing_assemblies:
            coords = asm.metadata.get("centerline_coords")
            if not coords or len(coords) < 2:
                continue
            ap1, ap2 = coords[0], coords[1]
            a_dx, a_dy = ap2[0] - ap1[0], ap2[1] - ap1[1]
            a_len = math.hypot(a_dx, a_dy)
            if a_len < 1.0:
                continue
            a_ang = math.degrees(math.atan2(a_dy, a_dx)) % 180.0

            asm_thick = asm.thickness_mm or self.default_wall_thickness_mm or cand.thickness_mm
            ang_diff = abs(c_ang - a_ang) % 180.0
            ang_diff = min(ang_diff, 180.0 - ang_diff)

            # 1. Test Collinear Extension (requires thickness agreement)
            if abs(cand.thickness_mm - asm_thick) <= self.thickness_tol_mm:
                if ang_diff <= self.collinear_angle_tol_deg:
                    u_ax, u_ay = a_dx / a_len, a_dy / a_len
                    dist_p1 = abs(-u_ay * (cp1[0] - ap1[0]) + u_ax * (cp1[1] - ap1[1]))
                    dist_p2 = abs(-u_ay * (cp2[0] - ap1[0]) + u_ax * (cp2[1] - ap1[1]))
                    if max(dist_p1, dist_p2) <= self.collinear_lateral_tol_mm:
                        t_c1 = (cp1[0] - ap1[0]) * u_ax + (cp1[1] - ap1[1]) * u_ay
                        t_c2 = (cp2[0] - ap1[0]) * u_ax + (cp2[1] - ap1[1]) * u_ay
                        min_c, max_c = min(t_c1, t_c2), max(t_c1, t_c2)

                        if min_c > a_len:
                            gap = min_c - a_len
                        elif max_c < 0.0:
                            gap = -max_c
                        else:
                            gap = 0.0

                        decision_key = (cand.id, asm.id)
                        if gap <= self.collinear_merge_gap_tol_mm:
                            return True, f"Collinear continuation (gap={round(gap, 1)}mm, angle_diff={round(ang_diff, 1)}deg)", asm.id
                        elif gap <= self.collinear_extension_max_gap_mm:
                            if decision_key not in recorded_decision_keys:
                                recorded_decision_keys.add(decision_key)
                                long_gap_decisions.append(
                                    LongGapDecisionRecord(
                                        candidate_id=cand.id,
                                        target_assembly_id=asm.id,
                                        gap_distance_mm=gap,
                                        decision="ACCEPTED_LOCAL_CONTINUATION",
                                        rationale=(
                                            f"Local collinear continuation across gap of {round(gap, 1)}mm "
                                            f"<= collinear_extension_max_gap_mm ({self.collinear_extension_max_gap_mm}mm)"
                                        ),
                                    )
                                )
                            return True, f"Local collinear continuation (gap={round(gap, 1)}mm, angle_diff={round(ang_diff, 1)}deg)", asm.id
                        else:
                            if decision_key not in recorded_decision_keys:
                                recorded_decision_keys.add(decision_key)
                                long_gap_decisions.append(
                                    LongGapDecisionRecord(
                                        candidate_id=cand.id,
                                        target_assembly_id=asm.id,
                                        gap_distance_mm=gap,
                                        decision="REJECTED_LARGE_GAP",
                                        rationale=(
                                            f"Gap of {round(gap, 1)}mm exceeds collinear_extension_max_gap_mm "
                                            f"({self.collinear_extension_max_gap_mm}mm); multi-metre extensions rejected"
                                        ),
                                    )
                                )

            # 2. Test L-corner or T-junction
            snap_dist = max(self.junction_snap_tol_mm, max(cand.thickness_mm, asm_thick) * 1.1)
            for ep_c in [cp1, cp2]:
                d_ep1 = math.hypot(ep_c[0] - ap1[0], ep_c[1] - ap1[1])
                d_ep2 = math.hypot(ep_c[0] - ap2[0], ep_c[1] - ap2[1])
                if min(d_ep1, d_ep2) <= snap_dist:
                    if 50.0 <= ang_diff <= 130.0:
                        return True, f"Corner junction (dist={round(min(d_ep1, d_ep2), 1)}mm, angle={round(ang_diff, 1)}deg)", asm.id

                t_proj = (ep_c[0] - ap1[0]) * (a_dx / a_len) + (ep_c[1] - ap1[1]) * (a_dy / a_len)
                if 20.0 < t_proj < a_len - 20.0:
                    d_perp = abs(-(a_dy / a_len) * (ep_c[0] - ap1[0]) + (a_dx / a_len) * (ep_c[1] - ap1[1]))
                    if d_perp <= snap_dist:
                        if 50.0 <= ang_diff <= 130.0:
                            return True, f"T-junction (dist={round(d_perp, 1)}mm, angle={round(ang_diff, 1)}deg)", asm.id

        return False, "", None

    def _test_both_ends_cross_thickness_support(
        self,
        cand: WallCandidate,
        primary_supp_id: str,
        existing_assemblies: list[WallAssembly],
    ) -> bool:
        """
        Check if a short cross-thickness candidate has corroboration on both ends
        or two-sided face contact, preventing floating stubs.
        """
        cp1, cp2 = cand.centerline_coords[0], cand.centerline_coords[1]
        c_dx, c_dy = cp2[0] - cp1[0], cp2[1] - cp1[1]
        c_len = math.hypot(c_dx, c_dy)
        if c_len < 1.0:
            return False

        # Determine which endpoint is connected to primary_supp_id
        prim_asm = next((a for a in existing_assemblies if a.id == primary_supp_id), None)
        if prim_asm is None:
            return False

        p_coords = prim_asm.metadata.get("centerline_coords", [])
        if len(p_coords) < 2:
            return False

        prim_line = sg.LineString(p_coords)
        d_p1 = prim_line.distance(sg.Point(cp1))
        d_p2 = prim_line.distance(sg.Point(cp2))

        prim_thick = prim_asm.thickness_mm or self.default_wall_thickness_mm or cand.thickness_mm
        snap_tol = max(self.junction_snap_tol_mm, max(cand.thickness_mm, prim_thick) * 1.1)
        if d_p1 <= snap_tol and d_p2 > snap_tol:
            other_ep = cp2
        elif d_p2 <= snap_tol and d_p1 > snap_tol:
            other_ep = cp1
        else:
            # Both ends are within snap tolerance of the SAME assembly
            # (e.g. stub entirely localized at one corner/cap of the assembly)
            return False

        other_pt = sg.Point(other_ep)
        # Check if other_ep meets any OTHER assembly within snap tolerance
        for asm in existing_assemblies:
            if asm.id == primary_supp_id:
                continue
            coords = asm.metadata.get("centerline_coords", [])
            if len(coords) < 2:
                continue
            line = sg.LineString(coords)
            asm_thick = asm.thickness_mm or self.default_wall_thickness_mm or cand.thickness_mm
            asm_snap = max(self.junction_snap_tol_mm, max(cand.thickness_mm, asm_thick) * 1.1)
            if line.distance(other_pt) <= asm_snap:
                return True

        return False

    def _merge_and_extract_gaps(
        self,
        assemblies: list[WallAssembly],
        all_entities: list[CADEntity],
    ) -> tuple[list[WallAssembly], list[ProvisionalOpeningGap], dict[str, Any]]:
        """
        Merge adjacent collinear segments with small gaps (<= 120mm) without openings,
        and extract provisional opening gaps where door/window geometry interrupts walls.
        Guarantees exact geometric equality: abs(distance(start, end) - gap_width) <= geometric_tolerance.
        """
        opening_geoms: list[tuple[str, sg.base.BaseGeometry]] = [
            (e.handle, e.normalized_geometry)
            for e in all_entities
            if e.normalized_geometry is not None
            and any(k in e.original_layer.upper() for k in ("DOOR", "WIND"))
        ]

        active = list(assemblies)

        # Step 1: Iteratively merge adjacent collinear segments with gap <= collinear_merge_gap_tol_mm
        # provided NO opening primitives exist in the gap corridor.
        merged = True
        while merged:
            merged = False
            for i in range(len(active)):
                for j in range(i + 1, len(active)):
                    w1 = active[i]
                    w2 = active[j]

                    c1 = w1.metadata.get("centerline_coords")
                    c2 = w2.metadata.get("centerline_coords")
                    if not c1 or not c2:
                        continue

                    t1 = w1.thickness_mm or self.default_wall_thickness_mm
                    t2 = w2.thickness_mm or self.default_wall_thickness_mm
                    if t1 is None or t2 is None or abs(t1 - t2) > 15.0:
                        continue

                    p1, p2 = c1[0], c1[1]
                    q1, q2 = c2[0], c2[1]
                    dx1, dy1 = p2[0] - p1[0], p2[1] - p1[1]
                    dx2, dy2 = q2[0] - q1[0], q2[1] - q1[1]
                    l1 = math.hypot(dx1, dy1)
                    l2 = math.hypot(dx2, dy2)
                    if l1 < 1.0 or l2 < 1.0:
                        continue

                    ang1 = math.degrees(math.atan2(dy1, dx1)) % 180.0
                    ang2 = math.degrees(math.atan2(dy2, dx2)) % 180.0
                    ang_diff = abs(ang1 - ang2) % 180.0
                    ang_diff = min(ang_diff, 180.0 - ang_diff)
                    if ang_diff > self.collinear_angle_tol_deg:
                        continue

                    u1x, u1y = dx1 / l1, dy1 / l1
                    d_q1 = abs(-u1y * (q1[0] - p1[0]) + u1x * (q1[1] - p1[1]))
                    d_q2 = abs(-u1y * (q2[0] - p1[0]) + u1x * (q2[1] - p1[1]))
                    if max(d_q1, d_q2) > self.collinear_lateral_tol_mm:
                        continue

                    t_q1 = (q1[0] - p1[0]) * u1x + (q1[1] - p1[1]) * u1y
                    t_q2 = (q2[0] - p1[0]) * u1x + (q2[1] - p1[1]) * u1y
                    min_q, max_q = min(t_q1, t_q2), max(t_q1, t_q2)

                    if min_q > l1:
                        gap_len = min_q - l1
                        t_start = l1
                        t_end = min_q
                    elif max_q < 0.0:
                        gap_len = -max_q
                        t_start = max_q
                        t_end = 0.0
                    else:
                        gap_len = 0.0
                        t_start = 0.0
                        t_end = 0.0

                    # Only merge small gaps without openings
                    if gap_len <= self.collinear_merge_gap_tol_mm:
                        has_openings = False
                        if gap_len > 1.0:
                            g_start = (p1[0] + t_start * u1x, p1[1] + t_start * u1y)
                            g_end = (p1[0] + t_end * u1x, p1[1] + t_end * u1y)
                            corridor = sg.LineString([g_start, g_end]).buffer(max(t1, t2) * 0.75)
                            has_openings = any(corridor.intersects(g_op) for _, g_op in opening_geoms)

                        if not has_openings:
                            merged_w = self._perform_collinear_merge(w1, w2, u1x, u1y, p1, l1, min_q, max_q)
                            active.pop(j)
                            active.pop(i)
                            active.append(merged_w)
                            merged = True
                            break
                if merged:
                    break

        # Step 2: Extract Provisional Opening Gaps between remaining adjacent assemblies
        provisional_gaps: list[ProvisionalOpeningGap] = []
        recorded_gap_pairs: set[tuple[str, str]] = set()
        gap_id_counter = 1

        for i in range(len(active)):
            for j in range(i + 1, len(active)):
                w1 = active[i]
                w2 = active[j]

                c1 = w1.metadata.get("centerline_coords")
                c2 = w2.metadata.get("centerline_coords")
                if not c1 or not c2:
                    continue

                t1 = w1.thickness_mm or self.default_wall_thickness_mm
                t2 = w2.thickness_mm or self.default_wall_thickness_mm
                if t1 is None or t2 is None or abs(t1 - t2) > 15.0:
                    continue

                p1, p2 = c1[0], c1[1]
                q1, q2 = c2[0], c2[1]
                dx1, dy1 = p2[0] - p1[0], p2[1] - p1[1]
                dx2, dy2 = q2[0] - q1[0], q2[1] - q1[1]
                l1 = math.hypot(dx1, dy1)
                l2 = math.hypot(dx2, dy2)
                if l1 < 1.0 or l2 < 1.0:
                    continue

                ang1 = math.degrees(math.atan2(dy1, dx1)) % 180.0
                ang2 = math.degrees(math.atan2(dy2, dx2)) % 180.0
                ang_diff = abs(ang1 - ang2) % 180.0
                ang_diff = min(ang_diff, 180.0 - ang_diff)
                if ang_diff > self.collinear_angle_tol_deg:
                    continue

                u1x, u1y = dx1 / l1, dy1 / l1
                d_q1 = abs(-u1y * (q1[0] - p1[0]) + u1x * (q1[1] - p1[1]))
                d_q2 = abs(-u1y * (q2[0] - p1[0]) + u1x * (q2[1] - p1[1]))
                if max(d_q1, d_q2) > self.collinear_lateral_tol_mm:
                    continue

                t_q1 = (q1[0] - p1[0]) * u1x + (q1[1] - p1[1]) * u1y
                t_q2 = (q2[0] - p1[0]) * u1x + (q2[1] - p1[1]) * u1y
                min_q, max_q = min(t_q1, t_q2), max(t_q1, t_q2)

                if min_q > l1:
                    gap_len = min_q - l1
                    t_start = l1
                    t_end = min_q
                    w1_facing_ep = p2
                    w2_facing_ep = q1 if t_q1 <= t_q2 else q2
                elif max_q < 0.0:
                    gap_len = -max_q
                    t_start = max_q
                    t_end = 0.0
                    w1_facing_ep = p1
                    w2_facing_ep = q1 if t_q1 >= t_q2 else q2
                else:
                    continue

                # Check if gap is within valid opening width range
                if not (self.opening_gap_min_width_mm <= gap_len <= self.opening_gap_max_width_mm):
                    continue

                # Ensure no other collinear wall sits between w1 and w2
                has_intermediate_wall = False
                for k, wk in enumerate(active):
                    if k == i or k == j:
                        continue
                    ck = wk.metadata.get("centerline_coords")
                    if not ck:
                        continue
                    tk1 = (ck[0][0] - p1[0]) * u1x + (ck[0][1] - p1[1]) * u1y
                    tk2 = (ck[1][0] - p1[0]) * u1x + (ck[1][1] - p1[1]) * u1y
                    mink, maxk = min(tk1, tk2), max(tk1, tk2)
                    if mink < t_end and maxk > t_start:
                        has_intermediate_wall = True
                        break
                if has_intermediate_wall:
                    continue

                pair_key = tuple(sorted([w1.id, w2.id]))
                if pair_key in recorded_gap_pairs:
                    continue

                g_start = (p1[0] + t_start * u1x, p1[1] + t_start * u1y)
                g_end = (p1[0] + t_end * u1x, p1[1] + t_end * u1y)

                g_line = sg.LineString([g_start, g_end])
                corridor = g_line.buffer(max(t1, t2) * 0.75)
                gap_corridor_openings = [
                    h_op for h_op, g_op in opening_geoms
                    if corridor.intersects(g_op)
                ]

                if gap_corridor_openings:
                    recorded_gap_pairs.add(pair_key)
                    dist_se = math.hypot(g_end[0] - g_start[0], g_end[1] - g_start[1])
                    c_err = abs(dist_se - gap_len)
                    gap_id = f"GAP-OPN-{gap_id_counter:03d}"
                    gap_id_counter += 1

                    provisional_gaps.append(
                        ProvisionalOpeningGap(
                            id=gap_id,
                            wall_assembly_ids=[w1.id, w2.id],
                            start_point=g_start,
                            end_point=g_end,
                            gap_width_mm=round(gap_len, 2),
                            centerline_coords=[g_start, g_end],
                            nearby_opening_primitive_handles=gap_corridor_openings,
                            gap_direction=(round(u1x, 4), round(u1y, 4)),
                            supporting_wall_orientation_deg=round(ang1, 2),
                            wall_endpoints={w1.id: w1_facing_ep, w2.id: w2_facing_ep},
                            is_geometrically_consistent=(c_err <= self.geometric_tolerance_mm),
                            consistency_error_mm=round(c_err, 4),
                            confidence=0.90,
                        )
                    )

        # Audit gap consistency
        inconsistent_ids: list[str] = []
        max_err = 0.0
        for gap in provisional_gaps:
            d = math.hypot(gap.end_point[0] - gap.start_point[0], gap.end_point[1] - gap.start_point[1])
            err = abs(d - gap.gap_width_mm)
            if err > self.geometric_tolerance_mm:
                gap.is_geometrically_consistent = False
                inconsistent_ids.append(gap.id)
            if err > max_err:
                max_err = err

        audit = {
            "total_gaps": len(provisional_gaps),
            "geometrically_consistent_count": len(provisional_gaps) - len(inconsistent_ids),
            "max_consistency_error_mm": round(max_err, 4),
            "all_passed": len(inconsistent_ids) == 0,
            "inconsistent_gaps": inconsistent_ids,
        }

        return active, provisional_gaps, audit

    def _perform_collinear_merge(
        self,
        w1: WallAssembly,
        w2: WallAssembly,
        u1x: float,
        u1y: float,
        origin: tuple[float, float],
        l1: float,
        min_q: float,
        max_q: float,
    ) -> WallAssembly:
        """Merge two collinear wall assemblies into a single extended WallAssembly."""
        combined_prims = list(w1.primitives) + list(w2.primitives)
        combined_layers = sorted(list(set(w1.source_layers + w2.source_layers)))
        combined_types = sorted(list(set(w1.source_dxf_types + w2.source_dxf_types)))
        cand_ids = sorted(list(set(
            w1.metadata.get("contributing_candidate_ids", []) +
            w2.metadata.get("contributing_candidate_ids", [])
        )))

        min_t = min(0.0, min_q)
        max_t = max(l1, max_q)
        m_start = (origin[0] + min_t * u1x, origin[1] + min_t * u1y)
        m_end = (origin[0] + max_t * u1x, origin[1] + max_t * u1y)
        new_len = math.hypot(m_end[0] - m_start[0], m_end[1] - m_start[1])

        obj_id = generate_deterministic_object_id(
            ArchitecturalObjectType.WALL,
            [p.handle for p in combined_prims],
            AssemblyMethod.GEOMETRIC_INFERENCE,
            prefix="WALL",
        )

        cl_geom = sg.LineString([m_start, m_end])
        t1 = w1.thickness_mm or self.default_wall_thickness_mm
        t2 = w2.thickness_mm or self.default_wall_thickness_mm
        if t1 is not None and t2 is not None:
            avg_thick = (t1 + t2) / 2.0
        elif t1 is not None:
            avg_thick = t1
        elif t2 is not None:
            avg_thick = t2
        else:
            avg_thick = self.collinear_lateral_tol_mm * 2.0

        return WallAssembly(
            id=obj_id,
            object_type=ArchitecturalObjectType.WALL,
            primitives=combined_prims,
            source_layers=combined_layers,
            source_dxf_types=combined_types,
            assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
            classification_confidence=min(w1.classification_confidence, w2.classification_confidence),
            bounding_box=cl_geom.buffer(avg_thick / 2.0).bounds,
            geometry_wkt=cl_geom.wkt,
            wall_centerline_wkt=cl_geom.wkt,
            wall_faces_wkt=list(w1.wall_faces_wkt) + list(w2.wall_faces_wkt),
            thickness_mm=round(avg_thick, 1),
            length_mm=round(new_len, 1),
            is_exterior=None,
            metadata={
                "is_seed": False,
                "contributing_candidate_ids": cand_ids,
                "original_confidence_band": "MERGED",
                "centerline_coords": [m_start, m_end],
                "thickness_mm": avg_thick,
            },
            diagnostics=list(w1.diagnostics) + list(w2.diagnostics) + [
                f"Collinearly merged assemblies {w1.id} and {w2.id} into continuous segment"
            ],
        )

    def _build_topology_graph(
        self,
        assemblies: list[WallAssembly],
        opening_gaps: list[ProvisionalOpeningGap],
        all_candidates: list[WallCandidate],
        assigned_primitives: set[str],
    ) -> tuple[list[WallTopologyNode], list[list[str]], list[str]]:
        """Construct topology nodes, connected components, and detect warnings."""
        nodes: list[WallTopologyNode] = []
        warnings: list[str] = []
        adjacency: dict[str, set[str]] = defaultdict(set)

        # IMPORTANT: Provisional opening gaps do NOT add edges to adjacency!
        # Wall assemblies remain in separate components unless connected through actual wall junctions.

        # Extract assembly geometry and endpoints
        eps: list[dict[str, Any]] = []
        for asm in assemblies:
            coords = asm.metadata.get("centerline_coords")
            if not coords or len(coords) < 2:
                continue
            thick = asm.thickness_mm or self.default_wall_thickness_mm or self.junction_snap_tol_mm
            p1, p2 = coords[0], coords[1]
            dx, dy = p2[0] - p1[0], p2[1] - p1[1]
            length = math.hypot(dx, dy)
            ang = math.degrees(math.atan2(dy, dx)) % 180.0
            eps.append({
                "asm_id": asm.id,
                "ep_idx": 0,
                "point": p1,
                "other_point": p2,
                "thickness": thick,
                "angle": ang,
                "length": length,
                "dx": dx,
                "dy": dy,
            })
            eps.append({
                "asm_id": asm.id,
                "ep_idx": 1,
                "point": p2,
                "other_point": p1,
                "thickness": thick,
                "angle": ang,
                "length": length,
                "dx": dx,
                "dy": dy,
            })

        ep_assigned: dict[tuple[str, int], int] = {}
        clusters: list[dict[str, Any]] = []

        # Step A: Associate EXACT opening gap endpoints with OPENING_GAP nodes
        for g in opening_gaps:
            for asm_id, facing_pt in g.wall_endpoints.items():
                best_ep_key = None
                best_dist = 999999.0
                for ep in eps:
                    if ep["asm_id"] == asm_id:
                        d = math.hypot(ep["point"][0] - facing_pt[0], ep["point"][1] - facing_pt[1])
                        if d < best_dist and d <= 50.0:
                            best_dist = d
                            best_ep_key = (ep["asm_id"], ep["ep_idx"])
                if best_ep_key and best_ep_key not in ep_assigned:
                    c_id = len(clusters)
                    clusters.append({
                        "point": facing_pt,
                        "type": WallNodeType.OPENING_GAP,
                        "assembly_ids": {asm_id},
                        "ep_keys": [best_ep_key],
                        "metadata": {"gap_id": g.id, "gap_width_mm": g.gap_width_mm},
                    })
                    ep_assigned[best_ep_key] = c_id

        # Step B: Corner Junctions (L-junctions) between unassigned endpoints
        for i in range(len(eps)):
            ep1 = eps[i]
            k1 = (ep1["asm_id"], ep1["ep_idx"])
            if k1 in ep_assigned:
                continue

            for j in range(i + 1, len(eps)):
                ep2 = eps[j]
                k2 = (ep2["asm_id"], ep2["ep_idx"])
                if ep1["asm_id"] == ep2["asm_id"] or k2 in ep_assigned:
                    continue

                ang_diff = abs(ep1["angle"] - ep2["angle"]) % 180.0
                ang_diff = min(ang_diff, 180.0 - ang_diff)
                if not (50.0 <= ang_diff <= 130.0):
                    continue

                p1, p2 = ep1["point"], ep1["other_point"]
                q1, q2 = ep2["point"], ep2["other_point"]
                d1x, d1y = p2[0] - p1[0], p2[1] - p1[1]
                d2x, d2y = q2[0] - q1[0], q2[1] - q1[1]
                denom = d1x * d2y - d1y * d2x
                is_corner = False
                corner_pt = ep1["point"]

                snap1 = max(self.junction_snap_tol_mm, ep1["thickness"] * 1.25)
                snap2 = max(self.junction_snap_tol_mm, ep2["thickness"] * 1.25)

                if abs(denom) > 1e-5:
                    t1 = ((q1[0] - p1[0]) * d2y - (q1[1] - p1[1]) * d2x) / denom
                    pint = (p1[0] + t1 * d1x, p1[1] + t1 * d1y)
                    dist1 = math.hypot(ep1["point"][0] - pint[0], ep1["point"][1] - pint[1])
                    dist2 = math.hypot(ep2["point"][0] - pint[0], ep2["point"][1] - pint[1])
                    if dist1 <= snap1 and dist2 <= snap2:
                        is_corner = True
                        corner_pt = pint

                if not is_corner:
                    direct_dist = math.hypot(ep1["point"][0] - ep2["point"][0], ep1["point"][1] - ep2["point"][1])
                    if direct_dist <= max(self.junction_snap_tol_mm, (ep1["thickness"] + ep2["thickness"]) * 0.85):
                        is_corner = True
                        corner_pt = ((ep1["point"][0] + ep2["point"][0]) / 2.0, (ep1["point"][1] + ep2["point"][1]) / 2.0)

                if is_corner:
                    c_id = len(clusters)
                    clusters.append({
                        "point": corner_pt,
                        "type": WallNodeType.CORNER,
                        "assembly_ids": {ep1["asm_id"], ep2["asm_id"]},
                        "ep_keys": [k1, k2],
                        "metadata": {"corner_angle_deg": round(ang_diff, 1)},
                    })
                    ep_assigned[k1] = c_id
                    ep_assigned[k2] = c_id
                    adjacency[ep1["asm_id"]].add(ep2["asm_id"])
                    adjacency[ep2["asm_id"]].add(ep1["asm_id"])
                    break

        # Step C: T-Junctions: unassigned endpoints meeting interior of other walls
        for ep1 in eps:
            k1 = (ep1["asm_id"], ep1["ep_idx"])
            if k1 in ep_assigned:
                continue

            for asm in assemblies:
                if asm.id == ep1["asm_id"]:
                    continue
                coords = asm.metadata.get("centerline_coords")
                if not coords or len(coords) < 2:
                    continue
                ap1, ap2 = coords[0], coords[1]
                adx, ady = ap2[0] - ap1[0], ap2[1] - ap1[1]
                alen = math.hypot(adx, ady)
                if alen < 1.0:
                    continue
                ux, uy = adx / alen, ady / alen
                t_proj = (ep1["point"][0] - ap1[0]) * ux + (ep1["point"][1] - ap1[1]) * uy
                if 20.0 <= t_proj <= alen - 20.0:
                    d_perp = abs(-(uy) * (ep1["point"][0] - ap1[0]) + ux * (ep1["point"][1] - ap1[1]))
                    other_thick = asm.thickness_mm or self.default_wall_thickness_mm or self.junction_snap_tol_mm
                    snap_t = max(self.junction_snap_tol_mm, (ep1["thickness"] + other_thick) * 0.85)
                    if d_perp <= snap_t:
                        asm_ang = math.degrees(math.atan2(ady, adx)) % 180.0
                        ang_diff = abs(ep1["angle"] - asm_ang) % 180.0
                        ang_diff = min(ang_diff, 180.0 - ang_diff)
                        if 50.0 <= ang_diff <= 130.0:
                            t_pt = (ap1[0] + t_proj * ux, ap1[1] + t_proj * uy)
                            c_id = len(clusters)
                            clusters.append({
                                "point": t_pt,
                                "type": WallNodeType.T_JUNCTION,
                                "assembly_ids": {ep1["asm_id"], asm.id},
                                "ep_keys": [k1],
                                "metadata": {"t_angle_deg": round(ang_diff, 1)},
                            })
                            ep_assigned[k1] = c_id
                            adjacency[ep1["asm_id"]].add(asm.id)
                            adjacency[asm.id].add(ep1["asm_id"])
                            break

        # Step D: Merge coincident junction clusters (within 30.0 mm)
        # OPENING_GAP clusters are never merged with structural junctions!
        merged_clusters: list[dict[str, Any]] = []
        used_cluster_indices: set[int] = set()

        for i, c in enumerate(clusters):
            if i in used_cluster_indices:
                continue
            used_cluster_indices.add(i)

            if c["type"] == WallNodeType.OPENING_GAP:
                merged_clusters.append(c)
                continue

            merged_pts = [c["point"]]
            merged_asms = set(c["assembly_ids"])
            types = {c["type"]}

            for j in range(i + 1, len(clusters)):
                if j in used_cluster_indices:
                    continue
                c2 = clusters[j]
                if c2["type"] == WallNodeType.OPENING_GAP:
                    continue
                if math.hypot(c["point"][0] - c2["point"][0], c["point"][1] - c2["point"][1]) <= 30.0:
                    merged_pts.append(c2["point"])
                    merged_asms.update(c2["assembly_ids"])
                    types.add(c2["type"])
                    used_cluster_indices.add(j)

            avg_pt = (sum(p[0] for p in merged_pts) / len(merged_pts), sum(p[1] for p in merged_pts) / len(merged_pts))
            for a1 in merged_asms:
                for a2 in merged_asms:
                    if a1 != a2:
                        adjacency[a1].add(a2)
                        adjacency[a2].add(a1)

            if len(merged_asms) >= 4:
                final_type = WallNodeType.CROSSING
            elif len(merged_asms) == 3 or WallNodeType.T_JUNCTION in types:
                final_type = WallNodeType.T_JUNCTION
            elif len(merged_asms) == 2:
                final_type = WallNodeType.CORNER
            else:
                final_type = WallNodeType.ENDPOINT

            merged_clusters.append({
                "point": avg_pt,
                "type": final_type,
                "assembly_ids": merged_asms,
                "metadata": c.get("metadata", {}),
            })

        # Step E: Classify remaining unassigned endpoints (ENDPOINT vs UNRESOLVED_JUNCTION)
        unassigned_candidates = [
            c for c in all_candidates
            if not any(h in assigned_primitives for h in c.primitive_handles)
            and not c.is_transverse_or_end_cap
        ]

        for ep in eps:
            k = (ep["asm_id"], ep["ep_idx"])
            if k in ep_assigned:
                continue

            pt = ep["point"]
            is_unresolved = False
            ambiguity_reason = ""

            # Check if close to another assembly (within 450mm)
            for other_asm in assemblies:
                if other_asm.id == ep["asm_id"]:
                    continue
                o_coords = other_asm.metadata.get("centerline_coords")
                if not o_coords or len(o_coords) < 2:
                    continue
                op1, op2 = o_coords[0], o_coords[1]
                odx, ody = op2[0] - op1[0], op2[1] - op1[1]
                olen = math.hypot(odx, ody)
                if olen < 1.0:
                    continue
                seg = sg.LineString([op1, op2])
                dist_to_wall = seg.distance(sg.Point(pt))
                if dist_to_wall <= 450.0:
                    is_unresolved = True
                    ambiguity_reason = f"Endpoint within {round(dist_to_wall, 1)}mm of assembly {other_asm.id} without confirmed junction"
                    break

            if not is_unresolved:
                # Check if close to unassigned candidates (within 350mm)
                for uc in unassigned_candidates:
                    uc_line = sg.LineString(uc.centerline_coords)
                    if uc_line.distance(sg.Point(pt)) <= 350.0:
                        is_unresolved = True
                        ambiguity_reason = f"Endpoint within 350mm of unassigned candidate {uc.id}"
                        break

            if is_unresolved:
                merged_clusters.append({
                    "point": pt,
                    "type": WallNodeType.UNRESOLVED_JUNCTION,
                    "assembly_ids": {ep["asm_id"]},
                    "metadata": {"ambiguity_reason": ambiguity_reason},
                })
            else:
                merged_clusters.append({
                    "point": pt,
                    "type": WallNodeType.ENDPOINT,
                    "assembly_ids": {ep["asm_id"]},
                    "metadata": {"reason": "Dead-end wall termination"},
                })

        # Step F: Create deterministic WallTopologyNode list
        node_id_counter = 1
        for mc in merged_clusters:
            n_type = mc["type"]
            node_id = f"NODE-{n_type.value[:4]}-{node_id_counter:03d}"
            node_id_counter += 1
            asms_sorted = sorted(list(mc["assembly_ids"]))
            nodes.append(
                WallTopologyNode(
                    id=node_id,
                    node_type=n_type,
                    point=(round(mc["point"][0], 2), round(mc["point"][1], 2)),
                    connected_assembly_ids=asms_sorted,
                    degree=len(asms_sorted),
                    metadata=mc.get("metadata", {}),
                )
            )

        # Step G: Compute connected components via BFS
        all_asm_ids = sorted([w.id for w in assemblies])
        visited_asms: set[str] = set()
        components: list[list[str]] = []

        for asm_id in all_asm_ids:
            if asm_id in visited_asms:
                continue
            comp = []
            queue = deque([asm_id])
            visited_asms.add(asm_id)
            while queue:
                curr = queue.popleft()
                comp.append(curr)
                for neighbor in sorted(list(adjacency.get(curr, set()))):
                    if neighbor not in visited_asms:
                        visited_asms.add(neighbor)
                        queue.append(neighbor)
            components.append(sorted(comp))

        # Topology warnings
        for n in nodes:
            if n.node_type == WallNodeType.ENDPOINT:
                warnings.append(f"Dead-end wall termination at {round(n.point[0], 1)}, {round(n.point[1], 1)} on assembly {n.connected_assembly_ids}")
            elif n.node_type == WallNodeType.UNRESOLVED_JUNCTION:
                warnings.append(f"Unresolved wall junction at {round(n.point[0], 1)}, {round(n.point[1], 1)}: {n.metadata.get('ambiguity_reason', '')}")

        return nodes, components, warnings

    def _compute_coverage_diagnostics(
        self,
        merged_assemblies: list[WallAssembly],
        all_candidates: list[WallCandidate],
        components: list[list[str]],
        nodes: list[WallTopologyNode],
        assigned_primitives: set[str],
        building_bounds: tuple[float, float, float, float],
    ) -> dict[str, Any]:
        """Compute comprehensive network coverage and spatial metrics."""
        selected_length_mm = sum(w.length_mm for w in merged_assemblies if w.length_mm is not None)
        eligible_cands = [c for c in all_candidates if not c.is_transverse_or_end_cap]
        eligible_length_mm = sum(c.length_mm for c in eligible_cands)
        coverage_percentage = round((selected_length_mm / eligible_length_mm) * 100.0, 2) if eligible_length_mm > 0 else 0.0

        component_sizes = [len(comp) for comp in components]
        assemblies_by_id = {w.id: w for w in merged_assemblies}

        largest_comp_len = 0.0
        largest_comp_size = 0
        for comp in components:
            comp_len = sum(assemblies_by_id[aid].length_mm or 0.0 for aid in comp if aid in assemblies_by_id)
            if (len(comp), comp_len) > (largest_comp_size, largest_comp_len):
                largest_comp_len = comp_len
                largest_comp_size = len(comp)

        isolated_assembly_count = sum(1 for comp in components if len(comp) == 1)
        unresolved_junction_count = sum(1 for n in nodes if n.node_type == WallNodeType.UNRESOLVED_JUNCTION)

        candidates_rejected_lack_of_seed = sum(
            1 for c in eligible_cands
            if c.confidence_band in ("HIGH", "HIGH_AMBIGUOUS", "MEDIUM")
            and not any(h in assigned_primitives for h in c.primitive_handles)
        )

        mid_x = (building_bounds[0] + building_bounds[2]) / 2.0
        mid_y = (building_bounds[1] + building_bounds[3]) / 2.0

        quadrants = {
            "NW": {"assembly_count": 0, "total_length_mm": 0.0},
            "NE": {"assembly_count": 0, "total_length_mm": 0.0},
            "SW": {"assembly_count": 0, "total_length_mm": 0.0},
            "SE": {"assembly_count": 0, "total_length_mm": 0.0},
        }

        for w in merged_assemblies:
            coords = w.metadata.get("centerline_coords")
            if coords and len(coords) >= 2:
                cx = (coords[0][0] + coords[1][0]) / 2.0
                cy = (coords[0][1] + coords[1][1]) / 2.0
                w_len = w.length_mm or 0.0
                if cx < mid_x and cy >= mid_y:
                    q_key = "NW"
                elif cx >= mid_x and cy >= mid_y:
                    q_key = "NE"
                elif cx < mid_x and cy < mid_y:
                    q_key = "SW"
                else:
                    q_key = "SE"
                quadrants[q_key]["assembly_count"] += 1
                quadrants[q_key]["total_length_mm"] = round(quadrants[q_key]["total_length_mm"] + w_len, 1)

        return {
            "selected_length_mm": round(selected_length_mm, 1),
            "eligible_length_mm": round(eligible_length_mm, 1),
            "candidate_hypothesis_length_selection_ratio": coverage_percentage,
            "coverage_percentage": coverage_percentage,
            "geometric_span_coverage": "NOT_AVAILABLE",
            "coverage_definition": (
                "candidate_hypothesis_length_selection_ratio measures selected wall centerline length "
                "divided by the sum of eligible raw candidate-hypothesis lengths. True geometric span coverage "
                "is NOT_AVAILABLE without planar union deduplication of overlapping candidate hypotheses."
            ),
            "component_sizes": component_sizes,
            "largest_component_metrics": {
                "assembly_count": largest_comp_size,
                "total_length_mm": round(largest_comp_len, 1),
            },
            "isolated_assembly_count": isolated_assembly_count,
            "unresolved_junction_count": unresolved_junction_count,
            "candidates_rejected_lack_of_seed": candidates_rejected_lack_of_seed,
            "spatial_quadrants": quadrants,
        }


class WallNetworkVisualizer:
    """Renders vector SVG diagnostics for the reconstructed wall network."""

    @staticmethod
    def render_svg(
        parsed_dxf: ParsedDXF,
        network_result: WallNetworkResult,
        output_svg_path: str,
        candidates: Optional[list[WallCandidate]] = None,
    ) -> str:
        """Render multi-layered vector SVG overlay of the reconstructed wall network."""
        if candidates is None:
            try:
                candidates = WallCandidateDiscovery().discover(parsed_dxf).candidates
            except Exception:
                candidates = None
        bb = network_result.building_region_bounds
        bw = bb[2] - bb[0]
        bh = bb[3] - bb[1]
        margin = max(bw, bh) * 0.08

        view_min_x = bb[0] - margin
        view_max_x = bb[2] + margin
        view_min_y = bb[1] - margin
        view_max_y = bb[3] + margin

        total_w = view_max_x - view_min_x
        total_h = view_max_y - view_min_y
        viewbox_w = 1600.0
        viewbox_h = viewbox_w * (total_h / total_w) if total_w > 0 else 1600.0

        def to_svg(x: float, y: float) -> tuple[float, float]:
            sx = ((x - view_min_x) / total_w) * viewbox_w
            sy = ((view_max_y - y) / total_h) * viewbox_h
            return round(sx, 1), round(sy, 1)

        svg_parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {viewbox_w:.1f} {viewbox_h:.1f}" '
            f'width="100%" height="100%" style="background-color: #0b132b; font-family: ui-monospace, SFMono-Regular, monospace;">',
            '<defs>',
            '  <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">',
            '    <feGaussianBlur stdDeviation="2.5" result="blur" />',
            '    <feMerge>',
            '      <feMergeNode in="blur" />',
            '      <feMergeNode in="SourceGraphic" />',
            '    </feMerge>',
            '  </filter>',
            '</defs>',
            '<!-- Group 1: Subdued CAD Primitives -->',
            '<g id="background_cad" stroke="#334155" stroke-width="0.75" opacity="0.30" fill="none">',
        ]

        # Draw original plan primitives
        for e in parsed_dxf.entities:
            if e.normalized_geometry is not None and e.normalized_geometry.geom_type == "LineString":
                coords = list(e.normalized_geometry.coords)
                if len(coords) >= 2:
                    cx = (coords[0][0] + coords[1][0]) / 2.0
                    cy = (coords[0][1] + coords[1][1]) / 2.0
                    if view_min_x <= cx <= view_max_x and view_min_y <= cy <= view_max_y:
                        p1 = to_svg(coords[0][0], coords[0][1])
                        p2 = to_svg(coords[1][0], coords[1][1])
                        svg_parts.append(f'  <line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" />')

        svg_parts.append('</g>')

        # Group 1b: Unselected Candidate Geometry (faint slate)
        if candidates is not None:
            svg_parts.append('<!-- Group 1b: Unselected Wall Candidates -->')
            svg_parts.append('<g id="unselected_candidates" stroke="#475569" stroke-width="1.0" opacity="0.25" stroke-dasharray="4,4">')
            selected_cand_ids = set()
            for w in network_result.wall_assemblies:
                selected_cand_ids.update(w.metadata.get("contributing_candidate_ids", []))
            for cand in candidates:
                if cand.id not in selected_cand_ids:
                    cp1 = to_svg(cand.centerline_coords[0][0], cand.centerline_coords[0][1])
                    cp2 = to_svg(cand.centerline_coords[1][0], cand.centerline_coords[1][1])
                    svg_parts.append(f'  <line x1="{cp1[0]}" y1="{cp1[1]}" x2="{cp2[0]}" y2="{cp2[1]}" />')
            svg_parts.append('</g>')

        # Group 2: Inferred Building Core Boundary
        p_tl = to_svg(bb[0], bb[3])
        p_br = to_svg(bb[2], bb[1])
        rw = abs(p_br[0] - p_tl[0])
        rh = abs(p_br[1] - p_tl[1])
        svg_parts.extend([
            '<!-- Group 2: Inferred Building Region Boundary -->',
            f'<rect x="{p_tl[0]}" y="{p_tl[1]}" width="{rw}" height="{rh}" '
            'fill="none" stroke="#38bdf8" stroke-dasharray="8,6" stroke-width="1.8" opacity="0.65" />',
            f'<text x="{p_tl[0] + 12}" y="{p_tl[1] + 24}" fill="#38bdf8" font-size="12" font-weight="bold">INFERRED BUILDING CORE BOUNDARY</text>',
        ])

        # Group 3: Reconstructed Wall Assemblies (colored by connected component)
        svg_parts.append('<!-- Group 3: Reconstructed Wall Assemblies -->')

        palette = [
            "#10b981", "#3b82f6", "#8b5cf6", "#ec4899", "#f59e0b",
            "#06b6d4", "#14b8a6", "#6366f1", "#f97316", "#84cc16",
        ]

        comp_color_map: dict[str, str] = {}
        for c_idx, comp in enumerate(network_result.connected_components):
            c_color = palette[c_idx % len(palette)]
            for aid in comp:
                comp_color_map[aid] = c_color

        for w in network_result.wall_assemblies:
            color = comp_color_map.get(w.id, "#10b981")
            is_seed = w.metadata.get("is_seed", False)
            coords = w.metadata.get("centerline_coords")
            if not coords or len(coords) < 2:
                continue

            cp1 = to_svg(coords[0][0], coords[0][1])
            cp2 = to_svg(coords[1][0], coords[1][1])

            # Draw Wall Faces (if available)
            if w.wall_faces_wkt:
                for fwkt in w.wall_faces_wkt:
                    try:
                        fline = sg.from_wkt(fwkt)
                        fc = list(fline.coords)
                        fp1 = to_svg(fc[0][0], fc[0][1])
                        fp2 = to_svg(fc[1][0], fc[1][1])
                        svg_parts.append(
                            f'  <line x1="{fp1[0]}" y1="{fp1[1]}" x2="{fp2[0]}" y2="{fp2[1]}" '
                            f'stroke="{color}" stroke-width="1.5" opacity="0.45" />'
                        )
                    except Exception:
                        pass

            # Centerline: solid for seed, dashed for extension
            dash_attr = '' if is_seed else 'stroke-dasharray="10,4"'
            stroke_w = "4.0" if is_seed else "3.2"
            svg_parts.append(
                f'  <line x1="{cp1[0]}" y1="{cp1[1]}" x2="{cp2[0]}" y2="{cp2[1]}" '
                f'stroke="{color}" stroke-width="{stroke_w}" opacity="0.95" {dash_attr} />'
            )

            # Centerline label
            lbl_x = (cp1[0] + cp2[0]) / 2.0
            lbl_y = (cp1[1] + cp2[1]) / 2.0
            short_id = w.id.split("-")[-1]
            seed_indicator = " [SEED]" if is_seed else ""
            svg_parts.append(
                f'  <text x="{lbl_x}" y="{lbl_y - 6}" fill="{color}" font-size="9" font-weight="bold">'
                f'{short_id}{seed_indicator} ({round(w.thickness_mm or 0)}mm, {round(w.length_mm or 0)}mm)</text>'
            )

        # Group 4: Provisional Opening Gaps (Magenta dashed lines)
        svg_parts.append('<!-- Group 4: Provisional Opening Gaps -->')
        for gap in network_result.provisional_opening_gaps:
            gp1 = to_svg(gap.start_point[0], gap.start_point[1])
            gp2 = to_svg(gap.end_point[0], gap.end_point[1])
            svg_parts.extend([
                f'  <line x1="{gp1[0]}" y1="{gp1[1]}" x2="{gp2[0]}" y2="{gp2[1]}" '
                f'stroke="#ec4899" stroke-dasharray="6,4" stroke-width="2.8" opacity="0.95" />',
                f'  <circle cx="{gp1[0]}" cy="{gp1[1]}" r="4" fill="#ec4899" />',
                f'  <circle cx="{gp2[0]}" cy="{gp2[1]}" r="4" fill="#ec4899" />',
                f'  <text x="{(gp1[0] + gp2[0]) / 2.0}" y="{(gp1[1] + gp2[1]) / 2.0 - 5}" '
                f'fill="#fda4af" font-size="8" font-weight="bold">GAP: {round(gap.gap_width_mm)}mm ({gap.id})</text>',
            ])

        # Group 5: Topology Nodes
        svg_parts.append('<!-- Group 5: Topology Nodes -->')
        node_colors = {
            WallNodeType.CORNER.value: "#38bdf8",            # Cyan
            WallNodeType.T_JUNCTION.value: "#f59e0b",        # Amber
            WallNodeType.CROSSING.value: "#a855f7",          # Purple
            WallNodeType.ENDPOINT.value: "#f87171",          # Coral
            WallNodeType.OPENING_GAP.value: "#ec4899",      # Magenta
            WallNodeType.UNRESOLVED_JUNCTION.value: "#eab308",# Yellow
        }

        for n in network_result.nodes:
            np = to_svg(n.point[0], n.point[1])
            col = node_colors.get(n.node_type.value, "#94a3b8")
            if n.node_type == WallNodeType.CORNER:
                svg_parts.append(f'  <polygon points="{np[0]},{np[1]-7} {np[0]+7},{np[1]} {np[0]},{np[1]+7} {np[0]-7},{np[1]}" fill="{col}" />')
            elif n.node_type == WallNodeType.CROSSING:
                svg_parts.append(f'  <rect x="{np[0]-5}" y="{np[1]-5}" width="10" height="10" fill="{col}" />')
            elif n.node_type == WallNodeType.UNRESOLVED_JUNCTION:
                svg_parts.append(f'  <polygon points="{np[0]},{np[1]-6} {np[0]+6},{np[1]+6} {np[0]-6},{np[1]+6}" fill="{col}" />')
            elif n.node_type == WallNodeType.OPENING_GAP:
                svg_parts.append(f'  <circle cx="{np[0]}" cy="{np[1]}" r="5" fill="none" stroke="{col}" stroke-width="2" />')
            else:
                svg_parts.append(f'  <circle cx="{np[0]}" cy="{np[1]}" r="5" fill="{col}" stroke="#0b132b" stroke-width="1.5" />')

        # Group 6: Diagnostic Legend & Metrics
        m = network_result.metrics
        cov = network_result.coverage_diagnostics
        audit = network_result.opening_gap_consistency_audit
        nc = m.get("node_counts_by_type", {})
        legend_h = 320
        svg_parts.extend([
            '<!-- Group 6: Diagnostic Legend & Metrics -->',
            '<g id="legend" transform="translate(24, 24)">',
            f'  <rect width="520" height="{legend_h}" rx="8" fill="#1e293b" opacity="0.94" stroke="#334155" stroke-width="1.5" />',
            f'  <text x="18" y="28" fill="#f8fafc" font-size="13" font-weight="bold">WALL NETWORK: {network_result.filename}</text>',
            f'  <text x="18" y="48" fill="#94a3b8" font-size="10">Assemblies: {m.get("wall_assembly_count", 0)} | Total Length: {m.get("total_wall_centerline_length_mm", 0)} mm</text>',
            f'  <text x="18" y="64" fill="#94a3b8" font-size="10">Connected Components: {m.get("connected_component_count", 0)} | Opening Gaps: {m.get("provisional_opening_gap_count", 0)} (Audit: {"PASSED" if audit.get("all_passed") else "FAILED"})</text>',
            f'  <text x="18" y="80" fill="#38bdf8" font-size="10">Selection Ratio: {cov.get("candidate_hypothesis_length_selection_ratio", cov.get("coverage_percentage", 0))}% | Span Coverage: NOT_AVAILABLE (Selected: {cov.get("selected_length_mm", 0)}mm / Eligible: {cov.get("eligible_length_mm", 0)}mm)</text>',
            '  <line x1="18" y1="90" x2="502" y2="90" stroke="#334155" stroke-width="1" />',
            '  <polygon points="28,106 34,111 28,116 22,111" fill="#38bdf8" />',
            f'  <text x="42" y="114" fill="#38bdf8" font-size="11" font-weight="bold">Corners (L-Junctions): {nc.get("CORNER", 0)}</text>',
            '  <circle cx="28" cy="132" r="5" fill="#f59e0b" />',
            f'  <text x="42" y="136" fill="#f59e0b" font-size="11" font-weight="bold">T-Junctions: {nc.get("T_JUNCTION", 0)}</text>',
            '  <circle cx="28" cy="154" r="5" fill="none" stroke="#ec4899" stroke-width="2" />',
            f'  <text x="42" y="158" fill="#ec4899" font-size="11" font-weight="bold">Opening Gap Nodes: {nc.get("OPENING_GAP", 0)}</text>',
            '  <polygon points="28,171 34,181 22,181" fill="#eab308" />',
            f'  <text x="42" y="180" fill="#eab308" font-size="11" font-weight="bold">Unresolved Junctions: {nc.get("UNRESOLVED_JUNCTION", 0)}</text>',
            '  <circle cx="28" cy="202" r="5" fill="#f87171" />',
            f'  <text x="42" y="206" fill="#f87171" font-size="11" font-weight="bold">Endpoints (Terminations): {nc.get("ENDPOINT", 0)}</text>',
            '  <line x1="18" y1="216" x2="502" y2="216" stroke="#334155" stroke-width="1" />',
            f'  <text x="18" y="232" fill="#cbd5e1" font-size="10">Candidate Provenance: {m.get("selected_candidate_count_by_confidence_band", {})}</text>',
            f'  <text x="18" y="248" fill="#cbd5e1" font-size="10">Primitives Absorbed: {m.get("total_primitives_used", 0)} | Selection Conflicts: {m.get("rejected_conflict_count", 0)} (Referenced: {m.get("competitor_ids_referenced_count", 0)})</text>',
            f'  <text x="18" y="264" fill="#94a3b8" font-size="10">Long Gap Decisions: {m.get("long_gap_decisions_count", 0)} | Isolated Assemblies: {cov.get("isolated_assembly_count", 0)}</text>',
            f'  <text x="18" y="280" fill="#94a3b8" font-size="10">Largest Component: {cov.get("largest_component_metrics", {}).get("assembly_count", 0)} asms ({cov.get("largest_component_metrics", {}).get("total_length_mm", 0)} mm)</text>',
            f'  <text x="18" y="296" fill="#94a3b8" font-size="10">Quadrants: NW({cov.get("spatial_quadrants",{}).get("NW",{}).get("assembly_count",0)}) NE({cov.get("spatial_quadrants",{}).get("NE",{}).get("assembly_count",0)}) SW({cov.get("spatial_quadrants",{}).get("SW",{}).get("assembly_count",0)}) SE({cov.get("spatial_quadrants",{}).get("SE",{}).get("assembly_count",0)})</text>',
            '</g>',
            '</svg>',
        ])

        os.makedirs(os.path.dirname(os.path.abspath(output_svg_path)), exist_ok=True)
        with open(output_svg_path, "w", encoding="utf-8") as f:
            f.write("\n".join(svg_parts))

        return output_svg_path

    @staticmethod
    def render_png(
        parsed_dxf: ParsedDXF,
        network_result: WallNetworkResult,
        output_png_path: str,
    ) -> Optional[str]:
        """Optionally render high-resolution PNG preview if local rasterizer is available."""
        try:
            import cairosvg
            svg_tmp = output_png_path.replace(".png", ".tmp.svg")
            WallNetworkVisualizer.render_svg(parsed_dxf, network_result, svg_tmp)
            cairosvg.svg2png(url=svg_tmp, write_to=output_png_path, dpi=200)
            if os.path.exists(svg_tmp):
                os.remove(svg_tmp)
            return output_png_path
        except Exception:
            return None

