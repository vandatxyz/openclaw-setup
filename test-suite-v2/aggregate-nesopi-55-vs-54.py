#!/usr/bin/env python3
import json, pathlib, statistics
ROOT=pathlib.Path('/root/.openclaw/workspace/test-suite-v2')
JDIR=ROOT/'judgments-nesopi-55-vs-54'
mapping=json.loads((JDIR/'blind-mapping.json').read_text())
TASKS=[f'T{i:02d}' for i in range(1,12)]
JUDGES=['J1','J2']
ALIASES=['N5','N4']
MODEL_NAME={'N5':'nes-opi/gpt-5.5','N4':'nes-opi/gpt-5.4'}
DIMS=['correctness','depth','code_quality','honesty','follow_instructions']
raw={t:{a:{} for a in ALIASES} for t in TASKS}
for t in TASKS:
  for j in JUDGES:
    d=json.loads((JDIR/f'{t}-{j}.json').read_text())
    for label,alias in mapping[t].items():
      block=d.get(label,{})
      raw[t][alias][j]={**{dim:block.get(dim,0) for dim in DIMS},'note':block.get('note','')}
results={}
for a in ALIASES:
  per_task={}
  for t in TASKS:
    vals=[]; notes=[]
    for j in JUDGES:
      if j in raw[t][a]:
        scores=[raw[t][a][j].get(dim,0) for dim in DIMS]
        vals.append(statistics.mean(scores))
        notes.append(raw[t][a].get(j,{}).get('note',''))
    per_task[t]={'mean':round(statistics.mean(vals),2) if vals else 0,'notes':notes}
  overall=round(statistics.mean([per_task[t]['mean'] for t in TASKS]),2)
  dim_means={}
  for dim in DIMS:
    xs=[]
    for t in TASKS:
      for j in JUDGES:
        if j in raw[t][a]: xs.append(raw[t][a][j].get(dim,0))
    dim_means[dim]=round(statistics.mean(xs),2) if xs else 0
  results[a]={'model':MODEL_NAME[a],'overall':overall,'per_dim':dim_means,'per_task':per_task}
out={'models':results}
(JDIR/'scores-final.json').write_text(json.dumps(out, ensure_ascii=False, indent=2))
print(json.dumps(out, ensure_ascii=False, indent=2))
