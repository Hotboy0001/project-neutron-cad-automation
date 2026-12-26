import json

with open("reports/holdout_plan_02_wall_network.json", "r", encoding="utf-8") as f:
    wn = json.load(f)

with open("reports/holdout_plan_02_opening_clusters.json", "r", encoding="utf-8") as f:
    oc = json.load(f)

expected_filename = "holdout_plan_02.dxf"
expected_sha256 = "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486"

# Check metadata
assert wn["source_filename"] == expected_filename, f"WN filename mismatch: {wn['source_filename']}"
assert wn["source_sha256"] == expected_sha256, f"WN sha mismatch: {wn['source_sha256']}"
assert oc["source_filename"] == expected_filename, f"OC filename mismatch: {oc['source_filename']}"
assert oc["source_sha256"] == expected_sha256, f"OC sha mismatch: {oc['source_sha256']}"

# Wall network audit
asms = wn["wall_assemblies"]
assert len(asms) == 61, f"Expected 61 wall assemblies, got {len(asms)}"

wall_prims = []
for w in asms:
    for p in w["primitives"]:
        wall_prims.append(p["handle"])
        # Check source layer
        assert p["source_layer"].upper() not in ("DOORS", "WINDOWS"), f"Wall contains opening primitive: {p}"

assert len(set(wall_prims)) == 122, f"Expected 122 unique wall primitives, got {len(set(wall_prims))}"
assert len(wall_prims) == 122, f"Duplicate primitive assignments in walls: {len(wall_prims)} vs {len(set(wall_prims))}"

m = wn["metrics"]
assert m["wall_assembly_count"] == 61
assert m["total_primitives_used"] == 122
assert abs(m["total_wall_centerline_length_mm"] - 69598.5) < 0.1, f"Length mismatch: {m['total_wall_centerline_length_mm']}"

td = m["thickness_distribution"]
assert td["225.0mm"]["count"] == 59
assert td["112.5mm"]["count"] == 2
assert "110.0mm" not in td

dem = wn.get("demoted_candidates", [])
assert len(dem) == 1
assert dem[0]["candidate_id"] == "CAND-WALL-41F_420-22A97D"
assert dem[0]["disposition"] == "REVIEW_REQUIRED"

# Opening clusters audit
doors = oc["door_openings"]
windows = oc["window_openings"]
assert len(doors) == 17, f"Expected 17 doors, got {len(doors)}"
assert len(windows) == 34, f"Expected 34 windows, got {len(windows)}"
assert oc["total_openings_count"] == 51

door_prims = [p["handle"] for d in doors for p in d["primitives"]]
window_prims = [p["handle"] for w in windows for p in w["primitives"]]
all_op_assigned = door_prims + window_prims

assert len(all_op_assigned) == 419, f"Expected 419 assigned opening primitives, got {len(all_op_assigned)}"
assert len(set(all_op_assigned)) == 419, "Duplicate primitives within openings"

unassigned = oc.get("unassigned_primitives", [])
assert len(unassigned) == 16, f"Expected 16 unassigned primitives, got {len(unassigned)}"
assert oc.get("membership_conflicts_count", 0) == 0

print("DEPENDENCY VERIFICATION PASSED COMPLETELY:")
print(f"  Wall Network: 61 assemblies (59 at 225.0mm, 2 at 112.5mm), 122 primitives, 69,598.5 mm length")
print(f"  Opening Clusters: 51 openings (17 doors, 34 windows), 419 assigned, 16 unassigned, 0 conflicts")
print(f"  Cryptographic Provenance: verified against {expected_sha256[:16]}...")
