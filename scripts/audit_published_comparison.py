"""Audit published-comparison arithmetic against the frozen records and raw roles."""
from pathlib import Path
import json,hashlib,math

repo=Path(__file__).resolve().parents[1]
folder=repo/'examples/published-comparison-20261213'
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def close(x,y):assert math.isclose(x,y,rel_tol=1e-12,abs_tol=1e-10),(x,y)
manifest=read(folder/'source-manifest.json')
for path,digest in manifest['pupsi_measurement_files'].items():
 assert hashlib.sha256((repo/path).read_bytes()).hexdigest()==digest,path
pub=read(folder/'published-baselines.json')['rows']
cells=read(folder/'pupsi-cells.json')['cells']
ratios=read(folder/'ratios.json')['rows']
assert len(pub)==35 and len(cells)==54 and len(ratios)==62
raw=repo/'examples/active-cache-20261213'
roles={n:{r:read(raw/f'N{n}/{r}-metrics.json') for r in ('S','R')} for n in (2**18,2**20,2**22)}
for c in cells:
 rs=[next(v for v in roles[c['N']][r] if v['state']==c['state']) for r in ('S','R')]
 close(c['online_seconds'],max(r['online_only_seconds'] for r in rs))
 close(c['recorded_round_seconds'],max(r['seconds'] for r in rs))
 assert c['online_sent_bytes']==sum(r['online_only_sent_bytes'] for r in rs)
 close(c['online_comm_MiB'],c['online_sent_bytes']/1048576)
 assert c['samples']==1
for r in ratios:
 c=next(c for c in cells if all(c[k]==r[k] for k in ('N','network','workload','u_per_party')))
 b=next(b for b in pub if b['protocol']==r['baseline'] and all(b[k]==r[k] for k in ('N','workload','u_per_party')))
 close(r['reported_time_over_pupsi_online'],b[r['network']+'_seconds']/c['online_seconds'])
 close(r['reported_time_over_pupsi_recorded_round'],b[r['network']+'_seconds']/c['recorded_round_seconds'])
 if b['normalized_comm_MiB'] is not None:
  close(r['reported_comm_over_pupsi_online'],b['normalized_comm_MiB']/c['online_comm_MiB'])
 assert r['workload']!='mixed'
best=read(folder/'best-observed.json')
for p,point in best['best_time_by_baseline'].items():
 selected=[r for r in ratios if r['baseline']==p and r['workload']=='delete']
 close(point['reported_time_over_pupsi_online'],max(r['reported_time_over_pupsi_online'] for r in selected))
assert len({(c['N'],c['network'],c['workload'],c['u_per_party']) for c in cells})==54
report={'passed':True,'source_files_rehashed':len(manifest['pupsi_measurement_files']),
        'raw_role_targets_checked':len(cells),'ratio_pairs_recomputed':len(ratios),
        'best_time_configurations_checked':len(best['best_time_by_baseline']),
        'published_values':'Numeric transcription separately checked against rendered source PDF tables; not a new execution of the baseline implementations.',
        'scope':'Record integrity, role-clock consistency, exact-byte conversion and ratio arithmetic; not a cryptographic security proof.'}
(folder/'audit.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps(report,indent=2))
