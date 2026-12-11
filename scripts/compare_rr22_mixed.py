"""Small real RR22 + full cache + same-bucket one-round mixed updates."""
import argparse
import hashlib
import json
import math
import secrets
import subprocess
from pathlib import Path

import pupsi
from pupsi.crypto import bucket
from pupsi.experiment import execute
from pupsi.network import PROFILES, probe
from compare_same_buckets import identifier


def validate_workload(base_size,update_sizes,repetitions):
    if base_size<128 or base_size%2:
        raise ValueError('The smaller initial size must be even and at least 128')
    if repetitions<1 or not update_sizes or len(set(update_sizes))!=len(update_sizes):
        raise ValueError('Use positive repetitions and distinct update sizes')
    if any(u<4 or u%4 or u//2>base_size for u in update_sizes):
        raise ValueError('Each total must be a positive multiple of four with u/2 <= smaller initial size')


def workload(n,base_size=128,update_sizes=(4,8,16,32,64),repetitions=3):
    validate_workload(base_size,update_sizes,repetitions)
    histories=[]
    for role in ('S','R'):
        initial=[identifier(f'base-shared-{j}') for j in range(base_size//2)]
        initial += [identifier(f'base-{role}-{j}') for j in range(base_size//2)]
        if n>base_size:initial += [identifier(f'extra-{role}-{j}') for j in range(n-base_size)]
        updates=[];labels=[]
        for rep in range(repetitions):
            for u in update_sizes:
                half=u//2
                minus=sorted(initial[:base_size])[:half]
                plus=[identifier(f'mixed-{u}-shared-{j}') for j in range(half//2)]
                plus += [identifier(f'mixed-{u}-{role}-{j}') for j in range(half//2)]
                updates += [{'minus':minus,'plus':plus},{'minus':plus,'plus':minus}]
                labels += [{'rep':rep,'kind':'mixed','u':u,'minus_per_party':half,
                            'plus_per_party':half,'purpose':'measured'},
                           {'rep':rep,'kind':'mixed','u':u,'minus_per_party':half,
                            'plus_per_party':half,'purpose':'restore-baseline'}]
        histories.append({'initial':initial,'updates':updates})
    return histories,labels


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--offline-initialization',action='store_true');p.add_argument('--sizes',type=int,nargs=2,default=[128,264]);p.add_argument('--update-sizes',type=int,nargs='+',default=[4,8,16,32,64]);p.add_argument('--repetitions',type=int,default=3);p.add_argument('--timeout',type=int,default=1800);p.add_argument('--rr22-update-baseline',action='store_true');a=p.parse_args()
    validate_workload(a.sizes[0],a.update_sizes,a.repetitions)
    root=Path(a.output);root.mkdir(parents=True,exist_ok=False)
    assert 128<=a.sizes[0]<a.sizes[1] and a.sizes[0]%2==0
    workloads={};commitments={}
    for n in a.sizes:
        histories,labels=workload(n,a.sizes[0],a.update_sizes,a.repetitions);workloads[n]=histories
        for role,h in zip(('S','R'),histories):
            path=root/f'committed-N{n}-{role}.json';path.write_text(json.dumps(h,indent=2))
            commitments[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    assert all(workloads[a.sizes[0]][i]['updates']==workloads[a.sizes[1]][i]['updates'] for i in (0,1))
    seed=secrets.token_hex(32)
    binary=Path('/opt/rr22-visa-build/pupsi_rr22')
    c=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
           preset_initial_state=False,initial_psi='rr22',rr22_binary=str(binary),
           rr22_ssp=40,rr22_threads=4,nmax=520,delta=100,m=41,bucket_expansion=8,
           days=2*len(a.update_sizes)*a.repetitions,workers=4,cloud_workers=4,encrypt_chunk=16,evaluate_chunk=16,
           inline_decrypt_limit=1,resident_keys=True,precompute_updates=True,
           pipeline_updates=True,randomizer_cache_buckets=0,hash_seed=seed,
           network='LAN',backend='real-RR22-full-cache-controlled-mixed')
    if a.offline_initialization:c.update(initial_cache_offline=True,parallel_initial_buckets=True,workers=16)
    c.update(nmax=max(520,max(a.sizes)));c['m']=8*c['nmax']//100
    plan={'scope':'Real RR22 O0, all encrypted buckets exchanged, no cloud in main runs.',
          'sizes':a.sizes,'cases':[['mixed',u] for u in a.update_sizes],
          'rr22_update_baseline':a.rr22_update_baseline,'repetitions':a.repetitions,'round_labels':labels,'config':c,'input_sha256':commitments,
          'restoration':'Each measured one-round replacement is followed by inverse update restoring exact baseline sets and O0; restore cost retained separately.',
          'mixed_budget':'PER PARTY total u = deletions + insertions, equal halves.',
          'native_binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),
          'rr22_profile':'Author Visa-Research source + mechanical libOTe API compatibility patch; standard semi-honest Baxos PSI; library default LPN encoder; statistical parameter 40. Not a 128-bit statistical claim.',
          'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(pupsi.__file__).parent.glob('*.py'))}}
    (root/'plan.json').write_text(json.dumps(plan,indent=2))
    mean=c['nmax']/c['m'];bits=-(math.log(2*c['m']*(c['days']+1))-mean+101*(1+math.log(mean/101)))/math.log(2)
    assert bits>=128
    capacities={}
    for n,hs in workloads.items():
        loads=[]
        for role,h in zip(('S','R'),hs):
            current=set(h['initial']);baseline=set(current)
            for day in range(c['days']+1):
                if day:
                    change=h['updates'][day-1]
                    assert set(change['minus'])<=current and not current&set(change['plus'])
                    current.difference_update(change['minus']);current.update(change['plus'])
                    if day%2==0:assert current==baseline
                assert len(current)==n
                counts=[0]*c['m']
                for x in current:counts[bucket(x,c)]+=1
                assert max(counts)<=100
                loads.append({'role':role,'state':day,'size':len(current),'maximum_bucket_occupancy':max(counts)})
        capacities[str(n)]=loads
    capacity={'chernoff_union_bound_bits':bits,'actual_bucket_loads':capacities,
              'update_bucket_sets':{role:[sorted({bucket(x,c) for x in change['minus']+change['plus']}) for change in workloads[a.sizes[0]][i]['updates']] for i,role in enumerate(('S','R'))}}
    (root/'capacity.json').write_text(json.dumps(capacity,indent=2))
    delay,rate,_,_=PROFILES['LAN']
    subprocess.run(['tc','qdisc','add','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
    progress=[]
    try:
        network=probe('LAN');(root/'network.json').write_text(json.dumps(network,indent=2))
        for n,hs in workloads.items():
            print(f'START RR22 N={n}; O0 + full cache, then mixed updates',flush=True)
            result=execute(root/f'N{n}',*hs,{**c,'network_evidence':network},timeout=a.timeout)
            assert set(result['exit_codes'])=={'S','R'}
            progress.append(f'rr22-{n}');(root/'progress.json').write_text(json.dumps(progress))
        for n,hs in ([] if a.offline_initialization else workloads.items()):
            # Same inputs/parameters/runtime/network, real cloud-only d=0 comparison.
            print(f'START cloud baseline N={n}',flush=True)
            empty=[{'initial':h['initial'],'updates':[]} for h in hs]
            execute(root/f'cloud-N{n}',*empty,{**c,'days':0,'initial_psi':'cloud','network_evidence':network},timeout=600)
            progress.append(f'cloud-{n}');(root/'progress.json').write_text(json.dumps(progress))
        if a.rr22_update_baseline:
            from rr22_rerun_baseline import measure
            for n,hs in workloads.items():
                print(f'START full RR22 reruns on updated sets N={n}',flush=True)
                measure(root/'rr22-reruns'/f'N{n}',hs,labels,c)
        (root/'complete.json').write_text(json.dumps({'all_passed':True,'instances':2,'measured_updates':2*len(a.update_sizes)*a.repetitions,'restoration_updates':2*len(a.update_sizes)*a.repetitions,'states':2*(c['days']+1),'cloud_baseline_states':0 if a.offline_initialization else 2},indent=2))
    finally:
        subprocess.run(['tc','qdisc','del','dev','lo','root'],check=True)


if __name__=='__main__':main()
