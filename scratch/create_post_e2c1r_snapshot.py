import os
import hashlib
import json

src_dir = 'src'
files = []
for root, dirs, filenames in os.walk(src_dir):
    if '__pycache__' in dirs:
        dirs.remove('__pycache__')
    for f in filenames:
        if f.endswith('.py'):
            rel_path = os.path.relpath(os.path.join(root, f), '.')
            full_path = os.path.join(root, f)
            with open(full_path, 'rb') as fp:
                data = fp.read()
                h = hashlib.sha256(data).hexdigest().upper()
                s = len(data)
            files.append({'path': rel_path, 'sha256': h, 'size_bytes': s})

files.sort(key=lambda x: x['path'])
snapshot = {
    'snapshot_metadata': {
        'description': 'Post-E2C1R production source snapshot',
        'phase': 'Phase 1.5E2C1R'
    },
    'total_source_files': len(files),
    'production_source_files': files
}

out_path = 'reports/holdout_plan_02_engine_snapshot_post_e2c1r.json'
with open(out_path, 'w', encoding='utf-8') as fp:
    json.dump(snapshot, fp, indent=2)

print(f'Wrote {len(files)} files to {out_path}')

# Compare with pre_e2c1r
pre = json.load(open('reports/holdout_plan_02_engine_snapshot_pre_e2c1r.json'))
pre_map = {x['path']: x['sha256'] for x in pre['production_source_files']}
for x in files:
    path = x['path']
    if path in pre_map:
        if pre_map[path] != x['sha256']:
            print(f'Modified: {path}')
    else:
        print(f'New file: {path}')
