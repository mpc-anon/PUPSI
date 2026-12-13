"""Independently audit full raw active-cache runs and export small public evidence."""
import argparse
import csv
import hashlib
import json
import math
import shutil
import statistics
from pathlib import Path

from evidence_helpers import buckets, hash_range, read
from update_scale_benchmark import write


def fingerprint(values):
    # Independent implementation of the documented sorted UTF-8-line format.
    digest=hashlib.sha256()
    for value in sorted(values):digest.update((value+'\n').encode())
    return {'size':len(values),'sorted_utf8_lines_sha256':digest.hexdigest()}


def close(a,b):
    if not math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-9):
        raise ValueError(f'inconsistent scalar measurement: {a} vs {b}')


def audit(root, output):
    done=read(root/'complete.json');plan=read(root/'plan.json');analysis=read(root/'analysis.json')
    assert done['passed'] and done['instances']==len(plan['sizes'])
    progress={x['N']:x for x in read(root/'progress.json')}
    total_states=0;initial=[];roots=0;cells=[]
    output.mkdir(parents=True,exist_ok=False)
    for n in plan['sizes']:
        folder=root/f'N{n}';cfg=read(folder/'config.json');summary=read(folder/'summary.json')
        streams={r:read(folder/f'{r}-metrics.json') for r in ('S','R')}
        histories={r:read(folder/f'{r}-input.json') for r in ('S','R')}
        assert summary['exit_codes']=={'S':0,'R':0} and summary['status']=='passed'
        assert summary['source_sha256']==plan['source_sha256']
        assert cfg['initial_psi']=='rr22' and not cfg.get('preset_initial_state',False)
        assert cfg['benchmark_compact_outputs'] and cfg['offline_update_preparation'] and cfg['workers']==1
        assert cfg['delta']==100 and cfg['nmax']==n+64 and cfg['m']==8*(n+64)//100
        assert cfg['days']==len(plan['labels'])
        active=cfg['benchmark_active_buckets'];assert len(active)==192
        coverage=sorted({j for h in histories.values() for change in h['updates']
                         for phase in ('minus','plus') for j in buckets(change[phase],cfg)})
        assert active==coverage==read(root/f'N{n}-coverage.json')['active_buckets']
        for r in ('S','R'):
            assert hashlib.sha256((folder/f'{r}-input.json').read_bytes()).hexdigest()==progress[n]['input_sha256'][r]
            assert len(histories[r]['initial'])==n and 'preset_initial_intersection' not in histories[r]
            assert streams[r][0]['rr22']['set_size']==streams[r][0]['rr22']['peer_size']==n
            assert streams[r][0]['rr22']['threads']==1 and streams[r][0]['rr22']['ssp']==44
            assert streams[r][0]['offline_initialization']['prepared_buckets']==len(active)
            assert streams[r][0]['offline_initialization']['coefficient_encryptions']==101*len(active)
            assert len(streams[r])==cfg['days']+1
        for a,b in (('S','R'),('R','S')):
            assert streams[a][0]['rr22']['sent_bytes']==streams[b][0]['rr22']['received_bytes']
        current={r:set(h['initial']) for r,h in histories.items()}
        assert len(current['S'] & current['R'])==n//2
        # Independently retain complete contents of every covered initial bucket.
        contents={r:{j:set() for j in active} for r in ('S','R')}
        initial_maximum={}
        for r in ('S','R'):
            loads=[0]*cfg['m']
            for value in current[r]:
                j=buckets([value],cfg)[0]
                loads[j]+=1
                if j in contents[r]:contents[r][j].add(value)
            initial_maximum[r]=max(loads)
            assert initial_maximum[r]<=100
            assert all(len(v)<=100 for v in contents[r].values())
        baseline=fingerprint(current['S'] & current['R'])
        for day in range(cfg['days']+1):
            if day:
                label=plan['labels'][day-1];touched=[]
                for r in ('S','R'):
                    change=histories[r]['updates'][day-1]
                    minus,plus=set(change['minus']),set(change['plus'])
                    if not label['measured']:
                        previous=histories[r]['updates'][day-2]
                        assert minus==set(previous['plus']) and plus==set(previous['minus'])
                    assert minus<=current[r] and not plus & current[r]
                    ids=buckets(minus|plus,cfg)
                    assert len(ids)==label['u'] and set(ids)<=set(active)
                    touched.append(set(ids))
                    current[r].difference_update(minus);current[r].update(plus)
                    for x in minus:contents[r][buckets([x],cfg)[0]].remove(x)
                    for x in plus:contents[r][buckets([x],cfg)[0]].add(x)
                    assert all(len(v)<=100 for v in contents[r].values())
                assert len(touched[0]&touched[1])==label['u']//2
            expected=fingerprint(current['S'] & current['R'])
            assert streams['R'][day]['intersection_fingerprint']==expected
            assert 'intersection_fingerprint' not in streams['S'][day] and 'intersection' not in streams['S'][day]
            assert summary['rows'][day]['intersection_size']==expected['size']
            if day and not label['measured']:assert expected==baseline
            for r in ('S','R'):
                row=streams[r][day]
                assert row['peer_cache_bucket_count']==len(active)
                assert row['cache_scope']['materialized_bucket_count']==len(active)
                assert not row['cache_scope']['unmaterialized_buckets_queryable']
                if day:
                    close(row['seconds'],row['local_update_preparation_seconds']+row['update_readiness_sync_seconds']+row['online_only_seconds'])
                    assert row['sent_bytes']==row['update_readiness_sent_bytes']+row['online_only_sent_bytes']
                    assert row['update_network_profile']==label['network']
                    assert row['fully_prepared_update_buckets']==label['u']
                    if day==1:
                        sample=row['prepared_update_example']
                        for item in sample['examples']:
                            j=item['bucket'];assert set(item['contents'])==contents[r][j]
                            coefficients=item['polynomial_coefficients']
                            assert len(coefficients)==len(item['encrypted_coefficients'])==101
                            assert all(0<c<sample['public_modulus']**2 for c in item['encrypted_coefficients'])
                            for x in item['contents']:
                                q=2**255-19
                                alpha=hash_range(b'PUPSI-H-v1'+bytes.fromhex(cfg['hash_seed']),x.encode(),q//3)
                                acc=0
                                for c in reversed(coefficients):acc=(acc*alpha+c)%q
                                assert acc==0;roots+=1
            if day:
                a,b=streams['S'][day],streams['R'][day]
                close(summary['rows'][day]['online_update_seconds'],max(a['online_only_seconds'],b['online_only_seconds']))
                close(summary['rows'][day]['online_update_communication_MB_decimal'],(a['online_only_sent_bytes']+b['online_only_sent_bytes'])/1e6)
        native=streams['S'][0]['rr22'],streams['R'][0]['rr22']
        initial.append({'N':n,'O0_size':n//2,
            'global_initial_maximum_bucket_occupancy_by_party':initial_maximum,
            'RR22_wrapper_seconds':max(streams[r][0]['components']['rr22_total_wall_seconds'] for r in ('S','R')),
            'RR22_core_seconds':max(x['core_seconds'] for x in native),
            'RR22_sent_bytes':sum(x['sent_bytes'] for x in native),
            'materialized_buckets_per_party':len(active),
            'partial_cache_d0_seconds':summary['rows'][0]['seconds'],
            'partial_cache_d0_sent_bytes':summary['rows'][0]['sent_bytes_all_roles']})
        for cell in [x for x in analysis['cells'] if x['N']==n]:
            days=[i+1 for i,l in enumerate(plan['labels']) if l['measured'] and l['network']==cell['network'] and l['kind']==cell['kind'] and l['u']==cell['u_per_party']]
            assert [x['state'] for x in cell['samples']]==days
            for sample in cell['samples']:
                d=sample['state'];s,r=streams['S'][d],streams['R'][d]
                close(sample['online_seconds'],max(s['online_only_seconds'],r['online_only_seconds']))
                assert sample['online_sent_bytes']==s['online_only_sent_bytes']+r['online_only_sent_bytes']
                close(sample['local_preparation_seconds'],max(s['local_update_preparation_seconds'],r['local_update_preparation_seconds']))
                close(sample['S_online_seconds'],s['online_only_seconds']);close(sample['R_online_seconds'],r['online_only_seconds'])
            for key in ('online_seconds','online_sent_bytes','local_preparation_seconds','S_online_seconds','R_online_seconds'):
                close(cell[key+'_mean'],statistics.mean(x[key] for x in cell['samples']))
            cells.append(cell)
        target=output/f'N{n}';target.mkdir()
        for name in ('config.json','summary.json','S-metrics.json','R-metrics.json','S.log','R.log'):
            shutil.copyfile(folder/name,target/name)
        for suffix in ('coverage.json','bootstrap-network.json'):
            shutil.copyfile(root/f'N{n}-{suffix}',output/f'N{n}-{suffix}')
        total_states+=cfg['days']+1
        del current,histories,streams,contents
    assert total_states==done['states']
    assert len(cells)==len(plan['sizes'])*len(plan['networks'])*9
    for name in ('plan.json','selection.json','progress.json','complete.json','analysis.json','report.md','input-reuse-verification.json'):
        shutil.copyfile(root/name,output/name)
    validation={'passed':True,'full_intersection_fingerprints_rechecked':total_states,
        'complete_initial_inputs_rehashed':2*len(plan['sizes']),'prepared_example_roots_rechecked':roots,
        'performance_cells':len(cells),'samples_per_cell':plan['repetitions'],
        'not_a_full_cache_memory_or_initialization_measurement':True,
        'public_compact_records_do_not_include_raw_initial_inputs':True}
    write(output/'validation.json',validation);write(output/'initial-RR22.json',initial)
    with (output/'online-updates.csv').open('w',newline='') as file:
        names=['N','network','kind','u_per_party','S_online_seconds_mean','R_online_seconds_mean',
               'online_seconds_mean','online_sent_bytes_mean','local_preparation_seconds_mean']
        writer=csv.DictWriter(file,fieldnames=names);writer.writeheader()
        for cell in cells:writer.writerow({key:cell[key] for key in names})
    lines=['','## Genuine initial RR22 (bootstrap LAN)','',
        '| Real N per party | O0 size | RR22 wrapper (s) | Native core (s) | RR22 total sent MB |',
        '|---:|---:|---:|---:|---:|']
    for row in initial:
        lines.append(f"| {row['N']} | {row['O0_size']} | {row['RR22_wrapper_seconds']:.4f} | {row['RR22_core_seconds']:.4f} | {row['RR22_sent_bytes']/1e6:.6f} |")
    lines+=['','Only 192 actual bucket caches per party were constructed and exchanged. No inactive polynomial construction, coefficient encryption, cache exchange, sixteen-copy allocation or sixteen-process performance is claimed.',
        '',f"The raw audit recomputed all {total_states} complete intersections and compared size/SHA256 fingerprints. Every raw initial input hash matches the progress manifest. Prepared samples were checked against all real colliders and polynomial roots.",
        '',f"There are {plan['repetitions']} within-session sample(s) per cell. One sample is a pilot, with no variance or confidence-interval claim. Different N uses fresh keys; equal work does not guarantee identical elapsed time.",
        '', 'Wire bytes include application framing, base64/JSON, evaluations, OT and synchronization in the stated interval; TCP/IP headers and retransmissions are excluded. The initial and readiness traffic are separate from online update traffic.',
        '', 'Raw summary notes retain generic descriptions of earlier optional profiles. The selected configuration, measurement_scope and online_only counters define this prepared run; readiness and local preparation are excluded from online_only. Later source clarifies those generic notes without changing recorded measurements.',
        '', 'Paillier1024 is the explicitly selected legacy profile. This is functional/performance evidence, not a security proof. The public future-coverage declaration is an extra controlled-benchmark disclosure.',
        '', 'Reproduction and accounting: [active-cache guide](../../docs/ACTIVE_PARTITION_EXPERIMENT.md). Full raw inputs remain local; the deterministic input family, seed, selection and raw input hashes are retained for regeneration.']
    with (output/'report.md').open('a') as file:file.write('\n'.join(lines)+'\n')
    return validation


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite',required=True);p.add_argument('--output',required=True)
    args=p.parse_args();print(json.dumps(audit(Path(args.suite),Path(args.output)),indent=2))


if __name__=='__main__':main()
