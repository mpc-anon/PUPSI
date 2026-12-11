import argparse,json,hashlib
from pathlib import Path

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))

def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.output);out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json');assert read(root/'complete.json')=={'passed':True,'states':2,'sizes':[4096,65536]}
    for name,digest in plan['input_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
    rows=[]
    for n in (4096,65536):
        folder=root/f'N{n}';summary=read(folder/'summary.json');c=read(folder/'config.json')
        assert c['workers']==16 and c['parallel_initial_buckets'] and c['initial_psi']=='rr22'
        assert summary['source_sha256']==plan['source_sha256'] and summary['exit_codes']=={'S':0,'R':0}
        inputs=[read(folder/f'{r}-input.json') for r in ('S','R')]
        assert all(not x['updates'] and len(x['initial'])==n for x in inputs)
        s,r=[read(folder/f'{role}-metrics.json')[0] for role in ('S','R')]
        assert r['intersection']==sorted(set(inputs[0]['initial'])&set(inputs[1]['initial']))
        assert 'intersection' not in s and 'intersection_size' not in s['rr22']
        assert s['peer_cache_bucket_count']==r['peer_cache_bucket_count']==c['m']==8*n//100
        assert all(len(x['local_worker_peak_rss_mb_by_pid'])==16 for x in (s,r))
        rows.append({'n_per_party':n,'workers_per_party':16,'total_arithmetic_workers':32,
                     'm':c['m'],'ciphertexts_per_party':c['m']*101,
                     'RR22_core_seconds':max(x['rr22']['core_seconds'] for x in (s,r)),
                     'full_initialization_seconds':summary['rows'][0]['seconds'],
                     'cache_construction_encryption_exchange_seconds':max(x['components']['rr22_cache_preparation_seconds'] for x in (s,r)),
                     'actual_initial_MB':summary['rows'][0]['communication_MB_decimal'],
                     'owner_parent_peak_RSS_MB':[x['process_peak_rss_mb'] for x in (s,r)],
                     'worker_polynomial_elapsed_sum_seconds':[x['components']['polynomial_worker_seconds'] for x in (s,r)],
                     'worker_encryption_elapsed_sum_seconds':[x['components']['encryption_worker_seconds'] for x in (s,r)]})
    (out/'analysis.json').write_text(json.dumps({'rows':rows,'verified':True,'source_sha256':plan['source_sha256']},indent=2)+'\n')
    lines=['# Full initialization with sixteen workers per party','',
           'Both owners construct bucket polynomials and freshly encrypt their coefficients concurrently using 16 worker processes each (32 on this host). Real RR22 computes O0 and every initial encrypted bucket is exchanged. No sparse-cache sampling is used. delta=100, m=floor(8*Nmax/100), with Nmax equal to the initial size and no update growth reserved.','',
           '| Initial elements per party | Buckets per party | Ciphertexts per party | RR22 core (s) | Cache construction/encryption/exchange (s) | Full initialization (s) | Total communication (MB) |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for x in rows:lines.append(f"| {x['n_per_party']} | {x['m']} | {x['ciphertexts_per_party']} | {x['RR22_core_seconds']:.6f} | {x['cache_construction_encryption_exchange_seconds']:.3f} | {x['full_initialization_seconds']:.3f} | {x['actual_initial_MB']:.3f} |")
    lines+=['','Each owner-local task builds one padded polynomial and encrypts all 101 coefficients. Up to 32 buckets are submitted per batch. Workers receive only their own owner key and the peer public key. Every ciphertext has fresh randomness. Sixteen actual worker PIDs per owner and all cached buckets were verified.','',
            'Full initialization includes keys, base OT for later updates, the RR22 wrapper, all bucket construction/encryption/exchange and synchronization. Independent oracles checked both output intersections element by element. Input generation, final full-output serialization and oracle checks are outside timing. RR22 and cache preparation are sequential in this profile.','',
            'Parameters: native RR22/Baxos, four threads, SSP40; legacy Paillier-1024, internal masking budget 128. This is not an overall 128-bit security claim. Both owners share one i5-1340P/16-logical-thread host, rather than owning sixteen exclusive cores each. LAN target RTT 0.2 ms / 1 Gbit/s.','',
            'Both rows measure T(N,16). Neither a single-process calibration nor 2^18/2^20 was measured. The ideal T(2^20,16) approximately T(2^16,1) cannot substitute the measured T(2^16,16) on the right. Summed per-worker elapsed times include scheduling waits and are not single-process CPU times. There is one independent instance per size.','',
            'Reproduce with Dockerfile.rr22, NET_ADMIN, and scripts/initial_parallel_scale.py --output <fresh-directory>. Analyze with scripts/analyze_initial_parallel.py. Source SHA256 maps are retained in the raw plan, summaries and analysis.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps(rows,indent=2))

if __name__=='__main__':main()
