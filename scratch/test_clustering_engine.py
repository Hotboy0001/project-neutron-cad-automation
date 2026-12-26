"""Scratch test to prototype and verify opening clustering logic."""
import math
from collections import Counter, defaultdict
import shapely.geometry as sg
from shapely.ops import unary_union

from cad_automation.engine import ValidationEngine
from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyContext,
    AssemblyMethod,
    OpeningType,
    PrimitiveProvenance,
    ArchitecturalOpening,
)
from cad_automation.assembly.wall_network import WallNetworkReconstructor

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

# Step 1: Wall network for provisional association
wall_reconstructor = WallNetworkReconstructor()
wall_result = wall_reconstructor.reconstruct(parsed)
print(f"Wall assemblies for weak context: {len(wall_result.wall_assemblies)}")

# Step 2: Door and window primitives
door_entities = [e for e in parsed.entities if e.semantic_type.value == 'DOOR']
window_entities = [e for e in parsed.entities if e.semantic_type.value == 'WINDOW']
print(f"Candidate door primitives: {len(door_entities)}")
print(f"Candidate window primitives: {len(window_entities)}")

# Group Door Arcs into clusters
door_arcs = [e for e in door_entities if e.entity_type == 'ARC']
door_lines = [e for e in door_entities if e.entity_type == 'LINE']
assigned_arcs = set()
arc_clusters = []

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
        dist_c = math.hypot(c2[0] - c1[0], c2[1] - c1[1])
        if dist_c <= (r1 + r2) * 1.35 and a1.normalized_geometry.distance(a2.normalized_geometry) <= 500.0:
            cluster.append(a2)
            assigned_arcs.add(a2.handle)
            
    arc_clusters.append(cluster)

print(f"Door arc clusters: {len(arc_clusters)}")

assigned_lines = set()
door_assemblies = []
for idx, ac in enumerate(arc_clusters):
    arc_geoms = [a.normalized_geometry for a in ac]
    union_arc = unary_union(arc_geoms)
    max_r = max(a.raw_attribs.get('radius', 0) for a in ac)
    
    cluster_lines = []
    for l in door_lines:
        if l.handle in assigned_lines:
            continue
        # Check proximity to arc or hinge
        dist_arc = union_arc.distance(l.normalized_geometry)
        dist_hinge = min(l.normalized_geometry.distance(sg.Point(a.normalized_coordinates[0])) for a in ac)
        if dist_arc <= max_r * 0.75 or dist_hinge <= max_r + 250.0:
            cluster_lines.append(l)
    
    for l in cluster_lines:
        assigned_lines.add(l.handle)
        
    all_cluster_entities = ac + cluster_lines
    provs = [PrimitiveProvenance.from_cad_entity(e) for e in all_cluster_entities]
    
    # Calculate geometric properties
    union_geom = unary_union([e.normalized_geometry for e in all_cluster_entities])
    minx, miny, maxx, maxy = union_geom.bounds
    dx = maxx - minx
    dy = maxy - miny
    
    leaf_count = len(ac)
    total_r = sum(a.raw_attribs.get('radius', 0) for a in ac)
    width = total_r
    depth = min(dx, dy)
    orientation = 0.0 if dx >= dy else 90.0
    center = ((minx + maxx) / 2.0, (miny + maxy) / 2.0)
    hinges = [a.normalized_coordinates[0] for a in ac]
    
    door_obj = ArchitecturalOpening.create(
        object_type=ArchitecturalObjectType.DOOR,
        opening_type=OpeningType.DOOR,
        primitives=provs,
        assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
        classification_confidence=1.0,
        assembly_confidence=0.95,
        width_mm=round(width, 1),
        frame_depth_mm=round(depth, 1),
        orientation_deg=round(orientation, 1),
        opening_center=(round(center[0], 1), round(center[1], 1)),
        bounding_box=(round(minx, 1), round(miny, 1), round(maxx, 1), round(maxy, 1)),
        geometry_wkt=union_geom.wkt,
        swing_wkt=union_arc.wkt,
        hinge_points=hinges,
        leaf_count=leaf_count,
        prefix="OPENING",
    )
    door_assemblies.append(door_obj)

print(f"Generated {len(door_assemblies)} door assemblies.")
print(f"Unassigned door lines: {len(door_lines) - len(assigned_lines)}")

# Group Window Primitives
win_geoms = [e.normalized_geometry for e in window_entities]
buffered = [g.buffer(80.0) for g in win_geoms]
merged_poly = unary_union(buffered)

if merged_poly.geom_type == 'MultiPolygon':
    polys = list(merged_poly.geoms)
elif merged_poly.geom_type == 'Polygon':
    polys = [merged_poly]
else:
    polys = []

print(f"Window spatial clusters: {len(polys)}")
win_assemblies = []
assigned_win_prims = set()

for idx, p in enumerate(polys):
    cluster_entities = [e for e in window_entities if p.intersects(e.normalized_geometry)]
    provs = [PrimitiveProvenance.from_cad_entity(e) for e in cluster_entities]
    for e in cluster_entities:
        assigned_win_prims.add(e.handle)
        
    union_geom = unary_union([e.normalized_geometry for e in cluster_entities])
    minx, miny, maxx, maxy = union_geom.bounds
    dx = maxx - minx
    dy = maxy - miny
    
    # Longitudinal dimension is width, transverse is depth
    if dx >= dy:
        width = dx
        depth = max(dy, 150.0)
        orientation = 0.0
    else:
        width = dy
        depth = max(dx, 150.0)
        orientation = 90.0
        
    center = ((minx + maxx) / 2.0, (miny + maxy) / 2.0)
    
    win_obj = ArchitecturalOpening.create(
        object_type=ArchitecturalObjectType.WINDOW,
        opening_type=OpeningType.WINDOW,
        primitives=provs,
        assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
        classification_confidence=1.0,
        assembly_confidence=0.95,
        width_mm=round(width, 1),
        frame_depth_mm=round(depth, 1),
        orientation_deg=round(orientation, 1),
        opening_center=(round(center[0], 1), round(center[1], 1)),
        bounding_box=(round(minx, 1), round(miny, 1), round(maxx, 1), round(maxy, 1)),
        geometry_wkt=union_geom.wkt,
        prefix="OPENING",
    )
    win_assemblies.append(win_obj)

print(f"Generated {len(win_assemblies)} window assemblies.")
print(f"Unassigned window primitives: {len(window_entities) - len(assigned_win_prims)}")

# Test AssemblyContext uniqueness and conflicts
ctx = AssemblyContext()
for d in door_assemblies:
    ctx.add_object(d)
for w in win_assemblies:
    ctx.add_object(w)

print(f"Total objects in AssemblyContext: {ctx.object_count} ({len(ctx.openings)} openings)")
print(f"Total conflicts: {len(ctx.conflicts)}")
