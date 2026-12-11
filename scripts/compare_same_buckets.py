"""Cloud-first, same update values and bucket sets, different initial sizes."""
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


CASES = [('insert',16),('insert',64),('insert',256),('delete',16),('delete',64)]


def identifier(label):
    return hashlib.sha256(('same-bucket-screen-v1/'+label).encode()).digest()[:16].hex()


def workload(n):
    result = []
    for role in ('S','R'):
        initial = [identifier(f'base-shared-{j}') for j in range(64)]
        initial += [identifier(f'base-{role}-{j}') for j in range(64)]
        if n == 264:
            # Extra elements are disjoint across owners: keep |O0|=64
            # fixed too, isolating initial set cardinality more closely.
            initial += [identifier(f'extra-{role}-{j}') for j in range(136)]
        updates, labels = [], []
        for rep in range(3):
            for kind,u in CASES:
                if kind == 'insert':
                    values = [identifier(f'add-{u}-shared-{j}') for j in range(u//2)]
                    values += [identifier(f'add-{u}-{role}-{j}') for j in range(u//2)]
                    minus,plus = [],values
                else:
                    # Both groups contain these exact same baseline elements.
                    values = sorted(initial[:128])[:u]
                    minus,plus = values,[]
                updates.append({'minus':minus,'plus':plus})
                labels.append({'rep':rep,'kind':kind,'u':u,'purpose':'measured'})
                updates.append({'minus':plus,'plus':minus})
                labels.append({'rep':rep,'kind':kind,'u':u,'purpose':'restore-baseline'})
        result.append({'initial':initial,'updates':updates})
    return result,labels


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    root=Path(a.output);root.mkdir(parents=True,exist_ok=False)
    workloads={};commitments={}
    for n in (128,264):
        histories,labels=workload(n);workloads[n]=histories
        for role,h in zip(('S','R'),histories):
            path=root/f'committed-N{n}-{role}.json';path.write_text(json.dumps(h,indent=2))
            commitments[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    assert all(workloads[128][k]['updates']==workloads[264][k]['updates'] for k in (0,1))
    seed=secrets.token_hex(32)  # no bucket-based input selection or hash retry
    c=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
           preset_initial_state=False,nmax=520,delta=100,m=41,bucket_expansion=8,
           days=30,workers=4,cloud_workers=4,encrypt_chunk=16,evaluate_chunk=16,
           inline_decrypt_limit=1,resident_keys=True,precompute_updates=True,
           pipeline_updates=True,randomizer_cache_buckets=0,hash_seed=seed,
           network='LAN',backend='same-bucket-real-cloud-baseline-restored')
    plan={'scope':'Same m, delta, hash and update values; different initial sizes; actual cloud O0.',
          'sizes':[128,264],'cases':CASES,'repetitions':3,'round_labels':labels,
          'config':c,'input_sha256':commitments,
          'restoration':'After each measured one-round update, execute inverse update to restore exact baseline sets and O0. Restoration timings retained but excluded from target table.',
          'limitations':'One key/session instance per size, three within-session repetitions; separate keys across sizes. Not independent key repetitions.',
          'unavailable_case':'Each-party deletion u=256 is invalid for initial N=128 and is not run.',
          'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(pupsi.__file__).parent.glob('*.py'))}}
    (root/'plan.json').write_text(json.dumps(plan,indent=2))
    mean=520/41
    capacity_bits=-(math.log(2*41*31)-mean+101*(1+math.log(mean/101)))/math.log(2)
    assert capacity_bits>=128
    capacities={}
    for n,histories in workloads.items():
        loads=[]
        for role,h in zip(('S','R'),histories):
            current=set(h['initial']);baseline=set(current)
            for day in range(31):
                if day:
                    change=h['updates'][day-1]
                    assert set(change['minus'])<=current and not current&set(change['plus'])
                    current.difference_update(change['minus']);current.update(change['plus'])
                    if day%2==0:assert current==baseline
                counts=[0]*41
                for x in current:counts[bucket(x,c)]+=1
                assert max(counts)<=100 and len(current)<=520
                loads.append({'role':role,'state':day,'size':len(current),'maximum_bucket_occupancy':max(counts)})
        capacities[str(n)]=loads
    evidence={'chernoff_union_bound_bits':capacity_bits,'actual_bucket_loads':capacities,
              'update_bucket_sets':{role:[sorted({bucket(x,c) for x in change['minus']+change['plus']}) for change in workloads[128][k]['updates']] for k,role in enumerate(('S','R'))}}
    (root/'capacity.json').write_text(json.dumps(evidence,indent=2))
    delay,rate,_,_=PROFILES['LAN']
    subprocess.run(['tc','qdisc','add','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
    progress=[]
    try:
        network=probe('LAN');(root/'network.json').write_text(json.dumps(network,indent=2))
        for n,histories in workloads.items():
            print(f'START N={n}: real cloud O0, m=41, then 15 measured updates plus 15 inverse restores',flush=True)
            result=execute(root/f'N{n}',*histories,{**c,'network_evidence':network},timeout=1800)
            assert result['status']=='passed'
            progress.append(n);(root/'progress.json').write_text(json.dumps(progress))
        (root/'complete.json').write_text(json.dumps({'all_passed':True,'instances':2,'measured_updates':30,'restoration_updates':30,'states':62},indent=2))
    finally:
        subprocess.run(['tc','qdisc','del','dev','lo','root'],check=True)


if __name__=='__main__':main()
