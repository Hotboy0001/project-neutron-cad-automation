from cad_automation.engine import ValidationEngine
from collections import Counter
import shapely.geometry as sg
import math

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

win_entities = [e for e in parsed.entities if e.original_layer == 'WINDOWS']
print(f"Total window lines: {len(win_entities)}")

# Analyze angles and lengths of window lines
h_lines = [] # roughly horizontal (angle ~ 0 or 180)
v_lines = [] # roughly vertical (angle ~ 90)
other_lines = []

for e in win_entities:
    coords = list(e.normalized_geometry.coords)
    dx = coords[1][0] - coords[0][0]
    dy = coords[1][1] - coords[0][1]
    length = math.hypot(dx, dy)
    ang = math.degrees(math.atan2(dy, dx)) % 180.0
    ang_norm = min(ang, 180.0 - ang)
    
    if ang_norm <= 5.0:
        h_lines.append((e, length, coords))
    elif abs(ang - 90.0) <= 5.0:
        v_lines.append((e, length, coords))
    else:
        other_lines.append((e, length, coords, ang))

print(f"Horizontal lines: {len(h_lines)}")
print(f"Vertical lines: {len(v_lines)}")
print(f"Other angle lines: {len(other_lines)}")

# Look at connected components / spatial clusters of window lines:
# Lines within say 100mm of each other
from shapely.ops import unary_union
win_geoms = [e.normalized_geometry for e in win_entities]
buffered = [g.buffer(80.0) for g in win_geoms]
merged_poly = unary_union(buffered)

if merged_poly.geom_type == 'MultiPolygon':
    polys = list(merged_poly.geoms)
elif merged_poly.geom_type == 'Polygon':
    polys = [merged_poly]
else:
    polys = []

print(f"\nConnected spatial clusters of window lines (buffer=80mm): {len(polys)}")
for idx, p in enumerate(polys):
    contained = [e.handle for e in win_entities if p.intersects(e.normalized_geometry)]
    bounds = p.bounds
    bw = bounds[2] - bounds[0] - 160.0
    bh = bounds[3] - bounds[1] - 160.0
    print(f"  Cluster {idx+1}: {len(contained)} primitives, bounds approx {bw:.0f}x{bh:.0f} mm, center=({(bounds[0]+bounds[2])/2:.0f}, {(bounds[1]+bounds[3])/2:.0f})")
