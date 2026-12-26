import json
import math
from shapely.wkt import loads as load_wkt
import shapely.geometry as sg

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

accepted = [g for g in gaps if g['id'] not in ('GAP-EXP-007', 'GAP-EXP-024', 'GAP-EXP-037') and g['gap_status'] in ('CONFIRMED_GAP', 'PROVISIONAL_GAP')]

print(f"Analyzing {len(accepted)} accepted gaps:")
for g in accepted:
    gid = g['id']
    st = g['gap_status']
    sp = g['start_point']
    ep = g['end_point']
    w_u = tuple(g['host_wall_direction'])
    adj_wall_ids = g['adjacent_wall_ids']
    
    # Gap line segment
    gap_len = math.hypot(ep[0] - sp[0], ep[1] - sp[1])
    # Parameter t along w_u:
    # Origin at sp: sp has t = 0, ep has t = gap_len
    # Let's project each adjacent wall along the line of w_u
    
    print(f"\nGap {gid} ({st}): len={gap_len:.1f}")
    print(f"  adj_wall_ids: {adj_wall_ids}")
    
    # Find walls that are collinear or flanking
    # For each wall in adj_wall_ids:
    for wid in adj_wall_ids:
        w = walls[wid]
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        t1 = (p1[0] - sp[0]) * w_u[0] + (p1[1] - sp[1]) * w_u[1]
        t2 = (p2[0] - sp[0]) * w_u[0] + (p2[1] - sp[1]) * w_u[1]
        perp1 = abs((p1[0] - sp[0]) * (-w_u[1]) + (p1[1] - sp[1]) * w_u[0])
        perp2 = abs((p2[0] - sp[0]) * (-w_u[1]) + (p2[1] - sp[1]) * w_u[0])
        t_min, t_max = min(t1, t2), max(t1, t2)
        print(f"    Wall {wid}: t=[{t_min:.1f}, {t_max:.1f}], perp=[{perp1:.1f}, {perp2:.1f}] primitives={[p['handle'] for p in w['primitives']]}")
