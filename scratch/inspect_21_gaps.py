import json
import math
from shapely.wkt import loads as load_wkt

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

accepted = [g for g in gaps if g['id'] not in ('GAP-EXP-007', 'GAP-EXP-024', 'GAP-EXP-037') and g['gap_status'] in ('CONFIRMED_GAP', 'PROVISIONAL_GAP')]

print(f"Inspecting {len(accepted)} remaining accepted gaps:")
for g in accepted:
    gid = g['id']
    st = g['gap_status']
    op_ids = g['associated_opening_ids']
    sp = g['start_point']
    ep = g['end_point']
    w_ids = g['wall_assembly_ids']
    print(f"\n--- {gid} ({st}) op={op_ids} ---")
    print(f"Gap segment: {sp} -> {ep}, width={g['gap_width_mm']}")
    print(f"Associated wall IDs: {w_ids}")
    for wid in w_ids:
        w = walls[wid]
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        print(f"  Wall {wid}: {p1} -> {p2} (len={w['length_mm']})")
