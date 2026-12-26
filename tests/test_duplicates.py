"""Tests for duplicate and collinear overlap detection."""

import pytest
from cad_automation.engine import ValidationEngine
from cad_automation.models.issue import IssueSeverity, IssueFixability


def test_duplicate_detection_categories(duplicates_dxf):
    engine = ValidationEngine()
    report = engine.validate_document(duplicates_dxf, filename="duplicates_test.dxf")

    rule_ids = [issue.rule_id for issue in report.issues]
    
    # 1. Exact duplicate must be detected
    assert "DUP-001" in rule_ids
    exact_issue = next(i for i in report.issues if i.rule_id == "DUP-001")
    assert exact_issue.severity == IssueSeverity.ERROR
    assert exact_issue.fixability == IssueFixability.AUTO
    assert exact_issue.confidence_score == 1.0

    # 2. Near-duplicate coincident must be detected
    assert "DUP-002" in rule_ids
    near_issue = next(i for i in report.issues if i.rule_id == "DUP-002")
    assert near_issue.severity == IssueSeverity.WARNING
    assert near_issue.fixability == IssueFixability.AUTO

    # 3. Partial collinear overlap must be detected
    assert "DUP-003" in rule_ids
    collinear_issue = next(i for i in report.issues if i.rule_id == "DUP-003")
    assert collinear_issue.severity == IssueSeverity.WARNING
    assert collinear_issue.fixability == IssueFixability.REVIEW

    # 4. Legitimate parallel walls (150 mm apart) MUST NOT be flagged as duplicate
    for issue in report.issues:
        if issue.rule_id in ("DUP-001", "DUP-002", "DUP-003"):
            # Ensure coordinates don't belong to the parallel wall at y=2000 and y=2150
            if issue.coordinates:
                ys = [c[1] for c in issue.coordinates]
                assert not (2000.0 in ys and 2150.0 in ys)
