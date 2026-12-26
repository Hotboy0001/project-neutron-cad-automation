import json
import math
from shapely.wkt import loads as load_wkt

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)
with open('reports/favour_ground_floor_opening_clusters.json') as f:
    op_data = json.load(f)

walls = net_data['immutable_seeds'] + net_data['newly_accepted_walls']
all_ops = op_data.get('door_openings', []) + op_data.get('window_openings', [])
openings = {op['id']: op for op in all_ops}

gaps = [
    ('GAP-EXP-007', 'OBJ-DOOR-GEOM-1BC638AA'),
    ('GAP-EXP-024', 'OBJ-WINDOW-GEOM-5D49BED3'),
    ('GAP-EXP-037', 'OBJ-WINDOW-GEOM-3FD51F66'),
]

for gid, oid in gaps:
    op = openings[oid]
    wkt = op.get('aperture_segment_wkt')
    pts = list(load_wkt(wkt).coords)
    ap_len = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
    ap_c = ((pts[0][0] + pts[1][0])/2, (pts[0][1] + pts[1][1])/2)
    print(f"\nAudit for {gid} ({oid}): center={ap_c}, width={op.get('width_mm')}")
    # Find any wall whose centerline is within 1500 mm
    nearby = []
    for w in walls:
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        w_dx, w_dy = p2[0]-p1[0], p2[1]-p1[1]
        w_len = math.hypot(w_dx, w_dy)
        dist = math.hypot(ap_c[0] - (p1[0]+p2[0])/2, ap_c[1] - (p1[1]+p2[1])/2)
        if dist < 4000:
            nearby.append((dist, w['id'], p1, p2))
    nearby.sort(key=lambda x: x[0])
    for dist, wid, p1, p2 in nearby[:5]:
        print(f"  Nearby Wall {wid} (dist={dist:.1f}): p1={p1}, p2={p2}")
