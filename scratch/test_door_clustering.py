from cad_automation.engine import ValidationEngine
from collections import Counter
import shapely.geometry as sg
import math

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

door_entities = [e for e in parsed.entities if e.original_layer == 'DOORS']
door_arcs = [e for e in door_entities if e.entity_type == 'ARC']
door_lines = [e for e in door_entities if e.entity_type == 'LINE']

# Cluster arcs that share aperture or are very close (double doors)
# An arc has a center (hinge point) and radius (leaf width).
# Two arcs that are within say 2500mm of each other and have overlapping/nearby bounding boxes
arc_clusters = []
assigned_arcs = set()

for i, a1 in enumerate(door_arcs):
    if a1.handle in assigned_arcs:
        continue
    c1 = a1.normalized_coordinates[0]
    r1 = a1.raw_attribs.get('radius', 0)
    cluster = [a1]
    assigned_arcs.add(a1.handle)
    
    for j, a2 in enumerate(door_arcs):
        if a2.handle in assigned_arcs:
            continue
        c2 = a2.normalized_coordinates[0]
        r2 = a2.raw_attribs.get('radius', 0)
        # Distance between arc centers
        dist_c = math.hypot(c2[0] - c1[0], c2[1] - c1[1])
        # Double doors typically have centers separated by sum of radii or share opening
        if dist_c <= (r1 + r2) * 1.25 and a1.normalized_geometry.distance(a2.normalized_geometry) <= 500.0:
            cluster.append(a2)
            assigned_arcs.add(a2.handle)
            
    arc_clusters.append(cluster)

print(f"Total door arc clusters (door openings with arcs): {len(arc_clusters)}")
from shapely.ops import unary_union
assigned_lines = set()
for idx, ac in enumerate(arc_clusters):
    arc_geoms = [a.normalized_geometry for a in ac]
    union_arc = unary_union(arc_geoms)
    # Search radius: max radius of arcs in cluster + 200mm
    max_r = max(a.raw_attribs.get('radius', 0) for a in ac)
    
    # Lines within max_r + 250mm of the arcs
    cluster_lines = []
    for l in door_lines:
        if l.handle in assigned_lines:
            continue
        if union_arc.distance(l.normalized_geometry) <= max_r * 0.75 or any(l.normalized_geometry.distance(sg.Point(a.normalized_coordinates[0])) <= max_r + 200.0 for a in ac):
            cluster_lines.append(l)
    
    for l in cluster_lines:
        assigned_lines.add(l.handle)
        
    leaf_count = len(ac)
    print(f"  Door Opening {idx+1}: {leaf_count} leaves ({[a.handle for a in ac]}), {len(cluster_lines)} lines, total prims = {leaf_count + len(cluster_lines)}")

unassigned = [l.handle for l in door_lines if l.handle not in assigned_lines]
print(f"\nUnassigned door lines not near any arc: {len(unassigned)}")
if unassigned:
    print(f"  Unassigned handles: {unassigned}")
