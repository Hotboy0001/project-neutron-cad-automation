"""Door and Window validation framework.

Validates:
- Unhosted openings (doors/windows placed in open space far from any wall)
- Overlapping / duplicate opening placements
- Uncertain semantic classification warnings
- Door swing clearance checking framework (extensible for future phases)
"""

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
from cad_automation.semantic_resolver import SemanticType


class OpeningValidator(BaseValidator):
    """
    Validates architectural opening placements (doors and windows).
    """

    def validate(self, context: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        tol = context.config.tolerances

        openings = context.opening_entities
        walls = context.wall_entities

        if not openings:
            return issues

        # Prepare wall spatial index for hosting validation
        wall_geoms = [w.normalized_geometry for w in walls if w.normalized_geometry is not None]
        wall_tree = STRtree(wall_geoms) if wall_geoms else None

        # 1. Validate individual openings (uncertain semantics & wall hosting)
        for op in openings:
            if op.normalized_geometry is None:
                continue

            # Check semantic certainty (Requirement 6)
            if op.semantic_confidence < 0.8:
                issues.append(
                    ValidationIssue(
                        id=f"ISS-OPN-UNCERTAIN-{op.handle}",
                        rule_id="OPN-003",
                        category=IssueCategory.OPENING_PLACEMENT,
                        severity=IssueSeverity.WARNING,
                        fixability=IssueFixability.REVIEW,
                        entity_handles=[op.handle],
                        description=(
                            f"Opening entity {op.handle} on layer '{op.original_layer}' has uncertain "
                            f"semantic classification (confidence {round(op.semantic_confidence, 2)})."
                        ),
                        coordinates=op.normalized_coordinates[:1],
                        suggested_correction="Assign entity explicitly to standard DOOR or WINDOW layer or block",
                        confidence_score=op.semantic_confidence,
                        metadata={"layer": op.original_layer, "block_name": op.block_name},
                    )
                )

            # Check wall hosting
            if wall_tree is not None and wall_geoms:
                min_dist_to_wall = self._distance_to_nearest_wall(op.normalized_geometry, wall_geoms, wall_tree)
                if min_dist_to_wall > tol.opening_max_wall_distance_mm:
                    issues.append(
                        ValidationIssue(
                            id=f"ISS-OPN-UNHOSTED-{op.handle}",
                            rule_id="OPN-001",
                            category=IssueCategory.OPENING_PLACEMENT,
                            severity=IssueSeverity.WARNING,
                            fixability=IssueFixability.MANUAL,
                            entity_handles=[op.handle],
                            description=(
                                f"{op.semantic_type.value.capitalize()} entity {op.handle} is {round(min_dist_to_wall, 1)}mm "
                                f"away from nearest wall (max allowed: {tol.opening_max_wall_distance_mm}mm)."
                            ),
                            coordinates=op.normalized_coordinates[:1],
                            suggested_correction="Move opening adjacent to host wall or verify architectural layer",
                            confidence_score=0.85,
                            metadata={"distance_to_wall_mm": round(min_dist_to_wall, 2)},
                        )
                    )

            # 2. Check door swing clearance (framework stub for future phases)
            swing_issue = self.check_swing_clearance(op, context)
            if swing_issue:
                issues.append(swing_issue)

        # 3. Check for overlapping openings
        if len(openings) >= 2:
            issues.extend(self._check_overlapping_openings(openings, tol))

        return issues

    def _distance_to_nearest_wall(
        self,
        op_geom: sg.base.BaseGeometry,
        wall_geoms: list[sg.base.BaseGeometry],
        wall_tree: STRtree,
    ) -> float:
        """Find minimum distance from opening geometry to any wall."""
        # Query nearest wall candidates
        candidate_indices = wall_tree.query(op_geom.buffer(300.0))
        if len(candidate_indices) > 0:
            return min(op_geom.distance(wall_geoms[idx]) for idx in candidate_indices)
        # Fallback full search
        return min(op_geom.distance(wg) for wg in wall_geoms)

    def _check_overlapping_openings(
        self,
        openings: list[CADEntity],
        tol,
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        op_geoms = [op.normalized_geometry for op in openings if op.normalized_geometry is not None]
        if len(op_geoms) < 2:
            return issues

        tree = STRtree(op_geoms)
        seen_pairs: set[tuple[int, int]] = set()

        for idx_a, op_a in enumerate(openings):
            geom_a = op_a.normalized_geometry
            if geom_a is None:
                continue

            candidates = tree.query(geom_a.buffer(tol.opening_overlap_tolerance_mm))
            for idx_b in candidates:
                if idx_a >= idx_b:
                    continue
                pair_key = (idx_a, idx_b)
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                op_b = openings[idx_b]
                geom_b = op_b.normalized_geometry
                dist = geom_a.distance(geom_b)

                if dist <= tol.opening_overlap_tolerance_mm:
                    issues.append(
                        ValidationIssue(
                            id=f"ISS-OPN-OVERLAP-{op_a.handle}-{op_b.handle}",
                            rule_id="OPN-002",
                            category=IssueCategory.OPENING_PLACEMENT,
                            severity=IssueSeverity.WARNING,
                            fixability=IssueFixability.REVIEW,
                            entity_handles=[op_a.handle, op_b.handle],
                            description=(
                                f"Overlapping openings detected between {op_a.semantic_type.value} {op_a.handle} "
                                f"and {op_b.semantic_type.value} {op_b.handle} (distance {round(dist, 1)}mm)."
                            ),
                            coordinates=op_a.normalized_coordinates[:1] + op_b.normalized_coordinates[:1],
                            suggested_correction=f"Relocate or remove conflicting opening entity {op_b.handle}",
                            confidence_score=0.90,
                            metadata={"separation_mm": round(dist, 2)},
                        )
                    )

        return issues

    def check_swing_clearance(self, opening: CADEntity, context: ValidationContext) -> Optional[ValidationIssue]:
        """
        Extensible framework for door swing clearance analysis.
        To be fully implemented in future phases.
        """
        # Phase 1 framework placeholder
        return None
