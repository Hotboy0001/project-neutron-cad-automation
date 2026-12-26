"""Basic wall geometry validator.

Focuses on:
- Zero-length / degenerate wall segments
- Micro-gaps between wall endpoints and T-junctions
- Dangling wall endpoints
- Suspicious crossing intersections without clean vertices
"""

import math
from typing import Sequence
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


class WallValidator(BaseValidator):
    """
    Validates wall geometry without requiring closed polygons.
    Operates on linear wall representations (parallel lines or single centerlines).
    """

    def validate(self, context: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        tol = context.config.tolerances

        walls = context.wall_entities
        if not walls:
            # If no semantic walls were classified, inform the user
            if any(e.semantic_type != "UNKNOWN" for e in context.all_entities):
                issues.append(
                    ValidationIssue(
                        id="ISS-WALL-NONE",
                        rule_id="WALL-000",
                        category=IssueCategory.LAYER_CONFORMANCE,
                        severity=IssueSeverity.INFO,
                        fixability=IssueFixability.MANUAL,
                        entity_handles=[],
                        description="No wall entities recognized via semantic layer resolver.",
                        suggested_correction="Verify wall layer naming matches configured wall aliases",
                        confidence_score=1.0,
                    )
                )
            return issues

        # 1. Check for zero-length / degenerate segments
        valid_linear_walls: list[CADEntity] = []
        for wall in walls:
            if wall.normalized_geometry is None:
                continue
            
            # Line or Polyline length
            geom_len = wall.normalized_geometry.length
            if geom_len <= tol.zero_length_tolerance_mm:
                issues.append(
                    ValidationIssue(
                        id=f"ISS-WALL-ZERO-{wall.handle}",
                        rule_id="WALL-001",
                        category=IssueCategory.WALL_GEOMETRY,
                        severity=IssueSeverity.ERROR,
                        fixability=IssueFixability.AUTO,
                        entity_handles=[wall.handle],
                        description=f"Zero-length wall segment detected (handle {wall.handle}).",
                        coordinates=wall.normalized_coordinates[:1],
                        suggested_correction=f"Delete degenerate entity {wall.handle}",
                        confidence_score=1.0,
                        metadata={"length_mm": round(geom_len, 4), "layer": wall.original_layer},
                    )
                )
            elif wall.normalized_geometry.geom_type == "LineString":
                valid_linear_walls.append(wall)

        if len(valid_linear_walls) < 2:
            return issues

        # 2. Check for suspicious intersections (crossing wall lines)
        wall_geoms = [w.normalized_geometry for w in valid_linear_walls]
        tree = STRtree(wall_geoms)

        seen_intersections: set[tuple[int, int]] = set()
        for idx_a, wall_a in enumerate(valid_linear_walls):
            geom_a = wall_geoms[idx_a]
            candidates = tree.query(geom_a)
            for idx_b in candidates:
                if idx_a >= idx_b:
                    continue
                pair_key = (idx_a, idx_b)
                if pair_key in seen_intersections:
                    continue
                seen_intersections.add(pair_key)

                wall_b = valid_linear_walls[idx_b]
                geom_b = wall_geoms[idx_b]

                if geom_a.crosses(geom_b):
                    inter = geom_a.intersection(geom_b)
                    inter_coords = list(inter.coords) if hasattr(inter, "coords") else []
                    coords = [(round(p[0], 2), round(p[1], 2)) for p in inter_coords]

                    issues.append(
                        ValidationIssue(
                            id=f"ISS-WALL-CROSS-{wall_a.handle}-{wall_b.handle}",
                            rule_id="WALL-003",
                            category=IssueCategory.WALL_GEOMETRY,
                            severity=IssueSeverity.WARNING,
                            fixability=IssueFixability.REVIEW,
                            entity_handles=[wall_a.handle, wall_b.handle],
                            description=(
                                f"Suspicious crossing intersection detected between walls {wall_a.handle} "
                                f"and {wall_b.handle} without a junction vertex."
                            ),
                            coordinates=coords,
                            suggested_correction="Split intersecting wall lines to form clean T/X junctions",
                            confidence_score=0.85,
                            metadata={"intersection_coords": coords},
                        )
                    )

        # 3. Check for micro-gaps and dangling endpoints
        issues.extend(self._validate_wall_endpoints(valid_linear_walls, tree, tol))

        return issues

    def _validate_wall_endpoints(
        self,
        walls: list[CADEntity],
        tree: STRtree,
        tol,
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        geoms = [w.normalized_geometry for w in walls]

        # Extract all endpoints: (wall_index, endpoint_coord, is_start)
        endpoint_records: list[tuple[int, tuple[float, float]]] = []
        for idx, w in enumerate(walls):
            coords = list(w.normalized_geometry.coords)
            if len(coords) >= 2:
                endpoint_records.append((idx, coords[0]))
                endpoint_records.append((idx, coords[-1]))

        reported_gaps: set[tuple[str, str]] = set()

        for idx_a, pt_a in endpoint_records:
            wall_a = walls[idx_a]
            pt_geom = sg.Point(pt_a)

            # Query nearby wall entities within micro-gap search distance
            candidate_indices = tree.query(pt_geom.buffer(tol.micro_gap_tolerance_mm))

            is_connected = False
            has_micro_gap = False
            closest_micro_gap_dist = float("inf")
            target_wall_handle = ""
            target_coord = pt_a

            for idx_b in candidate_indices:
                geom_b = geoms[idx_b]
                dist_to_geom = pt_geom.distance(geom_b)

                if idx_b == idx_a:
                    # Same wall: skip
                    continue

                if dist_to_geom <= tol.snap_tolerance_mm:
                    # Cleanly connected!
                    is_connected = True
                    break

                if tol.snap_tolerance_mm < dist_to_geom <= tol.micro_gap_tolerance_mm:
                    has_micro_gap = True
                    if dist_to_geom < closest_micro_gap_dist:
                        closest_micro_gap_dist = dist_to_geom
                        wall_b = walls[idx_b]
                        target_wall_handle = wall_b.handle
                        # Find nearest point on wall_b
                        nearest_pt = geom_b.interpolate(geom_b.project(pt_geom))
                        target_coord = (round(nearest_pt.x, 2), round(nearest_pt.y, 2))

            if is_connected:
                continue

            if has_micro_gap and target_wall_handle:
                pair_key = tuple(sorted([wall_a.handle, target_wall_handle]))
                if pair_key not in reported_gaps:
                    reported_gaps.add(pair_key)
                    issues.append(
                        ValidationIssue(
                            id=f"ISS-WALL-GAP-{wall_a.handle}-{target_wall_handle}",
                            rule_id="WALL-002",
                            category=IssueCategory.WALL_GEOMETRY,
                            severity=IssueSeverity.WARNING,
                            fixability=IssueFixability.AUTO,
                            entity_handles=[wall_a.handle, target_wall_handle],
                            description=(
                                f"Wall micro-gap of {round(closest_micro_gap_dist, 1)}mm detected between "
                                f"wall {wall_a.handle} and wall {target_wall_handle}."
                            ),
                            coordinates=[pt_a, target_coord],
                            suggested_correction=f"Extend or snap wall {wall_a.handle} to close the {round(closest_micro_gap_dist, 1)}mm gap",
                            confidence_score=0.90,
                            metadata={"gap_mm": round(closest_micro_gap_dist, 2)},
                        )
                    )
            else:
                # Dangling endpoint (not connected, and no micro-gap within search tolerance)
                # Only flag if wall is longer than min length
                if wall_a.normalized_geometry.length >= tol.dangling_wall_min_length_mm:
                    issues.append(
                        ValidationIssue(
                            id=f"ISS-WALL-DANGLE-{wall_a.handle}-{round(pt_a[0])}_{round(pt_a[1])}",
                            rule_id="WALL-004",
                            category=IssueCategory.WALL_GEOMETRY,
                            severity=IssueSeverity.INFO,
                            fixability=IssueFixability.REVIEW,
                            entity_handles=[wall_a.handle],
                            description=f"Dangling wall endpoint detected at ({round(pt_a[0], 1)}, {round(pt_a[1], 1)}).",
                            coordinates=[pt_a],
                            suggested_correction="Verify if this dangling wall is an intended partition or an open corner",
                            confidence_score=0.75,
                            metadata={"endpoint": pt_a},
                        )
                    )

        return issues
