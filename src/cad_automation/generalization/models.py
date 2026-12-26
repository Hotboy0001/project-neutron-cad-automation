from __future__ import annotations

"""Data models for generalization preflight, capability classification, and evaluation manifest."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class CapabilityClassification(str, Enum):
    """Drawing capability classification for automated architectural processing."""
    SUPPORTED_HIGH_CONFIDENCE = "SUPPORTED_HIGH_CONFIDENCE"
    SUPPORTED_WITH_LIMITATIONS = "SUPPORTED_WITH_LIMITATIONS"
    DIAGNOSTIC_ONLY = "DIAGNOSTIC_ONLY"
    UNSUPPORTED_SAFE_STOP = "UNSUPPORTED_SAFE_STOP"


@dataclass
class PreflightRisk:
    """A detected risk, anomaly, or limitation in the input drawing."""
    category: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    description: str
    metric_value: Optional[Any] = None
    entity_handles: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "category": self.category,
            "severity": self.severity,
            "description": self.description,
        }
        if self.metric_value is not None:
            d["metric_value"] = self.metric_value
        if self.entity_handles:
            d["entity_handles"] = self.entity_handles
        return d


@dataclass
class OrientationAnalysis:
    """Dominant geometric orientation analysis across linear geometry."""
    dominant_angles_deg: list[float] = field(default_factory=list)
    principal_axes_deg: list[float] = field(default_factory=list)
    plan_rotation_deg: float = 0.0
    orthogonality_index: float = 1.0  # Fraction of linear geometry aligned with principal axes
    is_predominantly_orthogonal: bool = True
    angle_distribution: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dominant_angles_deg": [round(a, 1) for a in self.dominant_angles_deg],
            "principal_axes_deg": [round(a, 1) for a in self.principal_axes_deg],
            "plan_rotation_deg": round(self.plan_rotation_deg, 2),
            "orthogonality_index": round(self.orthogonality_index, 3),
            "is_predominantly_orthogonal": self.is_predominantly_orthogonal,
            "angle_distribution": {k: round(v, 2) for k, v in self.angle_distribution.items()},
        }


@dataclass
class DrawingRegion:
    """A spatial region / building cluster detected in the drawing."""
    region_id: str
    bounds: list[float]  # [min_x, min_y, max_x, max_y]
    width_mm: float
    height_mm: float
    centroid: list[float]
    entity_count: int
    density: float
    classification: str  # PRIMARY_ARCHITECTURAL_PLAN, SECONDARY_REGION, TITLE_BLOCK_BORDER, MARGINAL_ANNOTATION
    unique_entity_count: int = 0
    unique_linear_primitive_count: int = 0
    entity_counts_by_type: dict[str, int] = field(default_factory=dict)
    entity_counts_by_layer: dict[str, int] = field(default_factory=dict)
    assigned_handles: list[str] = field(default_factory=list)
    unassigned_or_outlier_count: int = 0
    annotation_entity_count: int = 0
    percentage_of_model_space_entities: float = 0.0
    percentage_of_eligible_linework: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "region_id": self.region_id,
            "bounds": [round(v, 1) for v in self.bounds],
            "width_mm": round(self.width_mm, 1),
            "height_mm": round(self.height_mm, 1),
            "centroid": [round(v, 1) for v in self.centroid],
            "entity_count": self.entity_count,
            "density": round(self.density, 6),
            "classification": self.classification,
            "unique_entity_count": self.unique_entity_count or self.entity_count,
            "unique_linear_primitive_count": self.unique_linear_primitive_count,
            "entity_counts_by_type": self.entity_counts_by_type,
            "entity_counts_by_layer": self.entity_counts_by_layer,
            "assigned_handles": self.assigned_handles,
            "unassigned_or_outlier_count": self.unassigned_or_outlier_count,
            "annotation_entity_count": self.annotation_entity_count,
            "percentage_of_model_space_entities": round(self.percentage_of_model_space_entities, 2),
            "percentage_of_eligible_linework": round(self.percentage_of_eligible_linework, 2),
        }


@dataclass
class GeneralizationPreflightResult:
    """Comprehensive diagnostic result of generalization preflight inspection."""
    source_filename: str
    source_sha256: str
    file_size_bytes: int
    dxf_version: str
    units: dict[str, Any]
    entity_accounting: dict[str, Any]
    coordinate_extents: dict[str, Any]
    entity_type_distribution: dict[str, int]
    layer_inventory: list[dict[str, Any]]
    block_inventory: list[dict[str, Any]]
    model_space_vs_paper_space: dict[str, Any]
    dominant_geometric_orientations: OrientationAnalysis
    recurring_parallel_offset_clusters: list[dict[str, Any]]
    probable_drawing_regions: list[DrawingRegion]
    unsupported_entity_types: list[dict[str, Any]]
    detected_risks_and_limitations: list[PreflightRisk]
    capability_classification: CapabilityClassification
    classification_reasons: list[str]
    safe_stop_triggered: bool
    safe_stop_reason: Optional[str] = None
    overall_graphical_extents: dict[str, Any] = field(default_factory=dict)
    architectural_linework_extents: dict[str, Any] = field(default_factory=dict)
    opening_geometry_extents: dict[str, Any] = field(default_factory=dict)
    eligible_architectural_geometry_extents: dict[str, Any] = field(default_factory=dict)
    architectural_geometry_extents: dict[str, Any] = field(default_factory=dict)
    door_window_geometry_extents: dict[str, Any] = field(default_factory=dict)
    annotation_extents: dict[str, Any] = field(default_factory=dict)
    primary_region_extents: dict[str, Any] = field(default_factory=dict)
    coordinate_system_info: dict[str, Any] = field(default_factory=dict)
    normalization_origin: list[float] = field(default_factory=list)
    normalization_translation: dict[str, Any] = field(default_factory=dict)
    outlier_entities: list[dict[str, Any]] = field(default_factory=list)
    entity_support_by_scope: dict[str, Any] = field(default_factory=dict)
    region_entity_reconciliation: dict[str, Any] = field(default_factory=dict)
    schema_version: str = "1.0"
    producing_command: str = "generalization-preflight"
    production_timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def can_proceed_to_synthesis(self) -> bool:
        """Automated architectural synthesis is permitted only for supported drawings."""
        return (
            self.capability_classification in (
                CapabilityClassification.SUPPORTED_HIGH_CONFIDENCE,
                CapabilityClassification.SUPPORTED_WITH_LIMITATIONS,
            )
            and not self.safe_stop_triggered
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "producing_command": self.producing_command,
            "production_timestamp": self.production_timestamp,
            "source_filename": self.source_filename,
            "source_sha256": self.source_sha256,
            "file_size_bytes": self.file_size_bytes,
            "dxf_version": self.dxf_version,
            "capability_classification": self.capability_classification.value,
            "classification_reasons": self.classification_reasons,
            "safe_stop_triggered": self.safe_stop_triggered,
            "safe_stop_reason": self.safe_stop_reason,
            "can_proceed_to_synthesis": self.can_proceed_to_synthesis,
            "units": self.units,
            "coordinate_system_info": self.coordinate_system_info,
            "entity_accounting": self.entity_accounting,
            "coordinate_extents": self.coordinate_extents,
            "overall_graphical_extents": self.overall_graphical_extents or self.coordinate_extents,
            "architectural_linework_extents": self.architectural_linework_extents,
            "opening_geometry_extents": self.opening_geometry_extents or self.door_window_geometry_extents,
            "eligible_architectural_geometry_extents": self.eligible_architectural_geometry_extents or self.architectural_geometry_extents,
            "architectural_geometry_extents": self.architectural_geometry_extents or self.eligible_architectural_geometry_extents,
            "door_window_geometry_extents": self.door_window_geometry_extents or self.opening_geometry_extents,
            "annotation_extents": self.annotation_extents,
            "primary_region_extents": self.primary_region_extents,
            "normalization_origin": self.normalization_origin,
            "normalization_translation": self.normalization_translation,
            "outlier_entities": self.outlier_entities,
            "entity_support_by_scope": self.entity_support_by_scope,
            "region_entity_reconciliation": self.region_entity_reconciliation,
            "entity_type_distribution": self.entity_type_distribution,
            "layer_inventory": self.layer_inventory,
            "block_inventory": self.block_inventory,
            "model_space_vs_paper_space": self.model_space_vs_paper_space,
            "dominant_geometric_orientations": self.dominant_geometric_orientations.to_dict(),
            "recurring_parallel_offset_clusters": self.recurring_parallel_offset_clusters,
            "probable_drawing_regions": [r.to_dict() for r in self.probable_drawing_regions],
            "unsupported_entity_types": self.unsupported_entity_types,
            "detected_risks_and_limitations": [r.to_dict() for r in self.detected_risks_and_limitations],
        }


@dataclass
class EvaluationManifestRecord:
    """Record in the generalization evaluation manifest for a single drawing."""
    source_filename: str
    source_sha256: str
    preflight_classification: str
    detected_units: str
    supported_features: list[str] = field(default_factory=list)
    unsupported_features: list[str] = field(default_factory=list)
    manually_reviewed_sample_walls: list[str] = field(default_factory=list)
    manually_reviewed_sample_doors: list[str] = field(default_factory=list)
    manually_reviewed_sample_windows: list[str] = field(default_factory=list)
    known_non_architectural_samples: list[str] = field(default_factory=list)
    expected_safe_stop_conditions: list[str] = field(default_factory=list)
    evaluation_status: str = "PENDING_REVIEW"
    registered_at: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "source_filename": self.source_filename,
            "source_sha256": self.source_sha256,
            "preflight_classification": self.preflight_classification,
            "detected_units": self.detected_units,
            "supported_features": self.supported_features,
            "unsupported_features": self.unsupported_features,
            "manually_reviewed_sample_walls": self.manually_reviewed_sample_walls,
            "manually_reviewed_sample_doors": self.manually_reviewed_sample_doors,
            "manually_reviewed_sample_windows": self.manually_reviewed_sample_windows,
            "known_non_architectural_samples": self.known_non_architectural_samples,
            "expected_safe_stop_conditions": self.expected_safe_stop_conditions,
            "evaluation_status": self.evaluation_status,
            "registered_at": self.registered_at,
        }
        if self.notes:
            d["notes"] = self.notes
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EvaluationManifestRecord":
        return cls(
            source_filename=data.get("source_filename", ""),
            source_sha256=data.get("source_sha256", ""),
            preflight_classification=data.get("preflight_classification", "DIAGNOSTIC_ONLY"),
            detected_units=data.get("detected_units", "unspecified"),
            supported_features=data.get("supported_features", []),
            unsupported_features=data.get("unsupported_features", []),
            manually_reviewed_sample_walls=data.get("manually_reviewed_sample_walls", []),
            manually_reviewed_sample_doors=data.get("manually_reviewed_sample_doors", []),
            manually_reviewed_sample_windows=data.get("manually_reviewed_sample_windows", []),
            known_non_architectural_samples=data.get("known_non_architectural_samples", []),
            expected_safe_stop_conditions=data.get("expected_safe_stop_conditions", []),
            evaluation_status=data.get("evaluation_status", "PENDING_REVIEW"),
            registered_at=data.get("registered_at", datetime.now().isoformat()),
            notes=data.get("notes"),
        )


@dataclass
class DrawingEvaluationMetrics:
    """Per-drawing metrics for generalization benchmarking (never averaged blindly)."""
    source_filename: str
    source_sha256: str
    entity_accounting_completeness: float = 1.0
    crash_free_execution: bool = True
    source_file_invariance: bool = True
    supported_geometry_percentage: float = 0.0
    wall_precision_and_recall: dict[str, float] = field(default_factory=lambda: {"precision": 0.0, "recall": 0.0, "sample_count": 0})
    door_precision_and_recall: dict[str, float] = field(default_factory=lambda: {"precision": 0.0, "recall": 0.0, "sample_count": 0})
    window_precision_and_recall: dict[str, float] = field(default_factory=lambda: {"precision": 0.0, "recall": 0.0, "sample_count": 0})
    primitive_conflicts_count: int = 0
    false_wall_rate: float = 0.0
    confidence_calibration: dict[str, Any] = field(default_factory=dict)
    unsupported_feature_rate: float = 0.0
    unhosted_and_ambiguous_object_rates: dict[str, float] = field(default_factory=lambda: {"unhosted_rate": 0.0, "ambiguous_rate": 0.0})

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_filename": self.source_filename,
            "source_sha256": self.source_sha256,
            "entity_accounting_completeness": round(self.entity_accounting_completeness, 4),
            "crash_free_execution": self.crash_free_execution,
            "source_file_invariance": self.source_file_invariance,
            "supported_geometry_percentage": round(self.supported_geometry_percentage, 2),
            "wall_precision_and_recall": self.wall_precision_and_recall,
            "door_precision_and_recall": self.door_precision_and_recall,
            "window_precision_and_recall": self.window_precision_and_recall,
            "primitive_conflicts_count": self.primitive_conflicts_count,
            "false_wall_rate": round(self.false_wall_rate, 4),
            "confidence_calibration": self.confidence_calibration,
            "unsupported_feature_rate": round(self.unsupported_feature_rate, 4),
            "unhosted_and_ambiguous_object_rates": self.unhosted_and_ambiguous_object_rates,
        }
