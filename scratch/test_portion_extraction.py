import json
import math
from shapely.wkt import loads as load_wkt
import shapely.geometry as sg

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

print("Testing flanking/host portion extraction for 21 accepted gaps:")

for gid in accepted_ids:
    g = [x for x in gaps if x['id'] == gid][0]
    sp = tuple(g['start_point'])
    ep = tuple(g['end_point'])
    w_u = tuple(g['host_wall_direction'])
    gap_len = math.hypot(ep[0] - sp[0], ep[1] - sp[1])
    adj_wids = g['wall_assembly_ids']
    
    # Let's find best before-portion and after-portion among adj_wids (or all walls in network)
    # Check walls in adj_wids
    before_cand = None
    after_cand = None
    single_cand = None
    
    p_sp = sg.Point(sp)
    p_ep = sg.Point(ep)
    
    for wid in adj_wids:
        w = walls[wid]
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        line = sg.LineString([p1, p2])
        d_sp = line.distance(p_sp)
        d_ep = line.distance(p_ep)
        
        # Projection along w_u from sp
        t1 = (p1[0] - sp[0]) * w_u[0] + (p1[1] - sp[1]) * w_u[1]
        t2 = (p2[0] - sp[0]) * w_u[0] + (p2[1] - sp[1]) * w_u[1]
        t_min, t_max = min(t1, t2), max(t1, t2)
        
        # Check single host (spans before AND after)
        if t_min < -10.0 and t_max > gap_len + 10.0:
            single_cand = (wid, w, t_min, t_max, p1, p2)
        
        # Candidate before: t_max <= 100.0 or d_sp <= 800.0
        # If t_max <= 50.0 or center is before
        if t_max <= 100.0 or (t_min < 0 and t_max < gap_len):
            if before_cand is None or d_sp < before_cand['dist']:
                before_cand = {'wid': wid, 'dist': d_sp, 't_min': t_min, 't_max': t_max, 'p1': p1, 'p2': p2, 'w': w}
        # Candidate after: t_min >= gap_len - 100.0 or d_ep <= 800.0
        if t_min >= gap_len - 100.0 or (t_min > 0 and t_max > gap_len):
            if after_cand is None or d_ep < after_cand['dist']:
                after_cand = {'wid': wid, 'dist': d_ep, 't_min': t_min, 't_max': t_max, 'p1': p1, 'p2': p2, 'w': w}
    
    print(f"\n{gid} ({g['gap_status']}) len={gap_len:.1f}:")
    if single_cand:
        wid, w, t_min, t_max, p1, p2 = single_cand
        print(f"  SINGLE HOST: {wid} t=[{t_min:.1f}, {t_max:.1f}]")
        print(f"    before portion: len={-t_min:.1f}, dist=0.0")
        print(f"    after portion: len={t_max - gap_len:.1f}, dist=0.0")
    else:
        b_wid = before_cand['wid'] if before_cand else None
        b_dist = before_cand['dist'] if before_cand else 999.0
        a_wid = after_cand['wid'] if after_cand else None
        a_dist = after_cand['dist'] if after_cand else 999.0
        print(f"  FLANKING: before={b_wid} (dist={b_dist:.1f}), after={a_wid} (dist={a_dist:.1f})")
