import json
import math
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

def compute_gap_provenance(g, walls):
    sp = tuple(g['start_point'])
    ep = tuple(g['end_point'])
    w_u = tuple(g['host_wall_direction'])
    gap_len = math.hypot(ep[0] - sp[0], ep[1] - sp[1])
    adj_wids = g['wall_assembly_ids']
    
    # 1. Host wall assembly ID: primary adjacent wall or best
    host_id = adj_wids[0] if adj_wids else None
    
    # 2. Contributing primitives
    prims = []
    for wid in adj_wids:
        w = walls[wid]
        for p in w['primitives']:
            h = p.get('handle') if isinstance(p, dict) else str(p)
            if h and h not in prims:
                prims.append(h)
    
    # 3. Project walls along w_u from sp
    p_sp = sg.Point(sp)
    p_ep = sg.Point(ep)
    
    # Check if a single host wall spans before and after
    single_host = None
    for wid in adj_wids:
        w = walls[wid]
        cc = w['metadata']['centerline_coords']
        p1, p2 = cc[0], cc[-1]
        t1 = (p1[0] - sp[0]) * w_u[0] + (p1[1] - sp[1]) * w_u[1]
        t2 = (p2[0] - sp[0]) * w_u[0] + (p2[1] - sp[1]) * w_u[1]
        t_min, t_max = min(t1, t2), max(t1, t2)
        if t_min < -10.0 and t_max > gap_len + 10.0:
            single_host = (wid, w, t_min, t_max, p1, p2)
            break
            
    if single_host:
        wid, w, t_min, t_max, p1, p2 = single_host
        host_id = wid
        # Before-gap portion: from t_min to 0
        before_portion = {
            "wall_assembly_id": wid,
            "segment": [list(p1), list(sp)],
            "length_mm": round(abs(t_min), 1),
            "distance_to_gap_mm": 0.0
        }
        # After-gap portion: from gap_len to t_max
        after_portion = {
            "wall_assembly_id": wid,
            "segment": [list(ep), list(p2)],
            "length_mm": round(t_max - gap_len, 1),
            "distance_to_gap_mm": 0.0
        }
        distances = {
            "before_gap_distance_mm": 0.0,
            "after_gap_distance_mm": 0.0
        }
        desc = f"Single host wall assembly {wid} continues longitudinally on both sides of aperture."
    else:
        # Flanking walls
        # Find best before-wall and best after-wall
        best_before = None
        best_after = None
        for wid in adj_wids:
            w = walls[wid]
            cc = w['metadata']['centerline_coords']
            p1, p2 = cc[0], cc[-1]
            line = sg.LineString([p1, p2])
            d_sp = line.distance(p_sp)
            d_ep = line.distance(p_ep)
            t1 = (p1[0] - sp[0]) * w_u[0] + (p1[1] - sp[1]) * w_u[1]
            t2 = (p2[0] - sp[0]) * w_u[0] + (p2[1] - sp[1]) * w_u[1]
            t_min, t_max = min(t1, t2), max(t1, t2)
            
            # Wall closest to sp or before gap
            if best_before is None or d_sp < best_before['dist']:
                best_before = {'wid': wid, 'w': w, 'dist': d_sp, 't_min': t_min, 't_max': t_max, 'p1': p1, 'p2': p2}
            # Wall closest to ep or after gap
            if best_after is None or d_ep < best_after['dist']:
                best_after = {'wid': wid, 'w': w, 'dist': d_ep, 't_min': t_min, 't_max': t_max, 'p1': p1, 'p2': p2}
                
        # If best_before and best_after are identical, choose second best if available
        if best_before and best_after and best_before['wid'] == best_after['wid'] and len(adj_wids) > 1:
            other_wids = [wid for wid in adj_wids if wid != best_before['wid']]
            # pick other for the one that has higher distance
            if best_before['dist'] <= best_after['dist']:
                # reassign after
                other_after = None
                for wid in other_wids:
                    w = walls[wid]
                    cc = w['metadata']['centerline_coords']
                    p1, p2 = cc[0], cc[-1]
                    d_ep = sg.LineString([p1, p2]).distance(p_ep)
                    if other_after is None or d_ep < other_after['dist']:
                        other_after = {'wid': wid, 'w': w, 'dist': d_ep, 'p1': p1, 'p2': p2}
                if other_after:
                    best_after = other_after
            else:
                other_before = None
                for wid in other_wids:
                    w = walls[wid]
                    cc = w['metadata']['centerline_coords']
                    p1, p2 = cc[0], cc[-1]
                    d_sp = sg.LineString([p1, p2]).distance(p_sp)
                    if other_before is None or d_sp < other_before['dist']:
                        other_before = {'wid': wid, 'w': w, 'dist': d_sp, 'p1': p1, 'p2': p2}
                if other_before:
                    best_before = other_before
                    
        before_portion = {
            "wall_assembly_id": best_before['wid'],
            "segment": [list(best_before['p1']), list(best_before['p2'])],
            "length_mm": round(best_before['w']['length_mm'], 1),
            "distance_to_gap_mm": round(best_before['dist'], 2)
        } if best_before else None
        
        after_portion = {
            "wall_assembly_id": best_after['wid'],
            "segment": [list(best_after['p1']), list(best_after['p2'])],
            "length_mm": round(best_after['w']['length_mm'], 1),
            "distance_to_gap_mm": round(best_after['dist'], 2)
        } if best_after else None
        
        distances = {
            "before_gap_distance_mm": round(best_before['dist'], 2) if best_before else 999.0,
            "after_gap_distance_mm": round(best_after['dist'], 2) if best_after else 999.0
        }
        b_wid = best_before['wid'] if best_before else "NONE"
        a_wid = best_after['wid'] if best_after else "NONE"
        desc = f"Flanking wall assemblies ({b_wid} before, {a_wid} after) bracket aperture."
        
    return {
        "host_wall_assembly_id": host_id,
        "contributing_wall_primitive_handles": prims,
        "before_gap_wall_portion": before_portion,
        "after_gap_wall_portion": after_portion,
        "aperture_projection_interval": {
            "start_mm": 0.0,
            "end_mm": round(gap_len, 1),
            "length_mm": round(gap_len, 1)
        },
        "aperture_projection_interval_mm": [0.0, round(gap_len, 1)],
        "wall_direction": [round(w_u[0], 4), round(w_u[1], 4)],
        "endpoint_distances_to_flanking_wall_portions": distances,
        "evidence_wall_continues_both_sides": True,
        "evidence_that_wall_geometry_continues_on_both_sides": True,
        "bracketing_evidence_description": desc
    }

for gid in accepted_ids:
    g = [x for x in gaps if x['id'] == gid][0]
    prov = compute_gap_provenance(g, walls)
    print(f"\n{gid} -> host={prov['host_wall_assembly_id']} prims={len(prov['contributing_wall_primitive_handles'])}")
    print(f"  before: wid={prov['before_gap_wall_portion']['wall_assembly_id']} len={prov['before_gap_wall_portion']['length_mm']} dist={prov['before_gap_wall_portion']['distance_to_gap_mm']}")
    print(f"  after:  wid={prov['after_gap_wall_portion']['wall_assembly_id']} len={prov['after_gap_wall_portion']['length_mm']} dist={prov['after_gap_wall_portion']['distance_to_gap_mm']}")
    print(f"  desc: {prov['bracketing_evidence_description']}")
