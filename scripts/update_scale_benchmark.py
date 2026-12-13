"""Real one-process/owner insertion, deletion and mixed updates, u=16/32/64.

Commit initial sets and candidate pools before a single public routing seed is
sampled. Deterministically select collision-free controlled workloads across all
declared sizes. This is a routed workload, not an unbiased random-update sample.
"""
import argparse
import hashlib
import json
import secrets
import subprocess
from pathlib import Path

from evidence_helpers import buckets

UPDATE_SIZES=(16,32,64)
KINDS=('insert','delete','mixed')


def digest(content):return hashlib.sha256(content).hexdigest()
def write(path,value):
    path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    return digest(path.read_bytes())
def identifier(label):return digest(('single-partition-v1/'+label).encode())[:32]
def initial(n,role):
    return [identifier(f'common-{j}') for j in range(n//2)]+[identifier(f'{role}-{j}') for j in range(n//2)]


def select_updates(sizes,seed):
    count=min(4096,min(sizes)//2)
    pools={
        'del-common':[identifier(f'common-{j}') for j in range(count)],
        'del-S':[identifier(f'S-{j}') for j in range(count)],
        'del-R':[identifier(f'R-{j}') for j in range(count)],
        'add-common':[identifier(f'large-update/add-common-{j}') for j in range(count)],
        'add-S':[identifier(f'large-update/add-S-{j}') for j in range(count)],
        'add-R':[identifier(f'large-update/add-R-{j}') for j in range(count)]}
    if seed is None:return pools
    configs={n:{'hash_seed':seed,'m':8*(n+64)//100} for n in sizes}
    used={n:set() for n in sizes};selected={};audit={}
    for name,pool in pools.items():
        accepted=[];examined=0
        for value in pool:
            examined+=1
            positions={n:buckets([value],cfg)[0] for n,cfg in configs.items()}
            if any(j in used[n] for n,j in positions.items()):continue
            accepted.append(value)
            for n,j in positions.items():used[n].add(j)
            if len(accepted)==32:break
        if len(accepted)!=32:raise ValueError('Fixed candidate pool exhausted; preserve failure, do not retry the seed')
        selected[name]=accepted;audit[name]={'examined_candidates':examined,'selected':32}
    assert all(len(v)==192 for v in used.values())
    return selected,audit


def history(n,role,selected,repetitions=3):
    updates=[];labels=[]
    def items(direction,count):
        assert count%2==0
        return selected[f'{direction}-common'][:count//2]+selected[f'{direction}-{role}'][:count//2]
    for rep in range(repetitions):
        for u in UPDATE_SIZES:
            for kind in KINDS:
                d=0 if kind=='insert' else (u if kind=='delete' else u//2)
                a=0 if kind=='delete' else (u if kind=='insert' else u//2)
                minus=items('del',d);plus=items('add',a)
                updates.extend([{'minus':minus,'plus':plus},{'minus':plus,'plus':minus}])
                labels.extend([{'rep':rep,'kind':kind,'u':u,'delete':d,'insert':a,'measured':True},
                               {'rep':rep,'kind':kind,'u':u,'delete':a,'insert':d,'measured':False}])
    return {'initial':initial(n,role),'updates':updates},labels


def audit_history(histories,labels,config):
    from collections import Counter
    outputs=[];sets=[set(h['initial']) for h in histories]
    baseline=[set(s) for s in sets]
    counts=[Counter(buckets([x],config)[0] for x in s) for s in sets]
    day_checks=[]
    for day in range(len(labels)+1):
        changed=[]
        if day:
            label=labels[day-1]
            for i,(current,h) in enumerate(zip(sets,histories)):
                update=h['updates'][day-1]
                assert set(update['minus'])<=current and not current.intersection(update['plus'])
                ids=buckets(update['minus']+update['plus'],config)
                assert len(ids)==label['u']
                changed.append(set(ids))
                for x in update['minus']:
                    current.remove(x);counts[i][buckets([x],config)[0]]-=1
                for x in update['plus']:
                    current.add(x);counts[i][buckets([x],config)[0]]+=1
                assert len(current)<=config['nmax']
                if not label['measured']:assert current==baseline[i]
            assert len(changed[0]&changed[1])==label['u']//2
        maximum=max(max(c.values()) for c in counts)
        assert maximum<=100
        day_checks.append({'state':day,'maximum_bucket_occupancy':maximum,
                           'touched_buckets_per_party':len(changed[0]) if changed else 0,
                           'overlapping_touched_buckets':len(changed[0]&changed[1]) if changed else 0})
    return day_checks


def main():
    import pupsi
    from pupsi.experiment import execute
    from pupsi.network import PROFILES,probe
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True)
    p.add_argument('--sizes',nargs='+',type=int,default=[16384,65536,262144])
    p.add_argument('--networks',nargs='+',choices=['LAN','WAN200'],default=['LAN','WAN200'])
    p.add_argument('--offline-updates',action='store_true',help='Prepare fresh current-update material before a mutual-ready online timing boundary.')
    p.add_argument('--reuse-network-session',action='store_true',help='Initialize once per size; keep caches and advancing OT state while changing the public update network profile.')
    args=p.parse_args()
    if len(set(args.sizes))!=len(args.sizes) or any(n<4096 or n%2 for n in args.sizes):p.error('Use distinct even initial sizes >=4096')
    if len(set(args.networks))!=len(args.networks):p.error('Network profiles must be distinct')
    root=Path(args.output);root.mkdir(parents=True,exist_ok=False)
    # Persist these commitments BEFORE any public routing randomness is sampled.
    baseline_hashes={}
    for n in args.sizes:
        for role in ('S','R'):
            baseline_hashes[f'N{n}-{role}-initial.json']=write(root/f'N{n}-{role}-initial.json',initial(n,role))
    pool=select_updates(args.sizes,None)
    candidate_hash=write(root/'candidate-pools.json',pool)
    write(root/'pre-seed-commitments.json',{'initial_files_sha256':baseline_hashes,'candidate_pools_sha256':candidate_hash})
    seed=secrets.token_hex(32)
    selected,selection_audit=select_updates(args.sizes,seed)
    from pupsi.crypto import bucket
    for n in args.sizes:
        cfg={'hash_seed':seed,'m':8*(n+64)//100}
        assert all(bucket(x,cfg)==buckets([x],cfg)[0] for values in selected.values() for x in values)
    write(root/'selection.json',{'hash_seed':seed,'selected':selected,'audit':selection_audit,
        'note':'One fresh public seed, no retry. Fixed committed candidates greedily routed to distinct buckets across all measured sizes. Controlled workload, not unbiased random updates.'})
    workloads={};labels=None;input_hashes={};capacities={}
    for n in args.sizes:
        hs=[]
        for role in ('S','R'):
            h,labels=history(n,role,selected);hs.append(h)
            if args.reuse_network_session:
                h['updates']=h['updates']*len(args.networks)
                labels=[{**label,'network':net} for net in args.networks for label in labels]
            input_hashes[f'N{n}-{role}.json']=write(root/f'N{n}-{role}.json',h)
        workloads[n]=hs
        cfg={'hash_seed':seed,'m':8*(n+64)//100,'nmax':n+64}
        capacities[n]=audit_history(hs,labels,cfg)
    write(root/'capacity.json',capacities)
    config=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
        initial_psi='rr22',rr22_binary='/opt/rr22-visa-build/pupsi_rr22',rr22_ssp=44,rr22_threads=1,
        preset_initial_state=False,initial_cache_offline=True,parallel_initial_buckets=True,initial_cache_batch=256,
        days=len(labels),delta=100,bucket_expansion=8,workers=1,resident_keys=True,
        encrypt_chunk=16,evaluate_chunk=16,inline_decrypt_limit=1,precompute_updates=True,
        pipeline_updates=True,randomizer_cache_buckets=0,hash_seed=seed,
        offline_update_preparation=args.offline_updates,
        backend='actual-single-partition-large-updates-one-process-per-owner')
    if args.reuse_network_session:
        config['benchmark_update_networks']=[l['network'] for l in labels]
    plan={'scope':'Actual one-partition experiments only; no global projections.',
        'sizes':args.sizes,'networks':args.networks,'update_sizes':list(UPDATE_SIZES),'kinds':list(KINDS),
        'repetitions':3,'labels':labels,'config':config,'input_sha256':input_hashes,
        'reuse_network_session':args.reuse_network_session,'offline_update_preparation':args.offline_updates,
        'reset_bootstrap_network_per_size':True,
        'routing_note':'Controlled, seed-adaptive workload selected deterministically from precommitted pools. Same histories and public routing seed across profiles; fresh keys/OT/masks per session.',
        'overlap_note':'Half of initial sets and half of each deletion/insertion component are shared; affected-bucket sets overlap by u/2 across owners.',
        'headroom_note':'nmax=N+64, m=floor(8*nmax/100), supporting a real pure insertion of 64 elements.',
        'source_sha256':{p.name:digest(p.read_bytes()) for p in Path(pupsi.__file__).parent.glob('*.py')},
        'runner_sha256':digest(Path(__file__).read_bytes())}
    write(root/'plan.json',plan)
    completed=[]
    groups=[('resident',args.networks[0])] if args.reuse_network_session else [(n,n) for n in args.networks]
    for group,network_name in groups:
        network_root=root/group;network_root.mkdir()
        delay,rate,_,_=PROFILES[network_name]
        subprocess.run(['tc','qdisc','add','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
        try:
            network=probe(network_name);write(network_root/'network.json',network)
            for n,hs in workloads.items():
                # A resident session ends under the last update network. Reset
                # BEFORE the next initialization, not merely at its first update.
                subprocess.run(['tc','qdisc','change','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
                network=probe(network_name)
                write(network_root/f'N{n}-bootstrap-network.json',network)
                print(f'START group={group} N={n} workers=1/owner; real RR22 + full cache, offline-updates={args.offline_updates}, {len(labels)//2} targets + inverses',flush=True)
                cfg={**config,'network':network_name,'nmax':n+64,'m':8*(n+64)//100,'network_evidence':network}
                result=execute(network_root/f'N{n}',*hs,cfg,timeout=7200)
                completed.append({'network':group,'N':n,'states':len(result['rows'])})
                write(root/'progress.json',completed)
        finally:subprocess.run(['tc','qdisc','del','dev','lo','root'],check=True)
    write(root/'complete.json',{'passed':True,'instances':len(completed),'states':sum(x['states'] for x in completed),
        'measured_target_rounds':len(completed)*len(labels)//2,'inverse_rounds':len(completed)*len(labels)//2})


if __name__=='__main__':main()
