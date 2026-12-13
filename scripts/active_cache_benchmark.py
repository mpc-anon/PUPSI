"""Real full-set RR22 and controlled updates with only queried caches prepared.

Reuse yesterday's synthetic input family and public seed. This is a controlled
benchmark with disclosed future bucket coverage, not a full-cache deployment.
"""
import argparse
import gc
import hashlib
import json
import statistics
import subprocess
from pathlib import Path

from update_scale_benchmark import history, select_updates, write


def active_coverage(histories, config):
    from pupsi.crypto import bucket
    return sorted({bucket(x, config) for h in histories for update in h['updates']
                   for phase in ('minus', 'plus') for x in update[phase]})


def controlled_rounds(histories, labels, config):
    from pupsi.crypto import bucket
    checks = []
    for day, label in enumerate(labels, 1):
        positions = []
        for h in histories:
            change = h['updates'][day-1]
            ids = [bucket(x, config) for phase in ('minus', 'plus') for x in change[phase]]
            if len(ids) != label['u'] or len(set(ids)) != label['u']:
                raise ValueError('controlled update must touch exactly u distinct buckets per party')
            positions.append(set(ids))
        overlap = len(positions[0] & positions[1])
        if overlap != label['u']//2:
            raise ValueError('cross-party affected-bucket overlap changed')
        checks.append({'state': day, 'touched_buckets_per_party': label['u'],
                       'overlapping_touched_buckets': overlap})
    return checks


def summarize(root):
    plan = json.loads((root/'plan.json').read_text())
    cells = []
    for n in plan['sizes']:
        folder = root/f'N{n}'
        if not (folder/'summary.json').is_file():
            continue
        result = json.loads((folder/'summary.json').read_text())
        metrics = {role: json.loads((folder/f'{role}-metrics.json').read_text()) for role in ('S','R')}
        for network in plan['networks']:
            for kind in ('insert','delete','mixed'):
                for u in (16,32,64):
                    days = [i+1 for i,l in enumerate(plan['labels'])
                            if l['measured'] and l['network']==network and l['kind']==kind and l['u']==u]
                    samples = []
                    for d in days:
                        s,r = metrics['S'][d],metrics['R'][d]
                        samples.append({'state':d,
                            'online_seconds':max(s['online_only_seconds'],r['online_only_seconds']),
                            'online_sent_bytes':s['online_only_sent_bytes']+r['online_only_sent_bytes'],
                            'local_preparation_seconds':max(s['local_update_preparation_seconds'],r['local_update_preparation_seconds']),
                            'S_online_seconds':s['online_only_seconds'],'R_online_seconds':r['online_only_seconds']})
                    cell={'N':n,'network':network,'kind':kind,'u_per_party':u,'samples':samples}
                    for key in ('online_seconds','online_sent_bytes','local_preparation_seconds','S_online_seconds','R_online_seconds'):
                        cell[key+'_mean']=statistics.mean(x[key] for x in samples)
                    cells.append(cell)
        if result['status']!='passed':raise ValueError('failed protocol run')
    write(root/'analysis.json',{'scope':plan['scope'],'cells':cells,
        'note':'Actual full-set RR22; only declared queried buckets materialized. No complete-cache memory or d=0 transfer claim. Online bytes are measured, not multiplied by 16.'})
    lines=['# Active-cache online measurements','',plan['scope'],'',
        'One arithmetic process per party; parties run concurrently. Local preparation and readiness are excluded from online time. MB = 10^6 bytes.', '',
        '| N per party | Network | Update | u per party | Online (s) | Online bidirectional MB |',
        '|---:|---|---|---:|---:|---:|']
    for c in cells:
        lines.append(f"| {c['N']} | {c['network']} | {c['kind']} | {c['u_per_party']} | {c['online_seconds_mean']:.4f} | {c['online_sent_bytes_mean']/1e6:.6f} |")
    (root/'report.md').write_text('\n'.join(lines)+'\n')
    return cells


def main():
    from pupsi.experiment import execute
    from pupsi.network import PROFILES, probe
    import pupsi
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True)
    p.add_argument('--sizes',nargs='+',type=int,default=[2**18,2**20,2**22])
    p.add_argument('--networks',nargs='+',choices=['LAN','WAN200'],default=['LAN','WAN200'])
    p.add_argument('--repetitions',type=int,default=1)
    p.add_argument('--seed-file',default='examples/prepared-updates-20261212/selection.json')
    p.add_argument('--rr22-binary',default='/opt/rr22-visa-build/pupsi_rr22')
    args=p.parse_args()
    if len(set(args.sizes))!=len(args.sizes) or any(n<4096 or n%2 for n in args.sizes):p.error('distinct even sizes >=4096 required')
    if not args.networks or len(set(args.networks))!=len(args.networks) or args.repetitions<1:p.error('distinct networks and positive repetitions required')
    root=Path(args.output);root.mkdir(parents=True,exist_ok=False)
    source=Path(args.seed_file)
    seed=json.loads(source.read_text())['hash_seed']
    commitments=source.parent/'pre-seed-commitments.json'
    if commitments.is_file():
        from update_scale_benchmark import initial
        old=json.loads(commitments.read_text())['initial_files_sha256']
        reuse={}
        for role in ('S','R'):
            name=f'N262144-{role}-initial.json'
            if name in old:
                actual=hashlib.sha256((json.dumps(initial(262144,role),indent=2)+'\n').encode()).hexdigest()
                if actual!=old[name]:raise ValueError('reference input family does not match yesterday\'s committed originals')
                reuse[name]={'reference_sha256':old[name],'regenerated_sha256':actual,'equal':True}
        write(root/'input-reuse-verification.json',reuse)
    selected,audit=select_updates(args.sizes,seed)
    write(root/'selection.json',{'hash_seed':seed,'selected':selected,'audit':audit,
        'seed_origin_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'note':'Reused public seed and synthetic input family from yesterday. Seed-adaptive controlled selection; not unbiased random updates or a fresh precommitment experiment.'})
    config=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
        initial_psi='rr22',rr22_binary=args.rr22_binary,rr22_ssp=44,rr22_threads=1,
        initial_cache_offline=True,parallel_initial_buckets=True,initial_cache_batch=256,
        delta=100,bucket_expansion=8,workers=1,resident_keys=True,encrypt_chunk=16,evaluate_chunk=16,
        inline_decrypt_limit=1,precompute_updates=True,pipeline_updates=True,
        randomizer_cache_buckets=0,hash_seed=seed,offline_update_preparation=True,
        benchmark_compact_outputs=True,backend='full-set-rr22-reduced-active-cache')
    # Only labels are retained across sizes: do not hold three large input pairs.
    demo,base_labels=history(4096,'S',selected,args.repetitions);del demo
    labels=[{**l,'network':net} for net in args.networks for l in base_labels]
    plan={'scope':'Real full-set RR22 with reduced active caches; no global full-cache or 16-process measurement.',
        'sizes':args.sizes,'networks':args.networks,'repetitions':args.repetitions,'labels':labels,
        'config':config,'source_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in Path(pupsi.__file__).parent.glob('*.py')},
        'runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'preparation_policy':'Prepare only actual query coverage; no inactive polynomial construction, encryption or traffic.',
        'public_coverage_disclosure':'Future update bucket union is public in this controlled harness. This is an explicit benchmark-only disclosure.',
        'original_input_family':'single-partition-v1: common/S/R hash identifiers; the first N/2 identifiers of each group are retained when N grows.'}
    write(root/'plan.json',plan)
    completed=[]
    delay,rate,_,_=PROFILES[args.networks[0]]
    subprocess.run(['tc','qdisc','add','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
    try:
        for n in args.sizes:
            print(f'PREPARING real input N={n}/party',flush=True)
            hs=[history(n,role,selected,args.repetitions)[0] for role in ('S','R')]
            for h in hs:h['updates']=h['updates']*len(args.networks)
            cfg={**config,'nmax':n+64,'m':8*(n+64)//100,'days':len(labels),
                 'network':args.networks[0],'benchmark_update_networks':[l['network'] for l in labels]}
            cfg['benchmark_active_buckets']=active_coverage(hs,cfg)
            checks=controlled_rounds(hs,labels,cfg)
            write(root/f'N{n}-coverage.json',{'active_buckets':cfg['benchmark_active_buckets'],
                'global_m':cfg['m'],'checks':checks,'inactive_buckets_never_queried':True})
            subprocess.run(['tc','qdisc','change','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
            write(root/f'N{n}-bootstrap-network.json',probe(args.networks[0]))
            print(f'START real N={n}; prepare only {len(cfg["benchmark_active_buckets"])}/{cfg["m"]} buckets/party; {len(labels)} real update rounds',flush=True)
            result=execute(root/f'N{n}',*hs,cfg,timeout=7200)
            input_hashes={role:hashlib.sha256((root/f'N{n}'/f'{role}-input.json').read_bytes()).hexdigest() for role in ('S','R')}
            completed.append({'N':n,'states':len(result['rows']),'input_sha256':input_hashes})
            write(root/'progress.json',completed)
            summarize(root)
            del hs,result;gc.collect()
    finally:
        subprocess.run(['tc','qdisc','del','dev','lo','root'],check=True)
    write(root/'complete.json',{'passed':True,'instances':len(completed),'states':sum(c['states'] for c in completed)})


if __name__=='__main__':main()
