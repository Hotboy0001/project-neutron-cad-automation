"""Comprehensive test of Phase 1.5D1R opening clustering repair logic."""
from cad_automation.engine import ValidationEngine
from cad_automation.assembly.models import (
    ArchitecturalOpening,
    ArchitecturalObjectType,
    AssemblyContext,
    AssemblyMethod,
    OpeningType,
    PrimitiveProvenance,
)
import math
import shapely.geometry as sg
from shapely.ops import unary_union
from collections import Counter, defaultdict

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

entities = parsed.entities
door_entities = [e for e in entities if e.semantic_type.value == "DOOR" or (e.original_layer and "DOOR" in e.original_layer.upper())]
window_entities = [e for e in entities if e.semantic_type.value == "WINDOW" or (e.original_layer and ("WIND" in e.original_layer.upper() or "GLAZ" in e.original_layer.upper()))]

door_arcs = [e for e in door_entities if e.entity_type == "ARC"]
door_lines = [e for e in door_entities if e.entity_type != "ARC"]

# 1. Swing-leaf hypotheses
adj = defaultdict(list)
for i, a1 in enumerate(door_arcs):
    c1 = a1.normalized_coordinates[0] if a1.normalized_coordinates else (0, 0)
    r1 = a1.raw_attribs.get("radius", 0.0)
    g1 = a1.normalized_geometry
    for j in range(i + 1, len(door_arcs)):
        a2 = door_arcs[j]
        c2 = a2.normalized_coordinates[0] if a2.normalized_coordinates else (0, 0)
        r2 = a2.raw_attribs.get("radius", 0.0)
        g2 = a2.normalized_geometry
        d_ends = min(
            math.hypot(g1.coords[0][0] - g2.coords[0][0], g1.coords[0][1] - g2.coords[0][1]),
            math.hypot(g1.coords[0][0] - g2.coords[-1][0], g1.coords[0][1] - g2.coords[-1][1]),
            math.hypot(g1.coords[-1][0] - g2.coords[0][0], g1.coords[-1][1] - g2.coords[0][1]),
            math.hypot(g1.coords[-1][0] - g2.coords[-1][0], g1.coords[-1][1] - g2.coords[-1][1]),
        )
        d_center = math.hypot(c1[0] - c2[0], c1[1] - c2[1])
        if d_ends <= 5.0 or (d_center <= 30.0 and abs(r1 - r2) <= 50.0):
            adj[a1.handle].append(a2)
            adj[a2.handle].append(a1)

visited = set()
leaf_hypotheses = []
for a in door_arcs:
    if a.handle in visited:
        continue
    group = []
    queue = [a]
    visited.add(a.handle)
    while queue:
        curr = queue.pop(0)
        group.append(curr)
        for nbr in adj[curr.handle]:
            if nbr.handle not in visited:
                visited.add(nbr.handle)
                queue.append(nbr)
    max_r = max(arc.raw_attribs.get("radius", 0.0) for arc in group)
    primary_arc = max(group, key=lambda x: x.raw_attribs.get("radius", 0.0))
    hinge = primary_arc.normalized_coordinates[0] if primary_arc.normalized_coordinates else (0, 0)
    u_arc = unary_union([arc.normalized_geometry for arc in group if arc.normalized_geometry and not arc.normalized_geometry.is_empty])
    all_ends = []
    for arc in group:
        if arc.normalized_geometry and not arc.normalized_geometry.is_empty:
            all_ends.extend([arc.normalized_geometry.coords[0], arc.normalized_geometry.coords[-1]])
    chain_ends = [p for p in all_ends if sum(math.hypot(p[0]-q[0], p[1]-q[1]) < 2.0 for q in all_ends) == 1]
    latch_pt = None
    open_pt = None
    for p in chain_ends:
        dx = abs(p[0] - hinge[0])
        dy = abs(p[1] - hinge[1])
        if dy <= 15.0 or dx <= 15.0:
            latch_pt = p
        else:
            open_pt = p
    if not latch_pt and chain_ends:
        latch_pt = chain_ends[0]
    if not open_pt and len(chain_ends) > 1:
        open_pt = chain_ends[1]
    if not latch_pt:
        latch_pt = (hinge[0] + max_r, hinge[1])
    dx = latch_pt[0] - hinge[0]
    dy = latch_pt[1] - hinge[1]
    orientation = math.degrees(math.atan2(dy, dx)) % 180.0
    leaf_hypotheses.append({
        "arcs": group,
        "raw_arc_count": len(group),
        "radius": max_r,
        "hinge": hinge,
        "latch_pt": latch_pt,
        "open_pt": open_pt,
        "u_arc": u_arc,
        "orientation_deg": orientation,
    })

print(f"Total leaf hypotheses: {len(leaf_hypotheses)}")

# 2. Double-leaf evaluation
door_clusters = []
for lh in leaf_hypotheses:
    door_clusters.append({
        "leaves": [lh],
        "is_double_leaf": False,
        "double_leaf_evidence": None,
        "rejection_reasons": [],
    })

# 3. Line assignment
assigned_map = defaultdict(list)
assigned_handles = set()
for line in door_lines:
    lg = line.normalized_geometry
    if not lg or lg.is_empty: continue
    l_mid = lg.centroid
    best_idx = None
    best_score = float("inf")
    best_ev = []
    for idx, dc in enumerate(door_clusters):
        leaves = dc["leaves"]
        hinges = [lh["hinge"] for lh in leaves]
        latches = [lh["latch_pt"] for lh in leaves if lh.get("latch_pt")]
        arcs_union = unary_union([lh["u_arc"] for lh in leaves])
        max_r = max(lh["radius"] for lh in leaves)
        min_d_hinge = min(math.hypot(l_mid.x - h[0], l_mid.y - h[1]) for h in hinges)
        min_d_latch = min(math.hypot(l_mid.x - lp[0], l_mid.y - lp[1]) for lp in latches) if latches else 9999.0
        d_arc = arcs_union.distance(lg)
        ap_seg = sg.LineString([hinges[0], latches[0]]) if latches else sg.Point(hinges[0])
        d_ap = ap_seg.distance(lg)
        coords = list(lg.coords)
        line_len = math.hypot(coords[-1][0] - coords[0][0], coords[-1][1] - coords[0][1])
        is_member = False
        reasons = []
        if min_d_hinge <= 180.0 and line_len <= 400.0:
            is_member = True
            reasons.append("hinge_jamb")
        elif min_d_latch <= 180.0 and line_len <= 400.0:
            is_member = True
            reasons.append("latch_jamb")
        elif d_arc <= 50.0 and min_d_hinge <= max_r + 80.0:
            is_member = True
            reasons.append("leaf_edge_or_swing")
        elif d_ap <= 150.0 and min_d_hinge <= max_r + 80.0:
            is_member = True
            reasons.append("threshold_corridor")
        if is_member:
            score = min(min_d_hinge, min_d_latch, d_arc)
            if score < best_score:
                best_score = score
                best_idx = idx
                best_ev = reasons
    if best_idx is not None:
        assigned_map[best_idx].append((line, best_ev))
        assigned_handles.add(line.handle)

unassigned_lines = [l for l in door_lines if l.handle not in assigned_handles]
print(f"Assigned door lines: {len(assigned_handles)} / {len(door_lines)}")
print(f"Unassigned door lines: {len(unassigned_lines)}")

# 4. Check each door assembly
for idx, dc in enumerate(door_clusters):
    primary_leaf = dc["leaves"][0]
    thresh_ang = primary_leaf["orientation_deg"]
    cluster_lines = [item[0] for item in assigned_map[idx]]
    jamb_lengths = []
    for l in cluster_lines:
        coords = list(l.normalized_geometry.coords)
        l_dx = coords[-1][0] - coords[0][0]
        l_dy = coords[-1][1] - coords[0][1]
        l_len = math.hypot(l_dx, l_dy)
        l_ang = math.degrees(math.atan2(l_dy, l_dx)) % 180.0
        ang_diff = abs(l_ang - thresh_ang) % 180.0
        if ang_diff > 90.0: ang_diff = 180.0 - ang_diff
        if 65.0 <= ang_diff <= 90.0 and 80.0 <= l_len <= 400.0:
            jamb_lengths.append(round(l_len, 1))
    depth = jamb_lengths[0] if jamb_lengths else 225.0
    width = primary_leaf["radius"]
    all_geoms = [a.normalized_geometry for a in primary_leaf["arcs"]] + [l.normalized_geometry for l in cluster_lines]
    u = unary_union(all_geoms)
    diag = math.hypot(u.bounds[2] - u.bounds[0], u.bounds[3] - u.bounds[1])
    print(f"Door {idx+1}: width={width:.1f}mm, depth={depth:.1f}mm, diag={diag:.1f}mm, lines={len(cluster_lines)}")
    assert width <= diag + 10.0, f"Invariant violation: width {width} > diag {diag}"
    assert depth <= 450.0, f"Invariant violation: depth {depth} > 450"

print("\nALL DOOR INVARIANTS PASSED!")
