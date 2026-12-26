import json
import math
import shapely.geometry as sg

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

gaps_to_inspect = ['GAP-EXP-002', 'GAP-EXP-030', 'GAP-EXP-036', 'GAP-EXP-038', 'GAP-EXP-039']

for gid in gaps_to_inspect:
    g = [x for x in gaps if x['id'] == gid][0]
    sp = tuple(g['start_point'])
    ep = tuple(g['end_point'])
    w_u = tuple(g['host_wall_direction'])
    gap_len = math.hypot(ep[0] - sp[0], ep[1] - sp[1])
    p_sp = sg.Point(sp)
    p_ep = sg.Point(ep)
    print(f"\n{gid} ({g['associated_opening_ids']}) sp={sp}, ep={ep}, len={gap_len}:")
    for wid, w in walls.items():
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        line = sg.LineString([p1, p2])
        d_sp = line.distance(p_sp)
        d_ep = line.distance(p_ep)
        if d_sp <= 800.0 or d_ep <= 800.0:
            print(f"  Wall {wid}: d_sp={d_sp:.1f}, d_ep={d_ep:.1f}, p1={p1}, p2={p2}")
