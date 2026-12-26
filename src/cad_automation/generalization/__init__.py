"""Generalization and multi-drawing intake package."""

from cad_automation.generalization.models import (
    CapabilityClassification,
    DrawingEvaluationMetrics,
    DrawingRegion,
    EvaluationManifestRecord,
    GeneralizationPreflightResult,
    OrientationAnalysis,
    PreflightRisk,
)
from cad_automation.generalization.preflight import (
    GeneralizationPreflightEngine,
    generate_preflight_markdown_report,
)
from cad_automation.generalization.manifest import (
    EvaluationManifestManager,
)
from cad_automation.generalization.calibration import (
    CalibrationBlockerCode,
    ClusterEvidenceScore,
    CompletionEligibility,
    DrawingCalibration,
    ThicknessBand,
    UnresolvedCalibrationError,
    calibrate_drawing,
)

__all__ = [
    "CapabilityClassification",
    "DrawingEvaluationMetrics",
    "DrawingRegion",
    "EvaluationManifestRecord",
    "GeneralizationPreflightResult",
    "OrientationAnalysis",
    "PreflightRisk",
    "GeneralizationPreflightEngine",
    "generate_preflight_markdown_report",
    "EvaluationManifestManager",
    "CalibrationBlockerCode",
    "ClusterEvidenceScore",
    "CompletionEligibility",
    "DrawingCalibration",
    "ThicknessBand",
    "UnresolvedCalibrationError",
    "calibrate_drawing",
]

