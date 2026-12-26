import json
import math
from shapely.wkt import loads as load_wkt
import shapely.geometry as sg

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)
with open('reports/favour_ground_floor_opening_clusters.json') as f:
    op_data = json.load(f)

walls = net_data['immutable_seeds'] + net_data['newly_accepted_walls']
all_ops = op_data.get('door_openings', []) + op_data.get('window_openings', [])
all_openings = sorted(all_ops, key=lambda x: (x["bounding_box"][0], x["bounding_box"][1]))

QUARANTINED_OPENING_IDS = {"OBJ-DOOR-GEOM-65C8CDC3", "OBJ-DOOR-GEOM-AC1378A2"}

idx = 1
for op in all_openings:
    op_id = op["id"]
    if op_id in QUARANTINED_OPENING_IDS:
        continue
    wkt = op.get("aperture_segment_wkt")
    width_mm = op.get("width_mm", 0.0)
    pts = list(load_wkt(wkt).coords)
    ap_len = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
    ap_u = ((pts[1][0] - pts[0][0]) / ap_len, (pts[1][1] - pts[0][0]) / ap_len)
    ap_c = ((pts[0][0] + pts[1][0]) / 2.0, (pts[0][1] + pts[1][1]) / 2.0)
    
    cands = []
    for w in walls:
        cc = w.get("metadata", {}).get("centerline_coords", [])
        if not cc: continue
        p1, p2 = cc[0], cc[-1]
        w_dx, w_dy = p2[0] - p1[0], p2[1] - p1[1]
        w_len = math.hypot(w_dx, w_dy)
        if w_len == 0: continue
        w_u = (w_dx / w_len, w_dy / w_len)
        dot = abs(ap_u[0] * w_u[0] + ap_u[1] * w_u[1])
        angle_diff = math.degrees(math.acos(min(1.0, dot)))
        perp_dist = abs((ap_c[0] - p1[0]) * (-w_u[1]) + (ap_c[1] - p1[1]) * w_u[0])
        t_c = (ap_c[0] - p1[0]) * w_u[0] + (ap_c[1] - p1[1]) * w_u[1]
        if angle_diff <= 15.0 and perp_dist <= 350.0:
            cands.append({
                "wall_id": w["id"],
                "perp_dist": perp_dist,
                "angle_diff": angle_diff,
                "t_c": t_c,
                "w_len": w_len,
            })
    cands.sort(key=lambda c: c["perp_dist"])
    best = cands[0] if cands else None
    gid = f"GAP-EXP-{idx:03d}"
    idx += 1
    if best:
        print(f"{gid} ({op_id}): best={best['wall_id']} perp={best['perp_dist']:.1f} angle={best['angle_diff']:.1f} t_c={best['t_c']:.1f} w_len={best['w_len']:.1f} total_cands={len(cands)}")
    else:
        print(f"{gid} ({op_id}): NO CANDIDATES")
