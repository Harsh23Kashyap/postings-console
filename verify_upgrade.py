"""Verify release identity, all original seals and independently recount budget inputs."""
import json,statistics
from build_upgrade import ROOT,OUT,evidence,render,sha
seals=json.loads((ROOT/'experiments/budget-review-v2/original-file-seals.json').read_text())
for row in seals['files']:assert sha((ROOT/row['path']).read_bytes())==row['sha256'],row['path']
manifest=json.loads((OUT/'manifest.json').read_text())['files'];assert set(manifest)=={str(p.relative_to(OUT)) for p in OUT.rglob('*') if p.is_file() and p.name!='manifest.json'}
for n,h in manifest.items():assert sha((OUT/n).read_bytes())==h,n
raw=(OUT/'evidence.json').read_bytes();d=json.loads(raw);assert d==evidence();assert (OUT/'index.html').read_text()==render(raw);assert (OUT/'review.js').read_bytes()==(ROOT/'ui-src/review.js').read_bytes()
source=json.loads((ROOT/'results/test-cases.json').read_text());assert len(source)==6400
assert d['ids']==[r['query_id'] for r in json.loads((ROOT/'results/cohort-manifest.json').read_text())['cohorts']['test']]
assert len(d['ids'])==len(set(d['ids']))==800
summary=json.loads((ROOT/'results/summary.json').read_text())
for m in summary['metrics']:
 rows=[r for r in source if r['policy']==m['policy']];assert len(rows)==800
 assert abs(statistics.mean(r['total_products'] for r in rows)-m['mean_total_products'])<1e-9
 assert abs(statistics.mean(r['bound_products'] for r in rows)-m['mean_bound_products'])<1e-9
 assert abs(statistics.mean(r['scoring_products'] for r in rows)-m['mean_scoring_products'])<1e-9
 assert min(r['overlap'] for r in rows)==m['minimum_overlap'];assert sum(r['overlap']<.9 for r in rows)==m['below_90_percent']
for row in d['rows']:
 for values in row:assert len(values)==4 and values[1]==values[2]+values[3]
certificate=[r for r in source if r['policy']=='certificate-90'];assert min(r['overlap'] for r in certificate)==.9
assert summary['primary']['status']=='missed'
print(f'Validated {len(manifest)+1} release files, 6400 saved query-policy rows, all 800 cohort IDs and {len(seals["files"])} original seals.')
