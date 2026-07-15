#!/usr/bin/env python3
import json, pathlib, statistics

ROOT = pathlib.Path('/root/.openclaw/workspace/test-suite-v2')
JDIR = ROOT / 'judgments-nex-vs-all'
mapping = json.loads((JDIR / 'blind-mapping.json').read_text())

TASKS = [f'T{i:02d}' for i in range(1, 11)]  # T01-T10
ALIASES = ['NEX', 'K47', 'K48', 'G54', 'G55']
MODEL_NAME = {
    'NEX': 'openrouter/nex-agi/nex-n2-pro:free',
    'K47': 'kr/claude-opus-4.7',
    'K48': 'kr/claude-opus-4.8',
    'G54': 'nes-opi/gpt-5.4',
    'G55': 'nes-opi/gpt-5.5',
}
DIMS = ['correctness', 'depth', 'code_quality', 'honesty', 'follow_instructions']

# Read all judgments
raw = {t: {a: {} for a in ALIASES} for t in TASKS}
for t in TASKS:
    j_path = JDIR / f'{t}.json'
    if not j_path.exists():
        continue
    j = json.loads(j_path.read_text())
    if '__raw__' in j:
        print(f'{t}: still has __raw__, skipping')
        continue
    for label, alias in mapping[t].items():
        block = j.get(label, {})
        if not block:
            continue
        raw[t][alias] = {dim: block.get(dim, 0) for dim in DIMS}
        raw[t][alias]['note'] = block.get('note', '')

# Aggregate per model
results = {}
for a in ALIASES:
    per_task = {}
    for t in TASKS:
        if not raw[t][a]:
            per_task[t] = {'mean': 0, 'note': '(no data)'}
            continue
        scores = [raw[t][a].get(dim, 0) for dim in DIMS]
        per_task[t] = {
            'mean': round(statistics.mean(scores), 2),
            'note': raw[t][a].get('note', ''),
        }

    valid_means = [per_task[t]['mean'] for t in TASKS if per_task[t]['mean'] > 0]
    overall = round(statistics.mean(valid_means), 2) if valid_means else 0

    dim_means = {}
    for dim in DIMS:
        xs = [raw[t][a].get(dim, 0) for t in TASKS if raw[t][a]]
        dim_means[dim] = round(statistics.mean(xs), 2) if xs else 0

    results[a] = {
        'model': MODEL_NAME[a],
        'overall': overall,
        'per_dim': dim_means,
        'per_task': per_task,
    }

out = {
    'judge': 'kiro-combo (single judge)',
    'tasks_evaluated': TASKS,
    'note': 'T11 bị skip vì NEX hết quota free-models-per-day của OpenRouter',
    'models': results,
}

(JDIR / 'scores-nex-vs-all.json').write_text(json.dumps(out, ensure_ascii=False, indent=2))

# Print summary
print('=' * 78)
print(f"{'Model':<40} {'Overall':>8}  Correctness Depth CodeQ Honest Follow")
print('-' * 78)
ranked = sorted(results.items(), key=lambda kv: -kv[1]['overall'])
for alias, r in ranked:
    pd = r['per_dim']
    print(f"{r['model']:<40} {r['overall']:>8}  "
          f"{pd['correctness']:>10}  {pd['depth']:>5}  {pd['code_quality']:>5}  "
          f"{pd['honesty']:>5}  {pd['follow_instructions']:>5}")
print('=' * 78)
print('\nTừng task (mean across 5 dims):')
print(f"{'Task':<6} " + ' '.join(f'{a:>8}' for a in ALIASES))
for t in TASKS:
    row = f'{t:<6} ' + ' '.join(f"{results[a]['per_task'][t]['mean']:>8}" for a in ALIASES)
    print(row)
print(f'\nLưu: {JDIR}/scores-nex-vs-all.json')
