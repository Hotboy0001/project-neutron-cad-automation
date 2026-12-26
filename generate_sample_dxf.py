"""Generates a sample DXF floor plan with common CAD conditions."""

import ezdxf

def generate():
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # Millimeters
    msp = doc.modelspace()

    doc.layers.new(name="A-WALL", dxfattribs={"color": 7})
    doc.layers.new(name="A-DOOR", dxfattribs={"color": 1})
    doc.layers.new(name="A-WINDOW", dxfattribs={"color": 3})

    # Outer perimeter walls (5000 x 4000 mm)
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A-WALL"})
    # Intentional exact duplicate line
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A-WALL"})

    # Bottom right wall
    msp.add_line((2900, 0), (5000, 0), dxfattribs={"layer": "A-WALL"})

    # Right wall
    msp.add_line((5000, 0), (5000, 4000), dxfattribs={"layer": "A-WALL"})

    # Top wall with an 8mm micro-gap at the top left corner:
    # Top wall ends at (8, 4000) instead of (0, 4000)
    msp.add_line((5000, 4000), (8, 4000), dxfattribs={"layer": "A-WALL"})

    # Left wall: (0, 4000) -> (0, 0)
    msp.add_line((0, 4000), (0, 0), dxfattribs={"layer": "A-WALL"})

    # Legitimate parallel wall partition (150 mm thick interior wall)
    msp.add_line((2000, 1000), (4000, 1000), dxfattribs={"layer": "A-WALL"})
    msp.add_line((2000, 1150), (4000, 1150), dxfattribs={"layer": "A-WALL"})

    # Door placed properly in wall opening (2000, 0) -> (2900, 0)
    msp.add_line((2000, 0), (2900, 0), dxfattribs={"layer": "A-DOOR"})

    # Window on right wall
    msp.add_line((5000, 1500), (5000, 2500), dxfattribs={"layer": "A-WINDOW"})

    # Floating unhosted door (placed at (2500, 2500) in the middle of the room)
    msp.add_line((2500, 2500), (3400, 2500), dxfattribs={"layer": "A-DOOR"})

    doc.saveas("input/floorplan.dxf")
    print("Successfully generated input/floorplan.dxf")

if __name__ == "__main__":
    generate()
