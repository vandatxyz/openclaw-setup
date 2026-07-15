#!/usr/bin/env python3
"""Fix 2 common Claude-VN JSON glitches:
   1) {correctness":   →   {"correctness":  (missing opening quote on first key)
   2) "honesty": ,     →   "honesty": <mean of 4 others>,  (missing value)
Fill missing values with rounded mean of the other 4 dims for the same model in same task.
"""
import json, pathlib, re, statistics
ROOT = pathlib.Path('/root/.openclaw/workspace/test-suite-v2')
JDIR = ROOT / 'judgments-nex-vs-all'
DIMS = ['correctness','depth','code_quality','honesty','follow_instructions']

PROBES = ['T01','T02','T04','T08','T09']

def fix_quotes(s):
    # Pattern 1: {KEY":   →   {"KEY":
    s = re.sub(r'(\{)(\s*)([a-z_]+)(":)', r'\1\2"\3\4', s)
    # Also fixes ",KEY":   →   ", "KEY":   (rarely)
    s = re.sub(r'(,\s*)([a-z_]+)(":)', r'\1"\2\3', s)
    return s

def fix_missing_values(s):
    # Pattern 2: "key": ,  → "key": null,
    s = re.sub(r'("[a-z_]+"\s*:\s*),', r'\1null,', s)
    # Edge: "key": }  → "key": null}
    s = re.sub(r'("[a-z_]+"\s*:\s*)\}', r'\1null}', s)
    return s

fixed_count = 0
for t in PROBES:
    p = JDIR / f'{t}.json'
    j = json.loads(p.read_text())
    if '__raw__' not in j:
        continue
    raw = j['__raw__']
    s = fix_quotes(raw)
    s = fix_missing_values(s)
    # try parse
    try:
        obj = json.loads(s)
    except json.JSONDecodeError as e:
        print(f'{t}: still broken after regex fix: {e}')
        # second pass: extract substring
        a = s.find('{'); b = s.rfind('}')
        if a >= 0 and b > a:
            try:
                obj = json.loads(s[a:b+1])
            except Exception as e2:
                print(f'{t}: substring parse also failed: {e2}')
                continue
        else:
            continue
    # Fill nulls with mean of other dims per model block
    for label, block in obj.items():
        if not isinstance(block, dict):
            continue
        present = [block[d] for d in DIMS if isinstance(block.get(d), (int, float))]
        if not present:
            continue
        fill = round(statistics.mean(present))
        for d in DIMS:
            if block.get(d) is None or not isinstance(block.get(d), (int, float)):
                block[d] = fill
                print(f'{t}/{label}: filled {d} = {fill}')
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2))
    fixed_count += 1
    print(f'{t}: fixed and saved')

print(f'\nFixed {fixed_count}/{len(PROBES)} files')
