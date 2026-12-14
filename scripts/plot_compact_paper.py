"""Complementary manuscript figures; raw data and earlier layouts remain available."""
import argparse,json,hashlib
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator,ScalarFormatter,NullLocator,MaxNLocator

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--dataset',type=Path,default=Path(__file__).resolve().parents[1]/'examples/published-comparison-20261213')
 parser.add_argument('--output',type=Path)
 args=parser.parse_args();root=args.dataset.resolve()
 output=(args.output or root).resolve();output.mkdir(parents=True,exist_ok=True)
 cells=json.loads((root/'pupsi-cells.json').read_text(encoding='utf-8'))['cells']
 baseline=json.loads((root/'paper-baselines.json').read_text(encoding='utf-8'))['rows']
 assert len(baseline)==27 and all(b['source']=='LMR26-Table4' for b in baseline)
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
 legend_checks=[]
 def below_legend(fig,axes,ncol,figure_name):
  """One shared legend below the panels, clear of all axes and labels."""
  handles,labels=axes[0].get_legend_handles_labels()
  legend=fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.53,.005),
    ncol=ncol,fontsize=7.0,frameon=False,handlelength=1.5,handletextpad=.45,
    columnspacing=1.1,borderaxespad=0,labelspacing=.35)
  for _ in range(3):
   fig.canvas.draw();renderer=fig.canvas.get_renderer()
   box=legend.get_window_extent(renderer);plot_bottom=min(ax.get_tightbbox(renderer).y0 for ax in axes)
   if plot_bottom-box.y1>=4:break
   fig.subplots_adjust(bottom=fig.subplotpars.bottom+(4.5-(plot_bottom-box.y1))/fig.bbox.height)
  fig.canvas.draw();renderer=fig.canvas.get_renderer()
  box=legend.get_window_extent(renderer);plot_bottom=min(ax.get_tightbbox(renderer).y0 for ax in axes)
  assert box.y1+2<plot_bottom, 'Legend overlaps axes or labels: '+figure_name
  assert 0<=box.x0 and box.x1<=fig.bbox.x1 and 0<=box.y0
  legend_checks.append({'figure':figure_name,'position':'below panels','rows':(len(labels)+ncol-1)//ncol,
    'overlaps_plot_or_labels':False,'font_points':7.0})
 coverage=[]
 for kind,stem,height in (('insert','paper-insertion-time',3.35),('mixed','paper-mixed-time',3.35)):
  fig,axs=plt.subplots(2,1,figsize=(3.35,height))
  fig.subplots_adjust(left=.17,right=.985,bottom=.17,top=.94,hspace=.66)
  for r,net in enumerate(('LAN','WAN200')):
   ax=axs[r]
   for n,color,marker in zip(ns,colors,markers):
    ys=[own(n,net,kind,u)['online_seconds'] for u in us]
    coverage.extend([(n,net,kind,u) for u in us])
    label=rf'$N=2^{{{n.bit_length()-1}}}$'
    ax.plot(us,ys,color=color,marker=marker,markersize=3.5,label=label)
   style(ax);ax.set_ylim(0,max(max(line.get_ydata()) for line in ax.lines)*1.08);ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
   ax.set_title(('(a) LAN' if r==0 else '(b) WAN'),fontsize=8,pad=4)
   ax.set_ylabel('Update time (s)')
  below_legend(fig,list(axs),3,stem)
  save(fig,stem)

 protocols=['BMS24-reported-by-LMR26','LMR26-tree','LMR26-cuckoo']
 styles=[('PUPSI','PUPSI','#0072B2','o'),(protocols[0],'BMSTZ24','#D55E00','s'),(protocols[1],'LMR26 tree','#009E73','^'),(protocols[2],'LMR26 cuckoo','#A64D79','D')]
 fig,axs=plt.subplots(2,3,figsize=(7.05,3.65))
 fig.subplots_adjust(left=.075,right=.99,bottom=.16,top=.94,wspace=.23,hspace=.67)
 for r,net in enumerate(('LAN','WAN200')):
  for col,n in enumerate(ns):
   ax=axs[r,col]
   for p,label,color,marker in styles:
    if p=='PUPSI':
     ys=[own(n,net,'delete',u)['online_seconds'] for u in us]
    else:
     ys=[prior(p,n,u)[net+'_seconds'] for u in us]
    ax.plot(us,ys,label=label,color=color,marker=marker,markersize=3.1,
      linestyle='-' if p=='PUPSI' else '--',markerfacecolor=color if p=='PUPSI' else 'white')
   style(ax);ax.set_yscale('log');ax.set_ylim(.7,650)
   title='LAN' if r==0 else 'WAN'
   ax.set_title(rf'({chr(97+r*3+col)}) {title}, $N=2^{{{n.bit_length()-1}}}$',fontsize=8,pad=4)
   if col==0:ax.set_ylabel('Update time (s)')
   coverage.extend([(n,net,'delete',u) for u in us])
 below_legend(fig,list(axs.flat),4,'paper-deletion-time')
 save(fig,'paper-deletion-time')
 fig,ax=plt.subplots(figsize=(3.35,2.65))
 fig.subplots_adjust(left=.17,right=.985,bottom=.22,top=.96)
 for p,label,color,marker in styles:
  if p=='PUPSI':
   values=[[own(n,net,'delete',u)['online_sent_bytes']/1e6 for n in ns for net in ('LAN','WAN200')] for u in us]
   ys=[own(2**22,'LAN','delete',u)['online_sent_bytes']/1e6 for u in us]
  else:
   values=[[prior(p,n,u)['normalized_comm_MiB']*2**20/1e6 for n in ns] for u in us]
   ys=[prior(p,2**22,u)['normalized_comm_MiB']*2**20/1e6 for u in us]
  ax.fill_between(us,[min(v) for v in values],[max(v) for v in values],color=color,alpha=.15,linewidth=0)
  ax.plot(us,ys,label=label,color=color,marker=marker,markersize=3.3,
    linestyle='-' if p=='PUPSI' else '--',markerfacecolor=color if p=='PUPSI' else 'white')
 style(ax);ax.set_yscale('log');ax.set_ylim(.08,350);ax.set_ylabel('Communication (MB)')
 below_legend(fig,[ax],2,'paper-deletion-communication')
 save(fig,'paper-deletion-communication')
 assert len(coverage)==54 and len(set(coverage))==54
 report={'passed':True,'unique_pupsi_time_points':54,'time_point_occurrences_in_primary_figures':54,
         'insertion_and_mixed_time_points':36,'insertion_time_points':18,'mixed_time_points':18,'deletion_time_points':18,
         'communication_unit':'MB = 10^6 bytes; baseline MiB converted before plotting',
         'primary_figures':['paper-insertion-time','paper-mixed-time','paper-deletion-time','paper-deletion-communication'],
         'communication_markers':'N=2^22 LAN; envelopes span all initial sizes and both PUPSI links; not confidence intervals',
         'insertion_legend':'PUPSI self-evaluation only; colors and shapes identify initial size; no insertion baseline at unmatched batch sizes',
         'baseline_style':'Dashed lines and hollow markers; PUPSI solid lines and filled markers',
         'numerical_baseline_source':'Plotted deletion: LMR26 Table 4; matched BMSTZ24 insertion values discussed only in text',
         'legend_checks':legend_checks,
         'figure_sizes_inches':{'paper-insertion-time':[3.35,3.35],'paper-mixed-time':[3.35,3.35],'paper-deletion-communication':[3.35,2.65],'paper-deletion-time':[7.05,3.65]},
         'presentation':'Four complementary figures; insertion and mixed time plots fit one column, deletion time spans two, communication fits one; no full-update or preparation-time curve; earlier layouts preserved',
         'inputs_sha256':{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ('pupsi-cells.json','paper-baselines.json')}}
 (root/'compact-figure-check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(json.dumps(report,indent=2))

if __name__=='__main__':main()
