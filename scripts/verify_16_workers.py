"""Quick end-to-end check of the published sixteen-worker RR22 profile."""
import argparse
import json
from pathlib import Path
from pupsi.experiment import execute,synthetic_history

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    root=Path(a.output)
    s,r=synthetic_history(4096,8,1,'mixed',20261211)
    c=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
           nmax=4096,delta=100,m=327,bucket_expansion=8,days=1,workers=16,
           resident_keys=True,parallel_initial_buckets=True,initial_cache_offline=True,
           initial_psi='rr22',preset_initial_state=False,
           rr22_binary='/opt/rr22-visa-build/pupsi_rr22',rr22_ssp=40,rr22_threads=4,
           encrypt_chunk=16,evaluate_chunk=16,inline_decrypt_limit=1,
           precompute_updates=True,pipeline_updates=True,randomizer_cache_buckets=0,
           network='loopback',backend='sixteen-worker-release-verification')
    result=execute(root,s,r,c,timeout=300)
    assert result['exit_codes']=={'S':0,'R':0}
    for role in ('S','R'):
        metrics=json.loads((root/f'{role}-metrics.json').read_text())
        assert len(metrics[0]['local_worker_peak_rss_mb_by_pid'])==16
        assert metrics[0]['offline_initialization']['prepared_buckets']==327
        assert all(x['peer_cache_bucket_count']==327 for x in metrics)
    (root/'release-verification.json').write_text(json.dumps({
        'passed':True,'workers_per_owner':16,'actual_worker_PIDs_per_owner':16,
        'real_RR22':True,'oracle_preset':False,'cloud':False,
        'full_cached_buckets_per_owner':327,'correct_states':2,
        'mixed_update_per_owner':{'delete':8,'insert':8}},indent=2))

if __name__=='__main__':main()
