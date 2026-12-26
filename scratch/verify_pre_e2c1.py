import hashlib
import json

# 1. Verify Holdout 01
with open("input/holdout_plan_02.dxf", "rb") as f:
    h01_sha = hashlib.sha256(f.read()).hexdigest().upper()
assert h01_sha == "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486", f"H01 mismatch: {h01_sha}"
print("Holdout 01 SHA-256: VERIFIED UNTOUCHED")

# 2. Verify Regression DXF
with open("input/favour_ground_floor.dxf", "rb") as f:
    reg_sha = hashlib.sha256(f.read()).hexdigest().upper()
assert reg_sha == "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD", f"Reg mismatch: {reg_sha}"
print("Regression DXF SHA-256: VERIFIED UNTOUCHED")

# 3. Verify Engine Snapshot 36/36
with open("reports/holdout_plan_02_engine_snapshot_post_e2b2r.json") as f:
    snap = json.load(f)
for item in snap["production_source_files"]:
    p = item["path"].replace("\\", "/")
    with open(p, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest().upper()
    assert sha == item["sha256"], f"Engine source modified: {p}"
print(f"Engine Snapshot: ALL {len(snap['production_source_files'])} PRODUCTION SOURCE FILES MATCH POST-E2B2R SNAPSHOT BIT-FOR-BIT")
