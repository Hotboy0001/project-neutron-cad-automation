import json
import math
from shapely.wkt import loads as load_wkt

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)
with open('reports/favour_ground_floor_opening_clusters.json') as f:
    op_data = json.load(f)

walls = net_data['immutable_seeds'] + net_data['newly_accepted_walls']
all_ops = op_data.get('door_openings', []) + op_data.get('window_openings', [])
gaps = net_data['preserved_opening_gaps']

print("Auditing all 45 openings against completed wall network for bracketing evidence:")
for g in gaps:
    gid = g['id']
    op_id = g['associated_opening_id']
    if not op_id:
        print(f"\n{gid}: Quarantined/Multi-opening ({g['associated_opening_ids']})")
        continue
    
    # Get aperture segment
    wkt = g.get('source_aperture_wkt')
    width = g.get('aperture_width_mm', 0.0)
    if not wkt:
        continue
    pts = list(load_wkt(wkt).coords)
    ap_len = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
    ap_u = ((pts[1][0] - pts[0][0])/ap_len, (pts[1][1] - pts[0][1])/ap_len)
    ap_c = ((pts[0][0] + pts[1][0])/2, (pts[0][1] + pts[1][1])/2)
    
    # Check all candidate walls
    # Look for:
    # Option 1: A single wall that spans before AND after the aperture projection
    # Option 2: Two flanking walls (one before, one after)
    # Check parallel walls within 250mm
    cands = []
    for w in walls:
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        w_dx, w_dy = p2[0]-p1[0], p2[1]-p1[1]
        w_len = math.hypot(w_dx, w_dy)
        if w_len == 0: continue
        wu = (w_dx/w_len, w_dy/w_len)
        dot = abs(wu[0]*ap_u[0] + wu[1]*ap_u[1])
        if dot < 0.965: # > 15 deg
            continue
        # Alignment sign
        sign = 1.0 if (wu[0]*ap_u[0] + wu[1]*ap_u[1]) > 0 else -1.0
        wall_dir = wu if sign > 0 else (-wu[0], -wu[1])
        # perp distance of center to wall line
        perp = abs((ap_c[0]-p1[0])*(-wall_dir[1]) + (ap_c[1]-p1[1])*wall_dir[0])
        if perp > 250.0:
            continue
        # Projection of center along wall_dir
        # Let's project center:
        # Gap interval is [t_c - width/2, t_c + width/2]
        # Wall endpoints projected:
        t_p1 = (p1[0]-ap_c[0])*wall_dir[0] + (p1[1]-ap_c[1])*wall_dir[1]
        t_p2 = (p2[0]-ap_c[0])*wall_dir[0] + (p2[1]-ap_c[1])*wall_dir[1]
        t_wmin, t_wmax = min(t_p1, t_p2), max(t_p1, t_p2)
        cands.append({
            'wall_id': w['id'],
            'perp': perp,
            'wall_dir': wall_dir,
            'w_len': w_len,
            't_wmin': t_wmin,
            't_wmax': t_wmax,
            'gap_tmin': -width/2,
            'gap_tmax': width/2,
            'primitives': [p['handle'] for p in w['primitives']],
            'p1': p1,
            'p2': p2
        })
    
    # Check for Option 1: single wall covering before AND after
    # i.e. t_wmin <= -width/2 + tol and t_wmax >= width/2 - tol
    single_hosts = [c for c in cands if c['t_wmin'] <= -width/2 + 50.0 and c['t_wmax'] >= width/2 - 50.0]
    
    # Check for Option 2: flanking walls (one with t_wmax near -width/2, one with t_wmin near width/2)
    before_flanks = [c for c in cands if c['t_wmax'] <= 50.0 and c['t_wmin'] < -width/2]
    after_flanks = [c for c in cands if c['t_wmin'] >= -50.0 and c['t_wmax'] > width/2]
    
    print(f"\n{gid} ({g['gap_status']}) op={op_id} width={width:.1f}:")
    if single_hosts:
        print(f"  Single host found: {[sh['wall_id'] for sh in single_hosts]}")
        for sh in single_hosts:
            print(f"    Wall {sh['wall_id']}: w_range=[{sh['t_wmin']:.1f}, {sh['t_wmax']:.1f}] gap=[{sh['gap_tmin']:.1f}, {sh['gap_tmax']:.1f}] perp={sh['perp']:.1f}")
    elif before_flanks and after_flanks:
        print(f"  Flanking walls found: before={[bf['wall_id'] for bf in before_flanks]}, after={[af['wall_id'] for af in after_flanks]}")
        for bf in before_flanks:
            print(f"    Before {bf['wall_id']}: max={bf['t_wmax']:.1f} (dist={abs(bf['t_wmax'] - (-width/2)):.1f})")
        for af in after_flanks:
            print(f"    After {af['wall_id']}: min={af['t_wmin']:.1f} (dist={abs(af['t_wmin'] - (width/2)):.1f})")
    else:
        print(f"  NO VALID BRACKETING. Total cands={len(cands)}")
        for c in cands:
            print(f"    Cand {c['wall_id']}: w_range=[{c['t_wmin']:.1f}, {c['t_wmax']:.1f}] gap=[{c['gap_tmin']:.1f}, {c['gap_tmax']:.1f}] perp={c['perp']:.1f}")
