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
 assert selection['selected_baseline_rows']==31 and selection['selected_ratio_pairs']==62
 assert selection['plotted_baseline_rows']==27 and selection['plotted_ratio_pairs']==54
 assert selection['text_only_insertion_rows']==4 and selection['text_only_insertion_ratio_pairs']==8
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
 fallback=read(folder/'paper-insertion-analysis.json')
 assert len(fallback['baseline_rows'])==4 and len(fallback['ratio_rows'])==8
 for r in fallback['ratio_rows']:
  b=next(b for b in fallback['baseline_rows'] if (b['protocol'],b['N'],b['u_per_party'])==(r['baseline'],r['N'],r['u_per_party']))
  assert b in read(folder/'published-baselines.json')['rows']
  c=next(c for c in cells if (c['N'],c['u_per_party'],c['workload'],c['network'])==(r['N'],r['u_per_party'],'insert',r['network']))
  assert math.isclose(r['reported_time_over_pupsi_online'],b[r['network']+'_seconds']/c['online_seconds'],rel_tol=1e-12)
 bounds=[1/r['reported_time_over_pupsi_online'] for r in fallback['ratio_rows']]
 assert fallback['pupsi_time_over_baseline_range']==[min(bounds),max(bounds)]
 assert [round(min(bounds),2),round(max(bounds),2)]==[1.11,2.18]
 assert len(coverage['legend_checks'])==4
 assert all(x['position']=='below panels' and x['font_points']==7 and not x['overlaps_plot_or_labels'] for x in coverage['legend_checks'])
 assert all(coverage['figure_sizes_inches'][stem]==[3.35,3.35] for stem in ('paper-insertion-time','paper-mixed-time'))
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
  for name in ('pupsi-cells.json','published-baselines.json','ratios.json','best-observed.json','paper-baselines.json','paper-ratios.json','paper-selection.json','paper-insertion-analysis.json'):
   assert read(paper/'comparison-data'/name)==read(folder/name),name
  assert read(paper/'data/initial-rr22.json')==read(repo/'examples/active-cache-20261213/initial-RR22.json')
  for f in layout['figures']:
   assert (paper/'figures'/(f['stem']+'.pdf')).read_bytes()==(folder/(f['stem']+'.pdf')).read_bytes()
   block=next(x for x in re.findall(r'\\begin\{figure\*?\}.*?\\end\{figure\*?\}',tex,re.S) if 'figures/'+f['stem']+'.pdf' in x)
   assert ('\\begin{figure*}' in block)==(f['columns']==2)
  table=(paper/'results_tables.tex').read_text(encoding='utf-8')
  assert '\\begin{table*}' not in table
  for d in read(paper/'data/initial-rr22.json'):
   row='$2^{'+str(d['N'].bit_length()-1)+'}$ & '+' & '.join(f'{v:.3f}' for v in (d['RR22_wrapper_seconds'],d['RR22_sent_bytes']/1e6))
   assert row in table
  assert all(s in main for s in ('26.66','129.48','95.31'))
  assert '\\label{tab:complexity}' in main and '\\appendices' in main
  assert 'B_{\\rm PSI}' not in tex and 'M(\\delta)' not in tex
  assert 'after local batch preparation' in evaluation
  assert 'Each party uses one arithmetic process' in evaluation and 'RR22 uses one thread' in evaluation
  feature=next(x for x in re.findall(r'\\begin\{table\*?\}.*?\\end\{table\*?\}',main,re.S) if r'\label{tab:features}' in x)
  assert '\\begin{table*}' not in feature and '\\begin{tabularx}{\\columnwidth}' in feature
  assert 'Repetition' not in feature and feature.count('BMSTZ24~')==1
  assert all(row in feature for row in layout['related_work_table']['rows'])
  assert 'only the buckets queried by the workload are prepared' in evaluation and 'RR22 uses the complete input sets' in evaluation
  assert '1.11--2.18' in evaluation and 'insertion benchmarks in Figure' not in comparison
  assert 'BMSTZ24~\\cite{bmstz2024}' in comparison and 'LMR26~\\cite{lmr2026}' in comparison
  assert layout['publication_venues']=={'RR22':'CCS 2022','BMSTZ24':'ASIACRYPT 2024','LMR26':'EUROCRYPT 2026'}
  assert all(s in main for s in ('RR22 (CCS~2022)','BMSTZ24 (ASIACRYPT~2024)','LMR26 (EUROCRYPT~2026)'))
  notation=next(x for x in re.findall(r'\\begin\{table\*?\}.*?\\end\{table\*?\}',main,re.S) if r'\label{tab:notations}' in x)
  assert r'\raggedleft' not in notation and notation.count(r'\raggedright')==3
  assert r'\kappa' not in main
  referenced=set(re.findall(r'\\(?:ref|eqref)\{([^}]+)\}',tex))
  for equation in re.findall(r'\\begin\{equation\}.*?\\end\{equation\}',main,re.S):
   assert any(x in referenced for x in re.findall(r'\\label\{([^}]+)\}',equation))
  assert main.index('Let $N$ denote')<main.index(r'O(uN)')
  assert 'Total variation distance' in main or 'total variation distance' in main
  assert 'tab:complexity' in comparison and 'candidate' in evaluation
  paper_checks={'title_and_pdf_metadata':True,'data_snapshots':9,'figure_PDF_bytes':len(layout['figures']),'column_layout':True,'headline_values_and_phase_boundary':True,'deletion_source_and_text_only_insertion_fallback':True,'reviewer2_venues_notation_and_equation_numbering':True}
 report={'passed':True,'title':title,'measured_time_points_reconciled':54,'headline_time_factors':layout['best_time_factors'],
         'communication_reduction_percent':95.31,'parameters_checked_across_initial_sizes':3,
         'primary_figures':len(layout['figures']),'selected_baseline_rows':31,'selected_ratio_pairs':62,'plotted_deletion_ratio_pairs':54,'text_only_insertion_ratio_pairs':8,'local_paper_checks':paper_checks,
         'scope':'Artifact/source/data consistency; not a new performance run or cryptographic security proof.'}
 if args.output:
  args.output.parent.mkdir(parents=True,exist_ok=True)
  args.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(json.dumps(report,indent=2))

if __name__=='__main__':main()
