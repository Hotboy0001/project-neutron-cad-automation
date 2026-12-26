import json
import math
from shapely.wkt import loads as load_wkt
import shapely.geometry as sg

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

accepted = [g for g in gaps if g['id'] not in ('GAP-EXP-007', 'GAP-EXP-024', 'GAP-EXP-037') and g['gap_status'] in ('CONFIRMED_GAP', 'PROVISIONAL_GAP')]

print(f"Total accepted to analyze: {len(accepted)}")

for g in accepted:
    gid = g['id']
    st = g['gap_status']
    sp = g['start_point']
    ep = g['end_point']
    w_u = g['host_wall_direction']
    wall_ids = g['wall_assembly_ids']
    
    t_sp = 0.0
    t_ep = (ep[0] - sp[0])*w_u[0] + (ep[1] - sp[1])*w_u[1]
    t_min, t_max = min(t_sp, t_ep), max(t_sp, t_ep)
    
    print(f"\nGap {gid} ({st}) op={g['associated_opening_ids']}:")
    print(f"  Gap interval along w_u {w_u}: [{t_min:.1f}, {t_max:.1f}] len={t_max - t_min:.1f}")
    
    for wid in wall_ids:
        w = walls[wid]
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        t1 = (p1[0] - sp[0])*w_u[0] + (p1[1] - sp[1])*w_u[1]
        t2 = (p2[0] - sp[0])*w_u[0] + (p2[1] - sp[1])*w_u[1]
        t_wmin, t_wmax = min(t1, t2), max(t1, t2)
        perp1 = abs((p1[0] - sp[0])*(-w_u[1]) + (p1[1] - sp[1])*w_u[0])
        perp2 = abs((p2[0] - sp[0])*(-w_u[1]) + (p2[1] - sp[1])*w_u[0])
        print(f"  Wall {wid}: t=[{t_wmin:.1f}, {t_wmax:.1f}], perp=[{perp1:.1f}, {perp2:.1f}], len={w['length_mm']}")
