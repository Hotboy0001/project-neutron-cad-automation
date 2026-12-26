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
door_lines = [e for e in door_entities if e.entity_type == 'LINE']

# Step 1: Analyze arcs to build swing-leaf hypotheses
# Check which arcs form a single leaf (piecewise connected or concentric/offset)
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
        c2 = a2.normalized_coordinates[0]
        r2 = a2.raw_attribs.get('radius', 0)
        g2 = a2.normalized_geometry
        p2_start = g2.coords[0]
        p2_end = g2.coords[-1]
        
        # Check piecewise continuity: endpoints meet within 5mm
        d_ends = min(
            math.hypot(p1_start[0]-p2_start[0], p1_start[1]-p2_start[1]),
            math.hypot(p1_start[0]-p2_end[0], p1_start[1]-p2_end[1]),
            math.hypot(p1_end[0]-p2_start[0], p1_end[1]-p2_start[1]),
            math.hypot(p1_end[0]-p2_end[0], p1_end[1]-p2_end[1]),
        )
        # Check concentric / duplicate: centers within 25mm and radii within 50mm
        d_center = math.hypot(c1[0]-c2[0], c1[1]-c2[1])
        d_radius = abs(r1 - r2)
        
        if d_ends <= 5.0 or (d_center <= 25.0 and d_radius <= 50.0):
            group.append(a2)
            assigned_arcs.add(a2.handle)
            
    leaf_hypotheses.append(group)

print(f"Total swing-leaf hypotheses from 21 arcs: {len(leaf_hypotheses)}")
for idx, lh in enumerate(leaf_hypotheses):
    handles = [a.handle for a in lh]
    geoms = [a.normalized_geometry for a in lh]
    u_geom = unary_union(geoms)
    r_est = max(a.raw_attribs.get('radius', 0) for a in lh)
    print(f"Leaf {idx+1}: {len(lh)} arcs ({handles}), r_est={r_est:.1f}, bounds={u_geom.bounds}")
