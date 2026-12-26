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
    if not wkt:
        continue
    geom = load_wkt(wkt)
    pts = list(geom.coords)
    ap_len = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
    ap_u = ((pts[1][0] - pts[0][0])/ap_len, (pts[1][1] - pts[0][1])/ap_len)
    ap_c = ((pts[0][0] + pts[1][0])/2, (pts[0][1] + pts[1][1])/2)
    print(f'=== {gid} ({oid}) ap_c={ap_c} ===')
    for w in walls:
        wpts = w.get('metadata', {}).get('centerline_coords', [])
        if not wpts:
            continue
        p1, p2 = wpts[0], wpts[-1]
        w_dx, w_dy = p2[0]-p1[0], p2[1]-p1[1]
        w_len = math.hypot(w_dx, w_dy)
        if w_len == 0:
            continue
        w_u = (w_dx/w_len, w_dy/w_len)
        dot = abs(ap_u[0]*w_u[0] + ap_u[1]*w_u[1])
        adiff = math.degrees(math.acos(min(1.0, dot)))
        perp = abs((ap_c[0]-p1[0])*(-w_u[1]) + (ap_c[1]-p1[1])*w_u[0])
        tc = (ap_c[0]-p1[0])*w_u[0] + (ap_c[1]-p1[1])*w_u[1]
        if adiff <= 15.0 and perp <= 350.0:
            print(f'  Wall {w["id"]}: adiff={adiff:.2f}, perp={perp:.1f}, tc={tc:.1f}, wlen={w_len:.1f}, range=[0, {w_len:.1f}]')
            print(f'       p1={p1}, p2={p2}')
