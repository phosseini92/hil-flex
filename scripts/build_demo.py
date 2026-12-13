"""Embed unmodified archived selected-case data into an offline HTML trace explorer."""
import json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
ids=json.loads((ROOT/'demo/cases.json').read_text())
d=pd.read_csv(ROOT/'results_v052/trace.csv');d=d[d.case.isin(ids)]
assert set(d.case)==set(ids)
cols='case profile policy slot active locked fallback_A fallback_B eligible ask vote_A vote_B reason executed base candidate guarded chosen robust_options risk bound_A bound_B harm_A harm_B harm_violation outside coverage temp_A temp_B energy A B'.split()
records=json.loads(d[cols].to_json(orient='records',double_precision=15))
source={'cases':ids,'records':records,'summary':json.loads(pd.read_csv(ROOT/'results_v052/summary.csv').to_json(orient='records',double_precision=15))}
html=(ROOT/'demo/template.html').read_text().replace('__DATA__',json.dumps(source,separators=(',',':'),allow_nan=False).replace('</','<\\/'))
(ROOT/'demo/index.html').write_text(html,encoding='utf-8');print(f'{len(records)} archived rows embedded')
