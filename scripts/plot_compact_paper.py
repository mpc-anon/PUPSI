"""Complementary manuscript figures; raw data and earlier layouts remain available."""
import argparse,json,hashlib
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator,ScalarFormatter,NullLocator,MaxNLocator

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--dataset',type=Path,default=Path(__file__).resolve().parents[1]/'examples/published-comparison-20261213')
 parser.add_argument('--output',type=Path)
 args=parser.parse_args();root=args.dataset.resolve()
 output=(args.output or root).resolve();output.mkdir(parents=True,exist_ok=True)
 cells=json.loads((root/'pupsi-cells.json').read_text(encoding='utf-8'))['cells']
 baseline=json.loads((root/'published-baselines.json').read_text(encoding='utf-8'))['rows']
 ns=[2**18,2**20,2**22];us=[16,32,64]
 colors=['#0072B2','#D55E00','#009E73'];markers=['o','s','^']
 def own(n,net,kind,u):return next(c for c in cells if (c['N'],c['network'],c['workload'],c['u_per_party'])==(n,net,kind,u))
 def prior(p,n,u,kind='delete'):return next(c for c in baseline if (c['protocol'],c['N'],c['u_per_party'],c['workload'])==(p,n,u,kind))
 plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman'],'mathtext.fontset':'stix',
 'font.size':8,'axes.labelsize':8,'legend.fontsize':7.5,'axes.linewidth':.65,'lines.linewidth':1.05,
 'pdf.fonttype':42,'ps.fonttype':42,'savefig.dpi':600})
 def style(ax):
  ax.set_xscale('log',base=2);ax.xaxis.set_major_locator(FixedLocator(us))
  ax.xaxis.set_major_formatter(ScalarFormatter());ax.xaxis.set_minor_locator(NullLocator())
  ax.set_xlim(14.4,71);ax.set_xlabel(r'Changes per party, $u$')
  ax.grid(True,which='major',color='#d0d0d0',linestyle=':',linewidth=.5)
  ax.tick_params(direction='in',length=2.5,width=.6,labelsize=7.5)
 def save(fig,name):
  for ext in ('pdf','png','svg'):
   target=output/f'{name}.{ext}';fig.savefig(target)
   if ext=='svg':target.write_text('\n'.join(s.rstrip() for s in target.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8',newline='\n')
  plt.close(fig)
 coverage=[]
 for kind,stem,height in (('insert','paper-insertion-time',3.85),('mixed','paper-mixed-time',3.35)):
  fig,axs=plt.subplots(2,1,figsize=(3.35,height))
  fig.subplots_adjust(left=.17,right=.985,bottom=.105,top=.765 if kind=='insert' else .83,hspace=.61)
  for r,net in enumerate(('LAN','WAN200')):
   ax=axs[r]
   for n,color,marker in zip(ns,colors,markers):
    ys=[own(n,net,kind,u)['online_seconds'] for u in us]
    coverage.extend([(n,net,kind,u) for u in us])
    label=rf'PUPSI, $N=2^{{{n.bit_length()-1}}}$' if kind=='insert' else rf'$N=2^{{{n.bit_length()-1}}}$'
    ax.plot(us,ys,color=color,marker=marker,markersize=3.5,label=label)
   if kind=='insert':
    for n,color,marker in zip(ns[1:],colors[1:],markers[1:]):
     ax.plot([16,64],[prior('BMS24-addition',n,u,'insert')[net+'_seconds'] for u in (16,64)],
       color=color,marker=marker,markersize=4.0,markerfacecolor='white',markeredgewidth=.9,
       linestyle='None',label=rf'BMSTZ24, $N=2^{{{n.bit_length()-1}}}$')
   style(ax);ax.set_ylim(bottom=0);ax.margins(y=.10);ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
   ax.set_title(('(a) LAN' if r==0 else '(b) WAN'),fontsize=8,pad=4)
   ax.set_ylabel('Update time (s)')
  handles,labels=axs[0].get_legend_handles_labels()
  fig.legend(handles,labels,loc='upper center',ncol=2 if kind=='insert' else 3,frameon=False,
    fontsize=7 if kind=='insert' else 7.5,bbox_to_anchor=(.55,.995),columnspacing=.95,handlelength=1.2,handletextpad=.45)
  save(fig,stem)

 protocols=['BMS24-reported-by-LMR26','LMR26-tree','LMR26-cuckoo']
 styles=[('PUPSI','PUPSI','#0072B2','o'),(protocols[0],'BMSTZ24','#D55E00','s'),(protocols[1],'LMR26 tree','#009E73','^'),(protocols[2],'LMR26 cuckoo','#A64D79','D')]
 fig,axs=plt.subplots(2,3,figsize=(7.05,3.65))
 fig.subplots_adjust(left=.075,right=.99,bottom=.12,top=.81,wspace=.23,hspace=.67)
 for r,net in enumerate(('LAN','WAN200')):
  for col,n in enumerate(ns):
   ax=axs[r,col]
   for p,label,color,marker in styles:
    if p=='PUPSI':
     ys=[own(n,net,'delete',u)['online_seconds'] for u in us]
    else:
     ys=[prior(p,n,u)[net+'_seconds'] for u in us]
    ax.plot(us,ys,label=label,color=color,marker=marker,markersize=3.1)
   style(ax);ax.set_yscale('log');ax.set_ylim(.7,650)
   title='LAN' if r==0 else 'WAN'
   ax.set_title(rf'({chr(97+r*3+col)}) {title}, $N=2^{{{n.bit_length()-1}}}$',fontsize=8,pad=4)
   if col==0:ax.set_ylabel('Update time (s)')
   coverage.extend([(n,net,'delete',u) for u in us])
 handles,labels=axs[0,0].get_legend_handles_labels()
 fig.legend(handles,labels,loc='upper center',ncol=2,frameon=False,bbox_to_anchor=(.53,1.005),columnspacing=2.5)
 save(fig,'paper-deletion-time')
 fig,ax=plt.subplots(figsize=(3.35,2.55))
 fig.subplots_adjust(left=.18,right=.98,bottom=.19,top=.79)
 for p,label,color,marker in styles:
  if p=='PUPSI':
   values=[[own(n,net,'delete',u)['online_sent_bytes']/1e6 for n in ns for net in ('LAN','WAN200')] for u in us]
   ys=[own(2**22,'LAN','delete',u)['online_sent_bytes']/1e6 for u in us]
  else:
   values=[[prior(p,n,u)['normalized_comm_MiB']*2**20/1e6 for n in ns] for u in us]
   ys=[prior(p,2**22,u)['normalized_comm_MiB']*2**20/1e6 for u in us]
  ax.fill_between(us,[min(v) for v in values],[max(v) for v in values],color=color,alpha=.15,linewidth=0)
  ax.plot(us,ys,label=label,color=color,marker=marker,markersize=3.3)
 style(ax);ax.set_yscale('log');ax.set_ylim(.08,350);ax.set_ylabel('Communication (MB)')
 handles,labels=ax.get_legend_handles_labels()
 fig.legend(handles,labels,loc='upper center',ncol=2,frameon=False,bbox_to_anchor=(.55,1.015),columnspacing=1.2,handlelength=1.3)
 save(fig,'paper-deletion-communication')
 assert len(coverage)==54 and len(set(coverage))==54
 report={'passed':True,'unique_pupsi_time_points':54,'time_point_occurrences_in_primary_figures':54,
         'insertion_and_mixed_time_points':36,'insertion_time_points':18,'mixed_time_points':18,'deletion_time_points':18,
         'communication_unit':'MB = 10^6 bytes; baseline MiB converted before plotting',
         'primary_figures':['paper-insertion-time','paper-mixed-time','paper-deletion-time','paper-deletion-communication'],
         'communication_markers':'N=2^22 LAN; envelopes span all initial sizes and both PUPSI links; not confidence intervals',
         'insertion_legend':'Actual colored and shaped series handles; filled connected PUPSI, hollow unconnected BMSTZ24 at 16/64 only',
         'presentation':'Four complementary figures; insertion and mixed time plots fit one column, deletion time spans two, communication fits one; no full-update or preparation-time curve; earlier layouts preserved',
         'inputs_sha256':{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ('pupsi-cells.json','published-baselines.json')}}
 (root/'compact-figure-check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(json.dumps(report,indent=2))

if __name__=='__main__':main()
