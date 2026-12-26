import json

with open("reports/holdout_plan_02_opening_clusters.json", "r", encoding="utf-8") as f:
    oc = json.load(f)

op_map = {}
for op in oc["door_openings"] + oc["window_openings"]:
    op_map[op["id"]] = op["opening_center"]

with open("reports/holdout_plan_02_opening_wall_associations.json", "r", encoding="utf-8") as f:
    data = json.load(f)

provisional_items = [a for a in data["associations"] if a["association_status"] == "PROVISIONAL_HOST"]
print("Provisional items coordinates:")
for p in provisional_items:
    c = op_map[p["opening_id"]]
    print(f"  {p['opening_id']} ({p['opening_type']}) at ({c[0]:.1f}, {c[1]:.1f}) -> Host: {p['host_wall_id']}, offset: {p['geometric_evidence']['longitudinal_offset_mm']}mm {p['geometric_evidence']['longitudinal_position']}")
