"""Plot only audited actual prepared-update samples (requires matplotlib/numpy)."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator,FixedFormatter,NullLocator,MaxNLocator
import numpy as np

STYLES=[('#0072B2','o','-',2**14),('#D55E00','s','--',2**16),('#009E73','^','-.',2**18)]
KINDS=['insert','delete','mixed']
KIND_NAMES=['Insertion','Deletion','Mixed update']


def style():
    plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','DejaVu Serif'],
        'font.size':7,'axes.labelsize':7,'xtick.labelsize':6.5,'ytick.labelsize':6.5,'legend.fontsize':6.5,
        'axes.linewidth':.55,'xtick.major.size':2.3,'ytick.major.size':2.3,
        'xtick.major.width':.5,'ytick.major.width':.5,'xtick.major.pad':1.5,'ytick.major.pad':1.5,
        'mathtext.fontset':'custom','mathtext.rm':'Times New Roman','mathtext.it':'Times New Roman:italic',
        'mathtext.bf':'Times New Roman:bold','mathtext.cal':'Times New Roman',
        'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none'})


def axis(ax,ylabel,title,peak):
    ax.set_xscale('log',base=2)
    ax.xaxis.set_major_locator(FixedLocator([16,32,64]))
    ax.xaxis.set_major_formatter(FixedFormatter([r'$2^4$',r'$2^5$',r'$2^6$']))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(2**3.92,2**6.08)
    ax.set_ylim(0,peak*1.08)
    ax.yaxis.set_major_locator(MaxNLocator(4))
    ax.set_xlabel('Changes per party, '+r'$u$',labelpad=1)
    ax.set_ylabel(ylabel,labelpad=2)
    ax.grid(True,ls='--',lw=.4,color='#c5c5c5',alpha=.8);ax.set_axisbelow(True)
    ax.text(.5,-.34,title,transform=ax.transAxes,ha='center',va='top',fontsize=7)


def line(ax,cells,color,marker,ls,mean_key,min_key=None,max_key=None):
    cells=sorted(cells,key=lambda c:c['u_per_party'])
    assert [c['u_per_party'] for c in cells]==[16,32,64]
    y=np.array([c[mean_key] for c in cells]);x=[16,32,64]
    if min_key:
        lo=np.array([c[min_key] for c in cells]);hi=np.array([c[max_key] for c in cells])
        ax.errorbar(x,y,yerr=[y-lo,hi-y],color=color,marker=marker,ls=ls,lw=.8,ms=3.2,
            mfc='white',mew=.7,elinewidth=.5,capsize=1.3,capthick=.5)
    else:ax.plot(x,y,color=color,marker=marker,ls=ls,lw=.8,ms=3.2,mfc='white',mew=.7)


def save(fig,out,stem):
    fig.canvas.draw();renderer=fig.canvas.get_renderer()
    for ax in fig.axes:
        for t in ax.texts:assert t.get_window_extent(renderer).y0>=0
    for ext in ('png','pdf','svg'):fig.savefig(out/f'{stem}.{ext}',dpi=600,facecolor='white')
    fig.savefig(out/f'{stem}_preview.png',dpi=240,facecolor='white');plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--analysis',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    data=json.loads(a.analysis.read_text(encoding='utf-8-sig'))
    assert data['complete'] and data['offline_update_preparation']
    cells=data['measured_updates'];assert len(cells)==54
    assert {c['N_per_party'] for c in cells}=={2**14,2**16,2**18}
    a.output.mkdir(parents=True,exist_ok=True);style()
    handles=[Line2D([],[],color=color,marker=marker,ls=ls,lw=.8,ms=3.2,mfc='white',mew=.7,
                   label=rf'$N=2^{{{int(np.log2(n))}}}$') for color,marker,ls,n in STYLES]
    fig,axes=plt.subplots(2,3,figsize=(183/25.4,98/25.4))
    fig.subplots_adjust(left=.075,right=.985,bottom=.14,top=.88,wspace=.30,hspace=.56)
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.53,.995),ncol=3,frameon=False,
               handlelength=1.7,handletextpad=.4,columnspacing=1.7)
    for row,network in enumerate(('LAN','WAN200')):
        for col,(kind,name) in enumerate(zip(KINDS,KIND_NAMES)):
            selected=[c for c in cells if c['network']==network and c['kind']==kind]
            axis(axes[row,col],'Online update time (s)',f'({"abcdef"[3*row+col]}) {name}: '+('LAN' if row==0 else 'WAN'),
                 max(c['max_online_seconds'] for c in selected))
            for color,marker,ls,n in STYLES:
                line(axes[row,col],[c for c in selected if c['N_per_party']==n],color,marker,ls,
                     'mean_online_seconds','min_online_seconds','max_online_seconds')
    save(fig,a.output,'fig_prepared_online_updates')
    for prep in (True,False):
        fig,axes=plt.subplots(1,3,figsize=(183/25.4,57/25.4))
        fig.subplots_adjust(left=.075,right=.985,bottom=.28,top=.83,wspace=.30)
        fig.legend(handles=handles if prep else [handles[1]],loc='upper center',bbox_to_anchor=(.53,.99),
                   ncol=3 if prep else 1,frameon=False,handlelength=1.7,columnspacing=1.7)
        for col,(kind,name) in enumerate(zip(KINDS,KIND_NAMES)):
            selected=[c for c in cells if c['network']=='LAN' and c['kind']==kind]
            if prep:
                axis(axes[col],'Local preparation time (s)',f'({"abc"[col]}) {name}',max(c['max_local_preparation_seconds'] for c in selected))
                for color,marker,ls,n in STYLES:
                    line(axes[col],[c for c in selected if c['N_per_party']==n],color,marker,ls,
                         'mean_local_preparation_seconds','min_local_preparation_seconds','max_local_preparation_seconds')
            else:
                central=[c for c in selected if c['N_per_party']==2**16]
                axis(axes[col],'Online communication (MB)',f'({"abc"[col]}) {name}',max(c['mean_online_MB'] for c in central))
                line(axes[col],central,*STYLES[1][:3],'mean_online_MB')
        save(fig,a.output,'fig_update_local_preparation' if prep else 'fig_update_online_communication')
    (a.output/'CAPTIONS.md').write_text('''# Figure definitions

Online time is measured AFTER both owners finish their local update preparation,
including the receiver insertion snapshot and pre-serialized encrypted coefficients.
It includes cache publication/installation, new-cache-dependent evaluation,
decryption, matching/OT, result maintenance and synchronization. Readiness control
and full-round/preparation costs are separately retained. No CPU-only claim.

The six online-time panels separate insertion, deletion and mixed updates, under
LAN and WAN. Every curve fixes one actual initial N per party. u=16/32/64 is total
changes PER PARTY; mixed deletes u/2 and inserts u/2. Points are three-target means;
whiskers are the observed min/max within the same session, not confidence intervals.
Horizontal axes use base-2 logarithmic spacing for the observed u=16,32,64.
Each target has a real inverse. No OT/randomness rollback or artificial coordinate
offsets. Axis ranges are individually fitted to each panel; all begin at zero.

The local-preparation figure uses actual LAN-phase local measurements. This is
owner-local elapsed before readiness, reported as the per-round maximum across
owners and averaged over three targets. Work is not assumed free or omitted.

The communication figure deliberately shows ONE recorded configuration,
N=2^16 under LAN, to avoid overlapping nearly identical byte curves. It is actual
bidirectional online application traffic, MB=10^6 bytes, excluding TCP/IP overhead.
All other sizes/profiles remain in JSON/CSV. No extrapolated point is inserted.

One real partition, one arithmetic process per owner, owners concurrent. RR22 is
one thread during initial O0 only. Initial state/caches are established once per
N and reused through continuously advancing LAN/WAN update phases. Dataset pools
are committed before a routing seed and deterministically selected to control
distinct affected buckets across sizes; this is not unbiased random routing.
Legacy Paillier1024. Source/build hashes and full timing definitions accompany
the dataset. Three actual initial sizes and three actual update sizes, no global
sixteen-partition projection. Full raw oracle checks cover all 327 states.
''',encoding='utf-8')
    (a.output/'manifest.json').write_text(json.dumps({
        'analysis_sha256':hashlib.sha256(a.analysis.read_bytes()).hexdigest(),
        'canonical_analysis_json_sha256':hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest(),
        'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in a.output.glob('fig_*')}
    },indent=2)+'\n',encoding='utf-8')
    print('Saved actual prepared-online, local-preparation and communication figures.')


if __name__=='__main__':main()
