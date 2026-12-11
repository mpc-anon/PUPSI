"""Small matched-final-set O0 experiment, no large instances."""
import argparse,json,secrets,hashlib,time
from pathlib import Path
from pupsi.experiment import execute,synthetic_history

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
 root=Path(a.output);root.mkdir(parents=True,exist_ok=False)
 s,r=synthetic_history(32,1,1,'insertion',20261211)
 finals={role: sorted(h['initial']) for role,h in [('S',s),('R',r)]}
 # Same elements and final intersection; deterministic order, histories fixed before H.
 history={role:{'initial':[],'updates':[{'minus':[],'plus':[x]} for x in values]} for role,values in finals.items()}
 (root/'workloads.json').write_text(json.dumps({'finals':finals,'incremental':history},indent=2))
 seed=secrets.token_hex(32)
 config=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,nmax=32,delta=100,m=1,hash_seed=seed,workers=4,encrypt_chunk=16,evaluate_chunk=16,inline_decrypt_limit=1,resident_keys=True,precompute_updates=True,pipeline_updates=True,randomizer_cache_buckets=0,network='unshaped-loopback',backend='python-real-OT-transpose-packed-O0-comparison')
 jobs=[]
 for rep in range(3):
  order=['cloud','incremental'] if rep%2==0 else ['incremental','cloud']
  for mode in order:
   folder=root/f'{mode}-{rep}'
   if mode=='cloud':
    ss={'initial':finals['S'],'updates':[]};rr={'initial':finals['R'],'updates':[]};c={**config,'days':0,'preset_initial_state':False}
   else:
    ss=history['S'];rr=history['R'];c={**config,'days':32,'preset_initial_state':True}
   start=time.perf_counter(); result=execute(folder,ss,rr,c,timeout=300)
   assert result['rows'][-1]['intersection_size']==16
   jobs.append(dict(mode=mode,rep=rep,folder=folder.name,harness_wall_seconds=time.perf_counter()-start))
   (root/'progress.json').write_text(json.dumps(jobs,indent=2))
 for rep in range(3):
  folder=root/f'batch-{rep}'
  ss={'initial':[],'updates':[{'minus':[],'plus':finals['S']}]}
  rr={'initial':[],'updates':[{'minus':[],'plus':finals['R']}]}
  start=time.perf_counter()
  result=execute(folder,ss,rr,{**config,'days':1,'preset_initial_state':True},timeout=300)
  assert result['rows'][-1]['intersection_size']==16
  jobs.append(dict(mode='batch',rep=rep,folder=folder.name,harness_wall_seconds=time.perf_counter()-start))
  (root/'progress.json').write_text(json.dumps(jobs,indent=2))
 (root/'complete.json').write_text(json.dumps({'all_passed':True,'jobs':jobs,'same_final_intersection':16},indent=2))
if __name__=='__main__':main()
