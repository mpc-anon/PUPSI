"""Compare cached PUPSI updates with full RR22 on identical updated sets."""
import argparse,json,hashlib,statistics
from pathlib import Path
from analyze_same_buckets import read

def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--analysis',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.analysis)
    measured=read(out/'analysis.json');plan=read(root/'plan.json')
    assert plan['rr22_update_baseline']
    rows=[];verified=0
    for n in plan['sizes']:
        hs=[read(root/f'N{n}/{r}-input.json') for r in ('S','R')]
        receiver=read(root/f'N{n}/R-metrics.json')
        base=root/'rr22-reruns'/f'N{n}';runs=read(base/'summary.json')
        assert len(runs)==len(plan['cases'])*plan['repetitions']
        for run in runs:
            idx=next(i for i,l in enumerate(plan['round_labels']) if l['purpose']=='measured' and l['u']==run['u'] and l['rep']==run['rep'])
            expected_sets=[]
            for role,h in zip(('S','R'),hs):
                change=h['updates'][idx]
                values=(set(h['initial'])-set(change['minus']))|set(change['plus']);expected_sets.append(values)
                path=base/f'u{run["u"]}'/f'{role}.csv'
                assert set(path.read_text().splitlines())==values
                assert hashlib.sha256(path.read_bytes()).hexdigest()==run['input_sha256'][role]
            folder=base/run['folder'];s,r=[read(folder/f'{role}.json') for role in ('S','R')]
            assert s['ssp']==r['ssp']==40 and s['threads']==r['threads']==4
            assert s['set_size']==r['set_size']==n
            assert 'intersection_size' not in s and not (folder/'S.out').exists()
            assert s['sent_bytes']==r['received_bytes'] and r['sent_bytes']==s['received_bytes']
            output=set((folder/'R.out').read_text().splitlines())
            assert output==expected_sets[0]&expected_sets[1]==set(receiver[idx+1]['intersection'])
            assert abs(run['protocol_seconds']-max(s['core_seconds'],r['core_seconds']))<1e-9
            assert abs(run['MB']-(s['sent_bytes']+r['sent_bytes'])/1e6)<1e-9
            verified+=1
        for u in [x[1] for x in plan['cases']]:
            cached=next(x for x in measured['cells'] if x['total_per_party']==u)[str(n)]
            items=[x for x in runs if x['u']==u];assert len(items)==plan['repetitions']
            rr_time=statistics.mean(x['protocol_seconds'] for x in items);rr_MB=statistics.mean(x['MB'] for x in items)
            rows.append({'initial_size':n,'total_changes_per_party':u,
                         'PUPSI_update_seconds':cached['mean_seconds'],'PUPSI_update_MB':cached['mean_MB'],
                         'RR22_full_PSI_seconds':rr_time,'RR22_full_PSI_MB':rr_MB,
                         'RR22_wrapper_seconds':statistics.mean(x['wrapper_wall_seconds'] for x in items),
                         'PUPSI_less_communication':cached['mean_MB']<rr_MB,
                         'PUPSI_less_protocol_time':cached['mean_seconds']<rr_time,
                         'RR22_core_samples':[x['protocol_seconds'] for x in items]})
    result={'verified_RR22_runs':verified,'rows':rows,'comparison':'resident-state PUPSI round vs native RR22 init/run/flush; wrapper I/O excluded from primary RR22 timing'}
    (out/'rr22-comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Small updates versus a full RR22 rerun','',
           'Each baseline uses the exact sets after the corresponding cached update. Both protocols must produce the same element-level intersection. u is total deletions plus insertions per party, split equally. Rows are means of three runs/rounds.','',
           '| Initial N per party | u per party | PUPSI update (s) | RR22 full PSI core (s) | PUPSI (MB) | RR22 (MB) | Less communication? | Less protocol time? |',
           '|---|---:|---:|---:|---:|---:|---|---|']
    for x in rows:lines.append(f"| {x['initial_size']} | {x['total_changes_per_party']} | {x['PUPSI_update_seconds']:.6f} | {x['RR22_full_PSI_seconds']:.6f} | {x['PUPSI_update_MB']:.6f} | {x['RR22_full_PSI_MB']:.6f} | {'Yes' if x['PUPSI_less_communication'] else 'No'} | {'Yes' if x['PUPSI_less_protocol_time'] else 'No'} |")
    lines+=['','Timing is elapsed protocol time including communication, not isolated CPU-only work. PUPSI uses resident state and includes the complete target update, excluding original initialization and complete-output serialization. RR22 core includes native protocol init/run/flush, excluding file reads, connection establishment, input-size exchange, process startup and output-file writing; wrapper timings are retained separately. RR22 is freshly rerun per sample, including its native correlation setup. PUPSI retains its existing OT state.','',
            'RR22 uses four native threads per party; PUPSI uses sixteen arithmetic worker processes per party and still has serial Python stages. This compares the recorded configurations, not equal CPU allocations or the fastest possible implementations. Both run on the same host and shaped LAN, sequentially to avoid benchmark contention.','',
            'Statistics are three within-session PUPSI rounds per cell versus three fresh native RR22 instances per cell. Different keys, runtime drift and implementation language remain confounders. Paillier-1024 is a legacy profile and RR22 SSP40 does not make the full combination 128-bit secure. No general superiority or asymptotic crossover is established by these samples.','',
            f'All {verified} full-RR22 outputs, input hashes, socket counters and corresponding PUPSI intersections were independently verified. Initialization and baseline-restoration costs are separately recorded in report.md. Communication uses library/application byte counters, excluding TCP/IP headers.']
    (out/'rr22-comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
