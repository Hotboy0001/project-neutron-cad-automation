"""Drawing units detection, scaling and normalization to millimeters."""

from enum import Enum
from typing import Optional, Tuple
from dataclasses import dataclass


class DrawingUnit(str, Enum):
    """Supported drawing units with conversion factors to millimetres."""
    MILLIMETERS = "millimetres"
    CENTIMETERS = "centimetres"
    METERS = "metres"
    INCHES = "inches"
    FEET = "feet"
    UNSPECIFIED = "unspecified"


# Scale factor to convert 1 unit of DrawingUnit to millimetres
SCALE_TO_MM: dict[DrawingUnit, float] = {
    DrawingUnit.MILLIMETERS: 1.0,
    DrawingUnit.CENTIMETERS: 10.0,
    DrawingUnit.METERS: 1000.0,
    DrawingUnit.INCHES: 25.4,
    DrawingUnit.FEET: 304.8,
    DrawingUnit.UNSPECIFIED: 1.0,  # Fallback scale when unspecified
}

# Standard AutoCAD $INSUNITS enumeration mapping
# Reference: AutoCAD DXF reference for $INSUNITS system variable
INSUNITS_MAP: dict[int, DrawingUnit] = {
    0: DrawingUnit.UNSPECIFIED,
    1: DrawingUnit.INCHES,
    2: DrawingUnit.FEET,
    4: DrawingUnit.MILLIMETERS,
    5: DrawingUnit.CENTIMETERS,
    6: DrawingUnit.METERS,
}


@dataclass
class UnitInfo:
    """Information about resolved drawing units."""
    unit: DrawingUnit
    scale_to_mm: float
    raw_insunits: Optional[int]
    is_determined: bool
    warning_message: Optional[str] = None


def resolve_drawing_units(insunits: Optional[int], default_unit: DrawingUnit = DrawingUnit.MILLIMETERS) -> UnitInfo:
    """
    Resolve the drawing unit from DXF $INSUNITS.
    
    If units cannot be determined (unspecified or unrecognized),
    returns is_determined=False with an informative warning message.
    """
    if insunits is None or insunits == 0:
        return UnitInfo(
            unit=default_unit,
            scale_to_mm=SCALE_TO_MM[default_unit],
            raw_insunits=insunits,
            is_determined=False,
            warning_message=(
                f"DXF $INSUNITS is {'missing' if insunits is None else '0 (unspecified)'}. "
                f"Defaulting to {default_unit.value} (scale factor {SCALE_TO_MM[default_unit]:.1f}) "
                f"for geometric validation. Explicit unit verification recommended."
            ),
        )

    resolved = INSUNITS_MAP.get(insunits)
    if resolved is None or resolved == DrawingUnit.UNSPECIFIED:
        return UnitInfo(
            unit=default_unit,
            scale_to_mm=SCALE_TO_MM[default_unit],
            raw_insunits=insunits,
            is_determined=False,
            warning_message=(
                f"DXF $INSUNITS code {insunits} is unsupported or unrecognized. "
                f"Defaulting to {default_unit.value}."
            ),
        )

    return UnitInfo(
        unit=resolved,
        scale_to_mm=SCALE_TO_MM[resolved],
        raw_insunits=insunits,
        is_determined=True,
        warning_message=None,
    )
