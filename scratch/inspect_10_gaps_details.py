import json
import math
from shapely.wkt import loads as load_wkt
import shapely.geometry as sg

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

gaps_to_inspect = ['GAP-EXP-002', 'GAP-EXP-003', 'GAP-EXP-009', 'GAP-EXP-030', 'GAP-EXP-036', 'GAP-EXP-038', 'GAP-EXP-039', 'GAP-EXP-041', 'GAP-EXP-042', 'GAP-EXP-045']

for gid in gaps_to_inspect:
    g = [x for x in gaps if x['id'] == gid][0]
    sp = g['start_point']
    ep = g['end_point']
    w_u = tuple(g['host_wall_direction'])
    print(f"\n=================== {gid} ({g['gap_status']}) op={g['associated_opening_ids']} ===================")
    print(f"Gap: sp={sp}, ep={ep}, width={g['gap_width_mm']}, dir={w_u}")
    print(f"Current wall_assembly_ids: {g['wall_assembly_ids']}")
    
    # Check all walls within 1000mm of sp or ep
    p_sp = sg.Point(sp)
    p_ep = sg.Point(ep)
    for wid, w in walls.items():
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        line = sg.LineString([p1, p2])
        d_sp = line.distance(p_sp)
        d_ep = line.distance(p_ep)
        if min(d_sp, d_ep) <= 1000.0:
            print(f"  Wall {wid}: dist_sp={d_sp:.1f}, dist_ep={d_ep:.1f}, len={w['length_mm']}, p1={p1}, p2={p2}")
