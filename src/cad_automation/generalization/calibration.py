from __future__ import annotations

"""Per-Drawing Calibration Object and Calibration Engine (Phase 1.5E1R).

Eliminates universal hardcoded dimensional assumptions (e.g., 225mm wall thickness,
458 opening primitives) by deriving an explicit, drawing-specific calibration
profile from preflight inspection and geometric discovery.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import math
import os
from pathlib import Path
from typing import Any, Optional, Sequence

from cad_automation.integrity import compute_file_sha256
from cad_automation.units import (
    DrawingUnit,
    UnitInfo,
    resolve_drawing_units,
)


class UnresolvedCalibrationError(ValueError):
    """Raised when an operation requires calibrated geometry/tolerances but calibration is unresolved."""
    pass


class CalibrationBlockerCode(str, Enum):
    """Typed, machine-readable completion blocker codes (replaces free-text keyword scanning)."""
    UNVERIFIED_PROVENANCE = "UNVERIFIED_PROVENANCE"
    UNVERIFIED_UNITS = "UNVERIFIED_UNITS"
    NO_RECURRING_CLUSTERS = "NO_RECURRING_CLUSTERS"
    INSUFFICIENT_SUPPORT = "INSUFFICIENT_SUPPORT"
    NO_CREDIBLE_WALL_CANDIDATES = "NO_CREDIBLE_WALL_CANDIDATES"
    AMBIGUOUS_COMPETING_BANDS = "AMBIGUOUS_COMPETING_BANDS"
    UNRESOLVED_THICKNESS = "UNRESOLVED_THICKNESS"
    INVALID_NORMALIZED_THICKNESS = "INVALID_NORMALIZED_THICKNESS"
    UNBACKED_PRIMARY_BAND = "UNBACKED_PRIMARY_BAND"
    INELIGIBLE_FOR_COMPLETION = "INELIGIBLE_FOR_COMPLETION"
    DEGRADED_WITHOUT_ELIGIBILITY = "DEGRADED_WITHOUT_ELIGIBILITY"
    STATUS_UNRESOLVED = "STATUS_UNRESOLVED"
    STATUS_FAILED = "STATUS_FAILED"
    ANNOTATION_OR_DETAIL_ONLY = "ANNOTATION_OR_DETAIL_ONLY"


class CompletionEligibility(str, Enum):
    """Explicit machine-readable completion eligibility state."""
    ELIGIBLE = "ELIGIBLE"
    BLOCKED = "BLOCKED"


@dataclass
class ClusterEvidenceScore:
    """Deterministic multi-signal evidence score ledger entry for a recurring offset cluster."""
    nominal_offset_mm: float
    support_count: int
    assigned_candidate_count: int
    high_count: int
    medium_count: int
    high_ambiguous_count: int
    low_count: int
    credible_candidate_count: int
    wall_like_candidate_ratio: float
    has_candidate_breakdown: bool
    mean_length_mm: float
    max_length_mm: float
    mean_span_ratio: float
    semantic_rejection_ratio: float
    total_rejection_ratio: float
    support_score: float
    candidate_quality_score: float
    candidate_ratio_score: float
    detail_penalty: float
    continuity_aspect_score: float
    semantic_evidence_score: float
    dimensional_prior_score: float
    total_evidence_score: float
    rank: int
    eligibility: str
    disposition: str
    disposition_reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "nominal_offset_mm": round(self.nominal_offset_mm, 1),
            "support_count": self.support_count,
            "assigned_candidate_count": self.assigned_candidate_count,
            "high_count": self.high_count,
            "medium_count": self.medium_count,
            "high_ambiguous_count": self.high_ambiguous_count,
            "low_count": self.low_count,
            "credible_candidate_count": self.credible_candidate_count,
            "wall_like_candidate_ratio": round(self.wall_like_candidate_ratio, 4),
            "has_candidate_breakdown": self.has_candidate_breakdown,
            "mean_length_mm": round(self.mean_length_mm, 1),
            "max_length_mm": round(self.max_length_mm, 1),
            "mean_span_ratio": round(self.mean_span_ratio, 2),
            "semantic_rejection_ratio": round(self.semantic_rejection_ratio, 4),
            "total_rejection_ratio": round(self.total_rejection_ratio, 4),
            "scoring_components": {
                "support_score": round(self.support_score, 2),
                "candidate_quality_score": round(self.candidate_quality_score, 2),
                "candidate_ratio_score": round(self.candidate_ratio_score, 2),
                "detail_penalty": round(self.detail_penalty, 2),
                "continuity_aspect_score": round(self.continuity_aspect_score, 2),
                "semantic_evidence_score": round(self.semantic_evidence_score, 2),
                "dimensional_prior_score": round(self.dimensional_prior_score, 2),
            },
            "total_evidence_score": round(self.total_evidence_score, 2),
            "rank": self.rank,
            "eligibility": self.eligibility,
            "disposition": self.disposition,
            "disposition_reason": self.disposition_reason,
        }


@dataclass
class ThicknessBand:
    """A calibrated wall thickness band discovered from drawing geometry."""
    band_id: str
    nominal_mm: float
    min_mm: float
    max_mm: float
    support_count: int = 1
    interpretation: str = ""
    is_primary: bool = False
    is_partition: bool = False

    def matches(self, thickness_mm: float) -> bool:
        """Check if a measured perpendicular distance falls within this band."""
        return self.min_mm <= thickness_mm <= self.max_mm

    def to_dict(self) -> dict[str, Any]:
        return {
            "band_id": self.band_id,
            "nominal_mm": round(self.nominal_mm, 1),
            "min_mm": round(self.min_mm, 1),
            "max_mm": round(self.max_mm, 1),
            "support_count": self.support_count,
            "interpretation": self.interpretation,
            "is_primary": self.is_primary,
            "is_partition": self.is_partition,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ThicknessBand":
        return cls(
            band_id=data.get("band_id", ""),
            nominal_mm=float(data.get("nominal_mm", 0.0)),
            min_mm=float(data.get("min_mm", 0.0)),
            max_mm=float(data.get("max_mm", 0.0)),
            support_count=int(data.get("support_count", 1)),
            interpretation=data.get("interpretation", ""),
            is_primary=bool(data.get("is_primary", False)),
            is_partition=bool(data.get("is_partition", False)),
        )


@dataclass
class DrawingCalibration:
    """Per-drawing geometric calibration profile passed explicitly through the pipeline."""
    source_filename: str
    source_sha256: str
    detected_unit: str = "mm"
    scale_to_mm: float = 1.0
    unit_confidence: str = "HIGH"
    discovered_clusters: list[dict[str, Any]] = field(default_factory=list)
    thickness_bands: list[ThicknessBand] = field(default_factory=list)
    primary_wall_band: Optional[ThicknessBand] = None
    partition_wall_bands: list[ThicknessBand] = field(default_factory=list)
    is_thickness_resolved: bool = False
    default_wall_thickness_mm: Optional[float] = None
    tolerances: dict[str, float] = field(default_factory=dict)
    calibration_status: str = "CALIBRATED"  # CALIBRATED, UNRESOLVED, DEGRADED, FAILED
    uncertainty_reasons: list[str] = field(default_factory=list)
    completion_eligibility: Optional[str] = None  # ELIGIBLE or BLOCKED
    is_completion_eligible: Optional[bool] = None
    blocking_codes: list[str] = field(default_factory=list)
    scored_cluster_ledger: list[dict[str, Any]] = field(default_factory=list)
    selected_primary_reason: str = ""
    calibration_timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    schema_version: str = "1.1"

    def __post_init__(self):
        if self.primary_wall_band and self.primary_wall_band not in self.thickness_bands:
            self.thickness_bands.insert(0, self.primary_wall_band)
        elif self.default_wall_thickness_mm and not self.thickness_bands and self.is_thickness_resolved:
            nom = float(self.default_wall_thickness_mm)
            band = ThicknessBand(
                band_id=f"{int(round(nom))}_PRIMARY",
                nominal_mm=nom,
                min_mm=round(nom * 0.945, 1),
                max_mm=round(nom * 1.055, 1),
                support_count=10,
                interpretation=f"{round(nom)}mm Primary Wall Band",
                is_primary=True,
                is_partition=False,
            )
            self.primary_wall_band = band
            self.thickness_bands.append(band)

        # Normalize typed blocker list
        norm_blockers: list[str] = []
        for bc in self.blocking_codes:
            val = bc.value if isinstance(bc, Enum) else str(bc)
            if val not in norm_blockers:
                norm_blockers.append(val)
        self.blocking_codes = norm_blockers

        # Auto-derive typed eligibility ONLY when neither field was explicitly supplied;
        # DEGRADED never auto-resolves to ELIGIBLE.
        if self.completion_eligibility is None and self.is_completion_eligible is None:
            can_auto_approve = (
                self.calibration_status == "CALIBRATED"
                and bool(self.is_thickness_resolved)
                and self.default_wall_thickness_mm is not None
                and self.default_wall_thickness_mm > 0
                and self.primary_wall_band is not None
                and self.unit_confidence != "LOW"
                and self.scale_to_mm > 0
                and len(self.blocking_codes) == 0
            )
            self.is_completion_eligible = can_auto_approve
            self.completion_eligibility = (
                CompletionEligibility.ELIGIBLE.value
                if can_auto_approve
                else CompletionEligibility.BLOCKED.value
            )
        elif self.completion_eligibility is not None and self.is_completion_eligible is None:
            self.is_completion_eligible = (
                str(self.completion_eligibility) == CompletionEligibility.ELIGIBLE.value
            )
        elif self.is_completion_eligible is not None and self.completion_eligibility is None:
            self.completion_eligibility = (
                CompletionEligibility.ELIGIBLE.value
                if self.is_completion_eligible
                else CompletionEligibility.BLOCKED.value
            )

        if self.calibration_status == "DEGRADED" and not self.is_completion_eligible:
            if CalibrationBlockerCode.DEGRADED_WITHOUT_ELIGIBILITY.value not in self.blocking_codes:
                self.blocking_codes.append(CalibrationBlockerCode.DEGRADED_WITHOUT_ELIGIBILITY.value)

    def get_matching_band(self, thickness_mm: float) -> Optional[ThicknessBand]:
        """Find the calibrated thickness band matching a given wall separation."""
        if self.primary_wall_band and self.primary_wall_band.matches(thickness_mm):
            return self.primary_wall_band
        for b in self.thickness_bands:
            if b.matches(thickness_mm):
                return b
        return None

    def get_effective_thickness(self, candidate_thickness: Optional[float] = None) -> Optional[float]:
        """Return candidate thickness if given, else calibrated default, else None."""
        if candidate_thickness is not None and candidate_thickness > 0:
            return candidate_thickness
        return self.default_wall_thickness_mm

    def validate_provenance(self, expected_sha256: Optional[str] = None) -> None:
        """Validate that calibration has a non-empty source_sha256 and matches expected if provided."""
        if not self.source_sha256 or not self.source_sha256.strip():
            raise ValueError("DrawingCalibration has missing or empty source_sha256 fingerprint.")
        if expected_sha256 is not None:
            if not expected_sha256.strip():
                raise ValueError("Expected fingerprint for calibration provenance validation cannot be empty.")
            if self.source_sha256.strip().upper() != expected_sha256.strip().upper():
                raise ValueError(
                    f"DrawingCalibration fingerprint mismatch: calibration has '{self.source_sha256}', "
                    f"expected '{expected_sha256}'"
                )

    def to_provenance_dict(self) -> dict[str, Any]:
        """Compact calibration provenance stamped into output artifacts."""
        if not self.source_sha256 or not self.source_sha256.strip():
            raise ValueError("DrawingCalibration has missing or empty source_sha256 fingerprint.")
        return {
            "source_sha256": self.source_sha256,
            "calibration_status": self.calibration_status,
            "completion_eligibility": self.completion_eligibility,
            "is_completion_eligible": self.is_completion_eligible,
            "blocking_codes": list(self.blocking_codes),
            "detected_unit": self.detected_unit,
            "scale_to_mm": self.scale_to_mm,
            "is_thickness_resolved": self.is_thickness_resolved,
            "primary_nominal_thickness_mm": self.primary_wall_band.nominal_mm if self.primary_wall_band else None,
            "selected_primary_reason": self.selected_primary_reason,
            "calibrated_bands": [b.to_dict() for b in self.thickness_bands],
            "calibrated_tolerances": self.tolerances,
        }

    def get_tolerance_provenance_ledger(self) -> dict[str, dict[str, Any]]:
        """Detailed tolerance provenance ledger for all calibrated thresholds (Phase 1.5E2C2R3R)."""
        if not self.is_thickness_resolved or not self.default_wall_thickness_mm:
            return {}
        eff_t = self.default_wall_thickness_mm
        band_id = self.primary_wall_band.band_id if self.primary_wall_band else "UNKNOWN_BAND"

        return {
            "endpoint_snap_tolerance_mm": {
                "value": self.tolerances.get("endpoint_snap_tolerance_mm", max(15.0, min(25.0, round(0.08 * eff_t, 1)))),
                "normalized_unit": "mm",
                "derivation_formula": "clamp(15.0, 25.0, round(0.08 * eff_t, 1))",
                "calibration_source": "PRIMARY_WALL_THICKNESS_DISCOVERY",
                "wall_thickness_band_used": band_id,
                "min_safety_bound": 15.0,
                "max_safety_bound": 25.0,
                "safety_bound_justification": "Restricts physical snapping to genuine drafting noise; prevents merging adjacent distinct wall assemblies.",
                "tolerance_scope": "TOPOLOGY_INFERENCE",
            },
            "virtual_junction_max_extension_mm": {
                "value": self.tolerances.get("virtual_junction_max_extension_mm", max(120.0, round(0.75 * eff_t + 25.0, 1))),
                "normalized_unit": "mm",
                "derivation_formula": "max(120.0, round(0.75 * eff_t + 25.0, 1))",
                "calibration_source": "PRIMARY_WALL_THICKNESS_DISCOVERY",
                "wall_thickness_band_used": band_id,
                "min_safety_bound": 120.0,
                "max_safety_bound": 350.0,
                "safety_bound_justification": "Permits wall centerlines stopping at interior wall faces to span across the host wall body to its opposing centerline.",
                "tolerance_scope": "TOPOLOGY_INFERENCE",
            },
            "candidate_junction_evidence_tol_mm": {
                "value": self.tolerances.get("candidate_junction_evidence_tol_mm", max(200.0, round(1.10 * eff_t + 2.5, 1))),
                "normalized_unit": "mm",
                "derivation_formula": "max(200.0, round(1.10 * eff_t + 2.5, 1))",
                "calibration_source": "PRIMARY_WALL_THICKNESS_DISCOVERY",
                "wall_thickness_band_used": band_id,
                "min_safety_bound": 200.0,
                "max_safety_bound": 450.0,
                "safety_bound_justification": "Bounding search radius for candidate wall pairs before geometric orientation and intersection testing.",
                "tolerance_scope": "TOPOLOGY_INFERENCE",
            },
            "virtual_junction_drafting_margin_mm": {
                "value": self.tolerances.get("virtual_junction_drafting_margin_mm", max(20.0, min(50.0, round(0.15 * eff_t + 2.0, 1)))),
                "normalized_unit": "mm",
                "derivation_formula": "clamp(20.0, 50.0, round(0.15 * eff_t + 2.0, 1))",
                "calibration_source": "PRIMARY_WALL_THICKNESS_DISCOVERY",
                "wall_thickness_band_used": band_id,
                "min_safety_bound": 20.0,
                "max_safety_bound": 50.0,
                "safety_bound_justification": "Allows drafting tolerance margin beyond ideal geometric half-thickness for rough CAD linework.",
                "tolerance_scope": "TOPOLOGY_INFERENCE",
            },
            "virtual_junction_cluster_radius_mm": {
                "value": self.tolerances.get("virtual_junction_cluster_radius_mm", max(25.0, min(40.0, round(0.15 * eff_t + 2.0, 1)))),
                "normalized_unit": "mm",
                "derivation_formula": "clamp(25.0, 40.0, round(0.15 * eff_t + 2.0, 1))",
                "calibration_source": "PRIMARY_WALL_THICKNESS_DISCOVERY",
                "wall_thickness_band_used": band_id,
                "min_safety_bound": 25.0,
                "max_safety_bound": 40.0,
                "safety_bound_justification": "Spatial clustering threshold for grouping coincident or near-coincident virtual junction intersection points.",
                "tolerance_scope": "TOPOLOGY_INFERENCE",
            },
            "virtual_junction_forward_direction_allowance_mm": {
                "value": self.tolerances.get("virtual_junction_forward_direction_allowance_mm", max(10.0, min(25.0, round(0.07 * eff_t, 1)))),
                "normalized_unit": "mm",
                "derivation_formula": "clamp(10.0, 25.0, round(0.07 * eff_t, 1))",
                "calibration_source": "PRIMARY_WALL_THICKNESS_DISCOVERY",
                "wall_thickness_band_used": band_id,
                "min_safety_bound": 10.0,
                "max_safety_bound": 25.0,
                "safety_bound_justification": "Allows slight negative projection (pointing backwards) to accommodate endpoint overshoots in drafting.",
                "tolerance_scope": "TOPOLOGY_INFERENCE",
            },
            "virtual_junction_aperture_clearance_mm": {
                "value": self.tolerances.get("virtual_junction_aperture_clearance_mm", max(3.0, min(10.0, round(0.025 * eff_t, 1)))),
                "normalized_unit": "mm",
                "derivation_formula": "clamp(3.0, 10.0, round(0.025 * eff_t, 1))",
                "calibration_source": "PRIMARY_WALL_THICKNESS_DISCOVERY",
                "wall_thickness_band_used": band_id,
                "min_safety_bound": 3.0,
                "max_safety_bound": 10.0,
                "safety_bound_justification": "Minimum buffer distance around protected apertures to prevent virtual junction rays from clipping opening volumes.",
                "tolerance_scope": "AUDITING",
            },
        }

    def get_typed_blockers(self) -> list[str]:
        """Compute and return all authoritative typed completion blocker codes (never parses free-text)."""
        blockers: list[str] = list(self.blocking_codes)

        if not self.source_sha256 or not self.source_sha256.strip():
            blockers.append(CalibrationBlockerCode.UNVERIFIED_PROVENANCE.value)

        if self.unit_confidence == "LOW" or self.scale_to_mm <= 0 or not self.detected_unit:
            blockers.append(CalibrationBlockerCode.UNVERIFIED_UNITS.value)

        if not self.is_thickness_resolved:
            blockers.append(CalibrationBlockerCode.UNRESOLVED_THICKNESS.value)

        if self.calibration_status == "UNRESOLVED":
            blockers.append(CalibrationBlockerCode.STATUS_UNRESOLVED.value)
        elif self.calibration_status == "FAILED":
            blockers.append(CalibrationBlockerCode.STATUS_FAILED.value)

        if self.default_wall_thickness_mm is None or self.default_wall_thickness_mm <= 0:
            blockers.append(CalibrationBlockerCode.INVALID_NORMALIZED_THICKNESS.value)
        else:
            matching_band = self.get_matching_band(self.default_wall_thickness_mm)
            if self.primary_wall_band is None or matching_band is None:
                blockers.append(CalibrationBlockerCode.UNBACKED_PRIMARY_BAND.value)
            elif matching_band.support_count < 2:
                blockers.append(CalibrationBlockerCode.INSUFFICIENT_SUPPORT.value)

        if not self.is_completion_eligible or self.completion_eligibility != CompletionEligibility.ELIGIBLE.value:
            if self.calibration_status == "DEGRADED":
                blockers.append(CalibrationBlockerCode.DEGRADED_WITHOUT_ELIGIBILITY.value)
            blockers.append(CalibrationBlockerCode.INELIGIBLE_FOR_COMPLETION.value)

        # Preserve order, deduplicate
        unique: list[str] = []
        for b in blockers:
            if b not in unique:
                unique.append(b)
        return unique

    def get_blocking_uncertainty_reasons(self) -> list[str]:
        """Return typed completion blockers (backward-compatible accessor; no free-text keyword scanning)."""
        return self.get_typed_blockers()

    def validate_completion_contract(self) -> None:
        """Validate that calibration satisfies the strict typed completion-calibration contract.

        Requires:
          1. Verified non-empty provenance (source_sha256).
          2. Verified unit confidence and positive scale_to_mm.
          3. Explicitly resolved thickness (is_thickness_resolved is True).
          4. Calibration status not UNRESOLVED/FAILED (and DEGRADED cannot bypass eligibility).
          5. Positive normalized thickness backed by primary/matching band with support >= 2.
          6. Explicit completion eligibility (is_completion_eligible is True and completion_eligibility == 'ELIGIBLE').
          7. Zero typed blockers.

        Raises:
            UnresolvedCalibrationError: If any required typed condition fails.
        """
        blockers = self.get_typed_blockers()
        if blockers:
            ctx_parts: list[str] = []
            if CalibrationBlockerCode.UNRESOLVED_THICKNESS.value in blockers:
                ctx_parts.append("Drawing wall thickness is unresolved")
            if CalibrationBlockerCode.STATUS_FAILED.value in blockers or CalibrationBlockerCode.STATUS_UNRESOLVED.value in blockers:
                ctx_parts.append(f"Drawing calibration status is '{self.calibration_status}'")
            ctx_prefix = f"{'; '.join(ctx_parts)}: " if ctx_parts else ""
            reasons_ctx = f" Uncertainty notes: {self.uncertainty_reasons}" if self.uncertainty_reasons else ""
            raise UnresolvedCalibrationError(
                f"{ctx_prefix}Drawing calibration completion contract failed closed with typed blocker(s): "
                f"{blockers}.{reasons_ctx}"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "source_filename": self.source_filename,
            "source_sha256": self.source_sha256,
            "detected_unit": self.detected_unit,
            "scale_to_mm": self.scale_to_mm,
            "unit_confidence": self.unit_confidence,
            "is_thickness_resolved": self.is_thickness_resolved,
            "calibration_status": self.calibration_status,
            "completion_eligibility": self.completion_eligibility,
            "is_completion_eligible": self.is_completion_eligible,
            "blocking_codes": list(self.blocking_codes),
            "default_wall_thickness_mm": self.default_wall_thickness_mm,
            "primary_wall_band": self.primary_wall_band.to_dict() if self.primary_wall_band else None,
            "selected_primary_reason": self.selected_primary_reason,
            "partition_wall_bands": [b.to_dict() for b in self.partition_wall_bands],
            "thickness_bands": [b.to_dict() for b in self.thickness_bands],
            "discovered_clusters": self.discovered_clusters,
            "scored_cluster_ledger": self.scored_cluster_ledger,
            "tolerances": self.tolerances,
            "uncertainty_reasons": self.uncertainty_reasons,
            "calibration_timestamp": self.calibration_timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DrawingCalibration":
        raw_bands = data.get("thickness_bands") or data.get("calibrated_bands") or []
        tb_list = [ThicknessBand.from_dict(b) for b in raw_bands]
        prim_data = data.get("primary_wall_band")
        prim_b = ThicknessBand.from_dict(prim_data) if prim_data else (
            next((b for b in tb_list if b.is_primary), None) or (tb_list[0] if tb_list else None)
        )
        part_list = [ThicknessBand.from_dict(b) for b in data.get("partition_wall_bands", [])]
        if not part_list and tb_list:
            part_list = [b for b in tb_list if b.is_partition]

        def_thick = data.get("default_wall_thickness_mm") or data.get("primary_nominal_thickness_mm")
        if def_thick is None and prim_b is not None:
            def_thick = prim_b.nominal_mm

        tols = data.get("tolerances") or data.get("calibrated_tolerances") or {}

        return cls(
            source_filename=data.get("source_filename", ""),
            source_sha256=data.get("source_sha256", ""),
            detected_unit=data.get("detected_unit", "mm"),
            scale_to_mm=float(data.get("scale_to_mm", 1.0)),
            unit_confidence=data.get("unit_confidence", "HIGH"),
            discovered_clusters=data.get("discovered_clusters", []),
            thickness_bands=tb_list,
            primary_wall_band=prim_b,
            partition_wall_bands=part_list,
            is_thickness_resolved=bool(data.get("is_thickness_resolved", False)),
            default_wall_thickness_mm=def_thick,
            tolerances=tols,
            calibration_status=data.get("calibration_status", "CALIBRATED"),
            uncertainty_reasons=data.get("uncertainty_reasons", []),
            completion_eligibility=data.get("completion_eligibility", None),
            is_completion_eligible=data.get("is_completion_eligible", None),
            blocking_codes=list(data.get("blocking_codes", [])),
            scored_cluster_ledger=list(data.get("scored_cluster_ledger", [])),
            selected_primary_reason=data.get("selected_primary_reason", ""),
            calibration_timestamp=data.get("calibration_timestamp", datetime.now().isoformat()),
            schema_version=data.get("schema_version", "1.1"),
        )


def _extract_cand_field(cand: Any, key: str, default: Any = None) -> Any:
    if isinstance(cand, dict):
        return cand.get(key, default)
    return getattr(cand, key, default)


def _score_cluster_evidence(
    cluster: dict[str, Any],
    candidates: Optional[Sequence[Any]] = None,
) -> Optional[ClusterEvidenceScore]:
    """Compute a deterministic multi-signal evidence score for a recurring offset cluster."""
    nom = float(cluster.get("nominal_offset_mm", 0.0))
    if nom <= 0.0:
        return None

    sup = int(cluster.get("cluster_discovery_support_count", cluster.get("frequency", 0)))

    # Extract candidate breakdown if present on cluster or aggregated from candidates
    cands_by_band = cluster.get("candidate_counts_by_band")
    has_cand_breakdown = False
    total_cands = int(cluster.get("assigned_candidate_count", 0))
    high_cnt = 0
    med_cnt = 0
    high_ambig_cnt = 0
    low_cnt = 0

    matching_cands: list[Any] = []
    if candidates is not None:
        matching_cands = [
            c for c in candidates
            if abs(float(_extract_cand_field(c, "thickness_mm", -9999.0)) - nom) <= 15.0
        ]

    if isinstance(cands_by_band, dict) and (len(cands_by_band) > 0 or "assigned_candidate_count" in cluster):
        has_cand_breakdown = True
        high_cnt = int(cands_by_band.get("HIGH", 0))
        med_cnt = int(cands_by_band.get("MEDIUM", 0))
        high_ambig_cnt = int(cands_by_band.get("HIGH_AMBIGUOUS", 0))
        low_cnt = int(cands_by_band.get("LOW", 0))
        if total_cands == 0 and sum(cands_by_band.values()) > 0:
            total_cands = int(sum(cands_by_band.values()))
    elif matching_cands:
        has_cand_breakdown = True
        total_cands = len(matching_cands)
        for mc in matching_cands:
            band = _extract_cand_field(mc, "confidence_band", "LOW")
            if band == "HIGH":
                high_cnt += 1
            elif band == "MEDIUM":
                med_cnt += 1
            elif band == "HIGH_AMBIGUOUS":
                high_ambig_cnt += 1
            else:
                low_cnt += 1

    credible_cnt = high_cnt + med_cnt
    wall_like_ratio = (credible_cnt / max(1, total_cands)) if (has_cand_breakdown and total_cands > 0) else 0.0

    # Extract continuity / aspect / semantic rejection stats (prefer cluster fields, else aggregate from candidates)
    mean_len = float(cluster.get("mean_length_mm", 0.0))
    max_len = float(cluster.get("max_length_mm", 0.0))
    mean_sr = float(cluster.get("mean_span_ratio", cluster.get("mean_aspect_ratio", 0.0)))
    sem_rej_ratio = float(cluster.get("semantic_rejection_ratio", -1.0))
    tot_rej_ratio = float(cluster.get("total_rejection_ratio", -1.0))

    if matching_cands:
        if mean_len <= 0.0:
            mean_len = sum(float(_extract_cand_field(mc, "length_mm", 0.0)) for mc in matching_cands) / len(matching_cands)
        if max_len <= 0.0:
            max_len = max(float(_extract_cand_field(mc, "length_mm", 0.0)) for mc in matching_cands)
        if mean_sr <= 0.0:
            mean_sr = sum(float(_extract_cand_field(mc, "span_ratio", 0.0)) for mc in matching_cands) / len(matching_cands)
        if sem_rej_ratio < 0.0:
            sem_rej_cnt = sum(
                1 for mc in matching_cands
                if any(
                    kw in r.lower()
                    for r in (_extract_cand_field(mc, "rejection_reasons", []) or [])
                    for kw in ("excluded semantic", "non-wall", "opening", "layer")
                )
            )
            sem_rej_ratio = sem_rej_cnt / len(matching_cands)
        if tot_rej_ratio < 0.0:
            tot_rej_cnt = sum(1 for mc in matching_cands if (_extract_cand_field(mc, "rejection_reasons", []) or []))
            tot_rej_ratio = tot_rej_cnt / len(matching_cands)

    sem_rej_val = max(0.0, sem_rej_ratio)
    tot_rej_val = max(0.0, tot_rej_ratio)

    # 1. Support Evidence Score
    support_score = round(min(40.0, sup * 0.4), 2) if sup >= 2 else 0.0

    # 2. Candidate Participation & Quality Score
    if has_cand_breakdown:
        cand_quality_score = round(min(50.0, high_cnt * 3.0 + med_cnt * 1.5 + high_ambig_cnt * 0.5), 2)
        if total_cands > 0:
            if credible_cnt > 0:
                cand_ratio_score = round(wall_like_ratio * 25.0, 2)
                detail_penalty = 0.0
            else:
                cand_ratio_score = 0.0
                detail_penalty = -25.0 if (total_cands >= 3 and high_ambig_cnt == 0) else (-10.0 if high_ambig_cnt == 0 else 0.0)
        else:
            cand_ratio_score = 0.0
            detail_penalty = -15.0
    else:
        cand_quality_score = 0.0
        cand_ratio_score = 0.0
        detail_penalty = 0.0

    # 3. Continuity / Length / Aspect Score
    continuity_score = 0.0
    has_continuity = mean_len > 0.0 or max_len > 0.0 or mean_sr > 0.0
    if has_continuity:
        if max_len >= 1500.0 or mean_len >= 600.0:
            continuity_score += 10.0
        elif (max_len > 0.0 and max_len < 400.0) and (mean_len > 0.0 and mean_len < 250.0):
            continuity_score -= 15.0
        if mean_sr >= 2.0:
            continuity_score += 5.0
        elif 0.0 < mean_sr < 1.0:
            continuity_score -= 15.0

    # 4. Semantic & Non-Wall Rejection Evidence Score
    interp_text = (cluster.get("architectural_interpretation") or "").lower()
    rej_text = (cluster.get("rejection_reason") or cluster.get("notes") or "").lower()
    is_excluded_flag = bool(cluster.get("is_excluded_semantic", False))
    is_annotation_only_flag = bool(cluster.get("is_annotation_only", False))
    is_short_detail_flag = bool(cluster.get("is_detail_geometry", False))

    semantic_score = 0.0
    if is_excluded_flag or is_annotation_only_flag or is_short_detail_flag:
        semantic_score -= 30.0
    elif any(kw in f"{interp_text} {rej_text}" for kw in ("annotation", "text", "dimension")):
        semantic_score -= 30.0
    elif sem_rej_val >= 0.90 and credible_cnt == 0:
        semantic_score -= 25.0
    elif any(kw in f"{interp_text} {rej_text}" for kw in ("mullion", "frame", "casing", "not confirmed wall", "detail")):
        semantic_score -= 8.0
    elif any(kw in interp_text for kw in ("structural", "masonry", "load-bearing", "brick", "concrete")):
        semantic_score += 6.0
    elif any(kw in interp_text for kw in ("partition", "half-brick", "stud", "drywall", "single-leaf", "wall")):
        semantic_score += 4.0

    # 5. Soft Dimensional Prior (interpretation/prior only; NEVER vetoes corroborated evidence)
    if 75.0 <= nom <= 450.0:
        dim_prior = 5.0
    elif 35.0 <= nom < 75.0:
        dim_prior = 3.0
    else:
        dim_prior = -15.0

    total_score = round(
        support_score + cand_quality_score + cand_ratio_score + detail_penalty + continuity_score + semantic_score + dim_prior,
        2,
    )

    # Determine eligibility and truthful rejection reasons from independent evidence
    if sup < 2:
        elig = "REJECTED"
        disp = "REJECTED_INSUFFICIENT_SUPPORT"
        reason = f"Low support count ({sup} < 2 minimum required for recurring band)"
    elif is_annotation_only_flag or any(kw in f"{interp_text} {rej_text}" for kw in ("annotation", "text", "dimension")):
        elig = "REJECTED"
        disp = "REJECTED_ANNOTATION_ONLY"
        reason = "Annotation/dimension/text non-wall geometry"
    elif (nom > 450.0 or (0.0 < mean_sr < 1.0)) and credible_cnt == 0 and high_ambig_cnt == 0:
        elig = "REJECTED"
        disp = "REJECTED_AS_SPATIAL"
        reason = f"Zero credible HIGH/MEDIUM wall candidates ({total_cands} LOW) and non-wall aspect/span (span_ratio={mean_sr:.2f}, offset={nom:.1f}mm)"
    elif is_excluded_flag or is_short_detail_flag or (sem_rej_val >= 0.95 and credible_cnt == 0):
        elig = "REJECTED"
        disp = "REJECTED_AS_DETAIL"
        reason = "Rejected by excluded semantic or short/detail geometry evidence with zero credible wall candidates"
    elif has_cand_breakdown and total_cands >= 3 and credible_cnt == 0 and high_ambig_cnt == 0:
        elig = "REJECTED"
        disp = "REJECTED_AS_DETAIL"
        reason = f"Zero credible HIGH/MEDIUM wall candidates across {total_cands} instances (frame/detail pattern)"
    elif has_continuity and max_len > 0.0 and max_len < 350.0 and mean_sr < 1.2 and credible_cnt == 0:
        elig = "REJECTED"
        disp = "REJECTED_AS_DETAIL"
        reason = f"Short/detail geometry (max_len={max_len:.1f}mm, span_ratio={mean_sr:.2f}) with zero credible candidates"
    elif total_score <= 0.0:
        elig = "REJECTED"
        disp = "REJECTED_WEAK_EVIDENCE"
        reason = f"Non-positive cumulative evidence score ({total_score:.2f})"
    else:
        elig = "ELIGIBLE"
        disp = "ELIGIBLE_PRIMARY"
        reason = (
            f"Corroborated wall evidence (score={total_score:.2f}, support={sup}, "
            f"HIGH+MEDIUM={credible_cnt}/{total_cands})"
        )

    return ClusterEvidenceScore(
        nominal_offset_mm=nom,
        support_count=sup,
        assigned_candidate_count=total_cands,
        high_count=high_cnt,
        medium_count=med_cnt,
        high_ambiguous_count=high_ambig_cnt,
        low_count=low_cnt,
        credible_candidate_count=credible_cnt,
        wall_like_candidate_ratio=wall_like_ratio,
        has_candidate_breakdown=has_cand_breakdown,
        mean_length_mm=mean_len,
        max_length_mm=max_len,
        mean_span_ratio=mean_sr,
        semantic_rejection_ratio=sem_rej_val,
        total_rejection_ratio=tot_rej_val,
        support_score=support_score,
        candidate_quality_score=cand_quality_score,
        candidate_ratio_score=cand_ratio_score,
        detail_penalty=detail_penalty,
        continuity_aspect_score=continuity_score,
        semantic_evidence_score=semantic_score,
        dimensional_prior_score=dim_prior,
        total_evidence_score=total_score,
        rank=0,
        eligibility=elig,
        disposition=disp,
        disposition_reason=reason,
    )


def calibrate_drawing(
    file_path: Optional[str | Path] = None,
    source_sha256: Optional[str] = None,
    unit_info: Optional[UnitInfo] = None,
    offset_clusters: Optional[list[dict[str, Any]]] = None,
    tolerance_ratio: float = 0.055,
    candidates: Optional[Sequence[Any]] = None,
) -> DrawingCalibration:
    """Derive an authoritative DrawingCalibration profile via deterministic evidence ranking.

    No hardcoded 75 mm or 150 mm boundary may make a well-corroborated cluster
    eligible or ineligible by itself; thickness ranges serve only for soft priors
    and architectural naming.

    Args:
        file_path: Optional path to the DXF drawing file.
        source_sha256: Optional precomputed SHA-256 fingerprint.
        unit_info: Optional preflight-resolved unit info.
        offset_clusters: Discovered parallel line offset clusters.
        tolerance_ratio: Fractional tolerance window around cluster nominals (default 5.5%).
        candidates: Optional sequence of discovered wall candidates for per-cluster continuity/semantic aggregation.
    """
    fname = Path(file_path).name if file_path else "drawing.dxf"
    sha = source_sha256 or ""
    if not sha and file_path:
        p = Path(file_path)
        if not p.is_file():
            cand = Path("input") / p.name
            if cand.is_file():
                p = cand
        if p.is_file():
            sha = compute_file_sha256(p)

    detected_unit = unit_info.unit.value if unit_info else "mm"
    scale_to_mm = unit_info.scale_to_mm if unit_info else 1.0
    unit_confidence = "HIGH" if unit_info and unit_info.is_determined else ("LOW" if unit_info else "MEDIUM")

    uncertainty_reasons: list[str] = []
    blocking_codes: list[str] = []

    if unit_confidence == "LOW" or scale_to_mm <= 0:
        blocking_codes.append(CalibrationBlockerCode.UNVERIFIED_UNITS.value)
        uncertainty_reasons.append("Drawing units uncertain or unverified from DXF header")

    clusters = offset_clusters or []
    bands: list[ThicknessBand] = []
    primary_band: Optional[ThicknessBand] = None
    partition_bands: list[ThicknessBand] = []
    scored_entries: list[tuple[ClusterEvidenceScore, dict[str, Any]]] = []
    selected_primary_reason = ""

    if clusters:
        for c in clusters:
            sc = _score_cluster_evidence(c, candidates=candidates)
            if sc is not None:
                scored_entries.append((sc, c))

        # Deterministic sort: highest total_evidence_score, then credible_candidate_count, then support_count, then nominal_offset_mm
        scored_entries.sort(
            key=lambda item: (
                1 if item[0].eligibility == "ELIGIBLE" else 0,
                item[0].total_evidence_score,
                item[0].credible_candidate_count,
                item[0].support_count,
                item[0].nominal_offset_mm,
            ),
            reverse=True,
        )

        for rank_idx, (sc, _) in enumerate(scored_entries, start=1):
            sc.rank = rank_idx

        eligible_entries = [(sc, c) for sc, c in scored_entries if sc.eligibility == "ELIGIBLE"]

        if eligible_entries:
            top_sc, top_cluster = eligible_entries[0]
            top_sc.disposition = "SELECTED_PRIMARY"
            selected_primary_reason = (
                f"Rank #1 evidence score ({top_sc.total_evidence_score:.2f}; support={top_sc.support_count}, "
                f"HIGH+MEDIUM={top_sc.credible_candidate_count}/{top_sc.assigned_candidate_count}) outranked "
                f"{len(scored_entries) - 1} competing cluster(s)"
            )
            top_sc.disposition_reason = selected_primary_reason

            # Check for genuine unresolved ambiguity between top 2 distinct eligible wall bands
            if len(eligible_entries) >= 2:
                second_sc, _ = eligible_entries[1]
                if (
                    abs(top_sc.nominal_offset_mm - second_sc.nominal_offset_mm) >= 20.0
                    and abs(top_sc.total_evidence_score - second_sc.total_evidence_score) < 0.5
                    and abs(top_sc.support_count - second_sc.support_count) <= 1
                ):
                    blocking_codes.append(CalibrationBlockerCode.AMBIGUOUS_COMPETING_BANDS.value)
                    uncertainty_reasons.append(
                        f"Ambiguous tie between competing clusters {top_sc.nominal_offset_mm:.1f}mm "
                        f"and {second_sc.nominal_offset_mm:.1f}mm (score diff="
                        f"{abs(top_sc.total_evidence_score - second_sc.total_evidence_score):.2f})"
                    )

            nom = top_sc.nominal_offset_mm
            sup = top_sc.support_count
            min_mm = round(nom * (1.0 - tolerance_ratio), 1)
            max_mm = round(nom * (1.0 + tolerance_ratio), 1)
            if "min_offset_mm" in top_cluster and top_cluster["min_offset_mm"] < min_mm:
                min_mm = round(top_cluster["min_offset_mm"], 1)
            if "max_offset_mm" in top_cluster and top_cluster["max_offset_mm"] > max_mm:
                max_mm = round(top_cluster["max_offset_mm"], 1)

            band_id = f"{int(round(nom))}_PRIMARY"
            if nom >= 150.0:
                interp = f"{round(nom)}mm Primary Structural Wall Band"
            elif nom >= 75.0:
                interp = f"{round(nom)}mm Primary Wall Band (Single-Leaf Masonry / Partition Dominant)"
            else:
                interp = f"{round(nom)}mm Primary Thin Wall Band (Evidence-Corroborated)"

            primary_band = ThicknessBand(
                band_id=band_id,
                nominal_mm=nom,
                min_mm=min_mm,
                max_mm=max_mm,
                support_count=sup,
                interpretation=interp,
                is_primary=True,
                is_partition=False,
            )
            bands.append(primary_band)

        # Preserve secondary & rejected bands cleanly in thickness_bands with truthful ledger annotations
        for sc, oc in scored_entries:
            nom = sc.nominal_offset_mm
            if primary_band and abs(nom - primary_band.nominal_mm) < 15.0:
                continue

            min_mm = round(nom * (1.0 - tolerance_ratio), 1)
            max_mm = round(nom * (1.0 + tolerance_ratio), 1)
            if "min_offset_mm" in oc and oc["min_offset_mm"] < min_mm:
                min_mm = round(oc["min_offset_mm"], 1)
            if "max_offset_mm" in oc and oc["max_offset_mm"] > max_mm:
                max_mm = round(oc["max_offset_mm"], 1)

            # Secondary partition band preservation (thin interior partition thinner than primary wall)
            if (
                primary_band is not None
                and 75.0 <= nom <= 165.0
                and nom < primary_band.nominal_mm
                and abs(nom - primary_band.nominal_mm) >= 10.0
                and sc.disposition != "REJECTED_ANNOTATION_ONLY"
                and sc.support_count >= 2
            ):
                part_band = ThicknessBand(
                    band_id=f"{int(round(nom))}_PARTITION",
                    nominal_mm=nom,
                    min_mm=min_mm,
                    max_mm=max_mm,
                    support_count=sc.support_count,
                    interpretation=f"{round(nom)}mm Partition Wall Band",
                    is_primary=False,
                    is_partition=True,
                )
                if sc.eligibility == "ELIGIBLE":
                    sc.disposition = "PRESERVED_PARTITION"
                    sc.disposition_reason = (
                        f"Preserved as secondary partition band distinct from primary {primary_band.band_id}"
                    )
                partition_bands.append(part_band)
                bands.append(part_band)
                continue

            if any(abs(nom - pb.nominal_mm) < 10.0 for pb in partition_bands):
                continue

            if sc.disposition in ("REJECTED_AS_DETAIL", "REJECTED_ANNOTATION_ONLY") or nom < 75.0:
                tag = "MULLION"
                default_interp = f"{round(nom)}mm Frame/Mullion Detail Band"
            elif nom > 250.0:
                tag = "THICK"
                default_interp = f"{round(nom)}mm Thick/Cavity Offset Band"
            else:
                tag = "SECONDARY"
                default_interp = f"{round(nom)}mm Secondary Wall Band"

            if sc.eligibility == "ELIGIBLE":
                sc.disposition = "PRESERVED_SECONDARY"
                sc.disposition_reason = (
                    f"Preserved as secondary wall band ranked #{sc.rank} behind primary {primary_band.band_id if primary_band else 'N/A'}"
                )

            interp = oc.get("architectural_interpretation") or default_interp
            sec_band = ThicknessBand(
                band_id=f"{int(round(nom))}_{tag}",
                nominal_mm=nom,
                min_mm=min_mm,
                max_mm=max_mm,
                support_count=sc.support_count,
                interpretation=interp,
                is_primary=False,
                is_partition=False,
            )
            bands.append(sec_band)

    # Resolve overall calibration status, typed blockers, and completion eligibility
    if not clusters or not scored_entries:
        is_resolved = False
        default_thickness = None
        status = "UNRESOLVED"
        completion_elig = CompletionEligibility.BLOCKED.value
        is_comp_elig = False
        blocking_codes.append(CalibrationBlockerCode.NO_RECURRING_CLUSTERS.value)
        uncertainty_reasons.append("No recurring parallel wall thickness clusters discovered in drawing geometry")
    elif primary_band is None:
        is_resolved = False
        default_thickness = None
        status = "UNRESOLVED"
        completion_elig = CompletionEligibility.BLOCKED.value
        is_comp_elig = False
        top_sc = scored_entries[0][0]
        if all(sc.support_count < 2 for sc, _ in scored_entries):
            blocking_codes.append(CalibrationBlockerCode.INSUFFICIENT_SUPPORT.value)
            uncertainty_reasons.append(
                f"Low support count ({top_sc.support_count}) for candidate wall band "
                f"({top_sc.nominal_offset_mm:.1f}mm); minimum support of 2 required"
            )
        elif any(sc.disposition == "REJECTED_ANNOTATION_ONLY" for sc, _ in scored_entries) and all(
            sc.credible_candidate_count == 0 for sc, _ in scored_entries
        ):
            blocking_codes.append(CalibrationBlockerCode.ANNOTATION_OR_DETAIL_ONLY.value)
            blocking_codes.append(CalibrationBlockerCode.NO_CREDIBLE_WALL_CANDIDATES.value)
            uncertainty_reasons.append(
                "Only annotation or detail geometry discovered; zero credible wall candidates available"
            )
        else:
            blocking_codes.append(CalibrationBlockerCode.NO_CREDIBLE_WALL_CANDIDATES.value)
            uncertainty_reasons.append(
                f"All {len(scored_entries)} discovered offset clusters failed independent wall evidence gating "
                f"(top candidate {top_sc.nominal_offset_mm:.1f}mm: {top_sc.disposition_reason})"
            )
    elif blocking_codes:
        # e.g. UNVERIFIED_UNITS or AMBIGUOUS_COMPETING_BANDS
        is_resolved = True
        default_thickness = primary_band.nominal_mm
        status = "DEGRADED"
        completion_elig = CompletionEligibility.BLOCKED.value
        is_comp_elig = False
    else:
        is_resolved = True
        default_thickness = primary_band.nominal_mm
        status = "CALIBRATED"
        completion_elig = CompletionEligibility.ELIGIBLE.value
        is_comp_elig = True

    # Compute scale-dependent geometric tolerances
    if is_resolved and default_thickness is not None:
        eff_t = default_thickness
        tolerances = {
            "parallel_angle_tol_deg": 2.0,
            "collinear_distance_tol_mm": max(25.0, round(0.10 * eff_t, 1)),
            "collinear_angle_tol_deg": 3.0,
            "junction_snap_tol_mm": max(50.0, round(0.25 * eff_t, 1)),
            "association_corridor_mm": max(75.0, round(0.33 * eff_t, 1)),
            "min_wall_length_mm": max(200.0, round(1.0 * eff_t, 1)),
            "max_wall_thickness_mm": max(600.0, round(2.5 * eff_t, 1)),
            "min_opening_width_mm": 500.0,
            "max_opening_width_mm": 3500.0,
            # Phase 1.5E2C2R3 / R3R Virtual Junction Tolerances
            "endpoint_snap_tolerance_mm": max(15.0, min(25.0, round(0.08 * eff_t, 1))),
            "virtual_junction_max_extension_mm": max(120.0, round(0.75 * eff_t + 25.0, 1)),
            "candidate_junction_evidence_tol_mm": max(200.0, round(1.10 * eff_t + 2.5, 1)),
            "virtual_junction_drafting_margin_mm": max(20.0, min(50.0, round(0.15 * eff_t + 2.0, 1))),
            "virtual_junction_cluster_radius_mm": max(25.0, min(40.0, round(0.15 * eff_t + 2.0, 1))),
            "virtual_junction_forward_direction_allowance_mm": max(10.0, min(25.0, round(0.07 * eff_t, 1))),
            "virtual_junction_aperture_clearance_mm": max(3.0, min(10.0, round(0.025 * eff_t, 1))),
        }
    else:
        tolerances = {}

    return DrawingCalibration(
        source_filename=fname,
        source_sha256=sha,
        detected_unit=detected_unit,
        scale_to_mm=scale_to_mm,
        unit_confidence=unit_confidence,
        discovered_clusters=clusters,
        thickness_bands=bands,
        primary_wall_band=primary_band,
        partition_wall_bands=partition_bands,
        is_thickness_resolved=is_resolved,
        default_wall_thickness_mm=default_thickness,
        tolerances=tolerances,
        calibration_status=status,
        uncertainty_reasons=uncertainty_reasons,
        completion_eligibility=completion_elig,
        is_completion_eligible=is_comp_elig,
        blocking_codes=blocking_codes,
        scored_cluster_ledger=[sc.to_dict() for sc, _ in scored_entries],
        selected_primary_reason=selected_primary_reason,
    )
