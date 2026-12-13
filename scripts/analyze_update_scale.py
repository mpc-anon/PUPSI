"""Audit complete raw update-scale suites; summarize measured targets only."""
import argparse
import csv
import hashlib
import json
import statistics
from pathlib import Path
from evidence_helpers import hash_range


def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')


def analyze(root,out,allow_partial=False):
    out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json')
    complete=(root/'complete.json').is_file()
    if not allow_partial:assert complete,'Full protocol suite has not finished'
    commitments=read(root/'pre-seed-commitments.json')
    for name,h in commitments['initial_files_sha256'].items():assert sha(root/name)==h
    assert sha(root/'candidate-pools.json')==commitments['candidate_pools_sha256']
    for name,h in plan['input_sha256'].items():assert sha(root/name)==h
    selected=read(root/'selection.json');assert selected['hash_seed']==plan['config']['hash_seed']
    capacity=read(root/'capacity.json')
    resident=plan.get('reuse_network_session',False)
    offline=plan.get('offline_update_preparation',False)
    state_count=len(plan['labels'])+1
    groups=['resident'] if resident else plan['networks']
    expected_instances={(p,n) for p in groups for n in plan['sizes']}
    instances=read(root/'progress.json') if (root/'progress.json').is_file() else []
    seen={(i['network'],i['N']) for i in instances}
    assert len(seen)==len(instances) and seen<=expected_instances
    if complete:assert seen==expected_instances
    records=[];stages=[];checked=0;networks={};network_phase_probes=[]
    for instance in instances:
        group,n=instance['network'],instance['N']
        folder=root/group/f'N{n}'
        summary=read(folder/'summary.json');c=read(folder/'config.json')
        assert summary['exit_codes']=={'S':0,'R':0}
        assert summary['source_sha256']==plan['source_sha256']
        assert c['workers']==c['rr22_threads']==1 and c['rr22_ssp']==44
        assert c['initial_psi']=='rr22' and not c['preset_initial_state']
        assert c['nmax']==n+64 and c['m']==8*(n+64)//100
        assert c['hash_seed']==plan['config']['hash_seed']
        assert c['network']==(plan['networks'][0] if resident else group)
        sm,rm=(read(folder/f'{r}-metrics.json') for r in ('S','R'))
        hs=[read(root/f'N{n}-{r}.json') for r in ('S','R')]
        assert hs==[read(folder/f'{r}-input.json') for r in ('S','R')]
        base=[set(h['initial']) for h in hs];current=[set(s) for s in base]
        assert len(base[0])==len(base[1])==n and len(base[0]&base[1])==n//2
        assert len(sm)==len(rm)==len(summary['rows'])==state_count
        assert len(capacity[str(n)])==state_count
        baseline_intersection=base[0]&base[1]
        for day in range(state_count):
            if day:
                label=plan['labels'][day-1]
                if label['measured']:assert current==base
                for cur,h in zip(current,hs):
                    u=h['updates'][day-1]
                    assert len(u['minus'])==label['delete'] and len(u['plus'])==label['insert']
                    assert set(u['minus'])<=cur and not cur.intersection(u['plus'])
                    cur.difference_update(u['minus']);cur.update(u['plus'])
                    assert len(cur)<=c['nmax']
                if not label['measured']:assert current==base
                assert capacity[str(n)][day]['touched_buckets_per_party']==label['u']
                assert capacity[str(n)][day]['overlapping_touched_buckets']==label['u']//2
            expected=current[0]&current[1]
            assert len(rm[day]['intersection'])==len(expected) and set(rm[day]['intersection'])==expected
            assert 'intersection' not in sm[day]
            assert sm[day]['peer_cache_bucket_count']==rm[day]['peer_cache_bucket_count']==c['m']
            assert not sm[day]['local_worker_peak_rss_mb_by_pid'] and not rm[day]['local_worker_peak_rss_mb_by_pid']
            row=summary['rows'][day]
            assert row['correct'] and row['intersection_size']==len(expected)
            assert row['seconds']==max(sm[day]['seconds'],rm[day]['seconds'])
            assert row['sent_bytes_all_roles']==sm[day]['sent_bytes']+rm[day]['sent_bytes']
            if day and offline:
                for stream in (sm,rm):
                    v=stream[day]
                    assert abs(v['seconds']-v['local_update_preparation_seconds']-v['update_readiness_sync_seconds']-v['online_only_seconds'])<1e-7
                    assert v['sent_bytes']==v['update_readiness_sent_bytes']+v['online_only_sent_bytes']
                    assert v['fully_prepared_update_buckets']==label['u']
                assert row['online_update_seconds']==max(sm[day]['online_only_seconds'],rm[day]['online_only_seconds'])
                assert row['online_update_communication_MB_decimal']==(sm[day]['online_only_sent_bytes']+rm[day]['online_only_sent_bytes'])/1e6
            if day and resident:
                assert sm[day]['update_network_profile']==rm[day]['update_network_profile']==plan['labels'][day-1]['network']
                if 'benchmark_network_evidence' in sm[day]:
                    evidence=sm[day]['benchmark_network_evidence']
                    assert evidence['profile']==sm[day]['update_network_profile']
                    networks[evidence['profile']]=evidence
                    network_phase_probes.append({'N_per_party':n,'state':day,'profile':evidence['profile'],'evidence':evidence})
            assert max(x['maximum_bucket_occupancy'] for x in capacity[str(n)])<=100
            checked+=1
        assert current[0]&current[1]==baseline_intersection
        for role,stream in (('S',sm),('R',rm)):
            write(out/f'N{n}-{role}-metrics-compact.json',[
                {k:v for k,v in row.items() if k not in ('intersection','prepared_update_example')}
                for row in stream])
        for profile,kind,u in ((p,k,u) for p in (plan['networks'] if resident else [group]) for k in plan['kinds'] for u in plan['update_sizes']):
                days=[i+1 for i,l in enumerate(plan['labels']) if l['measured'] and l['kind']==kind and l['u']==u and (not resident or l['network']==profile)]
                assert len(days)==3
                times=[max(sm[d]['seconds'],rm[d]['seconds']) for d in days]
                comm=[(sm[d]['sent_bytes']+rm[d]['sent_bytes'])/1e6 for d in days]
                cell={'network':profile,'N_per_party':n,'kind':kind,'u_per_party':u,
                    'deletions_per_party':plan['labels'][days[0]-1]['delete'],
                    'insertions_per_party':plan['labels'][days[0]-1]['insert'],
                    'touched_buckets_per_party':u,'samples':3,'target_days':days,
                    'samples_elapsed_seconds':times,'mean_elapsed_seconds':statistics.mean(times),
                    'min_elapsed_seconds':min(times),'max_elapsed_seconds':max(times),
                    'samples_total_MB':comm,'mean_total_MB':statistics.mean(comm),
                    'mean_S_seconds':statistics.mean(sm[d]['seconds'] for d in days),
                    'mean_R_seconds':statistics.mean(rm[d]['seconds'] for d in days),
                    'mean_S_sent_MB':statistics.mean(sm[d]['sent_bytes']/1e6 for d in days),
                    'mean_R_sent_MB':statistics.mean(rm[d]['sent_bytes']/1e6 for d in days)}
                if offline:
                    online=[max(sm[d]['online_only_seconds'],rm[d]['online_only_seconds']) for d in days]
                    prep=[max(sm[d]['local_update_preparation_seconds'],rm[d]['local_update_preparation_seconds']) for d in days]
                    cell.update(samples_online_seconds=online,mean_online_seconds=statistics.mean(online),
                        min_online_seconds=min(online),max_online_seconds=max(online),
                        samples_local_preparation_seconds=prep,mean_local_preparation_seconds=statistics.mean(prep),
                        min_local_preparation_seconds=min(prep),max_local_preparation_seconds=max(prep),
                        mean_S_online_seconds=statistics.mean(sm[d]['online_only_seconds'] for d in days),
                        mean_R_online_seconds=statistics.mean(rm[d]['online_only_seconds'] for d in days),
                        mean_S_preparation_seconds=statistics.mean(sm[d]['local_update_preparation_seconds'] for d in days),
                        mean_R_preparation_seconds=statistics.mean(rm[d]['local_update_preparation_seconds'] for d in days),
                        mean_S_online_MB=statistics.mean(sm[d]['online_only_sent_bytes']/1e6 for d in days),
                        mean_R_online_MB=statistics.mean(rm[d]['online_only_sent_bytes']/1e6 for d in days),
                        mean_readiness_sync_seconds=statistics.mean(max(sm[d]['update_readiness_sync_seconds'],rm[d]['update_readiness_sync_seconds']) for d in days),
                        mean_online_MB=statistics.mean((sm[d]['online_only_sent_bytes']+rm[d]['online_only_sent_bytes'])/1e6 for d in days),
                        mean_readiness_MB=statistics.mean((sm[d]['update_readiness_sent_bytes']+rm[d]['update_readiness_sent_bytes'])/1e6 for d in days))
                records.append(cell)
        if offline:
            for role,stream in (('S',sm),('R',rm)):
                fixture=stream[1]['prepared_update_example']
                assert fixture['synthetic_fixture_only']
                for item in fixture['examples']:
                    assert len(item['polynomial_coefficients'])==len(item['encrypted_coefficients'])==101
                    assert all(0<x<fixture['public_modulus']**2 for x in item['encrypted_coefficients'])
                    q=2**255-19
                    for value in item['contents']:
                        alpha=hash_range(b'PUPSI-H-v1'+bytes.fromhex(c['hash_seed']),value.encode(),q//3)
                        evaluated=0
                        for coefficient in reversed(item['polynomial_coefficients']):evaluated=(evaluated*alpha+coefficient)%q
                        assert evaluated==0
                write(out/f'N{n}-{role}-prepared-example.json',fixture)
        effective_bootstrap=(plan['networks'][-1] if resident and not plan.get('reset_bootstrap_network_per_size',False)
                             and n!=plan['sizes'][0] else c['network'])
        bootstrap_probe=root/group/f'N{n}-bootstrap-network.json'
        if bootstrap_probe.is_file():assert read(bootstrap_probe)['profile']==effective_bootstrap
        stages.append({'group':group,'configured_initial_network_label':c['network'],
            'effective_bootstrap_network':effective_bootstrap,
            'bootstrap_network_evidence':'per-size probe' if bootstrap_probe.is_file() else 'inferred from the recorded public qdisc schedule; not a new per-size bootstrap probe',
            'N_per_party':n,'buckets':c['m'],
            'precomputation_seconds':max(sm[0]['offline_initialization']['seconds'],rm[0]['offline_initialization']['seconds']),
            'online_d0_seconds':summary['rows'][0]['seconds'],'online_d0_MB':summary['rows'][0]['communication_MB_decimal']})
        if not resident:networks[group]=read(root/group/'network.json')
    if complete:
        status=read(root/'complete.json')
        assert status['passed'] and checked==status['states']==state_count*len(expected_instances)
        assert len(records)==9*len(plan['networks'])*len(plan['sizes'])
        if resident:assert len(network_phase_probes)==len(plan['networks'])*len(plan['sizes'])
    result={'complete':complete,'scope':'Actual one-partition measurements; no global projections.',
        'raw_elementwise_states_rechecked':checked,'instances':instances,'network_evidence':networks,
        'network_phase_probes':network_phase_probes,
        'preparation_and_initialization':stages,'measured_updates':records,
        'source_sha256':plan['source_sha256'],'runner_sha256':plan['runner_sha256'],
        'controlled_workload':'Same seed-adaptive selected updates across sizes/profiles; candidates committed before the single seed. Touched counts u and owner overlap u/2. Not unbiased random routing.',
        'statistics':'Mean of three within-session target rounds; per-round max owner elapsed; sum sent bytes. Inverses excluded from target means, exact outputs audited.',
        'pure_CPU_time_measured':False,'offline_update_preparation':offline,'reuse_network_session':resident,
        'bootstrap_profile_reset_per_size':plan.get('reset_bootstrap_network_per_size',False),
        'bootstrap_bookkeeping_note':('Legacy resident runner retained the previous final WAN profile during later initializations, despite a LAN config label. Effective bootstrap profiles are inferred and explicitly recorded; update profiles are independently reset/probed and their measurements are unchanged. Published runner now resets/probes before every initialization.'
            if resident and not plan.get('reset_bootstrap_network_per_size',False) else 'Bootstrap profile explicitly reset/probed before every size.')}
    write(out/'analysis.json',result)
    with (out/'updates.csv').open('w',newline='',encoding='utf-8') as f:
        fields=[k for k,v in records[0].items() if not isinstance(v,list)] if records else []
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(records)
    lines=['# Real update-scale measurements: 16, 32 and 64 changes','',
        '**'+('COMPLETE' if complete else 'PARTIAL / IN PROGRESS')+' actual one-partition suite.**',
        '',f'{checked} complete intersection states rechecked element by element against independent set intersection.','',
        'Each owner runs one arithmetic process; initial RR22 uses one thread per owner. Owners execute concurrently. All updates follow actual RR22 O0 and complete cache exchange. Precomputation and d=0 are excluded from update timers. No cloud or preset intersection.','',
        '**Bootstrap bookkeeping:** '+result['bootstrap_bookkeeping_note'],'',
        '| Network | Actual initial N per party | Workload | Changes u per party | Local prep (s) | Online (s) | Full round (s) | Online bidirectional MB |',
        '|---|---:|---|---:|---:|---:|---:|---:|']
    for r in records:
        lines.append(f"| {r['network']} | {r['N_per_party']} | {r['kind']} | {r['u_per_party']} | {r.get('mean_local_preparation_seconds',0):.6f} | {r.get('mean_online_seconds',r['mean_elapsed_seconds']):.6f} | {r['mean_elapsed_seconds']:.6f} | {r.get('mean_online_MB',r['mean_total_MB']):.6f} |")
    lines+=['','u is deletions plus insertions PER PARTY. Insertion/deletion workloads change u elements; mixed workloads delete u/2 and insert u/2. Each component is half shared and half owner-private. The three kinds are distinct curves.','',
        'Each mean uses three target rounds within a session, each followed by a real inverse returning to the logical baseline. Keys/randomness/OT state advance normally. Error ranges describe those samples, not independent-key confidence intervals.','',
        'Full-round elapsed includes current-batch polynomial reconstruction, fresh encryption, evaluation, decryption, matching/OT, transfers, waiting, synchronization and incremental output maintenance. In the explicitly prepared profile, the separately measured online interval excludes locally completed preparation as defined below. Full sorted output serialization and the independent harness oracle are outside timers. CPU-only computation is not separately measured. MB=10^6 serialized application bytes, excluding TCP/IP headers, ACKs and retransmissions.','',
        '## Workload control and bounds','',
        'Initial sets and finite candidate pools are committed before a single public hash seed. A deterministic greedy selection then chooses distinct affected buckets at every initial size; seed failures are preserved, not retried. This is an explicitly seed-adaptive controlled workload, not an unbiased random-update distribution. The same histories/public routing seed are used across network profiles, while session keys and cryptographic coins are fresh.','',
        'nmax=N+64 supports actual pure insertion of 64 elements; delta=100 and m=floor(8*nmax/100). These bucket counts differ slightly from the earlier small-update suite using nmax=N+1. Touched bucket count per owner equals u; the two owners\' affected bucket sets overlap by u/2. All selected changed elements occupy distinct relevant buckets. Raw capacity/state checks and exact output comparisons are retained.','',
        '## Explicit update preparation boundary and cache reuse','',
        'When offline_update_preparation is true, both owners finish current-update padded polynomials, fresh coefficient encryption, candidate hashes/bucket indices, masks and mask encryption, and coefficient-message serialization BEFORE a readiness barrier. This includes the receiver\'s later insertion snapshot. Online clocks start only after this barrier. New online message-dependent evaluation, decryption, matching/OT, cache publication/installation and incremental result maintenance remain online.','',
        'Each owner\'s full round equals its local preparation + readiness synchronization + online elapsed. These are separately measured, not estimated by subtracting independently maximized components. Readiness traffic is separately retained; online communication excludes it, while full communication retains it. Independently maximizing each phase across owners need not make the three reported phase maxima sum exactly to the full-round maximum.','',
        'With reuse_network_session enabled, each size initializes ONCE under the first network, then performs the public LAN/WAN update phases in the same resident session. Logical inputs return to baseline through real inverses. Cache state, keys and evolving OT state persist; there is no snapshot rollback or reuse of one-time masks. Environment shaping/probes and their control barriers are outside update clocks and recorded as benchmark control, not protocol work. No second-network d=0 measurement is claimed for this new suite.','',
        'Prepared coefficient bundles bind to the owner, key and expected bucket snapshot and are consumed once. Synthetic example JSONs show one prepared polynomial/encrypted vector per owner for illustration; repeated viewing is allowed, but the live measurements do not replay the same random materials. Secret keys, mask values and OT tapes are not exported. Inputs, public routing and untouched initial caches can be reused across targets. Cross-restart secret-state/cache persistence is not implemented.','',
        'The original summary notes are generic descriptions of default/legacy branches, not an execution trace. For this prepared profile, offline_update_preparation, the explicit per-role boundary fields and the corresponding summary columns define the actual timing scope.','',
        'Paillier1024 is an explicit legacy performance profile, not 128-bit computational-security evidence. RR22 SSP44 and one native thread. Container-local tc netem: LAN target RTT 0.2 ms/1000 Mbit/s, WAN200 target RTT 80 ms/200 Mbit/s. No sixteen-partition projection or global performance claim is made.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--suite',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--allow-partial',action='store_true');a=p.parse_args()
    data=analyze(a.suite,a.output,a.allow_partial)
    print(json.dumps({'complete':data['complete'],'states':data['raw_elementwise_states_rechecked'],
        'cells':len(data['measured_updates'])},indent=2))


if __name__=='__main__':main()
