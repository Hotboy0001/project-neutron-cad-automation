"""Focused tests proving complete entity accounting and diagnostics."""

import json
import pytest
import ezdxf
from cad_automation.engine import ValidationEngine
from cad_automation.models.issue import AccountingStatus
from cad_automation.semantic_resolver import SemanticType


def test_entity_accounting_complete_types():
    """
    Synthetic DXF containing every semantic type:
    WALL, DOOR, WINDOW, COLUMN, STAIR, DIMENSION, TEXT, UNKNOWN.
    Proves that 100% of entities are accounted for and balanced.
    """
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters
    msp = doc.modelspace()

    # Create distinct architectural layers
    doc.layers.new(name="A-WALL")
    doc.layers.new(name="A-DOOR")
    doc.layers.new(name="A-WIND")
    doc.layers.new(name="A-COL")
    doc.layers.new(name="A-STAIR")
    doc.layers.new(name="MISC_LAYER")

    # 1. WALL entity (LINE)
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A-WALL"})
    # 2. DOOR entity (LINE)
    msp.add_line((2000, 0), (2900, 0), dxfattribs={"layer": "A-DOOR"})
    # 3. WINDOW entity (LINE)
    msp.add_line((3000, 0), (4500, 0), dxfattribs={"layer": "A-WIND"})
    # 4. COLUMN entity (LINE)
    msp.add_line((0, 1000), (300, 1000), dxfattribs={"layer": "A-COL"})
    # 5. STAIR entity (LINE)
    msp.add_line((500, 1000), (1500, 1000), dxfattribs={"layer": "A-STAIR"})
    # 6. TEXT entity
    msp.add_text("ROOM 101", dxfattribs={"layer": "0", "insert": (1000, 500)})
    # 7. DIMENSION entity (linear dimension)
    msp.add_aligned_dim(p1=(0, 0), p2=(2000, 0), distance=100, dxfattribs={"layer": "0"})
    # 8. UNKNOWN entity on non-matching layer
    msp.add_line((5000, 5000), (6000, 6000), dxfattribs={"layer": "MISC_LAYER"})

    total_expected = 8

    engine = ValidationEngine()
    report = engine.validate_document(doc, filename="accounting_complete.dxf")

    # 1. Total count checks
    assert report.entity_count == total_expected
    assert report.accounting.reported_entity_total == total_expected
    assert report.accounting.counted_entity_total == total_expected
    assert report.accounting.difference == 0
    assert report.accounting.status == AccountingStatus.BALANCED

    # 2. Verify all SemanticType members exist in entity_counts_by_semantic_type
    for st in SemanticType:
        assert st.value in report.entity_counts_by_semantic_type

    # 3. Check individual semantic counts
    counts = report.entity_counts_by_semantic_type
    assert counts[SemanticType.WALL.value] == 1
    assert counts[SemanticType.DOOR.value] == 1
    assert counts[SemanticType.WINDOW.value] == 1
    assert counts[SemanticType.COLUMN.value] == 1
    assert counts[SemanticType.STAIR.value] == 1
    assert counts[SemanticType.TEXT.value] == 1
    assert counts[SemanticType.DIMENSION.value] == 1
    assert counts[SemanticType.UNKNOWN.value] == 1

    # Exact mathematical equality
    assert sum(counts.values()) == report.entity_count

    # 4. Verify DXF type breakdown sums to entity_count
    assert sum(report.entity_counts_by_dxf_type.values()) == report.entity_count
    assert "LINE" in report.entity_counts_by_dxf_type
    assert "TEXT" in report.entity_counts_by_dxf_type
    assert "DIMENSION" in report.entity_counts_by_dxf_type

    # 5. Verify layer breakdown sums to entity_count
    assert sum(report.entity_counts_by_layer.values()) == report.entity_count
    assert report.entity_counts_by_layer["A-WALL"] == 1
    assert report.entity_counts_by_layer["MISC_LAYER"] == 1

    # 6. Check JSON serialization includes all accounting fields
    json_str = engine.report_generator.to_json(report)
    parsed = json.loads(json_str)
    assert parsed["accounting"]["status"] == "BALANCED"
    assert parsed["accounting"]["difference"] == 0
    assert parsed["accounting"]["counted_entity_total"] == total_expected
    assert parsed["entity_counts_by_semantic_type"]["DIMENSION"] == 1
    assert parsed["entity_counts_by_semantic_type"]["TEXT"] == 1


def test_clean_room_accounting_balanced(clean_room_dxf):
    """Verify accounting balance on existing clean_room_dxf fixture."""
    engine = ValidationEngine()
    report = engine.validate_document(clean_room_dxf, filename="clean_room.dxf")

    assert report.entity_count == 6
    assert report.accounting.status == AccountingStatus.BALANCED
    assert report.accounting.difference == 0
    assert sum(report.entity_counts_by_semantic_type.values()) == 6
    assert sum(report.entity_counts_by_dxf_type.values()) == 6
    assert sum(report.entity_counts_by_layer.values()) == 6
