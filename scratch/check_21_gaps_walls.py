import json
import math
from shapely.wkt import loads as load_wkt

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

accepted_ids = [
    'GAP-EXP-002', 'GAP-EXP-003', 'GAP-EXP-009',
    'GAP-EXP-021', 'GAP-EXP-022', 'GAP-EXP-023', 'GAP-EXP-025', 'GAP-EXP-026',
    'GAP-EXP-027', 'GAP-EXP-028', 'GAP-EXP-029', 'GAP-EXP-030', 'GAP-EXP-035',
    'GAP-EXP-036', 'GAP-EXP-038', 'GAP-EXP-039', 'GAP-EXP-041', 'GAP-EXP-042',
    'GAP-EXP-043', 'GAP-EXP-044', 'GAP-EXP-045'
]

print(f"Checking 21 gaps:")
for gid in accepted_ids:
    g = [x for x in gaps if x['id'] == gid][0]
    w_ids = g['wall_assembly_ids']
    sp = g['start_point']
    ep = g['end_point']
    w_u = g['host_wall_direction']
    print(f"\n{gid} ({g['gap_status']}) - walls: {w_ids}")
    for wid in w_ids:
        w = walls[wid]
        p1, p2 = w['metadata']['centerline_coords'][0], w['metadata']['centerline_coords'][-1]
        print(f"  Wall {wid}: {p1} -> {p2}")
