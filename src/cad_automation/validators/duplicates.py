"""Duplicate and collinear overlap geometry validator.

Distinguishes:
A. Exact duplicate lines
B. Near-duplicate coincident lines
C. Partial collinear overlaps
D. Legitimate parallel wall faces (e.g. 150 mm apart)
"""

import math
from typing import Optional
import shapely.geometry as sg
from shapely.strtree import STRtree

from cad_automation.models.geometry import CADEntity
from cad_automation.models.issue import (
    ValidationIssue,
    IssueCategory,
    IssueSeverity,
    IssueFixability,
)
from cad_automation.validators.base import BaseValidator, ValidationContext


class DuplicateValidator(BaseValidator):
    """
    Validates drawing geometry for duplicate and overlapping elements
    using spatial indexing (STRtree) and rigorous collinear interval analysis.
    """

    def validate(self, context: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        tol = context.config.tolerances

        # We inspect entities that have linear geometry (LineString)
        linear_entities = [
            e for e in context.all_entities
            if e.normalized_geometry is not None and e.normalized_geometry.geom_type == "LineString"
        ]

        if len(linear_entities) < 2:
            return issues

        # Build spatial index for linear geometries
        geoms = [e.normalized_geometry for e in linear_entities]
        tree = STRtree(geoms)

        seen_pairs: set[tuple[int, int]] = set()

        for idx_a, entity_a in enumerate(linear_entities):
            geom_a = geoms[idx_a]
            coords_a = list(geom_a.coords)
            if len(coords_a) != 2:
                continue

            # Query nearby candidates within search envelope (tight threshold)
            buffer_dist = max(tol.duplicate_distance_tolerance_mm, tol.snap_tolerance_mm) * 2.0
            candidate_indices = tree.query(geom_a.buffer(buffer_dist))

            for idx_b in candidate_indices:
                if idx_a >= idx_b:
                    continue

                pair_key = (idx_a, idx_b)
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                entity_b = linear_entities[idx_b]
                geom_b = geoms[idx_b]
                coords_b = list(geom_b.coords)
                if len(coords_b) != 2:
                    continue

                issue = self._analyze_line_pair(
                    entity_a, entity_b, coords_a, coords_b, tol
                )
                if issue:
                    issues.append(issue)

        return issues

    def _analyze_line_pair(
        self,
        entity_a: CADEntity,
        entity_b: CADEntity,
        coords_a: list[tuple[float, float]],
        coords_b: list[tuple[float, float]],
        tol,
    ) -> Optional[ValidationIssue]:
        """
        Analyze a pair of 2D line segments to classify duplication/overlap.
        """
        p1, p2 = coords_a[0], coords_a[1]
        q1, q2 = coords_b[0], coords_b[1]

        # Vector for line A
        dx_a = p2[0] - p1[0]
        dy_a = p2[1] - p1[1]
        len_a = math.hypot(dx_a, dy_a)

        # Vector for line B
        dx_b = q2[0] - q1[0]
        dy_b = q2[1] - q1[1]
        len_b = math.hypot(dx_b, dy_b)

        if len_a < tol.zero_length_tolerance_mm or len_b < tol.zero_length_tolerance_mm:
            return None

        ux_a = dx_a / len_a
        uy_a = dy_a / len_a

        ux_b = dx_b / len_b
        uy_b = dy_b / len_b

        # 1. Check parallelism: |cos(theta)|
        cos_theta = abs(ux_a * ux_b + uy_a * uy_b)
        min_cos = math.cos(math.radians(tol.duplicate_angle_tolerance_deg))
        if cos_theta < min_cos:
            # Not parallel: cannot be duplicate or collinear overlap
            return None

        # 2. Check perpendicular distance from q1 and q2 to line A
        # Line A equation: uy_a * (x - p1.x) - ux_a * (y - p1.y) = 0
        dist_q1 = abs(uy_a * (q1[0] - p1[0]) - ux_a * (q1[1] - p1[1]))
        dist_q2 = abs(uy_a * (q2[0] - p1[0]) - ux_a * (q2[1] - p1[1]))

        # D. Legitimate parallel wall faces:
        # If perpendicular distance > duplicate_distance_tolerance_mm, they are separate parallel faces
        if dist_q1 > tol.duplicate_distance_tolerance_mm or dist_q2 > tol.duplicate_distance_tolerance_mm:
            return None

        # 3. Project both segments onto line A's axis to compute 1D interval overlap
        t_p1 = 0.0
        t_p2 = len_a
        min_a, max_a = 0.0, len_a

        t_q1 = (q1[0] - p1[0]) * ux_a + (q1[1] - p1[1]) * uy_a
        t_q2 = (q2[0] - p1[0]) * ux_a + (q2[1] - p1[1]) * uy_a
        min_b = min(t_q1, t_q2)
        max_b = max(t_q1, t_q2)

        # Compute interval overlap
        overlap_start = max(min_a, min_b)
        overlap_end = min(max_a, max_b)
        overlap_len = overlap_end - overlap_start

        # If they don't overlap or merely touch at an endpoint within snap tolerance
        if overlap_len <= tol.snap_tolerance_mm:
            return None

        # Determine if exact, near-duplicate, or partial collinear overlap
        # Check raw coordinates for exact duplicate vs near-coincident
        raw_a = entity_a.original_coordinates
        raw_b = entity_b.original_coordinates
        is_exact = False
        if len(raw_a) >= 2 and len(raw_b) >= 2:
            rp1, rp2 = raw_a[0][:2], raw_a[1][:2]
            rq1, rq2 = raw_b[0][:2], raw_b[1][:2]
            is_exact = (
                (abs(rp1[0] - rq1[0]) < 1e-4 and abs(rp1[1] - rq1[1]) < 1e-4 and
                 abs(rp2[0] - rq2[0]) < 1e-4 and abs(rp2[1] - rq2[1]) < 1e-4) or
                (abs(rp1[0] - rq2[0]) < 1e-4 and abs(rp1[1] - rq2[1]) < 1e-4 and
                 abs(rp2[0] - rq1[0]) < 1e-4 and abs(rp2[1] - rq1[1]) < 1e-4)
            )

        dist_direct_1 = math.hypot(p1[0] - q1[0], p1[1] - q1[1])
        dist_direct_2 = math.hypot(p2[0] - q2[0], p2[1] - q2[1])
        dist_rev_1 = math.hypot(p1[0] - q2[0], p1[1] - q2[1])
        dist_rev_2 = math.hypot(p2[0] - q1[0], p2[1] - q1[1])

        is_near_coincident = (
            not is_exact and (
                (dist_direct_1 <= tol.snap_tolerance_mm and dist_direct_2 <= tol.snap_tolerance_mm) or
                (dist_rev_1 <= tol.snap_tolerance_mm and dist_rev_2 <= tol.snap_tolerance_mm)
            )
        )

        handles = [entity_a.handle, entity_b.handle]
        coords_list = [p1, p2, q1, q2]

        if is_exact:
            # Case A: Exact duplicate lines
            return ValidationIssue(
                id=f"ISS-DUP-EXACT-{entity_a.handle}-{entity_b.handle}",
                rule_id="DUP-001",
                category=IssueCategory.DUPLICATE_GEOMETRY,
                severity=IssueSeverity.ERROR,
                fixability=IssueFixability.AUTO,
                entity_handles=handles,
                description=f"Exact duplicate line detected between entities {entity_a.handle} and {entity_b.handle}.",
                coordinates=[p1, p2],
                suggested_correction=f"Remove redundant entity {entity_b.handle}",
                confidence_score=1.0,
                metadata={
                    "type": "EXACT_DUPLICATE",
                    "layers": [entity_a.original_layer, entity_b.original_layer],
                    "length_mm": round(len_a, 2),
                },
            )

        elif is_near_coincident:
            # Case B: Near-duplicate coincident lines
            return ValidationIssue(
                id=f"ISS-DUP-NEAR-{entity_a.handle}-{entity_b.handle}",
                rule_id="DUP-002",
                category=IssueCategory.DUPLICATE_GEOMETRY,
                severity=IssueSeverity.WARNING,
                fixability=IssueFixability.AUTO,
                entity_handles=handles,
                description=(
                    f"Near-duplicate coincident line detected between entities {entity_a.handle} and "
                    f"{entity_b.handle} within {tol.snap_tolerance_mm}mm tolerance."
                ),
                coordinates=[p1, p2],
                suggested_correction=f"Merge endpoints and remove duplicate entity {entity_b.handle}",
                confidence_score=0.95,
                metadata={
                    "type": "NEAR_COINCIDENT",
                    "layers": [entity_a.original_layer, entity_b.original_layer],
                    "deviation_mm": round(max(dist_direct_1, dist_direct_2), 3),
                },
            )

        else:
            # Case C: Partial collinear overlaps
            return ValidationIssue(
                id=f"ISS-DUP-COLLINEAR-{entity_a.handle}-{entity_b.handle}",
                rule_id="DUP-003",
                category=IssueCategory.DUPLICATE_GEOMETRY,
                severity=IssueSeverity.WARNING,
                fixability=IssueFixability.REVIEW,
                entity_handles=handles,
                description=(
                    f"Partial collinear overlap of {round(overlap_len, 1)}mm detected between "
                    f"entities {entity_a.handle} and {entity_b.handle}."
                ),
                coordinates=coords_list,
                suggested_correction=f"Trim or merge overlapping collinear lines {entity_a.handle} and {entity_b.handle}",
                confidence_score=0.90,
                metadata={
                    "type": "PARTIAL_COLLINEAR_OVERLAP",
                    "overlap_length_mm": round(overlap_len, 2),
                    "layers": [entity_a.original_layer, entity_b.original_layer],
                },
            )
