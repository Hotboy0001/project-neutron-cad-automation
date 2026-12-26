import json
import math
from shapely.wkt import loads as load_wkt
import shapely.geometry as sg

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

print("Auditing accepted gaps and their host walls:")
for g in gaps:
    if g['gap_status'] not in ('CONFIRMED_GAP', 'PROVISIONAL_GAP'):
        continue
    gid = g['id']
    st = g['gap_status']
    wall_ids = g['wall_assembly_ids']
    sp = g.get('start_point')
    ep = g.get('end_point')
    print(f"\n{gid} [{st}] - op: {g['associated_opening_ids']} - walls: {wall_ids}")
    if not wall_ids:
        print("  NO WALLS!")
        continue
    for wid in wall_ids:
        w = walls.get(wid)
        if not w:
            print(f"  Wall {wid} not found!")
            continue
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        print(f"  Wall {wid}: p1={p1}, p2={p2}, primitives={[p['handle'] for p in w['primitives']]}")
