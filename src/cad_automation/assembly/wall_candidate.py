from __future__ import annotations

"""Wall Candidate Discovery and Visual Diagnostics (Phase 1.5C1).

Discovers likely wall-face geometry from normalized CAD primitives without
altering the raw DXF, modifying existing semantic classifications, or changing
validation results.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import json
import math
import os
from typing import Any, Optional, Sequence, TYPE_CHECKING
import shapely.geometry as sg
from shapely.strtree import STRtree

from cad_automation.models.geometry import CADEntity

if TYPE_CHECKING:
    from cad_automation.parser.dxf_parser import ParsedDXF


@dataclass
class RecurringOffsetCluster:
    """A recurring geometric spacing/offset cluster discovered from parallel CAD lines."""
    nominal_offset_mm: float
    cluster_discovery_support_count: int = 0
    min_offset_mm: float = 0.0
    max_offset_mm: float = 0.0
    architectural_interpretation: Optional[str] = None
    assigned_candidate_count: int = 0
    candidate_counts_by_band: dict[str, int] = field(default_factory=dict)
    frequency: Optional[int] = None

    def __post_init__(self):
        if self.frequency is not None and self.cluster_discovery_support_count == 0:
            self.cluster_discovery_support_count = self.frequency
        elif self.frequency is None:
            self.frequency = self.cluster_discovery_support_count

    @property
    def nominal_thickness_mm(self) -> float:
        return self.nominal_offset_mm

    @property
    def min_thickness_mm(self) -> float:
        return self.min_offset_mm

    @property
    def max_thickness_mm(self) -> float:
        return self.max_offset_mm


# Backward compatibility alias
ThicknessCluster = RecurringOffsetCluster


@dataclass
class WallCandidate:
    """A paired wall-face candidate with multi-factor confidence, span ratio, and ambiguity diagnostics."""
    id: str
    primitive_handles: list[str]
    source_layers: list[str]
    source_dxf_types: list[str]
    face1_coords: list[tuple[float, float]]
    face2_coords: list[tuple[float, float]]
    centerline_coords: list[tuple[float, float]]
    length_mm: float
    thickness_mm: float  # Paired face lateral separation (geometric offset)
    confidence: float
    confidence_band: str  # HIGH, HIGH_AMBIGUOUS, MEDIUM, LOW
    evidence: dict[str, float]
    rejection_reasons: list[str] = field(default_factory=list)
    has_junction_evidence: bool = False
    near_opening_primitives: bool = False
    has_face_interval_gap: bool = False

    # Span ratio and longitudinal geometry (Requirement 1 & 2 & 3)
    span_ratio: float = 0.0
    axial_overlap_length_mm: float = 0.0
    face_separation_mm: float = 0.0
    is_transverse_or_end_cap: bool = False

    # Pairing ambiguity diagnostics (Requirement B & 4)
    competing_candidates_face1: int = 0
    competing_candidates_face2: int = 0
    competing_candidate_ids: list[str] = field(default_factory=list)
    pairing_uniqueness_score: float = 1.0
    is_unambiguous: bool = True
    confidence_reduced_by_competition: bool = False

    # Best-partner competition analysis (Requirement 5)
    is_best_for_face1: bool = False
    is_best_for_face2: bool = False
    is_decisive_pairing: bool = False
    best_partner_selection_reasons: list[str] = field(default_factory=list)

    @property
    def has_opening_interruption(self) -> bool:
        return self.near_opening_primitives

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "primitive_handles": self.primitive_handles,
            "source_layers": self.source_layers,
            "source_dxf_types": self.source_dxf_types,
            "face1_coords": [[round(c[0], 1), round(c[1], 1)] for c in self.face1_coords],
            "face2_coords": [[round(c[0], 1), round(c[1], 1)] for c in self.face2_coords],
            "centerline_coords": [[round(c[0], 1), round(c[1], 1)] for c in self.centerline_coords],
            "length_mm": round(self.length_mm, 1),
            "axial_overlap_length_mm": round(self.axial_overlap_length_mm, 1),
            "thickness_mm": round(self.thickness_mm, 1),
            "face_separation_mm": round(self.face_separation_mm, 1),
            "span_ratio": round(self.span_ratio, 2),
            "confidence": round(self.confidence, 3),
            "confidence_band": self.confidence_band,
            "evidence": {k: round(v, 3) for k, v in self.evidence.items()},
            "rejection_reasons": self.rejection_reasons,
            "has_junction_evidence": self.has_junction_evidence,
            "near_opening_primitives": self.near_opening_primitives,
            "has_face_interval_gap": self.has_face_interval_gap,
            "is_transverse_or_end_cap": self.is_transverse_or_end_cap,
            "pairing_ambiguity": {
                "competing_candidates_face1": self.competing_candidates_face1,
                "competing_candidates_face2": self.competing_candidates_face2,
                "competing_candidate_ids": self.competing_candidate_ids,
                "pairing_uniqueness_score": round(self.pairing_uniqueness_score, 3),
                "is_unambiguous": self.is_unambiguous,
                "confidence_reduced_by_competition": self.confidence_reduced_by_competition,
                "is_best_for_face1": self.is_best_for_face1,
                "is_best_for_face2": self.is_best_for_face2,
                "is_decisive_pairing": self.is_decisive_pairing,
                "best_partner_selection_reasons": self.best_partner_selection_reasons,
            },
        }


@dataclass
class WallCandidateDiagnosticResult:
    """Complete diagnostic report of wall-candidate discovery."""
    filename: str
    total_linear_primitives: int
    recurring_offset_clusters: list[RecurringOffsetCluster]
    building_region_bounds: tuple[float, float, float, float]
    counts_by_confidence_band: dict[str, int]
    total_candidates: int
    candidates: list[WallCandidate]
    summary_diagnostics: dict[str, Any] = field(default_factory=dict)
    primitive_competition_analysis: dict[str, dict[str, Any]] = field(default_factory=dict)
    calibration_provenance: Optional[dict[str, Any]] = None

    # Backward compatibility alias
    @property
    def detected_thickness_clusters(self) -> list[RecurringOffsetCluster]:
        return self.recurring_offset_clusters

    def to_dict(self) -> dict[str, Any]:
        d = {
            "filename": self.filename,
            "total_linear_primitives": self.total_linear_primitives,
            "recurring_offset_clusters": [
                {
                    "nominal_offset_mm": round(tc.nominal_offset_mm, 1),
                    "cluster_discovery_support_count": tc.cluster_discovery_support_count,
                    "assigned_candidate_count": tc.assigned_candidate_count,
                    "candidate_counts_by_band": tc.candidate_counts_by_band,
                    "range_mm": [round(tc.min_offset_mm, 1), round(tc.max_offset_mm, 1)],
                    "architectural_interpretation": tc.architectural_interpretation,
                    "frequency": tc.frequency,
                }
                for tc in self.recurring_offset_clusters
            ],
            # Backward-compatible key
            "detected_thickness_clusters": [
                {
                    "nominal_thickness_mm": round(tc.nominal_offset_mm, 1),
                    "frequency": tc.frequency,
                    "cluster_discovery_support_count": tc.cluster_discovery_support_count,
                    "assigned_candidate_count": tc.assigned_candidate_count,
                    "range_mm": [round(tc.min_offset_mm, 1), round(tc.max_offset_mm, 1)],
                }
                for tc in self.recurring_offset_clusters
            ],
            "building_region_bounds": [round(b, 1) for b in self.building_region_bounds],
            "counts_by_confidence_band": self.counts_by_confidence_band,
            "total_candidates": self.total_candidates,
            "summary_diagnostics": self.summary_diagnostics,
            "primitive_competition_analysis": self.primitive_competition_analysis,
            "candidates": [c.to_dict() for c in self.candidates],
        }
        if self.calibration_provenance is not None:
            d["calibration_provenance"] = self.calibration_provenance
        return d


class WallCandidateDiscovery:
    """
    Data-driven wall candidate discovery engine.
    
    Examines normalized linear CAD primitives, infers data-driven recurring offsets,
    penalizes non-wall semantics, detects pairing ambiguity, and scores candidates.
    """

    EXCLUDED_LAYER_PATTERNS = [
        "FURN", "CASE", "SANR", "FIXT", "EQPM", "REINFORCE",
        "DIM", "NOTE", "TEXT", "ANNO", "DOOR", "WIND", "GLAZ",
    ]

    def __init__(
        self,
        min_wall_length_mm: float = 150.0,
        max_wall_thickness_mm: float = 650.0,
        min_wall_thickness_mm: float = 40.0,
        parallel_angle_tolerance_deg: float = 2.0,
        min_high_axial_overlap_mm: float = 500.0,
        min_high_span_ratio: float = 2.0,
        decisive_margin_threshold: float = 0.15,
        require_unambiguous_for_high: bool = True,
        calibration: Optional[Any] = None,
    ):
        self.min_wall_length_mm = min_wall_length_mm
        self.max_wall_thickness_mm = max_wall_thickness_mm
        self.min_wall_thickness_mm = min_wall_thickness_mm
        self.parallel_angle_tolerance_deg = parallel_angle_tolerance_deg
        self.min_high_axial_overlap_mm = min_high_axial_overlap_mm
        self.min_high_span_ratio = min_high_span_ratio
        self.decisive_margin_threshold = decisive_margin_threshold
        self.require_unambiguous_for_high = require_unambiguous_for_high
        self.calibration = calibration

    def discover(self, parsed_dxf: ParsedDXF, calibration: Optional[Any] = None) -> WallCandidateDiagnosticResult:
        """Execute read-only candidate discovery on a parsed DXF drawing."""
        if calibration is not None:
            self.calibration = calibration

        entities = parsed_dxf.entities

        # 1. Filter eligible linear primitives
        linear_entities = [
            e for e in entities
            if e.normalized_geometry is not None
            and e.normalized_geometry.geom_type == "LineString"
            and len(list(e.normalized_geometry.coords)) == 2
        ]

        # 2. Inferred building plan region bounds
        building_bounds = self._infer_building_region(entities, linear_entities)

        # 3. Detect data-driven recurring spacing/offset clusters
        offset_clusters = self._detect_offset_clusters(linear_entities, building_bounds)

        # 4. Discover parallel face candidate pairs using spatial index
        raw_candidates = self._find_wall_candidates(linear_entities, offset_clusters, building_bounds, entities)

        # 5. Compute best-partner analysis, pairing ambiguity diagnostics, and confidence bands (Phase 1.5C1B)
        final_candidates, primitive_competition = self._evaluate_pairing_ambiguity(raw_candidates)

        # 6. Cluster accounting: assign candidates and count confidence bands (Requirement 8)
        for tc in offset_clusters:
            matching = [c for c in final_candidates if abs(c.thickness_mm - tc.nominal_offset_mm) <= 15.0]
            tc.assigned_candidate_count = len(matching)
            tc.candidate_counts_by_band = dict(Counter(c.confidence_band for c in matching))

        # 7. Summarize counts by confidence band
        counts = {"HIGH": 0, "HIGH_AMBIGUOUS": 0, "MEDIUM": 0, "LOW": 0}
        for c in final_candidates:
            counts[c.confidence_band] = counts.get(c.confidence_band, 0) + 1

        # 8. Summary diagnostics (Requirement 7, 8, E)
        summary = self._compute_summary_diagnostics(final_candidates, offset_clusters, primitive_competition)

        calib_prov = self.calibration.to_provenance_dict() if (self.calibration and hasattr(self.calibration, "to_provenance_dict")) else None

        return WallCandidateDiagnosticResult(
            filename=parsed_dxf.filename,
            total_linear_primitives=len(linear_entities),
            recurring_offset_clusters=offset_clusters,
            building_region_bounds=building_bounds,
            counts_by_confidence_band=counts,
            total_candidates=len(final_candidates),
            candidates=final_candidates,
            summary_diagnostics=summary,
            primitive_competition_analysis=primitive_competition,
            calibration_provenance=calib_prov,
        )


    def _infer_building_region(
        self,
        all_entities: list[CADEntity],
        linear_entities: list[CADEntity],
    ) -> tuple[float, float, float, float]:
        """
        Infer the dense core building plan region boundary, filtering out sheet borders
        and distant peripheral text/title blocks.
        """
        opening_coords: list[tuple[float, float]] = []
        for e in all_entities:
            lay = e.original_layer.upper()
            sem_type_str = str(getattr(e, "semantic_type", "")).upper()
            if "DOOR" in lay or "WIND" in lay or "OPEN" in lay or lay == "A520" or "DOOR" in sem_type_str or "WINDOW" in sem_type_str:
                if e.normalized_geometry is not None and not e.normalized_geometry.is_empty:
                    b = e.normalized_geometry.bounds
                    opening_coords.extend([(b[0], b[1]), (b[2], b[3])])

        if opening_coords:
            xs = [p[0] for p in opening_coords]
            ys = [p[1] for p in opening_coords]
            margin = 1500.0  # 1.5m buffer
            return (min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin)

        if linear_entities:
            all_xs: list[float] = []
            all_ys: list[float] = []
            for e in linear_entities:
                b = e.normalized_geometry.bounds
                all_xs.extend([b[0], b[2]])
                all_ys.extend([b[1], b[3]])
            all_xs.sort()
            all_ys.sort()
            n = len(all_xs)
            return (all_xs[int(n * 0.05)], all_ys[int(n * 0.05)], all_xs[int(n * 0.95)], all_ys[int(n * 0.95)])

        return (0.0, 0.0, 10000.0, 10000.0)

    def _is_excluded_semantic(self, entity: CADEntity) -> tuple[bool, str]:
        """Check if an entity belongs to an explicitly excluded non-wall category."""
        if entity.semantic_type in ("DIMENSION", "TEXT"):
            return True, f"Native {entity.semantic_type} entity"

        lay_upper = entity.original_layer.upper()
        for pat in self.EXCLUDED_LAYER_PATTERNS:
            if pat in lay_upper:
                return True, f"Excluded layer pattern '{pat}' ({entity.original_layer})"

        return False, ""

    def _detect_offset_clusters(
        self,
        linear_entities: list[CADEntity],
        building_bounds: tuple[float, float, float, float],
    ) -> list[RecurringOffsetCluster]:
        """
        Data-driven detection of recurring line-spacing clusters in the drawing.
        """
        sample_lines: list[tuple[float, float, float, float, float, float, float]] = []
        for e in linear_entities:
            coords = list(e.normalized_geometry.coords)
            p1, p2 = coords[0], coords[1]
            dx, dy = p2[0] - p1[0], p2[1] - p1[1]
            length = math.hypot(dx, dy)
            if length < self.min_wall_length_mm:
                continue

            cx, cy = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
            if not (building_bounds[0] <= cx <= building_bounds[2] and building_bounds[1] <= cy <= building_bounds[3]):
                continue

            sample_lines.append((p1[0], p1[1], p2[0], p2[1], dx, dy, length))

        if len(sample_lines) < 2:
            return []

        separations: list[float] = []
        for i in range(len(sample_lines)):
            p1x, p1y, p2x, p2y, dx1, dy1, l1 = sample_lines[i]
            u1x, u1y = dx1 / l1, dy1 / l1
            for j in range(i + 1, min(i + 40, len(sample_lines))):
                q1x, q1y, q2x, q2y, dx2, dy2, l2 = sample_lines[j]
                u2x, u2y = dx2 / l2, dy2 / l2

                cos_theta = abs(u1x * u2x + u1y * u2y)
                if cos_theta < math.cos(math.radians(self.parallel_angle_tolerance_deg)):
                    continue

                dist_perp = abs(u1y * (q1x - p1x) - u1x * (q1y - p1y))
                if self.min_wall_thickness_mm <= dist_perp <= self.max_wall_thickness_mm:
                    t_q1 = (q1x - p1x) * u1x + (q1y - p1y) * u1y
                    t_q2 = (q2x - p1x) * u1x + (q2y - p1y) * u1y
                    min_q, max_q = min(t_q1, t_q2), max(t_q1, t_q2)
                    overlap = min(l1, max_q) - max(0.0, min_q)
                    if overlap >= self.min_wall_length_mm * 0.5:
                        separations.append(round(dist_perp, 1))

        if not separations:
            return []

        min_support = 1 if len(sample_lines) <= 20 else (2 if len(sample_lines) <= 50 else 3)
        bin_counts = Counter(round(s / 15.0) * 15.0 for s in separations)
        clusters: list[RecurringOffsetCluster] = []

        for nominal_bin, count in bin_counts.most_common(6):
            if count >= min_support:
                matching = [s for s in separations if abs(s - nominal_bin) <= 12.0]
                if matching:
                    avg_thick = sum(matching) / len(matching)
                    # Neutral architectural interpretation
                    interp = self._interpret_offset(avg_thick)
                    clusters.append(
                        RecurringOffsetCluster(
                            nominal_offset_mm=round(avg_thick, 1),
                            cluster_discovery_support_count=count,
                            frequency=count,
                            min_offset_mm=round(min(matching), 1),
                            max_offset_mm=round(max(matching), 1),
                            architectural_interpretation=interp,
                        )
                    )

        if not clusters and self.calibration and getattr(self.calibration, "thickness_bands", None):
            for b in self.calibration.thickness_bands:
                clusters.append(
                    RecurringOffsetCluster(
                        nominal_offset_mm=b.nominal_mm,
                        cluster_discovery_support_count=b.support_count,
                        frequency=b.support_count,
                        min_offset_mm=b.min_mm,
                        max_offset_mm=b.max_mm,
                        architectural_interpretation=b.interpretation,
                    )
                )

        clusters.sort(key=lambda c: -c.frequency)
        return clusters

    def _interpret_offset(self, offset_mm: float) -> str:
        """Assign neutral architectural interpretation to recurring geometric offsets."""
        if 200.0 <= offset_mm <= 260.0:
            return "Plausible primary wall-face separation (~9in masonry)"
        elif 100.0 <= offset_mm <= 140.0:
            return "Plausible partition wall-face separation (~4.5in half-brick)"
        elif 40.0 <= offset_mm <= 60.0:
            return "Plausible frame/mullion/casing offset (not confirmed wall)"
        elif 65.0 <= offset_mm <= 95.0:
            return "Plausible partition/panel offset (unconfirmed)"
        elif 280.0 <= offset_mm <= 330.0:
            return "Recurring ~300mm geometric offset (unconfirmed; requires longitudinal validation)"
        return "Recurring geometric offset (unconfirmed)"

    def _find_wall_candidates(
        self,
        linear_entities: list[CADEntity],
        offset_clusters: list[RecurringOffsetCluster],
        building_bounds: tuple[float, float, float, float],
        all_entities: list[CADEntity],
    ) -> list[WallCandidate]:
        """Find candidate pairs using STRtree index."""
        geoms = [e.normalized_geometry for e in linear_entities]
        tree = STRtree(geoms)

        # Collect opening geometries for precise locality check
        opening_geoms = [
            e.normalized_geometry for e in all_entities
            if e.normalized_geometry is not None
            and any(k in e.original_layer.upper() for k in ("DOOR", "WIND"))
        ]
        opening_tree = STRtree(opening_geoms) if opening_geoms else None

        seen_pairs: set[tuple[str, str]] = set()
        candidates: list[WallCandidate] = []

        endpoint_coords: list[tuple[float, float]] = []
        for e in linear_entities:
            c = list(e.normalized_geometry.coords)
            endpoint_coords.extend([c[0], c[-1]])

        for idx_a, entity_a in enumerate(linear_entities):
            geom_a = geoms[idx_a]
            coords_a = list(geom_a.coords)
            p1, p2 = coords_a[0], coords_a[1]
            dx_a, dy_a = p2[0] - p1[0], p2[1] - p1[1]
            len_a = math.hypot(dx_a, dy_a)

            candidate_indices = tree.query(geom_a.buffer(self.max_wall_thickness_mm))

            for idx_b in candidate_indices:
                if idx_a >= idx_b:
                    continue

                entity_b = linear_entities[idx_b]
                pair_key = tuple(sorted([entity_a.handle, entity_b.handle]))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                geom_b = geoms[idx_b]
                coords_b = list(geom_b.coords)
                q1, q2 = coords_b[0], coords_b[1]
                dx_b, dy_b = q2[0] - q1[0], q2[1] - q1[1]
                len_b = math.hypot(dx_b, dy_b)

                candidate = self._evaluate_pair(
                    entity_a, entity_b, p1, p2, q1, q2, len_a, len_b,
                    offset_clusters, building_bounds, endpoint_coords, opening_tree, opening_geoms
                )
                if candidate is not None:
                    candidates.append(candidate)

        return candidates

    def _evaluate_pair(
        self,
        entity_a: CADEntity,
        entity_b: CADEntity,
        p1: tuple[float, float],
        p2: tuple[float, float],
        q1: tuple[float, float],
        q2: tuple[float, float],
        len_a: float,
        len_b: float,
        offset_clusters: list[RecurringOffsetCluster],
        building_bounds: tuple[float, float, float, float],
        all_endpoints: list[tuple[float, float]],
        opening_tree: Optional[STRtree],
        opening_geoms: list[sg.base.BaseGeometry],
    ) -> Optional[WallCandidate]:
        """Evaluate a pair of linear primitives for wall-candidate candidacy."""
        if len_a < self.min_wall_length_mm or len_b < self.min_wall_length_mm:
            return None

        dx_a, dy_a = p2[0] - p1[0], p2[1] - p1[1]
        u1x, u1y = dx_a / len_a, dy_a / len_a

        dx_b, dy_b = q2[0] - q1[0], q2[1] - q1[1]
        u2x, u2y = dx_b / len_b, dy_b / len_b

        # 1. Parallelism Check
        cos_theta = abs(u1x * u2x + u1y * u2y)
        min_cos = math.cos(math.radians(self.parallel_angle_tolerance_deg))
        if cos_theta < min_cos:
            return None

        parallel_conf = (cos_theta - min_cos) / (1.0 - min_cos) if min_cos < 1.0 else 1.0

        # 2. Perpendicular Separation (Offset)
        dist_q1 = abs(u1y * (q1[0] - p1[0]) - u1x * (q1[1] - p1[1]))
        dist_q2 = abs(u1y * (q2[0] - p1[0]) - u1x * (q2[1] - p1[1]))
        avg_dist = (dist_q1 + dist_q2) / 2.0

        if not (self.min_wall_thickness_mm <= avg_dist <= self.max_wall_thickness_mm):
            return None

        # 3. Axial 1D Overlap
        t_q1 = (q1[0] - p1[0]) * u1x + (q1[1] - p1[1]) * u1y
        t_q2 = (q2[0] - p1[0]) * u1x + (q2[1] - p1[1]) * u1y
        min_q, max_q = min(t_q1, t_q2), max(t_q1, t_q2)
        overlap_len = min(len_a, max_q) - max(0.0, min_q)

        if overlap_len < self.min_wall_length_mm * 0.5:
            return None

        overlap_conf = min(1.0, overlap_len / max(len_a, len_b))

        # 4. Offset Cluster Proximity Confidence
        best_cluster_diff = float("inf")
        for tc in offset_clusters:
            diff = abs(avg_dist - tc.nominal_offset_mm)
            if diff < best_cluster_diff:
                best_cluster_diff = diff

        offset_conf = max(0.0, 1.0 - (best_cluster_diff / 50.0))

        # 5. Semantic Exclusion Check
        is_ex_a, reason_a = self._is_excluded_semantic(entity_a)
        is_ex_b, reason_b = self._is_excluded_semantic(entity_b)

        rejection_reasons: list[str] = []
        semantic_conf = 1.0

        if is_ex_a:
            rejection_reasons.append(f"Entity {entity_a.handle}: {reason_a}")
            semantic_conf *= 0.3
        if is_ex_b:
            rejection_reasons.append(f"Entity {entity_b.handle}: {reason_b}")
            semantic_conf *= 0.3

        # 6. Building Region Membership Check
        mid_x = (p1[0] + p2[0] + q1[0] + q2[0]) / 4.0
        mid_y = (p1[1] + p2[1] + q1[1] + q2[1]) / 4.0
        in_region = (
            building_bounds[0] <= mid_x <= building_bounds[2]
            and building_bounds[1] <= mid_y <= building_bounds[3]
        )

        region_conf = 1.0 if in_region else 0.0
        if not in_region:
            rejection_reasons.append("Located outside inferred dense building-plan region")

        is_border = len_a > 15000.0 or len_b > 15000.0
        if is_border:
            rejection_reasons.append("Exceeds standard building wall length (sheet border candidate)")

        # 7. Check Junction and Continuity Evidence
        has_junction = False
        junction_conf = 0.5
        for ep in [p1, p2, q1, q2]:
            near_count = sum(1 for o_ep in all_endpoints if 5.0 < math.hypot(ep[0] - o_ep[0], ep[1] - o_ep[1]) <= avg_dist * 1.5)
            if near_count >= 1:
                has_junction = True
                junction_conf = 0.85
                break

        # Compute Centerline Coordinates
        t_start = max(0.0, min_q)
        t_end = min(len_a, max_q)
        offset = avg_dist / 2.0

        nx = -u1y if (q1[0] - p1[0]) * (-u1y) + (q1[1] - p1[1]) * u1x > 0 else u1y
        ny = u1x if (q1[0] - p1[0]) * (-u1y) + (q1[1] - p1[1]) * u1x > 0 else -u1x

        c_start = (p1[0] + t_start * u1x + offset * nx, p1[1] + t_start * u1y + offset * ny)
        c_end = (p1[0] + t_end * u1x + offset * nx, p1[1] + t_end * u1y + offset * ny)

        # 8. Corrected Opening Evidence (Requirement C: Locality & Corridor Check)
        near_opening = False
        if opening_tree is not None and opening_geoms:
            # Create a tight corridor envelope around the candidate centerline
            cl_line = sg.LineString([c_start, c_end])
            corridor = cl_line.buffer(avg_dist * 0.75)
            matching_openings = opening_tree.query(corridor)
            for op_idx in matching_openings:
                op_geom = opening_geoms[op_idx]
                if corridor.intersects(op_geom):
                    near_opening = True
                    break

        # Compute Span Ratio (Requirement 1)
        span_ratio = round(overlap_len / avg_dist, 3) if avg_dist > 0.0 else 0.0

        evidence = {
            "parallelism": parallel_conf,
            "thickness": offset_conf,
            "overlap": overlap_conf,
            "continuity": junction_conf,
            "region": region_conf,
            "semantic": semantic_conf,
            "span_ratio": span_ratio,
        }

        # near_opening_primitives is DIAGNOSTIC ONLY and adds 0.0 to confidence (Requirement 6)
        base_confidence = (
            0.20 * parallel_conf
            + 0.35 * offset_conf
            + 0.20 * overlap_conf
            + 0.15 * junction_conf
            + 0.10 * region_conf
        )
        total_confidence = base_confidence * semantic_conf

        if is_border or not in_region:
            total_confidence *= 0.3

        cand_id = self._generate_candidate_id(entity_a.handle, entity_b.handle, avg_dist)

        return WallCandidate(
            id=cand_id,
            primitive_handles=[entity_a.handle, entity_b.handle],
            source_layers=sorted(list({entity_a.original_layer, entity_b.original_layer})),
            source_dxf_types=sorted(list({entity_a.entity_type, entity_b.entity_type})),
            face1_coords=[p1, p2],
            face2_coords=[q1, q2],
            centerline_coords=[c_start, c_end],
            length_mm=overlap_len,
            thickness_mm=avg_dist,
            confidence=total_confidence,
            confidence_band="LOW",  # Will be assigned in _evaluate_pairing_ambiguity
            evidence=evidence,
            rejection_reasons=rejection_reasons,
            has_junction_evidence=has_junction,
            near_opening_primitives=near_opening,
            has_face_interval_gap=False,
            span_ratio=span_ratio,
            axial_overlap_length_mm=overlap_len,
            face_separation_mm=avg_dist,
        )

    def _evaluate_pairing_ambiguity(
        self,
        candidates: list[WallCandidate],
    ) -> tuple[list[WallCandidate], dict[str, dict[str, Any]]]:
        """
        Evaluate pairing ambiguity, compute best-partner competition analysis (Requirement 5),
        penalize competing partners, and assign refined confidence bands (Requirement 2, 3, 4).
        """
        handle_to_cands: dict[str, list[WallCandidate]] = defaultdict(list)
        for c in candidates:
            for h in c.primitive_handles:
                handle_to_cands[h].append(c)

        # 1. Best-Partner Competition Analysis per primitive (Requirement 5)
        primitive_competition: dict[str, dict[str, Any]] = {}
        for h, cands in handle_to_cands.items():
            sorted_cands = sorted(cands, key=lambda c: (-c.confidence, -c.span_ratio, -c.length_mm))
            best = sorted_cands[0]
            second_best = sorted_cands[1] if len(sorted_cands) > 1 else None

            if second_best is not None:
                margin = round(best.confidence - second_best.confidence, 3)
                is_decisive = margin >= self.decisive_margin_threshold
                reasons: list[str] = []
                if best.span_ratio > second_best.span_ratio:
                    reasons.append(f"Superior span ratio ({best.span_ratio:.2f} vs {second_best.span_ratio:.2f})")
                elif best.span_ratio < second_best.span_ratio:
                    reasons.append(f"Lower span ratio than competitor ({best.span_ratio:.2f} vs {second_best.span_ratio:.2f})")

                if best.length_mm > second_best.length_mm:
                    reasons.append(f"Greater axial overlap ({best.length_mm:.1f}mm vs {second_best.length_mm:.1f}mm)")
                elif best.length_mm < second_best.length_mm:
                    reasons.append(f"Shorter axial overlap than competitor ({best.length_mm:.1f}mm vs {second_best.length_mm:.1f}mm)")

                if abs(best.thickness_mm - second_best.thickness_mm) > 5.0:
                    reasons.append(f"Offset difference ({best.thickness_mm:.1f}mm vs {second_best.thickness_mm:.1f}mm)")

                if is_decisive:
                    reasons.append(f"Decisive confidence margin ({margin:.3f} >= {self.decisive_margin_threshold})")
                else:
                    reasons.append(f"Indecisive margin ({margin:.3f} < {self.decisive_margin_threshold})")
            else:
                margin = round(best.confidence, 3)
                is_decisive = True
                reasons = ["Unique pairing candidate for primitive"]

            primitive_competition[h] = {
                "primitive_handle": h,
                "candidate_count": len(sorted_cands),
                "best_candidate_id": best.id,
                "second_best_candidate_id": second_best.id if second_best else None,
                "confidence_margin": margin,
                "is_decisive": is_decisive,
                "reasons": reasons,
            }

        # 2. Candidate Ambiguity and Partner Analysis
        for c in candidates:
            h1, h2 = c.primitive_handles[0], c.primitive_handles[1]
            comp_1 = [o.id for o in handle_to_cands[h1] if o.id != c.id]
            comp_2 = [o.id for o in handle_to_cands[h2] if o.id != c.id]

            c.competing_candidates_face1 = len(comp_1)
            c.competing_candidates_face2 = len(comp_2)
            c.competing_candidate_ids = sorted(list(set(comp_1 + comp_2)))

            total_comp = len(comp_1) + len(comp_2)
            c.is_unambiguous = (total_comp == 0)
            c.pairing_uniqueness_score = 1.0 / (1.0 + 0.35 * total_comp)

            # Best-partner associations
            c.is_best_for_face1 = (primitive_competition[h1]["best_candidate_id"] == c.id)
            c.is_best_for_face2 = (primitive_competition[h2]["best_candidate_id"] == c.id)
            c.is_decisive_pairing = (
                primitive_competition[h1]["is_decisive"]
                and primitive_competition[h2]["is_decisive"]
            )

            if c.is_best_for_face1 and c.is_best_for_face2:
                c.best_partner_selection_reasons = primitive_competition[h1]["reasons"]
            elif c.is_best_for_face1:
                c.best_partner_selection_reasons = primitive_competition[h1]["reasons"]
            elif c.is_best_for_face2:
                c.best_partner_selection_reasons = primitive_competition[h2]["reasons"]
            else:
                c.best_partner_selection_reasons = ["Declined: not the preferred candidate for either face"]

            # Penalize confidence if competing partners exist
            if total_comp > 0:
                c.confidence_reduced_by_competition = True
                if c.is_best_for_face1 and c.is_best_for_face2:
                    c.confidence = c.confidence * (0.65 + 0.35 * c.pairing_uniqueness_score)
                elif c.is_best_for_face1 or c.is_best_for_face2:
                    c.confidence = c.confidence * (0.50 + 0.35 * c.pairing_uniqueness_score)
                else:
                    c.confidence = c.confidence * 0.40 * c.pairing_uniqueness_score
                    if not any("superseded" in r.lower() for r in c.rejection_reasons):
                        c.rejection_reasons.append("Superseded by higher-confidence competitor for both primitives")

            # 3. Transverse Detail / End Cap / Jamb check (Requirement 3)
            # length_mm <= thickness_mm or span_ratio < 1.0
            if c.length_mm <= c.thickness_mm or c.span_ratio < 1.0:
                c.is_transverse_or_end_cap = True
                if not any("transverse" in r.lower() or "end cap" in r.lower() for r in c.rejection_reasons):
                    c.rejection_reasons.append("Likely transverse detail, end cap, or jamb (length <= thickness or span_ratio < 1.0)")

            # 4. Longitudinal wall face criteria for HIGH confidence (Requirement 2)
            has_longitudinal_evidence = (
                c.length_mm >= self.min_high_axial_overlap_mm
                and c.span_ratio >= self.min_high_span_ratio
                and (c.has_junction_evidence or c.length_mm >= 1500.0)
                and not c.is_transverse_or_end_cap
            )

            # 5. Assign Confidence Band (Requirement 4)
            if c.confidence >= 0.75 and not c.rejection_reasons and has_longitudinal_evidence:
                if c.is_unambiguous:
                    c.confidence_band = "HIGH"
                else:
                    # Ambiguous with strong longitudinal evidence
                    if self.require_unambiguous_for_high:
                        c.confidence_band = "HIGH_AMBIGUOUS"
                    else:
                        if c.is_decisive_pairing and c.is_best_for_face1 and c.is_best_for_face2:
                            c.confidence_band = "HIGH"
                        else:
                            c.confidence_band = "HIGH_AMBIGUOUS"
            elif c.confidence >= 0.50 and not (c.confidence_reduced_by_competition and c.pairing_uniqueness_score < 0.40):
                c.confidence_band = "MEDIUM"
            else:
                c.confidence_band = "LOW"
                if not c.rejection_reasons:
                    if c.pairing_uniqueness_score < 0.70 and c.confidence < 0.50:
                        c.rejection_reasons.append("High pairing competition/ambiguity")
                    else:
                        c.rejection_reasons.append("Low combined multi-factor confidence")

        candidates.sort(key=lambda c: (-c.confidence, -c.length_mm))
        return candidates, primitive_competition

    def _compute_summary_diagnostics(
        self,
        candidates: list[WallCandidate],
        offset_clusters: list[RecurringOffsetCluster],
        primitive_competition: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        """Compute summary statistics for diagnostics report (Requirement 7, 8, E)."""
        high_cands = [c for c in candidates if c.confidence_band == "HIGH"]
        high_ambig_cands = [c for c in candidates if c.confidence_band == "HIGH_AMBIGUOUS"]
        high_prims: set[str] = set()
        prim_high_counts: Counter[str] = Counter()

        for c in high_cands:
            for h in c.primitive_handles:
                high_prims.add(h)
                prim_high_counts[h] += 1

        multi_high_prims = [h for h, cnt in prim_high_counts.items() if cnt > 1]
        max_multiplicity = max(prim_high_counts.values()) if prim_high_counts else 0

        unambiguous_count = sum(1 for c in candidates if c.is_unambiguous)
        ambiguous_count = len(candidates) - unambiguous_count

        layer_comb_counts = Counter(
            "+".join(c.source_layers) for c in candidates
        )

        offset_band_counts: dict[str, dict[str, Any]] = {}
        for tc in offset_clusters:
            key = f"{tc.nominal_offset_mm}mm"
            matching_cands = [
                c for c in candidates
                if abs(c.thickness_mm - tc.nominal_offset_mm) <= 15.0
            ]
            by_band = Counter(c.confidence_band for c in matching_cands)
            offset_band_counts[key] = {
                "nominal_offset_mm": tc.nominal_offset_mm,
                "cluster_discovery_support_count": tc.cluster_discovery_support_count,
                "assigned_candidate_count": len(matching_cands),
                "counts_by_confidence_band": {
                    "HIGH": by_band.get("HIGH", 0),
                    "HIGH_AMBIGUOUS": by_band.get("HIGH_AMBIGUOUS", 0),
                    "MEDIUM": by_band.get("MEDIUM", 0),
                    "LOW": by_band.get("LOW", 0),
                },
                "architectural_interpretation": tc.architectural_interpretation,
            }

        opening_prox_counts = {
            "near_opening_true": sum(1 for c in candidates if c.near_opening_primitives),
            "near_opening_false": sum(1 for c in candidates if not c.near_opening_primitives),
        }

        # Cluster ~298.5mm specific diagnostic evaluation (Requirement 7)
        cands_298 = [c for c in candidates if abs(c.thickness_mm - 298.5) <= 15.0]
        cands_298_short = sum(1 for c in cands_298 if c.length_mm < 300.0)
        cands_298_le_thick = sum(1 for c in cands_298 if c.length_mm <= c.thickness_mm)
        cands_298_unambiguous = sum(1 for c in cands_298 if c.is_unambiguous)
        cands_298_remain_high = sum(1 for c in cands_298 if c.confidence_band == "HIGH")
        cands_298_high_ambig = sum(1 for c in cands_298 if c.confidence_band == "HIGH_AMBIGUOUS")
        cands_298_med = sum(1 for c in cands_298 if c.confidence_band == "MEDIUM")
        cands_298_low = sum(1 for c in cands_298 if c.confidence_band == "LOW")

        cluster_298_eval = {
            "nominal_offset_mm": 298.5,
            "total_assigned_candidates": len(cands_298),
            "shorter_than_300mm_count": cands_298_short,
            "length_le_thickness_count": cands_298_le_thick,
            "unambiguous_count": cands_298_unambiguous,
            "remain_high_count": cands_298_remain_high,
            "high_ambiguous_count": cands_298_high_ambig,
            "medium_count": cands_298_med,
            "low_count": cands_298_low,
            "assessment": (
                "Cluster consists predominantly of short transverse geometry or end caps"
                if cands_298_le_thick > len(cands_298) * 0.5
                else "Cluster contains mixed longitudinal and transverse geometry"
            ),
        }

        # Longitudinal span ranges for HIGH candidates
        high_lens = [c.length_mm for c in high_cands]
        high_spans = [c.span_ratio for c in high_cands]
        high_len_range = [round(min(high_lens), 1), round(max(high_lens), 1)] if high_lens else [0.0, 0.0]
        high_span_range = [round(min(high_spans), 2), round(max(high_spans), 2)] if high_spans else [0.0, 0.0]

        # Best-partner competition statistics
        decisive_count = sum(1 for p in primitive_competition.values() if p["is_decisive"])
        indecisive_count = len(primitive_competition) - decisive_count

        return {
            "high_candidate_count": len(high_cands),
            "high_candidate_unambiguous_count": sum(1 for c in high_cands if c.is_unambiguous),
            "high_candidate_unique_primitive_count": len(high_prims),
            "high_candidate_length_range_mm": high_len_range,
            "high_candidate_span_ratio_range": high_span_range,
            "high_ambiguous_candidate_count": len(high_ambig_cands),
            "primitives_in_multiple_high_candidates": len(multi_high_prims),
            "max_candidate_multiplicity": max_multiplicity,
            "unambiguous_candidate_count": unambiguous_count,
            "ambiguous_candidate_count": ambiguous_count,
            "decisive_partner_stats": {
                "primitives_evaluated": len(primitive_competition),
                "decisive_partner_count": decisive_count,
                "indecisive_competition_count": indecisive_count,
            },
            "cluster_298_evaluation": cluster_298_eval,
            "candidate_counts_by_source_layer_combination": dict(layer_comb_counts.most_common(10)),
            "candidate_counts_by_offset_cluster_and_band": offset_band_counts,
            "provisional_opening_proximity_counts": opening_prox_counts,
        }

    def _generate_candidate_id(self, handle_a: str, handle_b: str, thickness: float) -> str:
        """Deterministic ID: CAND-WALL-{h1}_{h2}-{hash}"""
        handles_str = "_".join(sorted([str(handle_a).upper(), str(handle_b).upper()]))
        payload = f"{handles_str}|{round(thickness, 1)}"
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:6].upper()
        return f"CAND-WALL-{handles_str}-{digest}"


class WallCandidateVisualizer:
    """
    Renders high-quality vector SVG visual diagnostics overlays.
    
    Cropped tightly to inferred building region with aspect-ratio preservation.
    Generates distinct overlays for high, high+medium, rejected/low, and labeled detail.
    """

    @staticmethod
    def render_svg_overlays(
        parsed_dxf: ParsedDXF,
        diagnostic_result: WallCandidateDiagnosticResult,
        base_output_path: str,
    ) -> dict[str, str]:
        """
        Generate multiple focused SVG overlays:
        1. Base overview (HIGH + MEDIUM)
        2. HIGH only
        3. HIGH + MEDIUM
        4. REJECTED / LOW only
        5. LABELED detail version
        """
        output_dir = os.path.dirname(os.path.abspath(base_output_path))
        base_name = os.path.splitext(os.path.basename(base_output_path))[0]
        # Clean any trailing suffix
        if base_name.endswith("_wall_candidates"):
            clean_base = base_name
        else:
            clean_base = f"{base_name}_wall_candidates"

        paths = {
            "overview": os.path.join(output_dir, f"{clean_base}.svg"),
            "high_only": os.path.join(output_dir, f"{clean_base}_high.svg"),
            "high_medium": os.path.join(output_dir, f"{clean_base}_high_medium.svg"),
            "rejected_only": os.path.join(output_dir, f"{clean_base}_rejected.svg"),
            "labeled_detail": os.path.join(output_dir, f"{clean_base}_labeled.svg"),
        }

        # 1. Base overview (HIGH + HIGH_AMBIGUOUS + MEDIUM)
        WallCandidateVisualizer._render_single_svg(
            parsed_dxf, diagnostic_result, paths["overview"],
            include_bands=["HIGH", "HIGH_AMBIGUOUS", "MEDIUM"], labeled=False
        )

        # 2. HIGH only (Strictly unambiguous longitudinal wall faces)
        WallCandidateVisualizer._render_single_svg(
            parsed_dxf, diagnostic_result, paths["high_only"],
            include_bands=["HIGH"], labeled=False
        )

        # 3. HIGH + MEDIUM (Includes HIGH, HIGH_AMBIGUOUS, MEDIUM)
        WallCandidateVisualizer._render_single_svg(
            parsed_dxf, diagnostic_result, paths["high_medium"],
            include_bands=["HIGH", "HIGH_AMBIGUOUS", "MEDIUM"], labeled=False
        )

        # 4. REJECTED only
        WallCandidateVisualizer._render_single_svg(
            parsed_dxf, diagnostic_result, paths["rejected_only"],
            include_bands=["LOW"], labeled=False
        )

        # 5. LABELED detail version (HIGH only labeled)
        WallCandidateVisualizer._render_single_svg(
            parsed_dxf, diagnostic_result, paths["labeled_detail"],
            include_bands=["HIGH"], labeled=True
        )

        return paths

    @staticmethod
    def render_svg(
        parsed_dxf: ParsedDXF,
        diagnostic_result: WallCandidateDiagnosticResult,
        output_svg_path: str,
    ) -> None:
        """Backward-compatible entry point rendering the full overlay set."""
        WallCandidateVisualizer.render_svg_overlays(parsed_dxf, diagnostic_result, output_svg_path)

    @staticmethod
    def _render_single_svg(
        parsed_dxf: ParsedDXF,
        diagnostic_result: WallCandidateDiagnosticResult,
        output_svg_path: str,
        include_bands: list[str],
        labeled: bool = False,
    ) -> None:
        all_entities = parsed_dxf.entities

        # Requirement A: Crop to inferred building-core bounds with an 8% margin
        bb = diagnostic_result.building_region_bounds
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

        # SVG header
        title_suffix = " & ".join(include_bands)
        if labeled:
            title_suffix += " (LABELED DETAIL)"

        svg_parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {viewbox_w:.1f} {viewbox_h:.1f}" '
            f'width="100%" height="100%" style="background-color: #0f172a; font-family: ui-monospace, SFMono-Regular, monospace;">',
            '<defs>',
            '  <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">',
            '    <feGaussianBlur stdDeviation="2.5" result="blur" />',
            '    <feMerge>',
            '      <feMergeNode in="blur" />',
            '      <feMergeNode in="SourceGraphic" />',
            '    </feMerge>',
            '  </filter>',
            '</defs>',
            '<!-- Group 1: Original Drawing Geometry (Faint Grey) -->',
            '<g id="original_drawing" stroke="#475569" stroke-width="0.75" opacity="0.40" fill="none">',
        ]

        # Draw original plan primitives that intersect the building viewport
        for e in all_entities:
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

        # Group 2: Building Core Boundary
        p_tl = to_svg(bb[0], bb[3])
        p_br = to_svg(bb[2], bb[1])
        rw = abs(p_br[0] - p_tl[0])
        rh = abs(p_br[1] - p_tl[1])
        svg_parts.extend([
            '<!-- Group 2: Inferred Building Region Boundary -->',
            f'<rect x="{p_tl[0]}" y="{p_tl[1]}" width="{rw}" height="{rh}" '
            'fill="none" stroke="#38bdf8" stroke-dasharray="8,6" stroke-width="1.8" opacity="0.75" />',
            f'<text x="{p_tl[0] + 12}" y="{p_tl[1] + 24}" fill="#38bdf8" font-size="12" font-weight="bold">INFERRED BUILDING CORE BOUNDARY</text>',
        ])

        # Group 3: Wall Candidates
        svg_parts.append('<!-- Group 3: Wall Candidates -->')

        color_map = {
            "HIGH": "#10b981",            # Emerald Green
            "HIGH_AMBIGUOUS": "#06b6d4",  # Cyan
            "MEDIUM": "#f59e0b",          # Amber
            "LOW": "#ef4444",             # Red
        }

        # Filter candidates for this overlay
        filtered = [c for c in diagnostic_result.candidates if c.confidence_band in include_bands]

        # Draw LOW candidates (if included)
        if "LOW" in include_bands:
            for cand in filtered:
                if cand.confidence_band != "LOW":
                    continue
                color = color_map["LOW"]
                for f in [cand.face1_coords, cand.face2_coords]:
                    p1 = to_svg(f[0][0], f[0][1])
                    p2 = to_svg(f[1][0], f[1][1])
                    svg_parts.append(
                        f'  <line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" '
                        f'stroke="{color}" stroke-width="1.2" opacity="0.5" />'
                    )

        # Draw MEDIUM candidates (if included)
        if "MEDIUM" in include_bands:
            for cand in filtered:
                if cand.confidence_band != "MEDIUM":
                    continue
                color = color_map["MEDIUM"]
                for f in [cand.face1_coords, cand.face2_coords]:
                    p1 = to_svg(f[0][0], f[0][1])
                    p2 = to_svg(f[1][0], f[1][1])
                    svg_parts.append(
                        f'  <line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" '
                        f'stroke="{color}" stroke-width="2.2" opacity="0.85" />'
                    )
                cp1 = to_svg(cand.centerline_coords[0][0], cand.centerline_coords[0][1])
                cp2 = to_svg(cand.centerline_coords[1][0], cand.centerline_coords[1][1])
                svg_parts.append(
                    f'  <line x1="{cp1[0]}" y1="{cp1[1]}" x2="{cp2[0]}" y2="{cp2[1]}" '
                    f'stroke="{color}" stroke-dasharray="4,4" stroke-width="1.0" opacity="0.75" />'
                )

        # Draw HIGH_AMBIGUOUS candidates (if included)
        if "HIGH_AMBIGUOUS" in include_bands:
            for cand in filtered:
                if cand.confidence_band != "HIGH_AMBIGUOUS":
                    continue
                color = color_map["HIGH_AMBIGUOUS"]
                for f in [cand.face1_coords, cand.face2_coords]:
                    p1 = to_svg(f[0][0], f[0][1])
                    p2 = to_svg(f[1][0], f[1][1])
                    svg_parts.append(
                        f'  <line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" '
                        f'stroke="{color}" stroke-dasharray="6,3" stroke-width="2.6" opacity="0.90" />'
                    )
                cp1 = to_svg(cand.centerline_coords[0][0], cand.centerline_coords[0][1])
                cp2 = to_svg(cand.centerline_coords[1][0], cand.centerline_coords[1][1])
                svg_parts.append(
                    f'  <line x1="{cp1[0]}" y1="{cp1[1]}" x2="{cp2[0]}" y2="{cp2[1]}" '
                    f'stroke="{color}" stroke-dasharray="4,4" stroke-width="1.2" opacity="0.80" />'
                )

        # Draw HIGH candidates (if included)
        if "HIGH" in include_bands:
            for cand in filtered:
                if cand.confidence_band != "HIGH":
                    continue
                color = color_map["HIGH"]
                for f in [cand.face1_coords, cand.face2_coords]:
                    p1 = to_svg(f[0][0], f[0][1])
                    p2 = to_svg(f[1][0], f[1][1])
                    svg_parts.append(
                        f'  <line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" '
                        f'stroke="{color}" stroke-width="3.2" opacity="0.95" />'
                    )
                cp1 = to_svg(cand.centerline_coords[0][0], cand.centerline_coords[0][1])
                cp2 = to_svg(cand.centerline_coords[1][0], cand.centerline_coords[1][1])
                svg_parts.append(
                    f'  <line x1="{cp1[0]}" y1="{cp1[1]}" x2="{cp2[0]}" y2="{cp2[1]}" '
                    f'stroke="#34d399" stroke-dasharray="5,3" stroke-width="1.6" opacity="0.95" />'
                )

                if cand.has_junction_evidence:
                    jp = to_svg(cand.centerline_coords[0][0], cand.centerline_coords[0][1])
                    svg_parts.append(f'  <circle cx="{jp[0]}" cy="{jp[1]}" r="3.5" fill="#6ee7b7" />')

                # Labels for detail view
                if labeled:
                    lbl_x = (cp1[0] + cp2[0]) / 2.0
                    lbl_y = (cp1[1] + cp2[1]) / 2.0
                    short_id = cand.id.split("-")[-1]
                    svg_parts.append(
                        f'  <text x="{lbl_x}" y="{lbl_y - 4}" fill="#a7f3d0" font-size="8" font-weight="bold">{short_id} ({round(cand.thickness_mm)}mm, sr={round(cand.span_ratio, 1)})</text>'
                    )

        # Legend and Statistics Overlay
        clusters_summary = ", ".join(f"{c.nominal_offset_mm}mm ({c.frequency}x)" for c in diagnostic_result.recurring_offset_clusters[:3])
        legend_h = 240
        svg_parts.extend([
            '<!-- Group 4: Diagnostic Legend & Metrics -->',
            '<g id="legend" transform="translate(24, 24)">',
            f'  <rect width="470" height="{legend_h}" rx="8" fill="#1e293b" opacity="0.94" stroke="#334155" stroke-width="1.5" />',
            f'  <text x="18" y="28" fill="#f8fafc" font-size="13" font-weight="bold">WALL CANDIDATES: {parsed_dxf.filename} [{title_suffix}]</text>',
            f'  <text x="18" y="48" fill="#94a3b8" font-size="10">Recurring Offsets: {clusters_summary}</text>',
            f'  <text x="18" y="64" fill="#94a3b8" font-size="10">Displayed Candidates: {len(filtered)} / {diagnostic_result.total_candidates}</text>',
            '  <line x1="18" y1="74" x2="452" y2="74" stroke="#334155" stroke-width="1" />',
            '  <circle cx="28" cy="94" r="5.5" fill="#10b981" />',
            f'  <text x="42" y="98" fill="#10b981" font-size="11" font-weight="bold">HIGH (Unambiguous, Span &gt;= 2.0): {diagnostic_result.counts_by_confidence_band.get("HIGH", 0)} pairs</text>',
            '  <circle cx="28" cy="118" r="5.5" fill="#06b6d4" />',
            f'  <text x="42" y="122" fill="#06b6d4" font-size="11" font-weight="bold">HIGH_AMBIGUOUS (Competing Partners): {diagnostic_result.counts_by_confidence_band.get("HIGH_AMBIGUOUS", 0)} pairs</text>',
            '  <circle cx="28" cy="142" r="5.5" fill="#f59e0b" />',
            f'  <text x="42" y="146" fill="#f59e0b" font-size="11" font-weight="bold">MEDIUM Confidence: {diagnostic_result.counts_by_confidence_band.get("MEDIUM", 0)} pairs</text>',
            '  <circle cx="28" cy="166" r="5.5" fill="#ef4444" />',
            f'  <text x="42" y="170" fill="#ef4444" font-size="11" font-weight="bold">LOW / Rejected: {diagnostic_result.counts_by_confidence_band.get("LOW", 0)} pairs</text>',
            '  <line x1="18" y1="182" x2="452" y2="182" stroke="#334155" stroke-width="1" />',
            f'  <text x="18" y="198" fill="#cbd5e1" font-size="10">Unambiguous Candidates: {diagnostic_result.summary_diagnostics.get("unambiguous_candidate_count", 0)} | Ambiguous: {diagnostic_result.summary_diagnostics.get("ambiguous_candidate_count", 0)}</text>',
            f'  <text x="18" y="214" fill="#94a3b8" font-size="10">Longitudinal HIGH Length Range: {diagnostic_result.summary_diagnostics.get("high_candidate_length_range_mm", [0, 0])} mm</text>',
            f'  <text x="18" y="230" fill="#94a3b8" font-size="10">Viewport: Inferred Core Building (cropped 8% margin)</text>',
            '</g>',
            '</svg>',
        ])

        os.makedirs(os.path.dirname(os.path.abspath(output_svg_path)), exist_ok=True)
        with open(output_svg_path, "w", encoding="utf-8") as f:
            f.write("\n".join(svg_parts))
