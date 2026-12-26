from cad_automation.engine import ValidationEngine
import math
import shapely.geometry as sg
from shapely.ops import unary_union

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

entities_by_handle = {e.handle: e for e in parsed.entities}
door_entities = [e for e in parsed.entities if e.original_layer == 'DOORS']
door_arcs = [e for e in door_entities if e.entity_type == 'ARC']

# 15 leaf hypotheses
leaf_hypotheses = []
assigned_arcs = set()
for i, a1 in enumerate(door_arcs):
    if a1.handle in assigned_arcs:
        continue
    c1 = a1.normalized_coordinates[0]
    r1 = a1.raw_attribs.get('radius', 0)
    g1 = a1.normalized_geometry
    p1_start = g1.coords[0]
    p1_end = g1.coords[-1]
    group = [a1]
    assigned_arcs.add(a1.handle)
    for j, a2 in enumerate(door_arcs):
        if a2.handle in assigned_arcs:
            continue
        g2 = a2.normalized_geometry
        p2_start = g2.coords[0]
        p2_end = g2.coords[-1]
        d_ends = min(
            math.hypot(p1_start[0]-p2_start[0], p1_start[1]-p2_start[1]),
            math.hypot(p1_start[0]-p2_end[0], p1_start[1]-p2_end[1]),
            math.hypot(p1_end[0]-p2_start[0], p1_end[1]-p2_start[1]),
            math.hypot(p1_end[0]-p2_end[0], p1_end[1]-p2_end[1]),
        )
        if d_ends <= 5.0:
            group.append(a2)
            assigned_arcs.add(a2.handle)
    leaf_hypotheses.append(group)

print("Checking potential double-leaf pairings among the 15 leaf hypotheses:")
double_pairs = []
for i in range(len(leaf_hypotheses)):
    lh1 = leaf_hypotheses[i]
    r1 = max(a.raw_attribs.get('radius', 0) for a in lh1)
    g1 = unary_union([a.normalized_geometry for a in lh1])
    h1 = lh1[0].normalized_coordinates[0] # primary hinge
    for j in range(i + 1, len(leaf_hypotheses)):
        lh2 = leaf_hypotheses[j]
        r2 = max(a.raw_attribs.get('radius', 0) for a in lh2)
        g2 = unary_union([a.normalized_geometry for a in lh2])
        h2 = lh2[0].normalized_coordinates[0]
        dist_h = math.hypot(h1[0]-h2[0], h1[1]-h2[1])
        dist_g = g1.distance(g2)
        if dist_h <= (r1 + r2) * 1.5 or dist_g <= 1000.0:
            print(f"  Leaf {i+1} and Leaf {j+1}: hinge_dist={dist_h:.1f}mm, geom_dist={dist_g:.1f}mm, radii=({r1:.1f}, {r2:.1f})")
