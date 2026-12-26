"""Opening-to-Wall Association and Gap Reconciliation Models.

Provides data models for Phase 1.5D2 representing shadow associations between
architectural openings and reconstructed wall assemblies, as well as provisional
opening gap reconciliations, with strict primitive provenance and deterministic IDs.
"""

from __future__ import annotations

from enum import Enum
import hashlib
from typing import Any, Optional
from pydantic import BaseModel, Field

from cad_automation.assembly.models import OpeningType


class AssociationStatus(str, Enum):
    """Classification of opening-to-wall host association."""
    CONFIRMED_HOST = "CONFIRMED_HOST"
    PROVISIONAL_HOST = "PROVISIONAL_HOST"
    AMBIGUOUS_HOST = "AMBIGUOUS_HOST"
    UNHOSTED_NETWORK_COVERAGE = "UNHOSTED_NETWORK_COVERAGE"
    REJECTED_OPENING_REVIEW = "REJECTED_OPENING_REVIEW"
    REJECTED_GEOMETRIC_MISMATCH = "REJECTED_GEOMETRIC_MISMATCH"


class GapReconciliationStatus(str, Enum):
    """Classification of provisional opening gap reconciliation."""
    MATCHED_DOOR = "MATCHED_DOOR"
    MATCHED_WINDOW = "MATCHED_WINDOW"
    AMBIGUOUS_OPENING = "AMBIGUOUS_OPENING"
    UNMATCHED_GAP = "UNMATCHED_GAP"


class OpeningGapClassification(str, Enum):
    """Categorization of an opening's gap hosting context."""
    MATCHED_TO_NETWORK_GAP = "MATCHED_TO_NETWORK_GAP"
    HOSTED_WITHOUT_GAP = "HOSTED_WITHOUT_GAP"
    OUTSIDE_NETWORK_COVERAGE = "OUTSIDE_NETWORK_COVERAGE"
    AMBIGUOUS_OR_REVIEW = "AMBIGUOUS_OR_REVIEW"


def generate_deterministic_association_id(
    opening_id: str,
    host_wall_id: Optional[str] = None,
    prefix: str = "ASSOC",
) -> str:
    """
    Generate a deterministic, reproducible association ID.
    
    Formula: {prefix}-{TYPE}-{HASH8}
    Example: ASSOC-DOOR-A4E2B18C
    """
    op_type = "OPN"
    if "DOOR" in opening_id:
        op_type = "DOOR"
    elif "WIN" in opening_id:
        op_type = "WIN"

    wall_key = host_wall_id if host_wall_id else "NONE"
    payload = f"{opening_id}|{wall_key}"
    h8 = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8].upper()
    return f"{prefix}-{op_type}-{h8}"


def generate_deterministic_reconciliation_id(
    gap_id: str,
    prefix: str = "REC",
) -> str:
    """Generate a deterministic ID for a gap reconciliation record."""
    h8 = hashlib.sha256(gap_id.encode("utf-8")).hexdigest()[:8].upper()
    return f"{prefix}-{gap_id}-{h8}"


class CandidateDisposition(str, Enum):
    """Truthful disposition of a wall candidate evaluation."""
    SELECTED_CONFIRMED = "SELECTED_CONFIRMED"
    SELECTED_PROVISIONAL = "SELECTED_PROVISIONAL"
    VIABLE_COMPETITOR = "VIABLE_COMPETITOR"
    REJECTED_GEOMETRY = "REJECTED_GEOMETRY"
    REJECTED_DISTANCE = "REJECTED_DISTANCE"
    REJECTED_SCORE = "REJECTED_SCORE"
    REJECTED_QUARANTINE = "REJECTED_QUARANTINE"


class HostCandidateEvaluation(BaseModel):
    """Detailed evaluation of a wall assembly candidate for hosting an opening."""
    wall_id: str = Field(..., description="Deterministic ID of candidate WallAssembly")
    wall_primitive_handles: list[str] = Field(default_factory=list, description="Primitive handles of candidate wall")
    wall_confidence_band: str = Field(..., description="Confidence band of candidate wall (HIGH, MEDIUM, LOW)")
    transverse_distance: float = Field(..., description="Perpendicular/normal distance to wall centerline in mm")
    aperture_axis_alignment: float = Field(..., description="Angle difference between aperture axis and wall centerline in degrees")
    thickness_difference: float = Field(..., description="Absolute difference between opening frame depth and wall thickness in mm")
    longitudinal_position: str = Field(..., description="Projection position: WITHIN_SPAN, BEFORE_START, AFTER_END")
    longitudinal_offset: float = Field(..., description="Distance along wall centerline or distance outside wall endpoints in mm")
    aperture_span_overlap: float = Field(..., description="Overlap length in mm between projected aperture and wall span")
    wall_corridor_result: bool = Field(..., description="Whether opening center lies within transverse wall corridor")
    jamb_distance: Optional[float] = Field(default=None, description="Distance from opening jambs to wall faces in mm")
    endpoint_gap_evidence: bool = Field(default=False, description="Whether candidate projection is near wall endpoint or gap")
    total_candidate_score: float = Field(..., ge=0.0, le=1.0, description="Normalized composite candidate suitability score (0-1)")
    score_components: dict[str, float] = Field(default_factory=dict, description="Component penalties and base scores")
    eligibility_result: bool = Field(..., description="Whether candidate passed all geometric gate criteria")
    disposition: CandidateDisposition = Field(..., description="Final disposition of this candidate")
    rejection_reason: Optional[str] = Field(default=None, description="Explicit reason why candidate was rejected (null if selected or viable competitor)")


class UnassignedOpeningPrimitive(BaseModel):
    """Detailed record of an unassigned opening primitive propagated directly from opening clustering."""
    handle: str = Field(..., description="DXF entity handle")
    entity_type: str = Field(default="LINE", description="DXF entity type")
    source_layer: str = Field(..., description="Source CAD layer")
    coordinates: Optional[list[list[float]]] = Field(default=None, description="Start and end coordinates [[x1, y1], [x2, y2]]")
    length: Optional[float] = Field(default=None, description="Length in mm")
    classification_category: Optional[str] = Field(default=None, description="Classification category (e.g. WALL_REVEAL_TICK)")
    rejection_reason: Optional[str] = Field(default=None, description="Explicit reason why primitive remained unassigned")
    nearest_opening_assembly: Optional[str] = Field(default=None, description="ID of nearest opening assembly")
    distance_to_assembly: Optional[float] = Field(default=None, description="Distance to nearest assembly in mm")
    nearest_wall_assembly: Optional[str] = Field(default=None, description="Deterministic ID of nearest reconstructed wall assembly")
    distance_to_wall_assembly: Optional[float] = Field(default=None, description="Orthogonal distance to nearest wall assembly centerline in mm")


class OpeningWallCandidate(BaseModel):
    """Evaluation of a specific wall assembly as a candidate host for an opening (Legacy Model)."""
    wall_id: str = Field(..., description="Deterministic ID of candidate WallAssembly")
    wall_thickness_mm: float = Field(..., description="Wall thickness in mm")
    wall_confidence: float = Field(..., description="Candidate wall classification confidence")
    wall_confidence_band: str = Field(..., description="Confidence band of candidate wall (HIGH, MEDIUM, LOW)")
    distance_to_centerline_mm: float = Field(..., description="Perpendicular/normal distance to wall centerline in mm")
    longitudinal_offset_mm: float = Field(..., description="Distance along wall centerline or distance outside wall endpoints in mm")
    longitudinal_position: str = Field(..., description="Projection position: WITHIN_SPAN, BEFORE_START, AFTER_END")
    aperture_span_overlap_mm: float = Field(..., description="Overlap length in mm between projected aperture and wall span")
    axis_alignment_deg: float = Field(..., description="Angle difference between aperture axis and wall centerline in degrees (0-90)")
    thickness_diff_mm: float = Field(..., description="Absolute difference between opening frame depth and wall thickness in mm")
    inside_wall_corridor: bool = Field(..., description="Whether opening center lies within transverse wall corridor")
    jamb_to_face_distance_mm: Optional[float] = Field(default=None, description="Distance from opening jambs to wall faces in mm")
    is_near_endpoint_or_gap: bool = Field(default=False, description="Whether candidate projection is near wall endpoint or gap")
    candidate_score: float = Field(..., ge=0.0, le=1.0, description="Normalized candidate suitability score (0-1)")
    rejection_reason: Optional[str] = Field(default=None, description="Explicit reason why candidate was rejected if applicable")


class SelfConsistencyError(ValueError):
    """Raised when opening-wall association diagnostics violate self-consistency invariants."""
    pass


class OpeningWallAssociation(BaseModel):
    """
    Shadow association between an architectural opening and a host wall assembly.
    """
    id: str = Field(..., description="Deterministic association ID")
    opening_id: str = Field(..., description="Deterministic ID of ArchitecturalOpening")
    opening_type: OpeningType = Field(..., description="Opening category: DOOR or WINDOW")
    host_wall_id: Optional[str] = Field(default=None, description="Accepted host WallAssembly ID (null if unhosted or ambiguous)")
    opening_primitive_handles: list[str] = Field(default_factory=list, description="Primitive handles of opening")
    wall_primitive_handles: list[str] = Field(default_factory=list, description="Primitive handles of host wall")
    association_confidence: float = Field(..., ge=0.0, le=1.0, description="Overall categorical association confidence (0-1)")
    confidence_band: str = Field(..., description="Confidence band: HIGH, MEDIUM, LOW, REVIEW")
    association_status: AssociationStatus = Field(..., description="Explicit association classification status")
    final_association_status: Optional[AssociationStatus] = Field(default=None, description="Final association classification status")
    opening_gap_classification: OpeningGapClassification = Field(..., description="Gap context classification")
    geometric_evidence: dict[str, Any] = Field(default_factory=dict, description="Geometric metrics and evaluation evidence")
    uncertainty_reasons: list[str] = Field(default_factory=list, description="List of reasons for uncertainty if any")
    host_candidate_evaluations: list[HostCandidateEvaluation] = Field(default_factory=list, description="Truthful candidate-evaluation records for all evaluated walls")
    rejected_competing_candidates: list[OpeningWallCandidate] = Field(default_factory=list, description="Deprecated: list of rejected or competing candidates")
    winning_candidate_id: Optional[str] = Field(default=None, description="ID of winning candidate wall assembly")
    winning_candidate_score: Optional[float] = Field(default=None, description="Score of winning candidate wall assembly")
    runner_up_candidate_id: Optional[str] = Field(default=None, description="ID of runner-up candidate wall assembly if any")
    runner_up_candidate_score: Optional[float] = Field(default=None, description="Score of runner-up candidate wall assembly if any")
    score_margin: Optional[float] = Field(default=None, description="Difference between winning and runner-up candidate scores")
    applicable_ambiguity_threshold: float = Field(default=0.10, description="Score margin threshold below which candidates are considered ambiguous")
    status_selection_reason: str = Field(default="", description="Explicit reason why the final association status was selected")
    geometric_candidate_score: Optional[float] = Field(default=None, description="Continuous geometric candidate score (0-1), or null if unhosted/quarantined")
    association_decision_confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Categorical decision confidence based on rule certainty (0-1)")
    association_decision_confidence_band: str = Field(default="LOW", description="Categorical label: HIGH, MEDIUM, LOW, or REVIEW")
    opening_cluster_confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Classification confidence of opening assembly from cluster stage")
    matched_gap_id: Optional[str] = Field(default=None, description="Deterministic ID of matched ProvisionalOpeningGap if applicable")
    connection_segment: Optional[tuple[tuple[float, float], tuple[float, float]]] = Field(
        default=None,
        description="Coordinates of link from opening center to wall centerline for visualization: ((x1, y1), (x2, y2))",
    )
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary domain metadata")


class OpeningGapReconciliation(BaseModel):
    """
    Reconciliation record linking a ProvisionalOpeningGap to matching architectural openings.
    """
    id: str = Field(..., description="Deterministic reconciliation record ID")
    gap_id: str = Field(..., description="Deterministic ID of ProvisionalOpeningGap")
    gap_width_mm: float = Field(..., description="Gap width in mm")
    supporting_wall_assembly_ids: list[str] = Field(default_factory=list, description="Wall assemblies forming this gap")
    gap_start_point: tuple[float, float] = Field(..., description="Gap start coordinate (x, y)")
    gap_end_point: tuple[float, float] = Field(..., description="Gap end coordinate (x, y)")
    reconciliation_status: GapReconciliationStatus = Field(..., description="Status: MATCHED_DOOR, MATCHED_WINDOW, AMBIGUOUS_OPENING, UNMATCHED_GAP")
    matched_opening_id: Optional[str] = Field(default=None, description="Accepted matching opening ID (null if ambiguous or unmatched)")
    competing_opening_ids: list[str] = Field(default_factory=list, description="IDs of competing opening candidates")
    match_confidence: float = Field(..., ge=0.0, le=1.0, description="Match confidence")
    width_discrepancy_mm: Optional[float] = Field(default=None, description="Difference between gap width and opening width in mm")
    spatial_distance_mm: Optional[float] = Field(default=None, description="Distance between gap center and opening center in mm")
    notes: list[str] = Field(default_factory=list, description="Forensic audit notes and rationale")


class OpeningPrimitiveAccounting(BaseModel):
    """Complete and explicit primitive accounting statement for architectural openings."""
    source_opening_primitive_total: int = Field(default=0, description="Total source primitives from DOOR and WINDOW layers")
    door_candidate_primitive_total: int = Field(default=0, description="Total candidate primitives from DOORS layer")
    window_candidate_primitive_total: int = Field(default=0, description="Total candidate primitives from WINDOWS layer")
    assembly_assigned_primitive_total: int = Field(default=0, description="Primitives assigned to opening assemblies")
    unassigned_opening_primitive_total: int = Field(default=0, description="Unassigned opening primitives")
    membership_conflict_total: int = Field(default=0, description="Membership conflicts")
    accounting_difference: int = Field(default=0, description="Difference: source - (assigned + unassigned)")
    accounting_status: str = Field(default="BALANCED", description="Status: BALANCED or DISCREPANCY")
    wall_primitive_total: int = Field(default=0, description="Wall primitives in network")
    primitives_consumed_or_altered: int = Field(default=0, description="Primitives consumed or altered by association")
    wall_topology_altered: bool = Field(default=False, description="Whether wall topology was altered")


class OpeningHostingDiagnostics(BaseModel):
    """
    Aggregate diagnostics for opening-to-wall host associations and gap reconciliations.
    """
    filename: str = Field(..., description="Source CAD/DXF filename")
    total_openings_evaluated: int = Field(..., description="Total openings evaluated")
    doors_evaluated: int = Field(..., description="Total door openings evaluated")
    windows_evaluated: int = Field(..., description="Total window openings evaluated")
    confirmed_hosts: int = Field(..., description="Total openings with CONFIRMED_HOST")
    provisional_hosts: int = Field(..., description="Total openings with PROVISIONAL_HOST")
    ambiguous_hosts: int = Field(..., description="Total openings with AMBIGUOUS_HOST")
    unhosted_network_coverage: int = Field(..., description="Total openings with UNHOSTED_NETWORK_COVERAGE")
    rejected_opening_review: int = Field(..., description="Total openings with REJECTED_OPENING_REVIEW")
    rejected_geometric_mismatch: int = Field(..., description="Total openings with REJECTED_GEOMETRIC_MISMATCH")
    status_counts: dict[str, int] = Field(default_factory=dict, description="Overall status count breakdown")
    door_status_counts: dict[str, int] = Field(default_factory=dict, description="Status count breakdown for doors")
    window_status_counts: dict[str, int] = Field(default_factory=dict, description="Status count breakdown for windows")
    provisional_gaps_summary: dict[str, int] = Field(default_factory=dict, description="Summary of gap reconciliation statuses")
    openings_with_multiple_competitive_walls: int = Field(default=0, description="Count of openings with multiple viable competitive walls")
    openings_with_close_score_margin: int = Field(default=0, description="Count of openings with candidate score margin <= 0.15")
    host_wall_confidence_distribution: dict[str, int] = Field(default_factory=dict, description="Distribution of accepted host wall confidence bands")
    accounting: OpeningPrimitiveAccounting = Field(default_factory=OpeningPrimitiveAccounting, description="Explicit primitive accounting statement")
    unassigned_opening_primitives: list[UnassignedOpeningPrimitive] = Field(default_factory=list, description="Collection of unassigned opening primitives propagated from active opening clusters artifact")
    opening_width_distribution: dict[str, dict[str, int]] = Field(default_factory=dict, description="Dynamic distribution of opening widths by type")
    associations: list[OpeningWallAssociation] = Field(default_factory=list, description="List of all opening associations")
    gap_reconciliations: list[OpeningGapReconciliation] = Field(default_factory=list, description="List of all gap reconciliations")
    calibration_provenance: Optional[dict[str, Any]] = Field(default=None, description="Drawing calibration provenance")
    baseline_validation: Optional[dict[str, Any]] = Field(default=None, description="Baseline validation summary")

    def validate_self_consistency(self) -> None:
        """
        Enforce strict self-consistency invariants across all serialized fields.
        Raises SelfConsistencyError upon any mismatch.
        """
        # 1. Status count sum equals total openings
        total_by_status = sum(self.status_counts.values())
        if total_by_status != self.total_openings_evaluated:
            raise SelfConsistencyError(
                f"Status count sum ({total_by_status}) does not match total_openings_evaluated ({self.total_openings_evaluated})"
            )

        # 2. Door status count sum equals doors evaluated
        doors_by_status = sum(self.door_status_counts.values())
        if doors_by_status != self.doors_evaluated:
            raise SelfConsistencyError(
                f"Door status count sum ({doors_by_status}) does not match doors_evaluated ({self.doors_evaluated})"
            )

        # 3. Window status count sum equals windows evaluated
        windows_by_status = sum(self.window_status_counts.values())
        if windows_by_status != self.windows_evaluated:
            raise SelfConsistencyError(
                f"Window status count sum ({windows_by_status}) does not match windows_evaluated ({self.windows_evaluated})"
            )

        # 4. Association list length equals total openings
        if len(self.associations) != self.total_openings_evaluated:
            raise SelfConsistencyError(
                f"Association list length ({len(self.associations)}) does not match total_openings_evaluated ({self.total_openings_evaluated})"
            )

        # 5. Every ID appears exactly once
        assoc_ids = [a.opening_id for a in self.associations]
        if len(set(assoc_ids)) != len(assoc_ids):
            raise SelfConsistencyError("Duplicate opening IDs detected in association records")

        # 6. Host-field semantics: only CONFIRMED_HOST and PROVISIONAL_HOST may have non-null host_wall_id
        accepted_statuses = {AssociationStatus.CONFIRMED_HOST, AssociationStatus.PROVISIONAL_HOST}
        for a in self.associations:
            if a.final_association_status is None:
                a.final_association_status = a.association_status
            if a.final_association_status != a.association_status:
                raise SelfConsistencyError(
                    f"Association {a.opening_id} status mismatch: final={a.final_association_status} vs current={a.association_status}"
                )

            if a.association_status in accepted_statuses:
                if not a.host_wall_id:
                    raise SelfConsistencyError(f"Accepted association {a.opening_id} with status {a.association_status} has null host_wall_id")
                # Ensure selected host does NOT appear in deprecated rejected_competing_candidates
                for rc in a.rejected_competing_candidates:
                    if rc.wall_id == a.host_wall_id:
                        raise SelfConsistencyError(
                            f"Accepted host {a.host_wall_id} for opening {a.opening_id} appears in rejected_competing_candidates"
                        )
                # Ensure in host_candidate_evaluations, selected host has no rejection reason and truthful disposition
                for he in a.host_candidate_evaluations:
                    if he.wall_id == a.host_wall_id:
                        if he.rejection_reason is not None:
                            raise SelfConsistencyError(
                                f"Accepted host {a.host_wall_id} for opening {a.opening_id} has rejection_reason: '{he.rejection_reason}'"
                            )
                        if he.disposition not in (CandidateDisposition.SELECTED_CONFIRMED, CandidateDisposition.SELECTED_PROVISIONAL):
                            raise SelfConsistencyError(
                                f"Accepted host {a.host_wall_id} for opening {a.opening_id} has disposition '{he.disposition}'"
                            )
            else:
                if a.host_wall_id is not None:
                    raise SelfConsistencyError(
                        f"Non-accepted association {a.opening_id} with status {a.association_status} contains non-null host_wall_id '{a.host_wall_id}'"
                    )
                if a.wall_primitive_handles:
                    raise SelfConsistencyError(
                        f"Non-accepted association {a.opening_id} with status {a.association_status} contains wall_primitive_handles"
                    )
                if a.connection_segment is not None:
                    raise SelfConsistencyError(
                        f"Non-accepted association {a.opening_id} with status {a.association_status} contains connection_segment"
                    )

        # 7. Ambiguous host records must contain multiple viable candidates or span competition and explicit ambiguity reasons
        for a in self.associations:
            if a.association_status == AssociationStatus.AMBIGUOUS_HOST:
                viable = [
                    c for c in a.host_candidate_evaluations
                    if c.disposition == CandidateDisposition.VIABLE_COMPETITOR or c.rejection_reason is None
                ]
                if not viable and a.rejected_competing_candidates:
                    viable = [c for c in a.rejected_competing_candidates if c.rejection_reason is None]
                has_competing_openings = any("Overlapping projected aperture" in unc for unc in a.uncertainty_reasons)
                if len(viable) < 2 and not has_competing_openings:
                    raise SelfConsistencyError(
                        f"Ambiguous association {a.opening_id} has fewer than 2 viable candidate walls ({len(viable)})"
                    )
                if not a.uncertainty_reasons:
                    raise SelfConsistencyError(f"Ambiguous association {a.opening_id} missing uncertainty reasons")

        # 8. Accepted host count equals non-null host IDs
        non_null_hosts = len([a for a in self.associations if a.host_wall_id is not None])
        expected_accepted = self.confirmed_hosts + self.provisional_hosts
        if non_null_hosts != expected_accepted:
            raise SelfConsistencyError(
                f"Accepted host count ({expected_accepted}) does not equal non-null host_wall_id count ({non_null_hosts})"
            )

        # 9. Complete primitive accounting reconciliation
        acct = self.accounting
        expected_source = acct.assembly_assigned_primitive_total + acct.unassigned_opening_primitive_total
        if acct.source_opening_primitive_total != expected_source:
            raise SelfConsistencyError(
                f"Primitive accounting mismatch: assigned ({acct.assembly_assigned_primitive_total}) + unassigned ({acct.unassigned_opening_primitive_total}) != source total ({acct.source_opening_primitive_total})"
            )
        if acct.accounting_difference != 0 or acct.accounting_status != "BALANCED":
            raise SelfConsistencyError(f"Primitive accounting status not balanced: diff={acct.accounting_difference}, status={acct.accounting_status}")

        # Invariant 9b: Unassigned primitives disjoint from assigned openings and host walls
        assigned_handles: set[str] = set()
        assoc_wall_handles: set[str] = set()
        for a in self.associations:
            for h in a.opening_primitive_handles:
                assigned_handles.add(h)
            for h in a.wall_primitive_handles:
                assoc_wall_handles.add(h)
        unassigned_handles = {p.handle for p in self.unassigned_opening_primitives}
        assigned_overlap = unassigned_handles & assigned_handles
        if assigned_overlap:
            raise SelfConsistencyError(
                f"Unassigned primitive handles overlap with assigned opening primitives: {assigned_overlap}"
            )
        wall_overlap = unassigned_handles & assoc_wall_handles
        if wall_overlap:
            raise SelfConsistencyError(
                f"Unassigned primitive handles overlap with host wall primitives: {wall_overlap}"
            )
        if self.unassigned_opening_primitives and len(unassigned_handles) != acct.unassigned_opening_primitive_total:
            raise SelfConsistencyError(
                f"Unassigned opening primitive handle count ({len(unassigned_handles)}) does not match accounting ({acct.unassigned_opening_primitive_total})"
            )

        # Invariant 9c: Score margin reconciliation
        for a in self.associations:
            if a.winning_candidate_score is not None and a.runner_up_candidate_score is not None:
                calc_margin = round(abs(a.winning_candidate_score - a.runner_up_candidate_score), 3)
                if a.score_margin is not None and abs(a.score_margin - calc_margin) > 0.001:
                    raise SelfConsistencyError(
                        f"Association {a.opening_id} score margin {a.score_margin} does not reconcile with scores ({a.winning_candidate_score} - {a.runner_up_candidate_score} = {calc_margin})"
                    )

        # 10. Gap reconciliations match provisional gaps count
        gap_total = self.provisional_gaps_summary.get("total_gaps", len(self.gap_reconciliations))
        if len(self.gap_reconciliations) != gap_total:
            raise SelfConsistencyError(
                f"Gap reconciliation count ({len(self.gap_reconciliations)}) does not match summary total ({gap_total})"
            )

