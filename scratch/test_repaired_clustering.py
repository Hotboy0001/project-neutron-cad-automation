"""Test the repaired door clustering and window panel audit on favour_ground_floor.dxf."""
from cad_automation.engine import ValidationEngine
from collections import Counter
import math
import shapely.geometry as sg
from shapely.ops import unary_union

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

door_entities = [e for e in parsed.entities if e.original_layer == 'DOORS']
door_arcs = [e for e in door_entities if e.entity_type == 'ARC']
door_lines = [e for e in door_entities if e.entity_type == 'LINE']

# 1. Group arcs into leaf hypotheses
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

print(f"Total leaf hypotheses: {len(leaf_hypotheses)}")

# For each leaf hypothesis, compute:
# - primary hinge position
# - radius
# - aperture vector
# - aperture segment
door_clusters = []
for idx, lh in enumerate(leaf_hypotheses):
    u_arc = unary_union([a.normalized_geometry for a in lh])
    r = max(a.raw_attribs.get('radius', 0) for a in lh)
    h = lh[0].normalized_coordinates[0]
    
    # Identify the closed latch point
    # Collect all arc segment endpoints
    all_ends = []
    for a in lh:
        all_ends.extend([a.normalized_geometry.coords[0], a.normalized_geometry.coords[-1]])
    # Filter to chain endpoints (degree 1)
    chain_ends = [p for p in all_ends if sum(math.hypot(p[0]-q[0], p[1]-q[1]) < 2.0 for q in all_ends) == 1]
    
    # One chain end is at distance ~r from hinge along the threshold axis
    # The other chain end is the open position
    # In AutoCAD architectural doors, the threshold axis is along X or Y
    # Let's find which chain end is aligned with H horizontally or vertically
    latch_pt = None
    open_pt = None
    for p in chain_ends:
        dx = abs(p[0] - h[0])
        dy = abs(p[1] - h[1])
        # If aligned along X axis (dy ~ 0) or Y axis (dx ~ 0)
        if dy < 15.0 or dx < 15.0:
            latch_pt = p
        else:
            open_pt = p
            
    if not latch_pt and chain_ends:
        latch_pt = chain_ends[0]
    if not open_pt and len(chain_ends) > 1:
        open_pt = chain_ends[1]
        
    door_clusters.append({
        'id': f"DOOR_{idx+1}",
        'arcs': lh,
        'radius': r,
        'hinge': h,
        'latch': latch_pt,
        'open_pt': open_pt,
        'u_arc': u_arc,
        'lines': [],
    })

# Assign lines using strict positive membership evidence:
# Line must be:
# 1. Connected to hinge or latch or arc (dist <= 30mm)
# 2. Or within aperture corridor: dist to segment [H, Latch] <= 300mm AND projected interval in [-100, W+100]
# 3. And NOT closer to a competing door
assigned_lines = set()
for l in door_lines:
    lg = l.normalized_geometry
    l_mid = lg.centroid
    best_door = None
    best_score = 999999.0
    evidence = []
    
    for dc in door_clusters:
        h = dc['hinge']
        latch = dc['latch']
        r = dc['radius']
        u_arc = dc['u_arc']
        
        # Distance to hinge, latch, and arc
        d_hinge = math.hypot(l_mid.x - h[0], l_mid.y - h[1])
        d_latch = math.hypot(l_mid.x - latch[0], l_mid.y - latch[1]) if latch else 9999.0
        d_arc = u_arc.distance(lg)
        
        # Aperture segment
        if latch:
            ap_seg = sg.LineString([h, latch])
            d_ap = ap_seg.distance(lg)
        else:
            d_ap = d_hinge
            
        # Is this line a plausible member of this door?
        # A door frame line is near hinge (<= 150mm), near latch (<= 150mm),
        # or leaf edge (distance to arc <= 100mm, distance to hinge <= r + 50)
        is_member = False
        reasons = []
        if d_hinge <= 180.0:
            is_member = True
            reasons.append("hinge_jamb")
        elif d_latch <= 180.0:
            is_member = True
            reasons.append("latch_jamb")
        elif d_arc <= 50.0 and d_hinge <= r + 80.0:
            is_member = True
            reasons.append("leaf_edge_or_swing")
        elif d_ap <= 150.0 and d_hinge <= r + 80.0:
            is_member = True
            reasons.append("threshold_corridor")
            
        if is_member:
            score = min(d_hinge, d_latch, d_arc)
            if score < best_score:
                best_score = score
                best_door = dc
                evidence = reasons
                
    if best_door:
        best_door['lines'].append((l, evidence))
        assigned_lines.add(l.handle)

print(f"\nAssigned door lines: {len(assigned_lines)} / {len(door_lines)}")
print(f"Unassigned door lines: {len(door_lines) - len(assigned_lines)}")

for dc in door_clusters:
    lines = [x[0] for x in dc['lines']]
    arc_handles = [a.handle for a in dc['arcs']]
    r = dc['radius']
    
    # Calculate frame depth strictly from jamb lines of length <= 350mm
    jamb_lengths = []
    for l in lines:
        coords = list(l.normalized_geometry.coords)
        length = math.hypot(coords[1][0] - coords[0][0], coords[1][1] - coords[0][1])
        if 80.0 <= length <= 400.0:
            jamb_lengths.append(round(length, 1))
            
    frame_depth = jamb_lengths[0] if jamb_lengths else 225.0
    # Overall bounds
    all_geoms = [a.normalized_geometry for a in dc['arcs']] + [l.normalized_geometry for l in lines]
    u = unary_union(all_geoms)
    diag = math.hypot(u.bounds[2] - u.bounds[0], u.bounds[3] - u.bounds[1])
    
    print(f"\n{dc['id']} (Arcs {arc_handles}): {len(lines)} lines, r={r:.1f}")
    print(f"  Frame depth: {frame_depth:.1f} mm, Aperture width: {r:.1f} mm, BBox diag: {diag:.1f} mm")
    if r > diag:
        print(f"  ** INVARIANT FAILURE: width > diag **")
    if frame_depth > 450:
        print(f"  ** INVARIANT FAILURE: implausible depth **")
