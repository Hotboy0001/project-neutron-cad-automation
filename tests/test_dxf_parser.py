"""Tests for DXF parsing and raw CAD metadata preservation."""

import pytest
from cad_automation.parser.dxf_parser import DXFParser
from cad_automation.semantic_resolver import SemanticType
from cad_automation.units import DrawingUnit


def test_dxf_parser_preserves_raw_data(clean_room_dxf):
    parser = DXFParser()
    parsed = parser.parse_document(clean_room_dxf, filename="test_room.dxf")

    assert parsed.filename == "test_room.dxf"
    assert parsed.unit_info.unit == DrawingUnit.MILLIMETERS
    assert len(parsed.entities) == 6  # 5 walls + 1 door
    assert "A-WALL" in parsed.layers
    assert "A-DOOR" in parsed.layers

    # Check that each entity preserved raw attributes
    for entity in parsed.entities:
        assert entity.handle is not None and entity.handle != ""
        assert entity.original_layer in ("A-WALL", "A-DOOR")
        assert entity.source_filename == "test_room.dxf"
        assert len(entity.original_coordinates) >= 2
        # Verify semantic resolution
        if entity.original_layer == "A-WALL":
            assert entity.semantic_type == SemanticType.WALL
        elif entity.original_layer == "A-DOOR":
            assert entity.semantic_type == SemanticType.DOOR
