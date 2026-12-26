from cad_automation.engine import ValidationEngine
import math
import shapely.geometry as sg

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

arcs = [e for e in parsed.entities if e.original_layer == 'DOORS' and e.entity_type == 'ARC']

print(f"Total door arcs: {len(arcs)}")
for a in arcs:
    c = a.normalized_coordinates[0]
    r = a.raw_attribs.get('radius', 0)
    sa = a.raw_attribs.get('start_angle', 0)
    ea = a.raw_attribs.get('end_angle', 0)
    sweep = (ea - sa) % 360
    p_start = (c[0] + r * math.cos(math.radians(sa)), c[1] + r * math.sin(math.radians(sa)))
    p_end = (c[0] + r * math.cos(math.radians(ea)), c[1] + r * math.sin(math.radians(ea)))
    print(f"Arc {a.handle}: center=({c[0]:.1f}, {c[1]:.1f}), r={r:.1f}, sa={sa:.1f}, ea={ea:.1f}, sweep={sweep:.1f}, start=({p_start[0]:.1f}, {p_start[1]:.1f}), end=({p_end[0]:.1f}, {p_end[1]:.1f})")
