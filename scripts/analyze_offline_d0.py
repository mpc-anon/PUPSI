import argparse,json,hashlib,statistics
from pathlib import Path
from analyze_same_buckets import read,buckets

def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.output);out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json');done=read(root/'complete.json');lo,hi=plan['sizes'];m=plan['config']['m'];repetitions=plan['repetitions'];sizes=[x[1] for x in plan['cases']];days=2*len(sizes)*repetitions
    assert done=={'all_passed':True,'instances':2,'measured_updates':2*len(sizes)*repetitions,'restoration_updates':2*len(sizes)*repetitions,'states':2*(days+1),'cloud_baseline_states':0}
    for name,h in plan['input_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
    initial=[];rows=[];outputs={};phase_sets={};configs={};histories={}
    for n in (lo,hi):
        folder=root/f'N{n}';c=read(folder/'config.json');configs[n]=c
        summary=read(folder/'summary.json');sm,rm=[read(folder/f'{r}-metrics.json') for r in ('S','R')]
        hs=[read(folder/f'{r}-input.json') for r in ('S','R')]
        histories[n]=hs
        assert hs==[read(root/f'committed-N{n}-{r}.json') for r in ('S','R')]
        assert summary['exit_codes']=={'S':0,'R':0} and summary['source_sha256']==plan['source_sha256']
        assert c['initial_cache_offline'] and c['workers']==16 and c['m']==m and c['delta']==100
        assert not c['preset_initial_state'] and 'preset_initial_intersection' not in hs[1]
        assert len(sm)==len(rm)==days+1 and all('intersection' not in x for x in sm)
        assert all(x[0]['offline_initialization']['prepared_buckets']==m and x[0]['offline_initialization']['coefficient_encryptions']==m*101 for x in (sm,rm))
        assert all('encryption_worker_seconds' not in x[0]['components'] for x in (sm,rm))
        assert 'intersection_size' not in sm[0]['rr22'] and rm[0]['rr22']['intersection_size']==lo//2
        assert sm[0]['rr22']['sent_bytes']==rm[0]['rr22']['received_bytes']
        assert rm[0]['rr22']['sent_bytes']==sm[0]['rr22']['received_bytes']
        initial.append({'n0':n,'precomputation_seconds':max(x[0]['offline_initialization']['seconds'] for x in (sm,rm)),
                        'd0_seconds':summary['rows'][0]['seconds'],'d0_MB':summary['rows'][0]['communication_MB_decimal'],
                        'RR22_core_seconds':max(x[0]['rr22']['core_seconds'] for x in (sm,rm)),
                        'exchange_seconds':max(x[0]['components']['rr22_cache_preparation_seconds'] for x in (sm,rm))})
        current=[set(h['initial']) for h in hs];baseline=[set(x) for x in current];outputs[n]=[]
        for day in range(days+1):
            if day:
                label=plan['round_labels'][day-1]
                if label['purpose']=='measured':assert current==baseline
                for cur,h in zip(current,hs):
                    change=h['updates'][day-1];assert set(change['minus'])<=cur and not cur&set(change['plus'])
                    assert len(change['minus'])==len(change['plus'])==label['u']//2
                    cur.difference_update(change['minus']);cur.update(change['plus']);assert len(cur)==n
                if label['purpose']!='measured':assert current==baseline
            assert rm[day]['intersection']==sorted(current[0]&current[1]);outputs[n].append(rm[day]['intersection'])
            assert sm[day]['peer_cache_bucket_count']==rm[day]['peer_cache_bucket_count']==m
            if not day or label['purpose']!='measured':continue
            phases={}
            for role,h,record in zip(('S','R'),hs,(sm[day],rm[day])):
                change=h['updates'][day-1];minus,plus=[buckets(change[k],c) for k in ('minus','plus')]
                phases[role]={'minus':minus,'plus':plus}
                expected=len(set(minus)|set(plus)) if role=='S' else len(minus)+len(plus)
                assert record['components']['refreshed_buckets']==expected
            key=(label['u'],label['rep'])
            if key in phase_sets:assert phases==phase_sets[key]
            else:phase_sets[key]=phases
            row=summary['rows'][day]
            assert abs(row['seconds']-max(sm[day]['seconds'],rm[day]['seconds']))<1e-9
            rows.append({'n0':n,**label,'seconds':row['seconds'],'MB':row['communication_MB_decimal'],'phase_buckets':phases})
    assert outputs[lo]==outputs[hi]
    for k in (0,1):assert histories[lo][k]['updates']==histories[hi][k]['updates']
    for key in plan['config']:assert configs[lo][key]==configs[hi][key]
    cells=[]
    for u in sizes:
        cell={'total_per_party':u,'delete':u//2,'insert':u//2}
        for n in (lo,hi):
            group=[x for x in rows if x['n0']==n and x['u']==u];assert len(group)==repetitions
            cell[str(n)]={'mean_seconds':statistics.mean(x['seconds'] for x in group),'seconds':[x['seconds'] for x in group],'mean_MB':statistics.mean(x['MB'] for x in group)}
        cells.append(cell)
    data={'verified':done,'initialization':initial,'cells':cells,'measured_rows':rows,'source_sha256':plan['source_sha256']}
    (out/'analysis.json').write_text(json.dumps(data,indent=2)+'\n')
    lines=['# Precomputation, online initialization and controlled updates','',
           f'Initial set sizes are {lo:,} and {hi:,} per party. Both use m={m:,}, delta=100 and 16 worker processes per party. Real RR22 computes O0; no oracle output or cloud is supplied to the protocol. The two groups have identical update elements, per-phase affected bucket ID sets and intersection histories.','',
           '| Initial size per party | Precomputation (s) | Online d=0 (s) | RR22 core (s) | Cache exchange (s) |',
           '|---|---:|---:|---:|---:|']
    for x in initial:lines.append(f"| {x['n0']} | {x['precomputation_seconds']:.6f} | {x['d0_seconds']:.6f} | {x['RR22_core_seconds']:.6f} | {x['exchange_seconds']:.6f} |")
    lines+=['','Precomputation includes key generation, offline public-key/base-OT exchanges, local bucket polynomials and fresh coefficient encryption. Online timing restarts after both parties finish preparation and covers RR22, complete prepared-cache exchange and synchronization. Precomputation is retained as a separate cost.','',
            f'| Total changes per party | Deletions + insertions | N={lo} mean (s) | N={hi} mean (s) |',
            '|---|---|---:|---:|---:|']
    for x in cells:lines.append(f"| {x['total_per_party']} | {x['delete']} + {x['insert']} | {x[str(lo)]['mean_seconds']:.6f} | {x[str(hi)]['mean_seconds']:.6f} |")
    lines+=['',f'Each cell contains {repetitions} within-session measurements, one independent key/session instance per initial size. Each target is one update round starting from the original logical sets; real inverse updates restore the baseline afterward. Restoration costs are retained separately, not included in the target means. Keys, ciphertext randomness and OT counters are never rolled back.','',
            'The receiver refreshes deletion and insertion buckets in separate phases; a bucket touched in both phases is counted twice. The sender refreshes their union. Both full phase bucket ID sets and actual refresh counts are verified, not only their cardinalities. Updates use the real d=0 intersection and peer cache, preserving unaffected entries.','',
            'Update timing includes bucket refresh, fresh encryption, encrypted evaluation, decryption, private matching, OT, communication, synchronization and incremental intersection maintenance. It excludes initialization, complete-output export, JSON writing and the independent oracle. The encryption/evaluation/decryption pool has 16 processes per party; update-polynomial construction remains in the parent, and Python garbling, OT and communication are not all parallelized. Both parties share one host.','',
            f"All {done['states']} actual state outputs and baseline restorations passed independent element-level oracle checks. Differences must not be interpreted as a proof of constant time or statistical significance. The result is conditional on the fixed bucket configuration, affected bucket sets, cryptographic parameters, hardware and network.",'',
            'Parameters: Paillier-1024 is an explicit legacy performance profile; RR22 SSP=40, four native threads; PUPSI internal masking budget=128; LAN target RTT 0.2 ms / 1 Gbit/s; randomizer pools disabled. This combination is not a 128-bit computational/statistical security claim. Current cache reuse is within-session, not persistence across process restarts.','',
            'Reproduce with Dockerfile.rr22 and scripts/compare_rr22_mixed.py --offline-initialization --sizes <small> <large> --update-sizes <totals> --repetitions <count> --output <fresh-directory>, using NET_ADMIN. Analyze with scripts/analyze_offline_d0.py.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps({'initialization':initial,'cells':cells},indent=2))

if __name__=='__main__':main()
