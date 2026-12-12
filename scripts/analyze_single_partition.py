"""Keep local measurements and ideal sixteen-partition projections distinct."""
import argparse,json,hashlib,statistics
from pathlib import Path
from analyze_same_buckets import read,buckets

ALLOCATIONS={4:{'add1':2,'delete1':2,'idle':12},8:{'add1':4,'delete1':4,'idle':8},
             16:{'add1':8,'delete1':8},32:{'mixed2':16},64:{'mixed4':16}}

def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.output);out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json');done=read(root/'complete.json');assert done['passed'] and done['measured_partitions']==1
    network=read(root/'network.json')
    payload_rate=network['target_mbps']/8
    for name,h in plan['input_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
    measured=[];projected=[];initial_projected=[]
    for n in plan['sizes']:
        folder=root/f'N{n}';summary=read(folder/'summary.json');c=read(folder/'config.json')
        assert c['workers']==c['rr22_threads']==1 and c['rr22_ssp']==44
        assert c['network']==network['profile']
        assert summary['exit_codes']=={'S':0,'R':0} and summary['source_sha256']==plan['source_sha256']
        hs=[read(folder/f'{r}-input.json') for r in ('S','R')]
        sm,rm=[read(folder/f'{r}-metrics.json') for r in ('S','R')]
        assert hs==[read(root/f'N{n}-{r}.json') for r in ('S','R')]
        assert all(not x['local_worker_peak_rss_mb_by_pid'] for x in sm+rm)
        baseline=[set(h['initial']) for h in hs];current=[set(x) for x in baseline]
        cells={}
        for day in range(len(plan['labels'])+1):
            if day:
                label=plan['labels'][day-1]
                if label['measured']:assert current==baseline
                for cur,h in zip(current,hs):
                    change=h['updates'][day-1];assert set(change['minus'])<=cur and not cur&set(change['plus'])
                    assert len(buckets(change['minus'],c))==label['delete']
                    assert len(buckets(change['plus'],c))==label['insert']
                    assert len(buckets(change['minus']+change['plus'],c))==label['delete']+label['insert']
                    cur.difference_update(change['minus']);cur.update(change['plus'])
                if not label['measured']:assert current==baseline
            assert rm[day]['intersection']==sorted(current[0]&current[1])
            assert sm[day]['peer_cache_bucket_count']==rm[day]['peer_cache_bucket_count']==c['m']
            assert 'intersection' not in sm[day]
            if day and label['measured']:cells.setdefault(label['case'],[]).append(summary['rows'][day])
        cases={name:{'seconds':statistics.mean(x['seconds'] for x in values),
                     'MB':statistics.mean(x['communication_MB_decimal'] for x in values),
                     'samples_seconds':[x['seconds'] for x in values]} for name,values in cells.items()}
        assert all(len(v)==3 for v in cells.values())
        row={'partition_N_per_party':n,'m_per_partition':c['m'],'local_measurements':cases,
             'network_profile':network['profile'],
             'precomputation_seconds':max(x[0]['offline_initialization']['seconds'] for x in (sm,rm)),
             'precomputation_MB':sum(x[0]['offline_initialization']['sent_bytes'] for x in (sm,rm))/1e6,
             'd0_seconds':summary['rows'][0]['seconds'],'d0_MB':summary['rows'][0]['communication_MB_decimal'],
             'RR22_core_seconds':max(x[0]['rr22']['core_seconds'] for x in (sm,rm))}
        measured.append(row)
        initial_projected.append({'label':'IDEALIZED PROJECTION, NOT MEASURED GLOBAL EXECUTION',
            'global_N_per_party':16*n,'ideal_precomputation_reference_seconds':row['precomputation_seconds'],
            'estimated_global_precomputation_MB':16*row['precomputation_MB'],
            'ideal_online_d0_reference_seconds':row['d0_seconds'],'estimated_global_d0_MB':16*row['d0_MB'],
            'full_duplex_profile_aggregate_payload_lower_bound_seconds':16*row['d0_MB']/(2*payload_rate)})
        for total,allocation in ALLOCATIONS.items():
            assert sum(allocation.values())==16
            counts={'idle':(0,0),'add1':(0,1),'delete1':(1,0),'mixed2':(1,1),'mixed4':(2,2)}
            deletes=sum(count*counts[name][0] for name,count in allocation.items())
            inserts=sum(count*counts[name][1] for name,count in allocation.items())
            assert deletes==inserts==total//2
            MB=sum(count*cases[name]['MB'] for name,count in allocation.items())
            reference=max(cases[name]['seconds'] for name,count in allocation.items() if count)
            projected.append({'label':'IDEALIZED PROJECTION, NOT MEASURED GLOBAL EXECUTION',
                'global_N_per_party':16*n,'global_total_changes_per_party':total,
                'partition_allocation':allocation,'ideal_balanced_elapsed_reference_seconds':reference,
                'estimated_global_MB':MB,'full_duplex_profile_aggregate_payload_lower_bound_seconds':MB/(2*payload_rate),
                'aggregate_bucket_count':16*c['m']})
    data={'measured_partitions':1,'arithmetic_workers_per_party':1,'network':network,'measured':measured,'initial_projected':initial_projected,'projected':projected,'source_sha256':plan['source_sha256']}
    (out/'analysis.json').write_text(json.dumps(data,indent=2)+'\n')
    lines=['# Single-partition measurements and ideal parallel projections','',
           'Only ONE partition is actually executed, with one arithmetic process per party and one native RR22 thread. Two parties run concurrently. All local cache buckets are really constructed, encrypted and exchanged. No sixteen-way global execution is measured.','',
           f"Network: {network['profile']}, target RTT {network['target_rtt_ms']} ms and rate {network['target_mbps']} Mbit/s; observed probe RTT {network['observed_rtt_ms_median']:.3f} ms.",'',
           '| Measured local N per party | Buckets | Precompute (s) | Setup MB | Online d=0 (s) | d=0 bytes (MB) |',
           '|---|---:|---:|---:|---:|---:|']
    for x in measured:lines.append(f"| {x['partition_N_per_party']} | {x['m_per_partition']} | {x['precomputation_seconds']:.6f} | {x['precomputation_MB']:.6f} | {x['d0_seconds']:.6f} | {x['d0_MB']:.6f} |")
    lines+=['','## Idealized initial-stage projections — not experimental results','',
            '| Assumed global N per party | Ideal precompute reference (s) | Estimated setup MB | Ideal online d=0 reference (s) | Estimated d=0 MB |',
            '|---|---:|---:|---:|---:|']
    for x in initial_projected:lines.append(f"| {x['global_N_per_party']} | {x['ideal_precomputation_reference_seconds']:.6f} | {x['estimated_global_precomputation_MB']:.6f} | {x['ideal_online_d0_reference_seconds']:.6f} | {x['estimated_global_d0_MB']:.6f} |")
    lines+=['','Precomputation and online d=0 are separate stages. The precompute reference is the slower local owner, not the sum of the two owners. The online reference assumes independent partition links; it does not model all caches sharing one physical link. RR22 here is run within partitions, not as one monolithic global RR22 instance.', '',
            '## Measured local updates','', '| Local N | Case | Mean elapsed (s) | Mean local communication (MB) |','|---|---|---:|---:|']
    for x in measured:
        for name,v in x['local_measurements'].items():lines.append(f"| {x['partition_N_per_party']} | {name} | {v['seconds']:.6f} | {v['MB']:.6f} |")
    lines+=['','Case definitions: idle=0 changes; add1=one insertion; delete1=one deletion; mixed2=one deletion plus one insertion; mixed4=two deletions plus two insertions. Counts are per party. Each case has three within-session measurements and a real inverse update restoring the logical baseline. Keys and OT state are not rolled back.','',
            '## Idealized global update projections — not experimental results','',
            '| Assumed global N per party | Assumed global changes per party | Ideal balanced elapsed reference (s) | Estimated global communication (MB) | Full-duplex profile-rate payload lower bound (s) |',
            '|---|---:|---:|---:|---:|']
    for x in projected:lines.append(f"| {x['global_N_per_party']} | {x['global_total_changes_per_party']} | {x['ideal_balanced_elapsed_reference_seconds']:.6f} | {x['estimated_global_MB']:.6f} | {x['full_duplex_profile_aggregate_payload_lower_bound_seconds']:.6f} |")
    lines+=['','The reference takes the maximum measured local case time under the prescribed balanced allocation. For global u=16, eight partitions insert one and eight delete one per party. For u=32 all sixteen perform mixed2; for u=64 all perform mixed4. For u=4/8 the remaining partitions execute measured idle rounds. Allocations are assumptions, not evidence that random updates balance this way.','',
            'Communication is the sum of assumed local instances, not measured global traffic. Shared bandwidth, simultaneous socket contention, coordination, CPU frequency changes and slowest-partition imbalance are not simulated. The local elapsed reference already includes local communication and is neither a CPU-only time nor a guaranteed global bound. The payload serialization column is a separate loose ideal-link lower bound, not a runtime prediction: total bidirectional MB divided by twice the declared Mbit/s rate divided by eight. A shared aggregate budget instead gives MB/(rate/8) seconds; directional imbalance and framing can increase either bound. Actual netem queue configuration and probe evidence are recorded separately.','',
            'The model assumes disjoint consistently routed data partitions with independent keys, fresh randomness and protocol states. It does not copy the same data/ciphertexts/OT tapes sixteen times. Global intersections must be recombined correctly. Aggregate bucket count is 16*m_local and can differ from a monolithic bucket-count rule. Partition cardinalities must either be permitted leakage or appropriately padded; padding costs are not simulated. This is a partitioned protocol variant requiring its own composition argument, not a measurement of monolithic RR22 or PUPSI.','',
            'Independent partition processes could also overlap garbling/OT work that remains serial within each local instance. This differs from the earlier implementation using sixteen arithmetic workers inside one owner session. Such end-to-end partition parallelism is assumed here, not actually executed or validated at global scale.','',
            'Local RR22 SSP44 reserves four union-bound bits for sixteen instances targeting SSP40. PUPSI internal parameter inequalities and actual overflow checks remain active; Paillier1024 is a legacy performance profile. These samples do not establish 128-bit security, random-update load balance or superiority over full global RR22. Each global initial size in the projection tables is sixteen times its actually measured local size.','',
            'The analyzer checks that every local changed element occupies a distinct affected bucket in every measured size. Touched-bucket counts and overlap patterns are controlled; numerical bucket IDs may differ because m differs. This does not assert matching bucket identities across sizes.','',
            'Reproduce with scripts/single_partition_model.py --network '+network['profile']+' --initial-cache-batch '+str(plan['config']['initial_cache_batch'])+' --sizes '+' '.join(map(str,plan['sizes']))+' --output <fresh> inside the RR22 image with NET_ADMIN. Analyze with scripts/analyze_single_partition.py. Initial cache preparation can be slow because it too uses only one arithmetic process per party.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps(data,indent=2))

if __name__=='__main__':main()
