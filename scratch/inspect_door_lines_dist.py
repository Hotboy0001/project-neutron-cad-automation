from cad_automation.engine import ValidationEngine
from collections import Counter
import math
import shapely.geometry as sg
from shapely.ops import unary_union

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

entities_by_handle = {e.handle: e for e in parsed.entities}
door_entities = [e for e in parsed.entities if e.original_layer == 'DOORS']
door_arcs = [e for e in door_entities if e.entity_type == 'ARC']
door_lines = [e for e in door_entities if e.entity_type == 'LINE']

# Run the leaf hypothesis grouping
leaf_hypotheses = []
assigned_arcs = set()
for i, a1 in enumerate(door_arcs):
    if a1.handle in assigned_arcs:
        continue
    group = [a1]
    assigned_arcs.add(a1.handle)
    for j, a2 in enumerate(door_arcs):
        if a2.handle in assigned_arcs:
            continue
        g1 = a1.normalized_geometry
        g2 = a2.normalized_geometry
        d_ends = min(
            math.hypot(g1.coords[0][0]-g2.coords[0][0], g1.coords[0][1]-g2.coords[0][1]),
            math.hypot(g1.coords[0][0]-g2.coords[-1][0], g1.coords[0][1]-g2.coords[-1][1]),
            math.hypot(g1.coords[-1][0]-g2.coords[0][0], g1.coords[-1][1]-g2.coords[0][1]),
            math.hypot(g1.coords[-1][0]-g2.coords[-1][0], g1.coords[-1][1]-g2.coords[-1][1]),
        )
        if d_ends <= 5.0:
            group.append(a2)
            assigned_arcs.add(a2.handle)
    leaf_hypotheses.append(group)

# What are the door lines in general?
# Where are all 216 door lines located relative to the 15 door hinges?
line_lengths = []
for l in door_lines:
    coords = list(l.normalized_geometry.coords)
    length = math.hypot(coords[1][0] - coords[0][0], coords[1][1] - coords[0][1])
    # Min distance to any leaf arc
    min_d_arc = min(unary_union([a.normalized_geometry for a in lh]).distance(l.normalized_geometry) for lh in leaf_hypotheses)
    min_d_hinge = min(math.hypot(l.normalized_geometry.centroid.x - lh[0].normalized_coordinates[0][0], l.normalized_geometry.centroid.y - lh[0].normalized_coordinates[0][1]) for lh in leaf_hypotheses)
    line_lengths.append((l.handle, round(length, 1), round(min_d_arc, 1), round(min_d_hinge, 1)))

print("Top 10 closest to door arcs:")
for item in line_lengths[:15]:
    print(f"Handle {item[0]}: length={item[1]}, dist_arc={item[2]}, dist_hinge={item[3]}")

# Buckets of dist_arc
print("\nBuckets of min_d_arc (by 100mm):")
print(Counter(round(item[2] / 100) * 100 for item in line_lengths))
