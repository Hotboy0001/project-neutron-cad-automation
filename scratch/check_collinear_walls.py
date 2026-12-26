import json
import math

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)

walls = {w['id']: w for w in net_data['immutable_seeds'] + net_data['newly_accepted_walls']}
gaps = net_data['preserved_opening_gaps']

gaps_to_check = ['GAP-EXP-002', 'GAP-EXP-003', 'GAP-EXP-009', 'GAP-EXP-030', 'GAP-EXP-036', 'GAP-EXP-038', 'GAP-EXP-039', 'GAP-EXP-041', 'GAP-EXP-042', 'GAP-EXP-045']

for gid in gaps_to_check:
    g = [x for x in gaps if x['id'] == gid][0]
    sp = g['start_point']
    ep = g['end_point']
    w_u = g['host_wall_direction']
    print(f"\n=================== {gid} ({g['gap_status']}) op={g['associated_opening_ids']} ===================")
    print(f"Gap segment: {sp} -> {ep}, width={g['gap_width_mm']}, direction={w_u}")
    print(f"Current wall_assembly_ids: {g['wall_assembly_ids']}")
    
    # Check all walls in the network that are collinear (perp <= 250, angle <= 15 deg)
    for wid, w in walls.items():
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        w_dx, w_dy = p2[0]-p1[0], p2[1]-p1[1]
        w_len = math.hypot(w_dx, w_dy)
        if w_len == 0: continue
        wu = (w_dx/w_len, w_dy/w_len)
        dot = abs(wu[0]*w_u[0] + wu[1]*w_u[1])
        if dot < 0.95:  # not parallel
            continue
        # Perpendicular distance from line through sp with dir w_u
        perp1 = abs((p1[0]-sp[0])*(-w_u[1]) + (p1[1]-sp[1])*w_u[0])
        perp2 = abs((p2[0]-sp[0])*(-w_u[1]) + (p2[1]-sp[1])*w_u[0])
        if max(perp1, perp2) > 250:
            continue
        t1 = (p1[0]-sp[0])*w_u[0] + (p1[1]-sp[1])*w_u[1]
        t2 = (p2[0]-sp[0])*w_u[0] + (p2[1]-sp[1])*w_u[1]
        t_min, t_max = min(t1, t2), max(t1, t2)
        print(f"  Collinear Wall {wid} (len={w_len:.1f}): perp=({perp1:.1f}, {perp2:.1f}), t_range=[{t_min:.1f}, {t_max:.1f}]")
