"""Real RR22, all buckets constructed/encrypted by 16 workers per owner."""
import argparse,hashlib,json,secrets,subprocess
from pathlib import Path
import pupsi
from pupsi.experiment import execute,synthetic_history
from pupsi.network import PROFILES,probe

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    root=Path(a.output);root.mkdir(parents=True,exist_ok=False)
    inputs={};hashes={}
    for n in (4096,65536):
        hs=synthetic_history(n,1,1,'insertion',20261212)
        for role,h in zip(('S','R'),hs):
            h['updates']=[]
            path=root/f'N{n}-{role}.json';path.write_text(json.dumps(h,indent=2))
            hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        inputs[n]=hs
    base=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
              initial_psi='rr22',preset_initial_state=False,rr22_binary='/opt/rr22-visa-build/pupsi_rr22',
              rr22_threads=4,rr22_ssp=40,days=0,delta=100,bucket_expansion=8,
              workers=16,resident_keys=True,parallel_initial_buckets=True,
              encrypt_chunk=16,evaluate_chunk=16,inline_decrypt_limit=1,
              randomizer_cache_buckets=0,hash_seed=secrets.token_hex(32),network='LAN',
              backend='RR22-owner-local-parallel-polynomial-encryption-16')
    (root/'plan.json').write_text(json.dumps({'config':base,'input_sha256':hashes,
        'sizes':[4096,65536],'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(pupsi.__file__).parent.glob('*.py')},
        'scope':'Full actual initializations, 16 workers per party concurrently (32 total); not a single-process calibration or 2^20 measurement.'},indent=2))
    delay,rate,_,_=PROFILES['LAN'];subprocess.run(['tc','qdisc','add','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
    try:
        network=probe('LAN');(root/'network.json').write_text(json.dumps(network,indent=2))
        for n,hs in inputs.items():
            c={**base,'nmax':n,'m':8*n//100,'network_evidence':network}
            print(f'START N={n} workers=16/party m={c["m"]}',flush=True)
            execute(root/f'N{n}',*hs,c,timeout=1800)
        (root/'complete.json').write_text(json.dumps({'passed':True,'states':2,'sizes':[4096,65536]}))
    finally:subprocess.run(['tc','qdisc','del','dev','lo','root'],check=True)

if __name__=='__main__':main()
