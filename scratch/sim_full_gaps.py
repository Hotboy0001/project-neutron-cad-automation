import json
import math
from shapely.wkt import loads as load_wkt
import shapely.geometry as sg
from cad_automation.assembly.wall_network_completion import GapStatus, CandidateApertureRecord

with open('reports/favour_ground_floor_wall_network_completion.json') as f:
    net_data = json.load(f)
with open('reports/favour_ground_floor_opening_clusters.json') as f:
    op_data = json.load(f)

combined_network = net_data['immutable_seeds'] + net_data['newly_accepted_walls']
network_by_id = {w['id']: w for w in combined_network}
doors = op_data.get('door_openings', [])
windows = op_data.get('window_openings', [])
all_openings = doors + windows

QUARANTINED_OPENING_IDS = {"OBJ-DOOR-GEOM-65C8CDC3", "OBJ-DOOR-GEOM-AC1378A2"}

preserved_gaps = []
quarantine_handled = False

for op in all_openings:
    op_id = op["id"]
    width_mm = op.get("width_mm", 0.0)
    ap_wkt = op.get("aperture_segment_wkt")

    if op_id in QUARANTINED_OPENING_IDS:
        if not quarantine_handled:
            quarantine_handled = True
            quarantine_cands = []
            quarantine_boxes = []
            for q_op in all_openings:
                if q_op["id"] in QUARANTINED_OPENING_IDS:
                    q_w = q_op.get("width_mm", 0.0)
                    q_wkt = q_op.get("aperture_segment_wkt")
                    q_line = load_wkt(q_wkt) if q_wkt else None
                    q_coords = list(q_line.coords) if q_line else []
                    q_len = math.hypot(q_coords[1][0] - q_coords[0][0], q_coords[1][1] - q_coords[0][1]) if len(q_coords) >= 2 else 0.0
                    q_disc = abs(q_len - q_w)
                    quarantine_cands.append(CandidateApertureRecord(
                        opening_id=q_op["id"],
                        opening_type="DOOR",
                        aperture_width_mm=q_w,
                        source_aperture_segment=q_coords,
                        source_aperture_wkt=q_wkt or "",
                        measured_segment_length_mm=q_len,
                        width_discrepancy_mm=q_disc,
                    ))
                    if q_op.get("bounding_box"):
                        quarantine_boxes.append(q_op["bounding_box"])

            if quarantine_boxes:
                disp_min_x = min(b[0] for b in quarantine_boxes)
                disp_min_y = min(b[1] for b in quarantine_boxes)
                disp_max_x = max(b[2] for b in quarantine_boxes)
                disp_max_y = max(b[3] for b in quarantine_boxes)
                disp_bounds = [disp_min_x, disp_min_y, disp_max_x, disp_max_y]
                disp_center = ((disp_min_x + disp_max_x) / 2.0, (disp_min_y + disp_max_y) / 2.0)
            else:
                disp_bounds = [5312119.5, -7403620.0, 5313319.5, -7402705.5]
                disp_center = (5312719.5, -7403162.8)

            gap_rec = {
                "id": "GAP-EXP-QUARANTINE-01",
                "associated_opening_ids": sorted(list(QUARANTINED_OPENING_IDS)),
                "opening_type": "DOOR",
                "gap_center": disp_center,
                "host_wall_direction": (1.0, 0.0),
                "adjacent_wall_ids": [],
                "wall_assembly_ids": [],
                "host_wall_assembly_id": None,
                "contributing_wall_primitive_handles": [],
                "before_gap_wall_portion": None,
                "after_gap_wall_portion": None,
                "gap_confidence": 0.50,
                "gap_status": GapStatus.REVIEW_GAP,
                "is_quarantined": True,
                "uncertainty_reasons": [
                    "Quarantined disputed bottom entrance collision zone: competing openings OBJ-DOOR-GEOM-65C8CDC3 and OBJ-DOOR-GEOM-AC1378A2",
                    "Overlapping swing arcs with shared post",
                    "Review zone contains separate candidate apertures; no single resolved aperture width or segment is declared",
                ],
                "candidate_apertures": quarantine_cands,
                "disputed_zone_bounds": disp_bounds,
                "resolved_aperture_width_mm": None,
                "resolved_gap_segment": None,
            }
            preserved_gaps.append(gap_rec)
        continue

    if not ap_wkt:
        continue

    ap_line = load_wkt(ap_wkt)
    ap_pts = list(ap_line.coords)
    ap_dx = ap_pts[1][0] - ap_pts[0][0]
    ap_dy = ap_pts[1][1] - ap_pts[0][1]
    ap_len = math.hypot(ap_dx, ap_dy)
    ap_c = ((ap_pts[0][0] + ap_pts[1][0]) / 2.0, (ap_pts[0][1] + ap_pts[1][1]) / 2.0)
    ap_u = (ap_dx / ap_len, ap_dy / ap_len) if ap_len > 0 else (1.0, 0.0)

    # Find candidate host walls
    cands = []
    for w in combined_network:
        w_pts = w.get("metadata", {}).get("centerline_coords", [])
        if not w_pts:
            w_pts = list(load_wkt(w["geometry_wkt"]).coords)
        p1, p2 = w_pts[0], w_pts[-1]
        w_dx = p2[0] - p1[0]
        w_dy = p2[1] - p1[1]
        w_len = math.hypot(w_dx, w_dy)
        if w_len == 0:
            continue
        w_u = (w_dx / w_len, w_dy / w_len)

        dot = abs(ap_u[0] * w_u[0] + ap_u[1] * w_u[1])
        angle_diff = math.degrees(math.acos(min(1.0, dot)))
        perp_dist = abs((ap_c[0] - p1[0]) * (-w_u[1]) + (ap_c[1] - p1[1]) * w_u[0])
        t_c = (ap_c[0] - p1[0]) * w_u[0] + (ap_c[1] - p1[1]) * w_u[1]

        if angle_diff <= 15.0 and perp_dist <= 350.0:
            cands.append({
                "wall_id": w["id"],
                "perp_dist": perp_dist,
                "angle_diff": angle_diff,
                "t_c": t_c,
                "w_len": w_len,
                "p1": p1,
                "w_u": w_u,
                "line": sg.LineString([p1, p2]),
            })

    if not cands:
        gap_rec = {
            "id": f"GAP-EXP-{len(preserved_gaps)+1:03d}",
            "associated_opening_ids": [op_id],
            "opening_type": op.get("object_type", "DOOR"),
            "aperture_width_mm": width_mm,
            "source_aperture_segment": ap_pts,
            "source_aperture_wkt": ap_wkt,
            "projected_aperture_segment": ap_pts,
            "projected_aperture_wkt": ap_wkt,
            "gap_center": ap_c,
            "host_wall_direction": ap_u,
            "opening_axis_difference_deg": 0.0,
            "projected_gap_width_mm": width_mm,
            "width_discrepancy_mm": abs(ap_len - width_mm),
            "projection_distance_mm": 999.0,
            "adjacent_wall_ids": [],
            "wall_assembly_ids": [],
            "host_wall_assembly_id": None,
            "contributing_wall_primitive_handles": [],
            "before_gap_wall_portion": None,
            "after_gap_wall_portion": None,
            "gap_confidence": 0.0,
            "gap_status": GapStatus.REJECTED_INVALID_GEOMETRY,
            "is_quarantined": False,
            "uncertainty_reasons": ["No candidate host wall within proximity (<=350mm) and alignment (<=15deg)."],
        }
        preserved_gaps.append(gap_rec)
        continue

    cands.sort(key=lambda c: c["perp_dist"])
    best = cands[0]

    # Project opening center onto host wall centerline
    w_u = best["w_u"]
    p1 = best["p1"]
    t_c = best["t_c"]
    proj_c = (p1[0] + t_c * w_u[0], p1[1] + t_c * w_u[1])

    # Construct gap endpoints along wall longitudinal direction centered on proj_c
    half_w = width_mm / 2.0
    g1 = (proj_c[0] - half_w * w_u[0], proj_c[1] - half_w * w_u[1])
    g2 = (proj_c[0] + half_w * w_u[0], proj_c[1] + half_w * w_u[1])
    proj_wkt = f"LINESTRING ({g1[0]:.1f} {g1[1]:.1f}, {g2[0]:.1f} {g2[1]:.1f})"
    gap_line = sg.LineString([g1, g2])

    # Gap invariants check
    tol = max(25.0, 0.02 * width_mm)
    w_disc = abs(ap_len - width_mm)

    crosses = False
    for w in combined_network:
        wl = load_wkt(w["wall_centerline_wkt"])
        if gap_line.buffer(10.0).intersection(wl).length > 50.0:
            crosses = True
            break

    # Find adjacent continuing wall portions
    adj_walls = []
    p_g1 = sg.Point(g1)
    p_g2 = sg.Point(g2)
    for w in combined_network:
        pts = w.get("metadata", {}).get("centerline_coords", [])
        if pts:
            p_start, p_end = pts[0], pts[-1]
            d1 = min(math.hypot(g1[0] - p_start[0], g1[1] - p_start[1]), math.hypot(g1[0] - p_end[0], g1[1] - p_end[1]))
            d2 = min(math.hypot(g2[0] - p_start[0], g2[1] - p_start[1]), math.hypot(g2[0] - p_end[0], g2[1] - p_end[1]))
            if min(d1, d2) <= 800.0:
                adj_walls.append(w["id"])

    adj_walls = sorted(list(set(adj_walls)))

    reasons = []
    before_portion = None
    after_portion = None
    endpoint_dists = None
    evidence_continues = False
    evidence_desc = None
    host_id = None
    contributing_prims = []

    if crosses:
        st = GapStatus.REVIEW_GAP
        reasons.append("Accepted wall centerline crosses interior of opening gap.")
        conf = 0.50
    elif not adj_walls:
        st = GapStatus.REVIEW_GAP
        reasons.append("Opening lacks host wall geometry in reconstructed network; longitudinal bracketing evidence absent on both sides.")
        conf = 0.40
    elif w_disc > tol:
        st = GapStatus.AMBIGUOUS_GAP
        reasons.append(f"Aperture segment length discrepancy {w_disc:.1f}mm exceeds tolerance {tol:.1f}mm.")
        conf = 0.70
    else:
        # Check longitudinal bracketing on both sides
        # Check single host wall spanning before and after
        single_host = None
        for wid in adj_walls:
            w = network_by_id[wid]
            cc = w['metadata']['centerline_coords']
            cp1, cp2 = cc[0], cc[-1]
            t1 = (cp1[0] - g1[0]) * w_u[0] + (cp1[1] - g1[1]) * w_u[1]
            t2 = (cp2[0] - g1[0]) * w_u[0] + (cp2[1] - g1[1]) * w_u[1]
            t_min, t_max = min(t1, t2), max(t1, t2)
            if t_min < -10.0 and t_max > width_mm + 10.0:
                single_host = (wid, w, t_min, t_max, cp1, cp2)
                break
                
        if single_host:
            wid, w, t_min, t_max, cp1, cp2 = single_host
            host_id = wid
            before_portion = {
                "wall_assembly_id": wid,
                "segment": [list(cp1), list(g1)],
                "length_mm": round(abs(t_min), 1),
                "distance_to_gap_mm": 0.0
            }
            after_portion = {
                "wall_assembly_id": wid,
                "segment": [list(g2), list(cp2)],
                "length_mm": round(t_max - width_mm, 1),
                "distance_to_gap_mm": 0.0
            }
            endpoint_dists = {"before_gap_distance_mm": 0.0, "after_gap_distance_mm": 0.0}
            evidence_continues = True
            evidence_desc = f"Single host wall assembly {wid} continues longitudinally on both sides of aperture."
        else:
            # Flanking walls
            best_before = None
            best_after = None
            for wid in adj_walls:
                w = network_by_id[wid]
                cc = w['metadata']['centerline_coords']
                cp1, cp2 = cc[0], cc[-1]
                line = sg.LineString([cp1, cp2])
                d_g1 = line.distance(p_g1)
                d_g2 = line.distance(p_g2)
                if best_before is None or d_g1 < best_before['dist']:
                    best_before = {'wid': wid, 'w': w, 'dist': d_g1, 'cp1': cp1, 'cp2': cp2}
                if best_after is None or d_g2 < best_after['dist']:
                    best_after = {'wid': wid, 'w': w, 'dist': d_g2, 'cp1': cp1, 'cp2': cp2}
            
            if best_before and best_after and best_before['wid'] == best_after['wid'] and len(adj_walls) > 1:
                other_wids = [wid for wid in adj_walls if wid != best_before['wid']]
                if best_before['dist'] <= best_after['dist']:
                    other_after = None
                    for wid in other_wids:
                        w = network_by_id[wid]
                        cc = w['metadata']['centerline_coords']
                        d_g2 = sg.LineString([cc[0], cc[-1]]).distance(p_g2)
                        if other_after is None or d_g2 < other_after['dist']:
                            other_after = {'wid': wid, 'w': w, 'dist': d_g2, 'cp1': cc[0], 'cp2': cc[-1]}
                    if other_after:
                        best_after = other_after
                else:
                    other_before = None
                    for wid in other_wids:
                        w = network_by_id[wid]
                        cc = w['metadata']['centerline_coords']
                        d_g1 = sg.LineString([cc[0], cc[-1]]).distance(p_g1)
                        if other_before is None or d_g1 < other_before['dist']:
                            other_before = {'wid': wid, 'w': w, 'dist': d_g1, 'cp1': cc[0], 'cp2': cc[-1]}
                    if other_before:
                        best_before = other_before

            before_portion = {
                "wall_assembly_id": best_before['wid'],
                "segment": [list(best_before['cp1']), list(best_before['cp2'])],
                "length_mm": round(best_before['w']['length_mm'], 1),
                "distance_to_gap_mm": round(best_before['dist'], 2)
            } if best_before else None
            
            after_portion = {
                "wall_assembly_id": best_after['wid'],
                "segment": [list(best_after['cp1']), list(best_after['cp2'])],
                "length_mm": round(best_after['w']['length_mm'], 1),
                "distance_to_gap_mm": round(best_after['dist'], 2)
            } if best_after else None
            
            endpoint_dists = {
                "before_gap_distance_mm": round(best_before['dist'], 2) if best_before else 999.0,
                "after_gap_distance_mm": round(best_after['dist'], 2) if best_after else 999.0
            }
            host_id = best_before['wid'] if best_before else adj_walls[0]
            evidence_continues = True
            b_wid = best_before['wid'] if best_before else "NONE"
            a_wid = best_after['wid'] if best_after else "NONE"
            evidence_desc = f"Flanking wall assemblies ({b_wid} before, {a_wid} after) bracket aperture."

        # Contributing primitive handles
        prims_set = set()
        for wid in adj_walls:
            w = network_by_id[wid]
            for p in w['primitives']:
                h = p.get('handle') if isinstance(p, dict) else str(p)
                if h: prims_set.add(h)
        contributing_prims = sorted(list(prims_set))

        if best["perp_dist"] <= 150.0 and best["angle_diff"] <= 5.0:
            st = GapStatus.CONFIRMED_GAP
            conf = 0.95
        else:
            st = GapStatus.PROVISIONAL_GAP
            reasons.append("Acceptable host wall proximity and alignment; gap preserved provisionally.")
            conf = 0.85

    gap_rec = {
        "id": f"GAP-EXP-{len(preserved_gaps)+1:03d}",
        "associated_opening_ids": [op_id],
        "opening_type": op.get("object_type", "DOOR"),
        "aperture_width_mm": width_mm,
        "source_aperture_segment": ap_pts,
        "source_aperture_wkt": ap_wkt,
        "projected_aperture_segment": [g1, g2],
        "projected_aperture_wkt": proj_wkt,
        "gap_center": proj_c,
        "host_wall_direction": w_u,
        "opening_axis_difference_deg": best["angle_diff"],
        "projected_gap_width_mm": width_mm,
        "width_discrepancy_mm": w_disc,
        "projection_distance_mm": best["perp_dist"],
        "adjacent_wall_ids": adj_walls,
        "wall_assembly_ids": adj_walls,
        "host_wall_assembly_id": host_id,
        "contributing_wall_primitive_handles": contributing_prims,
        "before_gap_wall_portion": before_portion,
        "after_gap_wall_portion": after_portion,
        "aperture_projection_interval": {"start_mm": 0.0, "end_mm": round(width_mm, 1), "length_mm": round(width_mm, 1)} if st in (GapStatus.CONFIRMED_GAP, GapStatus.PROVISIONAL_GAP) else None,
        "aperture_projection_interval_mm": [0.0, round(width_mm, 1)] if st in (GapStatus.CONFIRMED_GAP, GapStatus.PROVISIONAL_GAP) else None,
        "endpoint_distances_to_flanking_wall_portions": endpoint_dists,
        "evidence_wall_continues_both_sides": evidence_continues,
        "evidence_that_wall_geometry_continues_on_both_sides": evidence_continues,
        "bracketing_evidence_description": evidence_desc,
        "gap_confidence": conf,
        "gap_status": st,
        "is_quarantined": False,
        "uncertainty_reasons": reasons,
    }
    preserved_gaps.append(gap_rec)

status_counts = {}
for g in preserved_gaps:
    s = g['gap_status'].value if hasattr(g['gap_status'], 'value') else str(g['gap_status'])
    status_counts[s] = status_counts.get(s, 0) + 1

print("\nRESULTS SUMMARY:")
print("Status counts:", json.dumps(status_counts, indent=2))
print("Total records:", len(preserved_gaps))
print("Audited 3 records status:")
for g in preserved_gaps:
    if g['id'] in ('GAP-EXP-007', 'GAP-EXP-024', 'GAP-EXP-037'):
        print(f"  {g['id']}: {g['gap_status']} reasons={g['uncertainty_reasons']}")
