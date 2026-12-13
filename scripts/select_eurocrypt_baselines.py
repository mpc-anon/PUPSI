"""Select plotted LMR26 deletion data and text-only original BMSTZ24 insertion data.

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
 insertion=[r for r in historical if r['workload']=='insert']
 assert len(insertion)==8
 insertion_baselines=[b for b in original['rows'] if b['workload']=='insert' and any((b['protocol'],b['N'],b['u_per_party'])==(r['baseline'],r['N'],r['u_per_party']) for r in insertion)]
 assert len(insertion_baselines)==4
 for r in insertion:
  b=next(b for b in insertion_baselines if (b['protocol'],b['N'],b['u_per_party'])==(r['baseline'],r['N'],r['u_per_party']))
  c=next(c for c in cells if (c['N'],c['u_per_party'],c['workload'],c['network'])==(r['N'],r['u_per_party'],'insert',r['network']))
  assert math.isclose(r['reported_time_over_pupsi_online'],b[r['network']+'_seconds']/c['online_seconds'],rel_tol=1e-12)
 fallback={'source':'BMS24 original Table 4','display':'Text analysis only; not plotted in insertion figure',
  'reason':'LMR26 Table 3 starts at 256 insertions; use matched original BMSTZ24 16/64 observations where available.',
  'baseline_rows':insertion_baselines,'ratio_rows':insertion,
  'pupsi_time_over_baseline_range':[min(1/r['reported_time_over_pupsi_online'] for r in insertion),max(1/r['reported_time_over_pupsi_online'] for r in insertion)],
  'communication_scope':'No normalized byte ratio inferred from the original addition table whose MB convention is unspecified.'}
 save('paper-insertion-analysis.json',fallback)
 baselines={'schema_version':1,'note':'Plotted deletion baselines: LMR26 Table 4, including its BMSTZ24 remeasurements. Text-only insertion fallback is separately recorded in paper-insertion-analysis.json.','rows':selected}
 save('paper-baselines.json',baselines);csv_rows('paper-baselines.csv',selected)
 save('paper-ratios.json',{'definition':read('ratios.json')['definition'],'numerical_source':'LMR26-Table4','rows':ratios});csv_rows('paper-ratios.csv',ratios)
 best=read('best-observed.json')
 for protocol,point in best['best_time_by_baseline'].items():
  actual=max((r for r in ratios if r['baseline']==protocol),key=lambda r:r['reported_time_over_pupsi_online'])
  assert point==actual
 report={'passed':True,'numerical_source':'Plotted deletion: EUROCRYPT 2026 Table 4; text-only insertion fallback: original BMSTZ24 Table 4','paper_url':'https://eprint.iacr.org/2026/438',
  'source_pdf':read('source-manifest.json')['papers']['LMR26'],'selected_baseline_rows':31,'selected_ratio_pairs':62,
  'plotted_baseline_rows':27,'plotted_ratio_pairs':54,'text_only_insertion_rows':4,'text_only_insertion_ratio_pairs':8,
  'historical_baseline_rows_preserved':35,'historical_ratio_pairs_preserved':62,
  'excluded_from_current_paper':{'source':'BMS24 original Table 4','baseline_rows':4,'reason':'Insertion sizes 256/1024 do not match the current small batches.'},
  'workload_roles':{'insertion':'PUPSI plot; original BMSTZ24 matched insertion values discussed only in text','mixed':'PUPSI self-evaluation only','deletion':'PUPSI versus LMR26 tree/cuckoo and BMSTZ24 values in LMR26 Table 4'},
  'best_observed_values_unchanged':True,
  'input_sha256':{n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in ('published-baselines.json','pupsi-cells.json','ratios.json')},
  'selected_sha256':{n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in ('paper-baselines.json','paper-ratios.json','paper-insertion-analysis.json')},
  'scope':'Selection and arithmetic verification of published records; no new benchmark or imputation.'}
 save('paper-selection.json',report)
 print(json.dumps({k:report[k] for k in ('passed','numerical_source','selected_baseline_rows','selected_ratio_pairs','best_observed_values_unchanged')},indent=2))

if __name__=='__main__':main()
