"""Tests for report generator and schema compliance."""

import json
import pytest
from cad_automation.engine import ValidationEngine
from cad_automation.models.issue import OverallStatus


def test_report_schema_and_metrics(clean_room_dxf):
    engine = ValidationEngine()
    report = engine.validate_document(clean_room_dxf, filename="clean_room.dxf")

    # Verify all required summary attributes from Requirement 8
    assert report.filename == "clean_room.dxf"
    assert report.dxf_version is not None
    assert report.drawing_units == "millimetres"
    assert report.entity_count == 6
    assert report.wall_count == 5
    assert report.door_count == 1
    assert report.window_count == 0
    assert report.unknown_entity_count == 0
    assert report.error_count == 0
    assert report.warning_count == 0
    assert report.validation_score == 100.0
    assert report.status == OverallStatus.PASS

    # Test JSON serialization
    json_str = engine.report_generator.to_json(report)
    parsed = json.loads(json_str)
    assert parsed["filename"] == "clean_room.dxf"
    assert parsed["validation_score"] == 100.0
    assert parsed["status"] == "PASS"


def test_missing_units_warning_in_report(missing_units_dxf):
    engine = ValidationEngine()
    report = engine.validate_document(missing_units_dxf, filename="unitless.dxf")

    assert report.status == OverallStatus.PASS_WITH_WARNINGS
    assert report.warning_count >= 1
    assert any(i.rule_id == "UNIT-001" for i in report.issues)
