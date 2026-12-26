from cad_automation.engine import ValidationEngine
import json
import shapely.geometry as sg

engine = ValidationEngine()
parsed = engine.parser.parse_file('input/favour_ground_floor.dxf')
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

entities_by_handle = {e.handle: e for e in parsed.entities}

with open('reports/favour_ground_floor_opening_clusters.json') as f:
    data = json.load(f)

for target_id in ['OBJ-DOOR-GEOM-37B3AC07', 'OBJ-DOOR-GEOM-64F7CD82', 'OBJ-DOOR-GEOM-13D647E0']:
    door = next((d for d in data['door_openings'] if d['id'] == target_id), None)
    if not door:
        continue
    print(f"\n==================== {target_id} ====================")
    print(f"BBox: {door['bounding_box']}, Depth: {door['frame_depth_mm']}, Width: {door['width_mm']}")
    prims = door['primitives']
    print(f"Primitives count: {len(prims)}")
    for p in prims:
        ent = entities_by_handle.get(p['handle'])
        geom = ent.normalized_geometry
        dx = geom.bounds[2] - geom.bounds[0]
        dy = geom.bounds[3] - geom.bounds[1]
        print(f"  {ent.handle} ({ent.entity_type}): bounds=({geom.bounds[0]:.1f}, {geom.bounds[1]:.1f}, {geom.bounds[2]:.1f}, {geom.bounds[3]:.1f}) size=({dx:.1f} x {dy:.1f})")
