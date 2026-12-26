import hashlib, os, json

def hash_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest().upper()

h1 = hash_file('input/holdout_plan_02.dxf')
expected_h1 = 'C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486'
print(f'Holdout-01: {h1 == expected_h1} ({h1})')

h_reg = hash_file('input/favour_ground_floor.dxf')
expected_reg = '7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD'
print(f'Regression: {h_reg == expected_reg} ({h_reg})')

with open('reports/holdout_plan_02_engine_snapshot_post_e2c2r.json') as f:
    snapshot = json.load(f)

files = snapshot['production_source_files']
mismatches = []
for file_info in files:
    rel_path = file_info['path']
    if not os.path.exists(rel_path):
        mismatches.append(f"Missing: {rel_path}")
        continue
    actual_hash = hash_file(rel_path)
    if actual_hash != file_info['sha256']:
        mismatches.append(f"Mismatch: {rel_path} expected {file_info['sha256']} got {actual_hash}")

print(f"Snapshot check: {len(mismatches)} mismatches out of {len(files)} files")
if mismatches:
    for m in mismatches:
        print(m)
