from cad_automation.engine import ValidationEngine
from collections import Counter
import shapely.geometry as sg
import math

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

door_entities = [e for e in parsed.entities if e.original_layer == 'DOORS']
window_entities = [e for e in parsed.entities if e.original_layer == 'WINDOWS']

door_arcs = [e for e in door_entities if e.entity_type == 'ARC']
print(f"Door ARCs ({len(door_arcs)}):")
for a in door_arcs:
    center = a.normalized_coordinates[0]
    radius = a.raw_attribs.get('radius', 0)
    sa = a.raw_attribs.get('start_angle', 0)
    ea = a.raw_attribs.get('end_angle', 0)
    print(f"  Arc {a.handle}: center=({center[0]:.1f}, {center[1]:.1f}), radius={radius:.1f}, angles=({sa:.1f}, {ea:.1f})")

# Let's inspect spatial clusters of door primitives:
door_lines = [e for e in door_entities if e.entity_type == 'LINE']
print(f"\nAnalyzing spatial clustering for doors...")

# For each arc, see which door lines are within distance radius * 1.2 of the center
for idx, a in enumerate(door_arcs):
    center = a.normalized_coordinates[0]
    radius = a.raw_attribs.get('radius', 0)
    pt_c = sg.Point(center)
    # Find lines whose geometry is within radius + 150mm of the center
    nearby = []
    for l in door_lines:
        if l.normalized_geometry.distance(pt_c) <= radius + 150.0:
            coords = list(l.normalized_geometry.coords)
            length = math.hypot(coords[1][0] - coords[0][0], coords[1][1] - coords[0][1])
            nearby.append((l.handle, round(length, 1)))
    print(f"Arc {a.handle} at ({center[0]:.0f}, {center[1]:.0f}) radius {radius:.0f}: {len(nearby)} nearby door lines: {nearby[:6]}")
