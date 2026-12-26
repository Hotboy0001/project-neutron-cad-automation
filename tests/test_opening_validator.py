"""Tests for opening (door and window) validation."""

import pytest
from cad_automation.engine import ValidationEngine
from cad_automation.models.issue import IssueSeverity


def test_opening_validator_issues(openings_issues_dxf):
    engine = ValidationEngine()
    report = engine.validate_document(openings_issues_dxf, filename="openings_test.dxf")

    rule_ids = [i.rule_id for i in report.issues]

    # 1. Unhosted door (floating far from wall)
    assert "OPN-001" in rule_ids
    unhosted = next(i for i in report.issues if i.rule_id == "OPN-001")
    assert unhosted.severity == IssueSeverity.WARNING
    assert "away from nearest wall" in unhosted.description

    # 2. Overlapping doors
    assert "OPN-002" in rule_ids
    overlap = next(i for i in report.issues if i.rule_id == "OPN-002")
    assert overlap.severity == IssueSeverity.WARNING


def test_clean_room_door(clean_room_dxf):
    engine = ValidationEngine()
    report = engine.validate_document(clean_room_dxf, filename="clean_room.dxf")

    # In clean room, door is right along the wall opening, so no unhosted door issue
    opening_issues = [i for i in report.issues if i.rule_id.startswith("OPN-")]
    assert len(opening_issues) == 0
