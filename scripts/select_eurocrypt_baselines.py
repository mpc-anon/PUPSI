"""Select current paper comparisons exclusively from LMR26 Table 4.

Original transcription and ratio archives are preserved without rewriting them.
"""
import argparse,csv,hashlib,json,math
from pathlib import Path

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--dataset',type=Path,default=Path(__file__).resolve().parents[1]/'examples/published-comparison-20261213')
 folder=parser.parse_args().dataset.resolve()
 read=lambda n:json.loads((folder/n).read_text(encoding='utf-8'))
 def save(name,value):
  (folder/name).write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8',newline='\n')
 def csv_rows(name,rows):
  with (folder/name).open('w',encoding='utf-8',newline='') as f:
   writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
 original=read('published-baselines.json');cells=read('pupsi-cells.json')['cells']
 selected=[b for b in original['rows'] if b['source']=='LMR26-Table4']
 assert len(selected)==27 and all(b['workload']=='delete' for b in selected)
 ratios=[]
 historical=read('ratios.json')['rows']
 for b in selected:
  for net in ('LAN','WAN200'):
   c=next(c for c in cells if (c['N'],c['u_per_party'],c['workload'],c['network'])==(b['N'],b['u_per_party'],'delete',net))
   r=next(r for r in historical if (r['N'],r['u_per_party'],r['baseline'],r['network'],r['workload'])==(b['N'],b['u_per_party'],b['protocol'],net,'delete'))
   assert math.isclose(r['reported_time_over_pupsi_online'],b[net+'_seconds']/c['online_seconds'],rel_tol=1e-12)
   assert math.isclose(r['reported_comm_over_pupsi_online'],b['normalized_comm_MiB']/c['online_comm_MiB'],rel_tol=1e-12)
   ratios.append(r)
 assert len(ratios)==54
 baselines={'schema_version':1,'note':'Current manuscript numerical baselines: LMR26 (EUROCRYPT 2026) Table 4 only, including its BMSTZ24 remeasurements. Original rows remain unchanged in published-baselines.json.','rows':selected}
 save('paper-baselines.json',baselines);csv_rows('paper-baselines.csv',selected)
 save('paper-ratios.json',{'definition':read('ratios.json')['definition'],'numerical_source':'LMR26-Table4','rows':ratios});csv_rows('paper-ratios.csv',ratios)
 best=read('best-observed.json')
 for protocol,point in best['best_time_by_baseline'].items():
  actual=max((r for r in ratios if r['baseline']==protocol),key=lambda r:r['reported_time_over_pupsi_online'])
  assert point==actual
 report={'passed':True,'numerical_source':'EUROCRYPT 2026 / LMR26 Table 4','paper_url':'https://eprint.iacr.org/2026/438',
  'source_pdf':read('source-manifest.json')['papers']['LMR26'],'selected_baseline_rows':27,'selected_ratio_pairs':54,
  'historical_baseline_rows_preserved':35,'historical_ratio_pairs_preserved':62,
  'excluded_from_current_paper':{'source':'BMS24 original Table 4','baseline_rows':8,'insertion_ratio_pairs':8,'reason':'Single numerical source policy; LMR26 Table 3 starts at 256 insertions per party, outside measured 16/32/64 batches.'},
  'workload_roles':{'insertion':'PUPSI self-evaluation only','mixed':'PUPSI self-evaluation only','deletion':'PUPSI versus LMR26 tree/cuckoo and BMSTZ24 values in LMR26 Table 4'},
  'best_observed_values_unchanged':True,
  'input_sha256':{n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in ('published-baselines.json','pupsi-cells.json','ratios.json')},
  'selected_sha256':{n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in ('paper-baselines.json','paper-ratios.json')},
  'scope':'Selection and arithmetic verification of published records; no new benchmark or imputation.'}
 save('paper-selection.json',report)
 print(json.dumps({k:report[k] for k in ('passed','numerical_source','selected_baseline_rows','selected_ratio_pairs','best_observed_values_unchanged')},indent=2))

if __name__=='__main__':main()
