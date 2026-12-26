"""Configuration and geometric tolerance parameters for CAD validation."""

from pydantic import BaseModel, Field
from cad_automation.units import DrawingUnit
from cad_automation.semantic_resolver import SemanticConfig


class TolerancesConfig(BaseModel):
    """Geometric tolerance parameters (in normalized millimetres)."""

    # Coordinate snapping tolerance for near-coincident points
    snap_tolerance_mm: float = Field(default=0.5, description="Snap tolerance for endpoint snapping")

    # Duplicate & overlap detection tolerances
    duplicate_distance_tolerance_mm: float = Field(
        default=0.2, description="Max perpendicular distance between lines to consider coincident"
    )
    duplicate_angle_tolerance_deg: float = Field(
        default=0.5, description="Max angular deviation for parallel/collinear overlap"
    )

    # Legitimate parallel wall faces minimum separation
    parallel_wall_min_distance_mm: float = Field(
        default=25.0, description="Minimum separation between legitimate parallel wall lines"
    )

    # Wall validation tolerances
    zero_length_tolerance_mm: float = Field(
        default=0.01, description="Line segments shorter than this are zero-length/degenerate"
    )
    micro_gap_tolerance_mm: float = Field(
        default=25.0, description="Max distance for an open endpoint to be flagged as a micro-gap"
    )
    dangling_wall_min_length_mm: float = Field(
        default=100.0, description="Minimum length of a dangling wall to check"
    )

    # Opening placement tolerances
    opening_max_wall_distance_mm: float = Field(
        default=150.0, description="Max distance from a wall segment for door/window to be hosted"
    )
    opening_overlap_tolerance_mm: float = Field(
        default=50.0, description="Distance threshold for flagging overlapping openings"
    )


class ValidationConfig(BaseModel):
    """Overall validation engine configuration."""
    default_unit: DrawingUnit = Field(default=DrawingUnit.MILLIMETERS)
    tolerances: TolerancesConfig = Field(default_factory=TolerancesConfig)
    semantics: SemanticConfig = Field(default_factory=SemanticConfig)
    
    # Severity weighting for validation score (0 to 100)
    error_penalty: float = Field(default=15.0)
    warning_penalty: float = Field(default=3.0)
