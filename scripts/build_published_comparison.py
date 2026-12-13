"""Rebuild attributed cross-report figures and ratios; no protocol execution."""
import argparse,csv,json,math,hashlib
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator,ScalarFormatter,NullLocator

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--dataset',type=Path,default=Path(__file__).resolve().parents[1]/'examples/published-comparison-20261213')
 args=parser.parse_args(); root=args.dataset.resolve()
 load=lambda name:json.loads((root/name).read_text(encoding='utf-8'))
 baselines=load('published-baselines.json')['rows'];cells=load('pupsi-cells.json')['cells']
 assert len(baselines)==35 and len(cells)==54
 assert len({(c['N'],c['network'],c['workload'],c['u_per_party']) for c in cells})==54
 protocols=['BMS24-reported-by-LMR26','LMR26-tree','LMR26-cuckoo']
 ns=[2**18,2**20,2**22];us=[16,32,64]
 def own(n,net,kind,u):return next(c for c in cells if (c['N'],c['network'],c['workload'],c['u_per_party'])==(n,net,kind,u))
 def prior(p,n,u,kind='delete'):return next(c for c in baselines if (c['protocol'],c['N'],c['u_per_party'],c['workload'])==(p,n,u,kind))
 ratios=[]
 for b in baselines:
  for net in ('LAN','WAN200'):
   matches=[c for c in cells if (c['N'],c['network'],c['workload'],c['u_per_party'])==(b['N'],net,b['workload'],b['u_per_party'])]
   if not matches:continue
   c=matches[0]; t=b[net+'_seconds'];mb=b['normalized_comm_MiB']
   ratios.append(dict(N=c['N'],u_per_party=c['u_per_party'],network=net,workload=c['workload'],baseline=b['protocol'],baseline_seconds=t,
    pupsi_online_seconds=c['online_seconds'],pupsi_recorded_round_seconds=c['recorded_round_seconds'],
    reported_time_over_pupsi_online=t/c['online_seconds'],reported_time_over_pupsi_recorded_round=t/c['recorded_round_seconds'],
    baseline_comm_MiB=mb,pupsi_online_comm_MiB=c['online_comm_MiB'],
    reported_comm_over_pupsi_online=(mb/c['online_comm_MiB'] if mb is not None else None),
    timing_comparison='Descriptive cross-report ratio; CPU/security/measurement populations differ'))
 assert len(ratios)==62
 assert all(c['recorded_round_seconds']>=c['online_seconds'] for c in cells)
 deletion_pairs=[r for r in ratios if r['workload']=='delete']
 peaks={p:max((r for r in deletion_pairs if r['baseline']==p),key=lambda r:r['reported_time_over_pupsi_online']) for p in protocols}
 best={'scope':'Best observed ratios over the shared recorded configurations, not global optima or matched-condition causal speedups.',
       'time_ratio_definition':'Published baseline epoch time / measured PUPSI prepared-online time',
       'best_time_by_baseline':peaks,
       'best_BMS24_communication':max((r for r in deletion_pairs if r['baseline']==protocols[0]),key=lambda r:r['reported_comm_over_pupsi_online'])}
 assert peaks['LMR26-cuckoo']['N']==2**22 and peaks['LMR26-cuckoo']['u_per_party']==16 and peaks['LMR26-cuckoo']['network']=='WAN200'
 (root/'best-observed.json').write_text(json.dumps(best,indent=2)+'\n',encoding='utf-8',newline='\n')
 (root/'ratios.json').write_text(json.dumps({'definition':'baseline published value divided by PUPSI measured value; >1 means PUPSI lower for that metric. Not a matched-condition causal speedup.','rows':ratios},indent=2)+'\n',encoding='utf-8',newline='\n')
 for name,rows in [('published-baselines.csv',baselines),('pupsi-cells.csv',cells),('ratios.csv',ratios)]:
  with (root/name).open('w',encoding='utf-8',newline='') as f:
   writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman'],'mathtext.fontset':'stix',
  'font.size':8,'axes.labelsize':8,'legend.fontsize':7.5,'axes.linewidth':.65,
  'lines.linewidth':1.05,'pdf.fonttype':42,'ps.fonttype':42,'savefig.dpi':600})
 styles=[('PUPSI-online','PUPSI: prepared online','#0072B2','o','-'),
         (protocols[0],'BMS24 (reported in LMR26)','#D55E00','s','-'),
         (protocols[1],'LMR26 tree','#009E73','^','-'),
         (protocols[2],'LMR26 cuckoo','#A64D79','D','-')]
 def axes_style(ax):
  ax.set_xscale('log',base=2);ax.set_yscale('log')
  ax.xaxis.set_major_locator(FixedLocator(us));ax.xaxis.set_major_formatter(ScalarFormatter());ax.xaxis.set_minor_locator(NullLocator())
  ax.set_xlim(14.4,71);ax.set_xlabel(r'Changes per party, $u$')
  ax.grid(True,which='major',color='#d0d0d0',linestyle=':',linewidth=.5);ax.tick_params(direction='in',length=2.5,width=.6)
 def save(fig,name):
  for ext in ('png','pdf','svg'):
   target=root/f'{name}.{ext}'
   fig.savefig(target)
   if ext=='svg':
    target.write_text('\n'.join(line.rstrip() for line in target.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8',newline='\n')
  plt.close(fig)
 fig,axs=plt.subplots(2,3,figsize=(7.05,3.95))
 fig.subplots_adjust(left=.075,right=.99,bottom=.11,top=.83,wspace=.22,hspace=.63)
 for row,net in enumerate(('LAN','WAN200')):
  for col,n in enumerate(ns):
   ax=axs[row,col]
   for p,label,color,marker,ls in styles:
    if p.startswith('PUPSI'):
     key='online_seconds' if p=='PUPSI-online' else 'recorded_round_seconds'
     ys=[own(n,net,'delete',u)[key] for u in us]
    else:ys=[prior(p,n,u)[net+'_seconds'] for u in us]
    ax.plot(us,ys,label=label,color=color,marker=marker,linestyle=ls,markersize=3.2)
   axes_style(ax);ax.set_ylim(.7,650)
   ax.set_title(rf'({chr(97+row*3+col)}) '+('LAN' if net=='LAN' else 'WAN')+rf', $N=2^{{{n.bit_length()-1}}}$',fontsize=8,pad=4)
   if col==0:ax.set_ylabel('Update time (s)')
 handles,labels=axs[0,0].get_legend_handles_labels()
 fig.legend(handles,labels,loc='upper center',ncol=2,frameon=False,bbox_to_anchor=(.53,1.005),columnspacing=2,handlelength=1.8)
 save(fig,'deletion-time-comparison')
 fig,axs=plt.subplots(1,3,figsize=(7.05,2.2))
 fig.subplots_adjust(left=.075,right=.99,bottom=.22,top=.75,wspace=.22)
 for col,n in enumerate(ns):
  ax=axs[col]
  for p,label,color,marker,ls in styles:
   if p=='PUPSI-round':continue
   ys=[own(n,'LAN','delete',u)['online_comm_MiB'] for u in us] if p=='PUPSI-online' else [prior(p,n,u)['normalized_comm_MiB'] for u in us]
   ax.plot(us,ys,label=label,color=color,marker=marker,linestyle=ls,markersize=3.2)
  axes_style(ax);ax.set_ylim(.07,350);ax.set_title(rf'({chr(97+col)}) $N=2^{{{n.bit_length()-1}}}$',fontsize=8,pad=4)
  if col==0:ax.set_ylabel('Communication (MiB)')
 handles,labels=axs[0].get_legend_handles_labels()
 fig.legend(handles,labels,loc='upper center',ncol=2,frameon=False,bbox_to_anchor=(.53,1.015),columnspacing=2)
 save(fig,'deletion-communication-comparison')
 rows=[]
 for n in (2**20,2**22):
  for u in (16,64):
   b=prior('BMS24-addition',n,u,'insert');a=own(n,'LAN','insert',u);w=own(n,'WAN200','insert',u)
   rows.append(rf'$2^{{{n.bit_length()-1}}}$ & {u} & {b["LAN_seconds"]:.3f} & {a["online_seconds"]:.3f} & {b["WAN200_seconds"]:.3f} & {w["online_seconds"]:.3f}'+r'\\')
 table=r'''\begin{table*}[!t]
\centering\small
\caption{Insertion observations at shared published configurations (seconds)}
\label{tab:published-insertion}
\setlength{\tabcolsep}{7pt}
\begin{tabular}{@{}ccrrrr@{}}\toprule
$N$ & $u$ & BMS24 LAN & PUPSI online LAN & BMS24 WAN & PUPSI online WAN\\\midrule
'''+ '\n'.join(rows)+r'''
\bottomrule\end{tabular}
\par\smallskip\parbox{\textwidth}{\footnotesize BMS24 values are from its original Table 4; PUPSI values are individual active-cache measurements after preparation. WAN is 200 Mbit/s. Hardware and security profiles differ. LMR26's addition table begins at $u=256$, so no small-batch LMR26 addition value is inferred.}
\end{table*}
'''
 (root/'insertion-comparison.tex').write_text(table,encoding='utf-8',newline='\n')
 evidence={'passed':True,'published_rows':len(baselines),'pupsi_cells':len(cells),'matched_configuration_ratios':len(ratios),
           'comparison_type':'Published implementation measurements versus existing local measurements; no new baseline execution',
           'data_sha256':{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ('published-baselines.json','pupsi-cells.json','source-manifest.json')}}
 (root/'validation.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(json.dumps(evidence,indent=2))

if __name__=='__main__':main()
