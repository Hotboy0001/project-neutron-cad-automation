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

# 15 leaf hypotheses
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

# For each leaf hypothesis, examine nearby door lines:
# A line belongs to a door if:
# 1. It is directly connected (touches or within 50mm) to the arc or another frame line in the door cluster
# 2. It lies within the door opening bounds (aperture + frame margin of 100mm)
for idx, lh in enumerate(leaf_hypotheses):
    u_arc = unary_union([a.normalized_geometry for a in lh])
    r = max(a.raw_attribs.get('radius', 0) for a in lh)
    # Hinge is the center of the arc
    h = lh[0].normalized_coordinates[0]
    
    # Let's find lines touching the arc or within 100mm of the hinge or arc ends
    arc_pts = []
    for a in lh:
        arc_pts.extend([a.normalized_geometry.coords[0], a.normalized_geometry.coords[-1]])
        
    nearby_lines = []
    for l in door_lines:
        lg = l.normalized_geometry
        # Distance to arc geometry
        d_arc = u_arc.distance(lg)
        d_hinge = math.hypot(lg.centroid.x - h[0], lg.centroid.y - h[1])
        if d_arc <= r + 50.0 and d_hinge <= r + 150.0:
            nearby_lines.append(l)
            
    print(f"\nDoor Leaf {idx+1} ({[a.handle for a in lh]}): r={r:.1f}, hinge=({h[0]:.1f}, {h[1]:.1f})")
    print(f"  Nearby lines count: {len(nearby_lines)}")
    # Find frame lines (short transverse lines representing jamb depth)
    jamb_depths = []
    for l in nearby_lines:
        c = list(l.normalized_geometry.coords)
        dx = abs(c[1][0] - c[0][0])
        dy = abs(c[1][1] - c[0][1])
        length = math.hypot(dx, dy)
        if 100.0 <= length <= 400.0:
            jamb_depths.append(round(length, 1))
    print(f"  Plausible jamb return lengths (frame depths): {Counter(jamb_depths)}")
