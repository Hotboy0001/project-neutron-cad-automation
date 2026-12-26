from cad_automation.engine import ValidationEngine
import json
import shapely.geometry as sg
import math

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

entities_by_handle = {e.handle: e for e in parsed.entities}

with open('reports/favour_ground_floor_opening_clusters.json') as f:
    data = json.load(f)

win_large = [w for w in data['window_openings'] if w.get('width_mm', 0) > 400]
print(f"Total >400mm windows: {len(win_large)}")

for idx, w in enumerate(win_large):
    c = w['opening_center']
    prims = w['primitives']
    prim_lines = [entities_by_handle[p['handle']] for p in prims]
    h_lines = []
    v_lines = []
    for l in prim_lines:
        coords = list(l.normalized_geometry.coords)
        dx = abs(coords[1][0] - coords[0][0])
        dy = abs(coords[1][1] - coords[0][1])
        if dx > dy:
            h_lines.append((l.handle, dx))
        else:
            v_lines.append((l.handle, dy))
    print(f"\nWindow {idx+1}: {w['id']} width={w['width_mm']:.1f}, depth={w['frame_depth_mm']:.1f}, prims={len(prims)} (H={len(h_lines)}, V={len(v_lines)})")
    print(f"  H line lengths: {[round(x[1], 1) for x in h_lines]}")
    print(f"  V line lengths: {[round(x[1], 1) for x in v_lines]}")
