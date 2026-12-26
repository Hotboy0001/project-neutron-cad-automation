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

# For each leaf hypothesis, establish:
# - hinge position
# - radius
# - aperture corridor
# - frame envelope
door_models = []
for idx, lh in enumerate(leaf_hypotheses):
    u_arc = unary_union([a.normalized_geometry for a in lh])
    r = max(a.raw_attribs.get('radius', 0) for a in lh)
    h = lh[0].normalized_coordinates[0]
    
    # Identify the closed latch point from the arc endpoints
    # The arc endpoints are:
    arc_ends = []
    for a in lh:
        g = a.normalized_geometry
        arc_ends.extend([g.coords[0], g.coords[-1]])
        
    # The two extreme endpoints of the compound arc:
    # One is near the latch (at distance ~r from hinge), one is near the open position
    # Let's find the endpoints that have degree 1 in the arc chain:
    chain_ends = [p for p in arc_ends if sum(math.hypot(p[0]-q[0], p[1]-q[1]) < 2.0 for q in arc_ends) == 1]
    
    door_models.append({
        'id': f"DOOR_{idx+1}",
        'arcs': lh,
        'radius': r,
        'hinge': h,
        'chain_ends': chain_ends,
        'lines': [],
    })

# Assign each door line to the best door leaf hypothesis with positive evidence
assigned_line_handles = set()
for l in door_lines:
    lg = l.normalized_geometry
    l_mid = lg.centroid
    best_door = None
    best_dist = 999999.0
    
    for dm in door_models:
        h = dm['hinge']
        r = dm['radius']
        u_arc = unary_union([a.normalized_geometry for a in dm['arcs']])
        
        # Positive evidence:
        # 1. Line distance to hinge <= r + 80mm
        # 2. Line distance to arc geometry <= r + 50mm
        # 3. Line midpoint inside local corridor around door
        dist_h = math.hypot(l_mid.x - h[0], l_mid.y - h[1])
        dist_arc = u_arc.distance(lg)
        
        # A line belongs to this door if it's within r + 80mm of hinge and close to arc
        if dist_h <= r + 80.0 and dist_arc <= 350.0:
            # Score by proximity
            score_dist = dist_arc + dist_h * 0.5
            if score_dist < best_dist:
                best_dist = score_dist
                best_door = dm
                
    if best_door:
        best_door['lines'].append(l)
        assigned_line_handles.add(l.handle)

print(f"Total assigned door lines: {len(assigned_line_handles)} / {len(door_lines)}")
print(f"Unassigned door lines: {len(door_lines) - len(assigned_line_handles)}")

for dm in door_models:
    lines = dm['lines']
    arc_handles = [a.handle for a in dm['arcs']]
    line_handles = [l.handle for l in lines]
    all_geoms = [a.normalized_geometry for a in dm['arcs']] + [l.normalized_geometry for l in lines]
    u = unary_union(all_geoms)
    # Compute frame-only geometry (excluding arc and leaf line of length ~800)
    frame_lines = []
    for l in lines:
        coords = list(l.normalized_geometry.coords)
        length = math.hypot(coords[1][0] - coords[0][0], coords[1][1] - coords[0][1])
        if length < dm['radius'] * 0.9:  # excludes leaf line
            frame_lines.append(l.normalized_geometry)
            
    if frame_lines:
        u_frame = unary_union(frame_lines)
        fb = u_frame.bounds
        fd_x = fb[2] - fb[0]
        fd_y = fb[3] - fb[1]
        depth = min(fd_x, fd_y)
        width = max(fd_x, fd_y)
    else:
        depth = 0
        width = dm['radius']
        
    print(f"\n{dm['id']} (Arcs {arc_handles}): {len(lines)} lines, r={dm['radius']:.1f}")
    print(f"  Frame bounds: {depth:.1f} depth x {width:.1f} width, Overall bounds: {u.bounds[2]-u.bounds[0]:.1f} x {u.bounds[3]-u.bounds[1]:.1f}")
