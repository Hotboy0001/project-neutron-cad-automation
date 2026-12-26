import json

with open("reports/holdout_plan_02_wall_network.json") as f:
    d = json.load(f)

print("Keys:", d.keys())
print("metrics:", d.get("metrics"))
print("coverage_diagnostics:", d.get("coverage_diagnostics"))
print("demoted_candidates:", d.get("demoted_candidates"))
print("accepted_ambiguous_extensions count:", len(d.get("accepted_ambiguous_extensions", [])))
for ext in d.get("accepted_ambiguous_extensions", []):
    if ext["thickness_relationship"] == "CROSS_THICKNESS_JUNCTION":
        print("Cross-thickness ext:", ext)
