"""Generate post-repair engine snapshot for Phase 1.5E2B2R."""

import datetime
import hashlib
import json
import os
from pathlib import Path

src_root = Path("src/cad_automation")
files_info = []

for py_path in sorted(src_root.rglob("*.py")):
    with open(py_path, "rb") as f:
        content = f.read()
    sha = hashlib.sha256(content).hexdigest().upper()
    rel_path = str(py_path.as_posix())
    files_info.append({
        "path": rel_path,
        "sha256": sha,
        "size_bytes": len(content),
    })

snapshot = {
    "snapshot_metadata": {
        "engine_phase": "Phase 1.5E2B2R: Post-Repair Production Source Snapshot",
        "timestamp_iso": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "POST_REPAIR_VERIFIED",
        "target_drawing": "input/holdout_plan_02.dxf",
        "target_sha256": "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486",
        "regression_baseline_drawing": "input/favour_ground_floor.dxf",
        "regression_baseline_sha256": "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD",
    },
    "total_source_files": len(files_info),
    "production_source_files": files_info,
}

out_path = "reports/holdout_plan_02_engine_snapshot_post_e2b2r.json"
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(snapshot, f, indent=2)

print(f"Generated {out_path} with {len(files_info)} source files.")
