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

win_300 = [w for w in data['window_openings'] if 290 <= w.get('width_mm', 0) <= 320]
print(f"Total ~300mm windows: {len(win_300)}")

# Check their locations and surrounding context
# Look at the coordinates of the lines in these windows
for idx, w in enumerate(win_300):
    c = w['opening_center']
    prims = w['primitives']
    prim_lines = [entities_by_handle[p['handle']] for p in prims]
    print(f"\n--- 300mm Window {idx+1}: {w['id']} at ({c[0]:.1f}, {c[1]:.1f}) ---")
    for l in prim_lines:
        geom = l.normalized_geometry
        dx = geom.bounds[2] - geom.bounds[0]
        dy = geom.bounds[3] - geom.bounds[1]
        print(f"  {l.handle}: coords={list(geom.coords)} length={math.hypot(dx, dy):.1f}")
    
    # Check if there are other window lines nearby (e.g. within 1500mm)
    nearby_wins = [
        other for other in data['window_openings']
        if other['id'] != w['id'] and math.hypot(other['opening_center'][0] - c[0], other['opening_center'][1] - c[1]) < 2000.0
    ]
    if nearby_wins:
        print(f"  Nearby other window assemblies ({len(nearby_wins)}):")
        for nw in nearby_wins:
            dist = math.hypot(nw['opening_center'][0] - c[0], nw['opening_center'][1] - c[1])
            print(f"    {nw['id']}: width={nw['width_mm']}, center=({nw['opening_center'][0]:.1f}, {nw['opening_center'][1]:.1f}), dist={dist:.1f}mm")
    else:
        print("  Isolated: no other window assembly within 2000mm.")
