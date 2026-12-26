from cad_automation.engine import ValidationEngine
from cad_automation.assembly.wall_network_completion import WallNetworkCompleter

engine = ValidationEngine()
parsed = engine.parser.parse_file("input/holdout_plan_02.dxf")
engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

sha = "C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486"

for tol in [250.0, 56.2]:
    c = WallNetworkCompleter(
        seed_network_json_path="reports/holdout_plan_02_wall_network.json",
        opening_clusters_json_path="reports/holdout_plan_02_opening_clusters.json",
        associations_json_path="reports/holdout_plan_02_opening_wall_associations.json",
        junction_snap_tol_mm=tol,
    )
    res = c.complete_network(parsed, source_sha256=sha)
    m = res["metrics"]
    print("--- TOLERANCE:", tol, "---")
    print("completed_walls:", m["total_completed_wall_count"])
    print("total_length_mm:", m["total_completed_wall_length_mm"])
    print("new_walls:", len(res["newly_accepted_walls"]))
    print("nodes:", m["wall_nodes_count"], "edges:", m["wall_edges_count"])
    print("corners:", m["corners_count"], "T:", m["t_junctions_count"], "cross:", m["cross_junctions_count"], "unresolved:", m["unresolved_endpoints_count"])
