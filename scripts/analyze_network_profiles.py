"""Merge verified local network suites; keep global estimates separate."""
import argparse,json
from pathlib import Path
from analyze_same_buckets import read


def main():
    p=argparse.ArgumentParser();p.add_argument('--suites',nargs='+',required=True)
    p.add_argument('--output',required=True);args=p.parse_args()
    roots=[Path(x) for x in args.suites];out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    datasets=[read(r/'analysis/analysis.json') for r in roots]
    plans=[read(r/'plan.json') for r in roots]
    assert len({d['network']['profile'] for d in datasets})==len(datasets)
    for d,p in zip(datasets,plans):
        assert d['source_sha256']==datasets[0]['source_sha256']==p['source_sha256']
        assert p['sizes']==plans[0]['sizes'] and p['labels']==plans[0]['labels']
        assert p['input_sha256']==plans[0]['input_sha256']
        for key in ('security_bits','paillier_bits','delta','bucket_expansion','rr22_ssp',
                    'initial_cache_batch','initial_psi','initial_cache_offline',
                    'experimental_legacy_paillier'):
            assert p['config'][key]==plans[0]['config'][key]
        assert p['config']['workers']==p['config']['rr22_threads']==1
    stages=[];updates=[];initial_projected=[];projected=[]
    for data in datasets:
        net=data['network'];profile=net['profile']
        for row in data['measured']:
            stages.append({k:v for k,v in row.items() if k!='local_measurements'})
            for case,values in row['local_measurements'].items():
                updates.append({'network_profile':profile,'partition_N_per_party':row['partition_N_per_party'],
                    'case':case,**values})
        initial_projected.extend({'network_profile':profile,**x} for x in data['initial_projected'])
        projected.extend({'network_profile':profile,**x} for x in data['projected'])
    result={'scope':'REAL LOCAL LAN/WAN MEASUREMENTS; GLOBAL SIXTEEN-PARTITION VALUES ARE IDEALIZED ESTIMATES',
        'network_evidence':[d['network'] for d in datasets],
        'measured_stages':stages,'measured_updates':updates,
        'ideal_initial_projections':initial_projected,'ideal_update_projections':projected,
        'source_sha256':datasets[0]['source_sha256'],
        'correct_states':sum(len(p['sizes'])*(len(p['labels'])+1) for p in plans)}
    (out/'network-comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Latest optimized PUPSI: LAN and WAN','',
        'Both parties run concurrently. Each measured partition has one arithmetic process per owner and one native RR22 thread. All initial buckets are really constructed and encrypted, native RR22 computes O0, complete caches are exchanged, and updates reuse that actual state. No preset intersection or cloud is used.','',
        '## Measured network environment','',
        '| Profile | Target RTT (ms) | Target rate (Mbit/s) | Probe median RTT (ms) | Probe effective payload Mbit/s |',
        '|---|---:|---:|---:|---:|']
    for data in datasets:
        n=data['network'];lines.append(f"| {n['profile']} | {n['target_rtt_ms']} | {n['target_mbps']} | {n['observed_rtt_ms_median']:.3f} | {n['effective_payload_mbps_including_startup_and_ack']:.3f} |")
    lines+=['','The container-local loopback queue is shaped with tc netem. Probe throughput includes TCP startup and acknowledgment delay, so it is not a saturation-bandwidth estimate. LAN and WAN suites execute sequentially to avoid cross-suite CPU contention. Communication counts serialized application messages including framing and native RR22 stream bytes, not TCP/IP headers, ACK packets or retransmissions.','',
        '## Actual precomputation and online initialization','',
        '| Profile | Local initial N per party | Buckets | Precompute (s) | Setup MB | RR22 core (s) | Online d=0 (s) | Online d=0 MB |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for x in stages:lines.append(f"| {x['network_profile']} | {x['partition_N_per_party']} | {x['m_per_partition']} | {x['precomputation_seconds']:.6f} | {x['precomputation_MB']:.6f} | {x['RR22_core_seconds']:.6f} | {x['d0_seconds']:.6f} | {x['d0_MB']:.6f} |")
    lines+=['','Inputs are already loaded and owner TCP connections/role handshake precede these timers. Precomputation ends at the owner synchronization after keys/base OT and complete local cache preparation. It includes public-key/base-OT setup messages. Online d=0 begins there and includes real RR22, cache transfer and completion synchronization. These costs are not charged again to updates. RR22 core is a submeasurement within d=0, not an additional time to add to it.','',
        '## Actual local updates','',
        '| Profile | Local N per party | Local changes per party | Mean full round (s) | Mean bidirectional MB |',
        '|---|---:|---|---:|---:|']
    for x in updates:lines.append(f"| {x['network_profile']} | {x['partition_N_per_party']} | {x['case']} | {x['seconds']:.6f} | {x['MB']:.6f} |")
    lines+=['','idle: no changes; add1: one insertion; delete1: one deletion; mixed2: one deletion and one insertion; mixed4: two deletions and two insertions. Counts are per party; both-party changes are twice these counts. Each mean uses three within-session measurements. A real inverse round follows every target, with fresh randomness and advancing OT state; inverse costs are retained but excluded from target means. Full update time includes current-batch construction/encryption, private matching/OT, transfers, waits, synchronization and incremental intersection maintenance.','',
        '## Ideal sixteen-partition initialization estimates, not global measurements','',
        '| Profile | Assumed global N per party | Ideal precompute reference (s) | Estimated setup MB | Ideal d=0 reference (s) | Estimated global d=0 MB | Ideal full-duplex profile-rate payload lower bound (s) |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for x in initial_projected:lines.append(f"| {x['network_profile']} | {x['global_N_per_party']} | {x['ideal_precomputation_reference_seconds']:.6f} | {x['estimated_global_precomputation_MB']:.6f} | {x['ideal_online_d0_reference_seconds']:.6f} | {x['estimated_global_d0_MB']:.6f} | {x['full_duplex_profile_aggregate_payload_lower_bound_seconds']:.6f} |")
    lines+=['','The ideal reference assumes independent equivalent partition links and enough cores per owner. A single shared physical link must carry all sixteen caches: the local d=0 time cannot replace its total transfer time. Payload lower bounds are separate accounting bounds, not predicted runtimes. Actual shared queue shaping is documented above.','',
        '## Ideal sixteen-partition update estimates, not global measurements','',
        '| Profile | Assumed global N per party | Global changes per party | Ideal balanced elapsed reference (s) | Estimated global MB |',
        '|---|---:|---:|---:|---:|']
    for x in projected:lines.append(f"| {x['network_profile']} | {x['global_N_per_party']} | {x['global_total_changes_per_party']} | {x['ideal_balanced_elapsed_reference_seconds']:.6f} | {x['estimated_global_MB']:.6f} |")
    lines+=['','For u=4/8/16, respectively 2/4/8 partitions insert one and the same number delete one; other partitions perform measured idle rounds. For u=32 all sixteen run mixed2; for u=64 all run mixed4. Elapsed reference is the maximum relevant local case mean; traffic is the sum, not always sixteen times a single mixed case. Do not divide again by sixteen or by two.','',
        '## Correctness, optimization and limits','',
        f"All {result['correct_states']} initial/update states were checked element by element against the independent harness oracle. Committed inputs, source hashes, all cache counts and logical inverse restoration passed the per-suite analyzer. Every measured size uses controlled touched-bucket counts and overlap patterns; numerical bucket identities may differ with m. Input histories are identical across network suites, but keys and public hash randomness are fresh. No favorable seed search or hidden retry is used.",'',
        'The latest code uses exact full-polynomial joint multi-exponentiation in a sole process and groups insertions by bucket once. Initial prepared-cache transfer uses public batches of '+str(plans[0]['config']['initial_cache_batch'])+' buckets, independent of arithmetic worker count, amortizing round trips without dropping ciphertexts. Partial final batches are included and complete cache counts are checked. Fresh padding, fresh encryption and the three matching phases remain active. No randomizer-pool work is hidden: that pool is disabled.','',
        'Parameters: delta=100, declared expansion 8, legacy Paillier1024, RR22 SSP44. The internal masking target is not overall computational security. These are not 128-bit security or privacy-composition proofs. Only one partition per instance is executed; copies do not validate sixteen distinct datasets. Global load balance, shared-link contention, routing, state isolation and composition are not tested. Times are elapsed including local communication, not pure CPU times. Three within-session samples are descriptive, not independent-key confidence intervals. No global 2^22 run or superiority over full global RR22 is established.','',
        'Reproduce each profile with scripts/single_partition_model.py --network LAN (or WAN200) --initial-cache-batch '+str(plans[0]['config']['initial_cache_batch'])+' --sizes '+' '.join(map(str,plans[0]['sizes']))+' --output <fresh>, then scripts/analyze_single_partition.py and scripts/analyze_network_profiles.py. Use NET_ADMIN inside the RR22 image.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'profiles':[d['network']['profile'] for d in datasets],
        'correct_states':result['correct_states'],'measured_stages':stages},indent=2))


if __name__=='__main__':main()
