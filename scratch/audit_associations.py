import json

with open("reports/holdout_plan_02_opening_wall_associations.json", "r", encoding="utf-8") as f:
    data = json.load(f)

associations = data.get("associations", [])
print(f"Total associations recorded: {len(associations)}")

doors = [a for a in associations if a["opening_type"] == "DOOR"]
windows = [a for a in associations if a["opening_type"] == "WINDOW"]
print(f"Doors: {len(doors)}, Windows: {len(windows)}")

door_statuses = {}
for d in doors:
    s = d["association_status"]
    door_statuses[s] = door_statuses.get(s, 0) + 1

window_statuses = {}
for w in windows:
    s = w["association_status"]
    window_statuses[s] = window_statuses.get(s, 0) + 1

print("Door statuses:", door_statuses)
print("Window statuses:", window_statuses)

with open("reports/holdout_plan_02_wall_network.json", "r", encoding="utf-8") as f:
    wn = json.load(f)
valid_wall_ids = set(w["id"] for w in wn["wall_assemblies"])

# Check accounting
hosted_count = 0
for a in associations:
    host_id = a.get("host_wall_id")
    if host_id:
        hosted_count += 1
        assert host_id in valid_wall_ids, f"Host {host_id} not in wall assemblies!"

print(f"Hosted openings count: {hosted_count} (all reference valid wall assemblies)")

# Inspect details of each status category
for status in ["CONFIRMED_HOST", "PROVISIONAL_HOST", "AMBIGUOUS_HOST", "UNHOSTED_NETWORK_COVERAGE", "REJECTED_OPENING_REVIEW", "REJECTED_GEOMETRIC_MISMATCH"]:
    items = [a for a in associations if a["association_status"] == status]
    print(f"\n=== Status: {status} (Count: {len(items)}) ===")
    for item in items[:3]: # print sample
        print(f"  ID: {item['id']}, Opening: {item['opening_id']} ({item['opening_type']}), Host: {item.get('host_wall_id')}")
        print(f"    Confidence: {item.get('association_confidence')}, Reasons: {item.get('uncertainty_reasons')}")
