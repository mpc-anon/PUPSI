"""Measure ONE partition, one arithmetic process/party; never claim global runs."""
import argparse,hashlib,json,secrets,subprocess
from pathlib import Path
import pupsi
from pupsi.experiment import execute
from pupsi.network import PROFILES,probe

CASES=[('idle',0,0),('add1',0,1),('delete1',1,0),('mixed2',1,1),('mixed4',2,2)]
def identifier(label):return hashlib.sha256(('single-partition-v1/'+label).encode()).digest()[:16].hex()
def history(n,role):
    common=[identifier(f'common-{j}') for j in range(n//2)]
    initial=common+[identifier(f'{role}-{j}') for j in range(n-n//2)]
    updates=[];labels=[]
    for rep in range(3):
        for name,d,a in CASES:
            minus=common[:d]
            plus=([identifier(f'{name}-new-shared')] if a else [])
            if a==2:plus.append(identifier(f'{name}-new-{role}'))
            updates += [{'minus':minus,'plus':plus},{'minus':plus,'plus':minus}]
            labels += [{'case':name,'delete':d,'insert':a,'rep':rep,'measured':True},
                       {'case':name,'delete':a,'insert':d,'rep':rep,'measured':False}]
    return {'initial':initial,'updates':updates},labels

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--sizes',type=int,nargs='+',default=[16384,65536])
    p.add_argument('--network',choices=sorted(PROFILES),default='LAN')
    p.add_argument('--initial-cache-batch',type=int,default=256)
    args=p.parse_args()
    if not 1<=args.initial_cache_batch<=1024:p.error('--initial-cache-batch must be between 1 and 1024')
    root=Path(args.output);root.mkdir(parents=True,exist_ok=False)
    inputs={};hashes={}
    for n in args.sizes:
        assert n>=4 and n%2==0
        s,labels=history(n,'S');r,_=history(n,'R');inputs[n]=(s,r)
        for role,h in [('S',s),('R',r)]:
            path=root/f'N{n}-{role}.json';path.write_text(json.dumps(h,indent=2));hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    c=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
           initial_psi='rr22',rr22_binary='/opt/rr22-visa-build/pupsi_rr22',rr22_ssp=44,rr22_threads=1,
           preset_initial_state=False,initial_cache_offline=True,parallel_initial_buckets=True,
           initial_cache_batch=args.initial_cache_batch,
           days=len(labels),delta=100,bucket_expansion=8,workers=1,resident_keys=True,
           encrypt_chunk=16,evaluate_chunk=16,inline_decrypt_limit=1,precompute_updates=True,
           pipeline_updates=True,randomizer_cache_buckets=0,hash_seed=secrets.token_hex(32),network=args.network,
           backend='single-partition-single-arithmetic-process')
    plan={'scope':'Only ONE partition is measured. Any sixteen-partition numbers are idealized projections, not global experimental results.',
          'sizes':args.sizes,'config':c,'labels':labels,'input_sha256':hashes,
          'projection_assumptions':['16 disjoint consistently routed input partitions','independent keys/randomness/protocol states','perfectly balanced prescribed update allocation','sixteen effective exclusive cores per owner','network aggregation/coordination excluded from ideal compute time'],
          'statistical_note':'Local RR22 SSP44 reserves four union-bound bits for sixteen instances targeting SSP40. This does not establish a composition proof or 128-bit security.',
          'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(pupsi.__file__).parent.glob('*.py')}}
    (root/'plan.json').write_text(json.dumps(plan,indent=2))
    delay,rate,_,_=PROFILES[args.network];subprocess.run(['tc','qdisc','add','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
    try:
        network=probe(args.network);(root/'network.json').write_text(json.dumps(network,indent=2))
        for n,hs in inputs.items():
            print(f'START SINGLE PARTITION N={n}, arithmetic workers=1/party, RR22 threads=1',flush=True)
            nmax=n+1;cfg={**c,'nmax':nmax,'m':8*nmax//100,'network_evidence':network}
            execute(root/f'N{n}',*hs,cfg,timeout=7200)
        (root/'complete.json').write_text(json.dumps({'passed':True,'sizes':args.sizes,'measured_partitions':1,'global_partition_count':16}))
    finally:subprocess.run(['tc','qdisc','del','dev','lo','root'],check=True)

if __name__=='__main__':main()
