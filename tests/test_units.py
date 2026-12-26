"""Tests for drawing units detection and scaling."""

import pytest
from cad_automation.units import resolve_drawing_units, DrawingUnit, SCALE_TO_MM


def test_resolve_standard_units():
    # INSUNITS: 1=Inches, 2=Feet, 4=Millimeters, 5=Centimeters, 6=Meters
    assert resolve_drawing_units(4).unit == DrawingUnit.MILLIMETERS
    assert resolve_drawing_units(4).scale_to_mm == 1.0
    assert resolve_drawing_units(4).is_determined is True

    assert resolve_drawing_units(5).unit == DrawingUnit.CENTIMETERS
    assert resolve_drawing_units(5).scale_to_mm == 10.0
    assert resolve_drawing_units(5).is_determined is True

    assert resolve_drawing_units(6).unit == DrawingUnit.METERS
    assert resolve_drawing_units(6).scale_to_mm == 1000.0
    assert resolve_drawing_units(6).is_determined is True

    assert resolve_drawing_units(1).unit == DrawingUnit.INCHES
    assert resolve_drawing_units(1).scale_to_mm == 25.4
    assert resolve_drawing_units(1).is_determined is True

    assert resolve_drawing_units(2).unit == DrawingUnit.FEET
    assert resolve_drawing_units(2).scale_to_mm == 304.8
    assert resolve_drawing_units(2).is_determined is True


def test_unspecified_units_warning():
    # 0 or None should emit warning and return is_determined=False
    info_none = resolve_drawing_units(None)
    assert info_none.is_determined is False
    assert info_none.warning_message is not None
    assert "missing" in info_none.warning_message

    info_zero = resolve_drawing_units(0)
    assert info_zero.is_determined is False
    assert info_zero.warning_message is not None
    assert "unspecified" in info_zero.warning_message
