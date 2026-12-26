"""Synthetic DXF fixtures and test utilities using ezdxf."""

import pytest
import ezdxf
from ezdxf.document import Drawing


@pytest.fixture
def clean_room_dxf() -> Drawing:
    """
    Synthetic DXF drawing representing a clean, closed rectangular room with a door.
    Units: Millimeters ($INSUNITS = 4).
    """
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters
    msp = doc.modelspace()

    # Create layers
    doc.layers.new(name="A-WALL", dxfattribs={"color": 7})
    doc.layers.new(name="A-DOOR", dxfattribs={"color": 1})

    # Add 4 clean walls (3000 x 4000 mm)
    # Bottom wall in two segments leaving a 900mm gap for a door:
    # (0, 0) -> (1000, 0) and (1900, 0) -> (3000, 0)
    msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "A-WALL"})
    msp.add_line((1900, 0), (3000, 0), dxfattribs={"layer": "A-WALL"})
    # Right wall: (3000, 0) -> (3000, 4000)
    msp.add_line((3000, 0), (3000, 4000), dxfattribs={"layer": "A-WALL"})
    # Top wall: (3000, 4000) -> (0, 4000)
    msp.add_line((3000, 4000), (0, 4000), dxfattribs={"layer": "A-WALL"})
    # Left wall: (0, 4000) -> (0, 0)
    msp.add_line((0, 4000), (0, 0), dxfattribs={"layer": "A-WALL"})

    # Add a door located right at the door opening: (1000, 0) -> (1900, 0)
    msp.add_line((1000, 0), (1900, 0), dxfattribs={"layer": "A-DOOR"})

    return doc


@pytest.fixture
def duplicates_dxf() -> Drawing:
    """
    Synthetic DXF containing:
    1. Exact duplicate lines
    2. Near-duplicate coincident lines (< 0.5 mm apart)
    3. Partial collinear overlaps
    4. Legitimate parallel wall faces (150 mm apart)
    """
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters
    msp = doc.modelspace()
    doc.layers.new(name="A-WALL")

    # 1. Exact duplicates: identical endpoints
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A-WALL"})
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A-WALL"})

    # 2. Near-duplicate coincident lines (0.2 mm deviation)
    msp.add_line((0, 500), (2000, 500), dxfattribs={"layer": "A-WALL"})
    msp.add_line((0.1, 500.1), (1999.9, 500.1), dxfattribs={"layer": "A-WALL"})

    # 3. Partial collinear overlap: (0, 1000)->(2000, 1000) and (1500, 1000)->(3500, 1000)
    msp.add_line((0, 1000), (2000, 1000), dxfattribs={"layer": "A-WALL"})
    msp.add_line((1500, 1000), (3500, 1000), dxfattribs={"layer": "A-WALL"})

    # 4. Legitimate parallel wall faces: 150 mm apart (MUST NOT BE FLAGGED)
    msp.add_line((0, 2000), (2000, 2000), dxfattribs={"layer": "A-WALL"})
    msp.add_line((0, 2150), (2000, 2150), dxfattribs={"layer": "A-WALL"})

    return doc


@pytest.fixture
def wall_issues_dxf() -> Drawing:
    """
    Synthetic DXF containing:
    1. Zero-length wall segment
    2. 10 mm micro-gap between two corner walls
    3. Crossing walls intersecting without a vertex
    """
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters
    msp = doc.modelspace()
    doc.layers.new(name="A-WALL")

    # 1. Zero-length wall
    msp.add_line((500, 500), (500, 500), dxfattribs={"layer": "A-WALL"})

    # 2. Corner with 10 mm micro-gap:
    # Wall A: (0, 0) -> (1000, 0)
    # Wall B: (1010, 0) -> (1010, 1000) (gap is 10 mm between (1000, 0) and (1010, 0))
    msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "A-WALL"})
    msp.add_line((1010, 0), (1010, 1000), dxfattribs={"layer": "A-WALL"})

    # 3. Crossing walls without a junction vertex
    msp.add_line((2000, 0), (2000, 2000), dxfattribs={"layer": "A-WALL"})
    msp.add_line((1000, 1000), (3000, 1000), dxfattribs={"layer": "A-WALL"})

    return doc


@pytest.fixture
def openings_issues_dxf() -> Drawing:
    """
    Synthetic DXF containing:
    1. Unhosted door (floating 800 mm away from wall)
    2. Overlapping doors
    """
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters
    msp = doc.modelspace()
    doc.layers.new(name="A-WALL")
    doc.layers.new(name="A-DOOR")

    # Host wall at y = 0
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A-WALL"})

    # 1. Unhosted door at y = 800 (far from wall)
    msp.add_line((1000, 800), (1900, 800), dxfattribs={"layer": "A-DOOR"})

    # 2. Two overlapping doors at y = 0
    msp.add_line((500, 0), (1300, 0), dxfattribs={"layer": "A-DOOR"})
    msp.add_line((510, 0), (1310, 0), dxfattribs={"layer": "A-DOOR"})

    return doc


@pytest.fixture
def missing_units_dxf() -> Drawing:
    """
    Synthetic DXF without $INSUNITS set (unitless).
    """
    doc = ezdxf.new("R2010")
    # INSUNITS explicitly set to 0 (unspecified)
    doc.header["$INSUNITS"] = 0
    msp = doc.modelspace()
    doc.layers.new(name="WALL")
    msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "WALL"})
    return doc
