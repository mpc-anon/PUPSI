"""Verify the paper-facing index, figure inputs and optional local LaTeX sources."""
import argparse,json,hashlib,re,math
from pathlib import Path

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--paper',type=Path,help='Optional local manuscript source directory')
 parser.add_argument('--output',type=Path)
 args=parser.parse_args();repo=Path(__file__).resolve().parents[1]
 folder=repo/'examples/published-comparison-20261213'
 read=lambda p:json.loads(p.read_text(encoding='utf-8'))
 layout=read(folder/'paper-layout.json');title=layout['title']
 assert (repo/'README.md').read_text(encoding='utf-8').splitlines()[0]=='# '+title
 assert title in (repo/'docs/PAPER_ARTIFACT_MAP.md').read_text(encoding='utf-8')
 cells=read(folder/'pupsi-cells.json')['cells'];active=read(repo/'examples/active-cache-20261213/analysis.json')['cells']
 assert len(cells)==len(active)==54
 for c in cells:
  a=next(x for x in active if (x['N'],x['network'],x['kind'],x['u_per_party'])==(c['N'],c['network'],c['workload'],c['u_per_party']))
  assert c['online_seconds']==a['online_seconds_mean']
  assert c['online_sent_bytes']==a['online_sent_bytes_mean']
  assert math.isclose(c['online_comm_MiB']*2**20/1e6,c['online_sent_bytes']/1e6,rel_tol=1e-12)
 for n in layout['parameters']['N_per_party']:
  config=read(repo/f'examples/active-cache-20261213/N{n}/summary.json')['config']
  for key in ('delta','workers','rr22_threads','rr22_ssp','paillier_bits','bucket_expansion'):
   assert config[key]==layout['parameters'][key],key
 coverage=read(folder/'compact-figure-check.json')
 assert coverage['unique_pupsi_time_points']==coverage['time_point_occurrences_in_primary_figures']==54
 for name,digest in coverage['inputs_sha256'].items():
  assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest
 assert coverage['primary_figures']==[f['stem'] for f in layout['figures']]
 selection=read(folder/'paper-selection.json')
 assert selection['selected_baseline_rows']==27 and selection['selected_ratio_pairs']==54
 for name,digest in {**selection['input_sha256'],**selection['selected_sha256']}.items():
  assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest
 selected=read(folder/'paper-baselines.json')['rows'];ratios=read(folder/'paper-ratios.json')['rows']
 assert len(selected)==27 and len(ratios)==54
 assert all(b['source']=='LMR26-Table4' and b['workload']=='delete' for b in selected)
 assert selected==[b for b in read(folder/'published-baselines.json')['rows'] if b['source']=='LMR26-Table4']
 for r in ratios:
  b=next(b for b in selected if (b['protocol'],b['N'],b['u_per_party'])==(r['baseline'],r['N'],r['u_per_party']))
  c=next(c for c in cells if (c['N'],c['u_per_party'],c['workload'],c['network'])==(r['N'],r['u_per_party'],'delete',r['network']))
  assert math.isclose(r['reported_time_over_pupsi_online'],b[r['network']+'_seconds']/c['online_seconds'],rel_tol=1e-12)
  assert math.isclose(r['reported_comm_over_pupsi_online'],b['normalized_comm_MiB']/c['online_comm_MiB'],rel_tol=1e-12)
 best=read(folder/'best-observed.json')
 for b in ('LMR26-cuckoo','BMS24-reported-by-LMR26'):
  assert round(best['best_time_by_baseline'][b]['reported_time_over_pupsi_online'],2)==layout['best_time_factors'][b]
 assert round(best['best_BMS24_communication']['reported_comm_over_pupsi_online'],2)==21.34
 for f in layout['figures']:
  for ext in ('pdf','png','svg'):assert (folder/(f['stem']+'.'+ext)).is_file()
 paper_checks=None
 if args.paper:
  paper=args.paper.resolve()
  main=(paper/'main.tex').read_text(encoding='utf-8')
  evaluation=(paper/'evaluation.tex').read_text(encoding='utf-8')
  comparison=(paper/'comparison.tex').read_text(encoding='utf-8')
  tex=main+evaluation+comparison
  assert '\\title{'+title+'}' in main and 'pdftitle={'+title+'}' in main
  assert not re.search(r'\bonline\b',tex,re.I)
  assert not re.search(r'\breported (?:by|in) LMR26\b',tex)
  for name in ('pupsi-cells.json','published-baselines.json','ratios.json','best-observed.json','paper-baselines.json','paper-ratios.json','paper-selection.json'):
   assert read(paper/'comparison-data'/name)==read(folder/name),name
  assert read(paper/'data/initial-rr22.json')==read(repo/'examples/active-cache-20261213/initial-RR22.json')
  for f in layout['figures']:
   assert (paper/'figures'/(f['stem']+'.pdf')).read_bytes()==(folder/(f['stem']+'.pdf')).read_bytes()
   block=next(x for x in re.findall(r'\\begin\{figure\*?\}.*?\\end\{figure\*?\}',tex,re.S) if 'figures/'+f['stem']+'.pdf' in x)
   assert ('\\begin{figure*}' in block)==(f['columns']==2)
  table=(paper/'results_tables.tex').read_text(encoding='utf-8')
  assert '\\begin{table*}' not in table
  for d in read(paper/'data/initial-rr22.json'):
   row='$2^{'+str(d['N'].bit_length()-1)+'}$ & '+' & '.join(f'{v:.3f}' for v in (d['RR22_wrapper_seconds'],d['RR22_sent_bytes']/1e6,d['partial_cache_d0_seconds'],d['partial_cache_d0_sent_bytes']/1e6))
   assert row in table
  assert all(s in main for s in ('26.66','129.48','95.31'))
  assert 'after both owners have prepared the current batch and passed a mutual-ready barrier' in evaluation
  assert 'each with one arithmetic process' in evaluation and 'RR22 uses one thread' in evaluation
  feature=next(x for x in re.findall(r'\\begin\{table\*\}.*?\\end\{table\*\}',main,re.S) if r'\label{tab:features}' in x)
  assert 'Repetition' not in feature and feature.count('BMSTZ24~')==1
  assert all(row in feature for row in layout['related_work_table']['rows'])
  assert '192 per owner' in evaluation and 'not complete-cache provisioning or residency' in evaluation
  assert '1.11--2.18' not in tex and 'insertion benchmarks in Figure' not in comparison
  assert 'All numerical comparison data come from Table~4' in comparison
  paper_checks={'title_and_pdf_metadata':True,'data_snapshots':8,'figure_PDF_bytes':len(layout['figures']),'column_layout':True,'headline_values_and_phase_boundary':True,'single_numerical_baseline_source':True}
 report={'passed':True,'title':title,'measured_time_points_reconciled':54,'headline_time_factors':layout['best_time_factors'],
         'communication_reduction_percent':95.31,'parameters_checked_across_initial_sizes':3,
         'primary_figures':len(layout['figures']),'selected_baseline_rows':27,'selected_ratio_pairs':54,'local_paper_checks':paper_checks,
         'scope':'Artifact/source/data consistency; not a new performance run or cryptographic security proof.'}
 if args.output:
  args.output.parent.mkdir(parents=True,exist_ok=True)
  args.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(json.dumps(report,indent=2))

if __name__=='__main__':main()
