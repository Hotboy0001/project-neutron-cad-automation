import json

with open('reports/holdout_plan_02_engine_snapshot_pre_e2b2r_repair.json') as f:
    pre = {item['path'].replace('\\', '/'): item['sha256'] for item in json.load(f)['production_source_files']}
with open('reports/holdout_plan_02_engine_snapshot_post_e2b2r.json') as f:
    post = {item['path'].replace('\\', '/'): item['sha256'] for item in json.load(f)['production_source_files']}

for p in sorted(pre.keys()):
    if pre[p] != post.get(p):
        print(f"Changed: {p} (pre: {pre[p][:8]} -> post: {post.get(p)[:8]})")
print("Total files:", len(pre))
