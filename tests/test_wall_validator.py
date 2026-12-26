"""Tests for basic wall validation without requiring closed polygons."""

import pytest
from cad_automation.engine import ValidationEngine
from cad_automation.models.issue import IssueSeverity


def test_wall_validator_issues(wall_issues_dxf):
    engine = ValidationEngine()
    report = engine.validate_document(wall_issues_dxf, filename="walls_test.dxf")

    rule_ids = [i.rule_id for i in report.issues]

    # 1. Zero-length wall segment
    assert "WALL-001" in rule_ids
    zero_len_issue = next(i for i in report.issues if i.rule_id == "WALL-001")
    assert zero_len_issue.severity == IssueSeverity.ERROR

    # 2. 10 mm micro-gap
    assert "WALL-002" in rule_ids
    gap_issue = next(i for i in report.issues if i.rule_id == "WALL-002")
    assert gap_issue.severity == IssueSeverity.WARNING
    assert "micro-gap" in gap_issue.description.lower()

    # 3. Crossing walls without vertex
    assert "WALL-003" in rule_ids
    cross_issue = next(i for i in report.issues if i.rule_id == "WALL-003")
    assert cross_issue.severity == IssueSeverity.WARNING


def test_clean_room_walls(clean_room_dxf):
    engine = ValidationEngine()
    report = engine.validate_document(clean_room_dxf, filename="clean_room.dxf")

    # Clean room walls should have no errors or micro-gaps
    wall_errors = [i for i in report.issues if i.rule_id in ("WALL-001", "WALL-002", "WALL-003")]
    assert len(wall_errors) == 0
