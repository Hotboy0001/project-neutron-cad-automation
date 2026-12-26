import json

with open("reports/holdout_plan_02_opening_wall_associations.json", "r", encoding="utf-8") as f:
    data = json.load(f)

associations = data["associations"]

questionable_catalog = []

for a in associations:
    op_id = a["opening_id"]
    op_type = a["opening_type"]
    status = a["association_status"]
    host_id = a.get("host_wall_id")
    ev = a.get("geometric_evidence", {})
    center = ev.get("opening_center", [0.0, 0.0])
    reasons = a.get("uncertainty_reasons", [])
    competing = a.get("rejected_competing_candidates", [])
    
    # 1. Check for host selection beyond wall endpoint (PROVISIONAL_HOST)
    if status == "PROVISIONAL_HOST":
        questionable_catalog.append({
            "opening_id": op_id,
            "opening_type": op_type,
            "status": status,
            "candidate_wall_ids": [host_id] + [c.get("wall_id") for c in competing],
            "coordinates": center,
            "category": "HOST_BEYOND_WALL_ENDPOINT",
            "score_margin": "N/A (dominant host)",
            "details": reasons[0] if reasons else "Projects beyond endpoint",
        })
        
    # 2. Check for close score margins / competing walls (AMBIGUOUS_HOST)
    elif status == "AMBIGUOUS_HOST":
        # Check reasons for competing walls and scores
        questionable_catalog.append({
            "opening_id": op_id,
            "opening_type": op_type,
            "status": status,
            "candidate_wall_ids": [c.get("wall_id") for c in competing] if competing else [],
            "coordinates": center,
            "category": "COMPETING_WALLS_CLOSE_SCORE",
            "score_margin": "<= 0.15",
            "details": "; ".join(reasons),
        })

    # 3. Check for rejected geometric mismatches (corridor offset > tolerance or longitudinal > tolerance)
    elif status == "REJECTED_GEOMETRIC_MISMATCH":
        questionable_catalog.append({
            "opening_id": op_id,
            "opening_type": op_type,
            "status": status,
            "candidate_wall_ids": [c.get("wall_id") for c in competing] if competing else [],
            "coordinates": center,
            "category": "GEOMETRIC_MISMATCH_OR_ACROSS_CORRIDOR",
            "score_margin": "0.0",
            "details": "; ".join(reasons),
        })

    # 4. Quarantined review items (the two 389.4mm doors)
    elif status == "REJECTED_OPENING_REVIEW":
        questionable_catalog.append({
            "opening_id": op_id,
            "opening_type": op_type,
            "status": status,
            "candidate_wall_ids": [],
            "coordinates": center,
            "category": "QUARANTINED_REVIEW_HYPOTHESIS",
            "score_margin": "0.0",
            "details": "Non-standard narrow aperture width (389.4mm < 600mm); cross-assembly collision",
        })

    # 5. Unhosted
    elif status == "UNHOSTED_NETWORK_COVERAGE":
        questionable_catalog.append({
            "opening_id": op_id,
            "opening_type": op_type,
            "status": status,
            "candidate_wall_ids": [],
            "coordinates": center,
            "category": "UNHOSTED_NO_WALL_WITHIN_1500MM",
            "score_margin": "0.0",
            "details": "No reconstructed wall assemblies within 1500mm search radius",
        })

print(f"Total entries in questionable catalog: {len(questionable_catalog)}")
categories = {}
for q in questionable_catalog:
    c = q["category"]
    categories[c] = categories.get(c, 0) + 1
print("Catalog breakdown by category:", categories)

# Check SVG files exist and inspect sizes
import os
for svg_name in ["holdout_plan_02_opening_wall_associations.svg", "holdout_plan_02_opening_gap_reconciliation.svg"]:
    p = os.path.join("reports", svg_name)
    assert os.path.exists(p)
    print(f"{svg_name}: exists, size = {os.path.getsize(p)} bytes")
