import json
import math

with open('reports/favour_ground_floor_opening_clusters.json') as f:
    data = json.load(f)

print("=== DOORS AUDIT ===")
for d in data['door_openings']:
    bb = d.get('bounding_box', [0,0,0,0])
    diag = math.hypot(bb[2] - bb[0], bb[3] - bb[1])
    w = d.get('width_mm', 0)
    hinges = d.get('hinge_points', [])
    h_dist = 0
    if len(hinges) >= 2:
        h_dist = math.hypot(hinges[1][0] - hinges[0][0], hinges[1][1] - hinges[0][1])
    prims = [p['handle'] for p in d.get('primitives', [])]
    arc_prims = [p['handle'] for p in d.get('primitives', []) if p['entity_type'] == 'ARC']
    print(f"ID: {d['id']}")
    print(f"  leaf_count: {d.get('leaf_count')}, width: {w}, diag: {diag:.1f}, depth: {d.get('frame_depth_mm')}")
    print(f"  arcs ({len(arc_prims)}): {arc_prims}")
    print(f"  hinges ({len(hinges)}): {hinges}, hinge_dist: {h_dist:.1f}")
    print(f"  total prims: {len(prims)}")
    if w > diag:
        print(f"  ** INVARIANT VIOLATION: width {w} > diag {diag:.1f} **")
    if d.get('frame_depth_mm', 0) > 600:
        print(f"  ** IMPLAUSIBLE DEPTH: {d.get('frame_depth_mm')} **")

print("\n=== 300mm WINDOWS AUDIT ===")
win_300 = [w for w in data['window_openings'] if 290 <= w.get('width_mm', 0) <= 320]
print(f"Total ~300mm windows: {len(win_300)}")
for w in win_300:
    print(f"ID: {w['id']}, width: {w.get('width_mm')}, depth: {w.get('frame_depth_mm')}, center: {w.get('opening_center')}, prims: {len(w.get('primitives', []))}")
