"""Validation issue and report models conforming to Phase 1 specifications."""

from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class IssueSeverity(str, Enum):
    """Severity of a detected validation issue."""
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class IssueFixability(str, Enum):
    """Categorization of whether an issue can be corrected automatically."""
    AUTO = "AUTO"
    REVIEW = "REVIEW"
    MANUAL = "MANUAL"


class IssueCategory(str, Enum):
    """Category of CAD validation issue."""
    DUPLICATE_GEOMETRY = "DUPLICATE_GEOMETRY"
    WALL_GEOMETRY = "WALL_GEOMETRY"
    OPENING_PLACEMENT = "OPENING_PLACEMENT"
    DRAWING_UNITS = "DRAWING_UNITS"
    LAYER_CONFORMANCE = "LAYER_CONFORMANCE"
    SYNTAX_ERROR = "SYNTAX_ERROR"


class OverallStatus(str, Enum):
    """Overall status of validation."""
    PASS = "PASS"
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
    FAIL = "FAIL"


class ValidationIssue(BaseModel):
    """
    Representation of an individual validation issue detected in CAD geometry.
    """
    id: str = Field(..., description="Unique issue identifier, e.g. ISS-DUP-001")
    rule_id: str = Field(..., description="Rule identifier, e.g. DUP-001, WALL-001")
    category: IssueCategory = Field(..., description="High-level category of the issue")
    severity: IssueSeverity = Field(..., description="Severity level")
    fixability: IssueFixability = Field(..., description="Safe automation fix classification")
    entity_handles: list[str] = Field(default_factory=list, description="Original DXF entity handles affected")
    description: str = Field(..., description="Detailed description of the problem")
    coordinates: Optional[list[tuple[float, float]]] = Field(
        default=None, description="Relevant 2D coordinates in normalized millimetres"
    )
    suggested_correction: str = Field(..., description="Recommended fix or guidance")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Detection confidence from 0.0 to 1.0")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary structured metadata for debugging/fixes")


class AccountingStatus(str, Enum):
    """Status of entity accounting verification."""
    BALANCED = "BALANCED"
    DISCREPANCY = "DISCREPANCY"


class EntityAccounting(BaseModel):
    """Explicit accounting audit reconciling counted versus reported entities."""
    counted_entity_total: int = Field(..., description="Sum of entities across all semantic types")
    reported_entity_total: int = Field(..., description="Total entities parsed from CAD modelspace")
    difference: int = Field(default=0, description="Difference between counted and reported totals")
    status: AccountingStatus = Field(default=AccountingStatus.BALANCED, description="Accounting balance status: BALANCED or DISCREPANCY")


class ValidationReport(BaseModel):
    """
    Comprehensive validation report summarizing the DXF drawing analysis.
    """
    filename: str = Field(..., description="Source DXF filename")
    dxf_version: str = Field(..., description="AutoCAD DXF version (e.g. AC1027, R2013)")
    drawing_units: str = Field(..., description="Resolved drawing units (millimetres, metres, etc.)")
    entity_count: int = Field(default=0, description="Total parsed CAD entities")
    wall_count: int = Field(default=0, description="Count of entities classified as WALL")
    door_count: int = Field(default=0, description="Count of entities classified as DOOR")
    window_count: int = Field(default=0, description="Count of entities classified as WINDOW")
    unknown_entity_count: int = Field(default=0, description="Count of unclassified entities")
    error_count: int = Field(default=0, description="Total issues with severity ERROR")
    warning_count: int = Field(default=0, description="Total issues with severity WARNING")
    info_count: int = Field(default=0, description="Total issues with severity INFO")
    validation_score: float = Field(..., ge=0.0, le=100.0, description="Quality score from 0 to 100")
    status: OverallStatus = Field(..., description="Overall drawing status: PASS, PASS_WITH_WARNINGS, FAIL")
    issues: list[ValidationIssue] = Field(default_factory=list, description="List of all detected issues")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Report metadata (timestamp, tolerances, etc.)")

    # Phase 1.5A Entity Accounting and Diagnostics
    entity_counts_by_semantic_type: dict[str, int] = Field(
        default_factory=dict, description="Complete breakdown of entities across all semantic types"
    )
    entity_counts_by_dxf_type: dict[str, int] = Field(
        default_factory=dict, description="Breakdown of entities by DXF primitive type (LINE, ARC, etc.)"
    )
    entity_counts_by_layer: dict[str, int] = Field(
        default_factory=dict, description="Breakdown of entities across all drawing layers"
    )
    accounting: EntityAccounting = Field(
        default_factory=lambda: EntityAccounting(counted_entity_total=0, reported_entity_total=0, difference=0, status=AccountingStatus.BALANCED),
        description="Explicit accounting check showing counted vs reported totals, difference, and status",
    )
