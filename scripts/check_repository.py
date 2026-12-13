"""Read-only checks of published evidence and local documentation links.

This rechecks the demo element by element. Large-run compact summaries are
checked for consistency; their omitted raw intersections are not reverified.
"""
import argparse
import hashlib
import json
import math
import re
import statistics
import zipfile
from pathlib import Path
from urllib.parse import unquote


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, label):
    require(math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12), label)


def canonical_digest(value):
    content = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
    return hashlib.sha256(content).hexdigest()


def within_root(root, target):
    path = (root / target).resolve()
    require(path.is_relative_to(root.resolve()), f'path outside selected repository: {target}')
    return path


def check_demo(root):
    folder = root / 'examples/single-partition-demo'
    histories, result, labels = (read(folder / name) for name in ('inputs.json', 'result.json', 'label-map.json'))
    raw = folder / 'raw'
    sm, rm = (read(raw / f'{role}-metrics.json') for role in ('S', 'R'))
    summary = read(raw / 'summary.json')
    require(result['passed'] and result['partitions_measured'] == 1, 'demo status/scope')
    require(summary['exit_codes'] == result['exit_codes'] == {'S': 0, 'R': 0}, 'demo exit codes')
    require(summary['source_sha256'] == result['source_sha256'], 'demo source provenance')
    require(hashlib.sha256((folder / 'inputs.json').read_bytes()).hexdigest() == result['inputs_sha256'], 'demo input commitment')
    require(len(sm) == len(rm) == len(result['states']) == 5, 'demo state count')
    require(not summary['config']['preset_initial_state'], 'demo must use real O0')
    require(len(set(labels.values())) == len(labels), 'demo label encoding collision')
    for role in ('S', 'R'):
        expected_input = {'initial': [labels[x] for x in histories[role]['initial']], 'updates': [
            {phase: [labels[x] for x in change[phase]] for phase in ('minus', 'plus')}
            for change in histories[role]['updates']]}
        require(expected_input == read(raw / f'{role}-input.json'), f'demo own input {role}')
    current = {role: set(h['initial']) for role, h in histories.items()}
    for day, row in enumerate(result['states']):
        require(row['d'] == day, 'demo state order')
        if day:
            for role in ('S', 'R'):
                change = histories[role]['updates'][day - 1]
                require(set(change['minus']) <= current[role] and not current[role] & set(change['plus']), 'demo valid history')
                current[role].difference_update(change['minus'])
                current[role].update(change['plus'])
                require(row['changes'][role] == change, 'demo displayed changes')
        expected = sorted(current['S'] & current['R'])
        require(row['S'] == sorted(current['S']) and row['R'] == sorted(current['R']), 'demo displayed sets')
        require(row['expected_intersection'] == row['actual_receiver_intersection'] == expected, 'demo element-level intersection')
        require(rm[day]['intersection'] == sorted(labels[x] for x in expected), 'demo raw receiver intersection')
        require('intersection' not in sm[day], 'sender output forbidden')
        require(sm[day]['peer_cache_bucket_count'] == rm[day]['peer_cache_bucket_count'] == 1, 'demo complete caches')
        require(row['correct'] and summary['rows'][day]['correct'], 'demo correctness flags')
    provenance = read(folder / 'screenshots/screenshot-evidence.json')
    for name, digest in provenance['image_sha256'].items():
        require(Path(name).name == name, 'screenshot name must be a basename')
        require(hashlib.sha256((folder / 'screenshots' / name).read_bytes()).hexdigest() == digest, f'screenshot bytes: {name}')
    return len(rm)


def check_network(root, relative_folder='examples/latest-network-20261212'):
    folder = root / relative_folder
    data = read(folder / 'network-comparison.json')
    cells = {(x['network_profile'], x['partition_N_per_party'], x['case']): x for x in data['measured_updates']}
    stages = {(x['network_profile'], x['partition_N_per_party']): x for x in data['measured_stages']}
    require(len(cells) == len(data['measured_updates']) and len(stages) == len(data['measured_stages']), 'network unique rows')
    states = 0
    expected_stages = set()
    for profile in ('LAN', 'WAN200'):
        plan = read(folder / profile / 'plan.json')
        require(read(folder / profile / 'complete.json')['passed'], 'network completed suite')
        require(plan['source_sha256'] == data['source_sha256'], 'network source fingerprints')
        require(read(folder / profile / 'network.json') in data['network_evidence'], 'network probe evidence')
        for n in plan['sizes']:
            expected_stages.add((profile, n))
            summary = read(folder / profile / f'N{n}-summary.json')
            config = read(folder / profile / f'N{n}-config.json')
            require(summary['source_sha256'] == plan['source_sha256'], 'network summary source')
            require(summary['exit_codes'] == {'S': 0, 'R': 0}, 'network exit codes')
            require(config['workers'] == config['rr22_threads'] == 1 and config['network'] == profile, 'network configuration')
            require(len(summary['rows']) == len(plan['labels']) + 1 == 31, 'network summary state count')
            require(all(x['correct'] for x in summary['rows']), 'network recorded correctness flags')
            states += len(summary['rows'])
            stage = stages[profile, n]
            close(stage['d0_seconds'], summary['rows'][0]['seconds'], 'network d0 time')
            close(stage['d0_MB'], summary['rows'][0]['communication_MB_decimal'], 'network d0 bytes')
            require(stage['m_per_partition'] == config['m'], 'network bucket count')
            for case in {x['case'] for x in plan['labels']}:
                records = [summary['rows'][i + 1] for i, label in enumerate(plan['labels'])
                           if label['measured'] and label['case'] == case]
                cell = cells[profile, n, case]
                require(len(records) == 3, 'network repetition count')
                require(cell['samples_seconds'] == [x['seconds'] for x in records], 'network samples')
                close(cell['seconds'], statistics.mean(x['seconds'] for x in records), 'network update mean')
                close(cell['MB'], statistics.mean(x['communication_MB_decimal'] for x in records), 'network update bytes')
    require(set(stages) == expected_stages, 'network stage coverage')
    require(set(cells) == {(profile, n, case) for profile, n in expected_stages
                          for case in ('idle', 'add1', 'delete1', 'mixed2', 'mixed4')}, 'network case coverage')
    require(states == data['correct_states'] == read(folder / 'validation.json')['states_verified'], 'network recorded state total')
    counts = {'idle': (0, 0), 'add1': (0, 1), 'delete1': (1, 0), 'mixed2': (1, 1), 'mixed4': (2, 2)}
    for row in data['ideal_update_projections']:
        profile, n = row['network_profile'], row['global_N_per_party'] // 16
        allocation = row['partition_allocation']
        require(sum(allocation.values()) == 16, 'projection partition count')
        require(all(sum(counts[name][phase] * count for name, count in allocation.items()) == row['global_total_changes_per_party'] // 2
                    for phase in (0, 1)), 'projection operation budget')
        close(row['ideal_balanced_elapsed_reference_seconds'], max(cells[profile, n, name]['seconds'] for name, count in allocation.items() if count), 'projection elapsed reference')
        close(row['estimated_global_MB'], sum(count * cells[profile, n, name]['MB'] for name, count in allocation.items()), 'projection bytes')
    for row in data['ideal_initial_projections']:
        source = stages[row['network_profile'], row['global_N_per_party'] // 16]
        close(row['ideal_precomputation_reference_seconds'], source['precomputation_seconds'], 'projected precomputation')
        close(row['ideal_online_d0_reference_seconds'], source['d0_seconds'], 'projected d0 reference')
        close(row['estimated_global_d0_MB'], 16 * source['d0_MB'], 'projected d0 bytes')
        close(row['estimated_global_precomputation_MB'], 16 * source['precomputation_MB'], 'projected setup bytes')
    return states


def check_links(root):
    paths = [root / 'README.md', root / 'PROTOCOL_REVIEW.md', *root.joinpath('docs').glob('*.md'),
             *root.joinpath('examples').rglob('*.md')]
    checked = 0
    for path in paths:
        for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8-sig')):
            if re.match(r'^(https?://|#|mailto:)', target):
                continue
            target = unquote(target.split('#')[0].strip('<>'))
            require(not target or within_root(root, path.parent / target).exists(), f'broken local link in {path.relative_to(root)}: {target}')
            checked += 1
    return checked


def check_prepared_updates(root):
    """Compact statistics plus public example roots; not omitted large outputs."""
    from evidence_helpers import hash_range,buckets
    folder=root/'examples/prepared-updates-20261212'
    data=read(folder/'analysis.json');plan=read(folder/'plan.json')
    done=read(folder/'complete.json');validation=read(folder/'validation.json')
    require(data['complete'] and done['passed'] and validation['passed'], 'prepared suite completion')
    require(data['offline_update_preparation'] and data['reuse_network_session'], 'prepared profile scope')
    require(data['source_sha256']==plan['source_sha256'], 'prepared source provenance')
    require(plan['config']['offline_update_preparation'], 'prepared online boundary enabled')
    require(plan['sizes']==[16384,65536,262144] and plan['update_sizes']==[16,32,64], 'prepared sizes')
    require(len(plan['labels'])==108 and done['instances']==3, 'prepared instance/state shape')
    require(len(data['measured_updates'])==54, 'prepared target cell count')
    cells={(c['network'],c['N_per_party'],c['kind'],c['u_per_party']):c for c in data['measured_updates']}
    expected={(net,n,kind,u) for net in ('LAN','WAN200') for n in plan['sizes']
              for kind in ('insert','delete','mixed') for u in (16,32,64)}
    require(set(cells)==expected, 'prepared complete target coverage')
    states=roots=0
    for n in plan['sizes']:
        summary=read(folder/f'N{n}/summary.json');config=read(folder/f'N{n}/config.json')
        require(summary['exit_codes']=={'S':0,'R':0}, 'prepared role exits')
        require(summary['source_sha256']==data['source_sha256'], 'prepared compact source')
        require(config['offline_update_preparation'] and config['workers']==config['rr22_threads']==1, 'prepared worker/boundary flags')
        require(config['nmax']==n+64 and config['m']==8*(n+64)//100, 'prepared headroom/buckets')
        require(config['benchmark_update_networks']==[l['network'] for l in plan['labels']], 'prepared public network schedule')
        stage=next(x for x in data['preparation_and_initialization'] if x['N_per_party']==n)
        bootstrap=plan['networks'][-1] if not plan.get('reset_bootstrap_network_per_size',False) and n!=plan['sizes'][0] else config['network']
        require(stage['configured_initial_network_label']==config['network'] and stage['effective_bootstrap_network']==bootstrap,
                'prepared bootstrap environment accounting')
        require(len(summary['rows'])==109 and all(r['correct'] for r in summary['rows']), 'prepared compact state flags')
        sm=read(folder/f'N{n}/S-metrics-compact.json');rm=read(folder/f'N{n}/R-metrics-compact.json')
        require(len(sm)==len(rm)==109,'prepared compact role stream lengths')
        for day,row in enumerate(summary['rows']):
            require(sm[day]['state']==rm[day]['state']==day,'prepared role state order')
            require(sm[day]['role']=='S' and rm[day]['role']=='R','prepared role labels')
            require('intersection' not in sm[day] and 'intersection' not in rm[day],'prepared compact array scope')
            require(sm[day]['peer_cache_bucket_count']==rm[day]['peer_cache_bucket_count']==config['m'],'prepared complete caches')
            require(not sm[day]['local_worker_peak_rss_mb_by_pid'] and not rm[day]['local_worker_peak_rss_mb_by_pid'],'prepared sole arithmetic process')
            close(row['seconds'],max(sm[day]['seconds'],rm[day]['seconds']),'prepared complete owner elapsed')
            close(row['communication_MB_decimal'],(sm[day]['sent_bytes']+rm[day]['sent_bytes'])/1e6,'prepared complete owner bytes')
            if day:
                label=plan['labels'][day-1]
                for stream in (sm,rm):
                    v=stream[day]
                    close(v['seconds'],v['local_update_preparation_seconds']+v['update_readiness_sync_seconds']+v['online_only_seconds'],'prepared own phase sum')
                    require(v['sent_bytes']==v['update_readiness_sent_bytes']+v['online_only_sent_bytes'],'prepared own byte sum')
                    require(v['fully_prepared_update_buckets']==label['u'],'prepared bucket count before ready')
                    require(v['update_network_profile']==label['network'],'prepared recorded network phase')
                close(row['online_update_seconds'],max(sm[day]['online_only_seconds'],rm[day]['online_only_seconds']),'prepared owner online elapsed')
                close(row['online_update_communication_MB_decimal'],(sm[day]['online_only_sent_bytes']+rm[day]['online_only_sent_bytes'])/1e6,'prepared owner online traffic')
        states+=109
        for net,nn,kind,u in sorted(expected):
            if nn!=n:continue
            days=[i+1 for i,l in enumerate(plan['labels']) if l['measured'] and l['network']==net and l['kind']==kind and l['u']==u]
            require(len(days)==3, 'prepared repetition count')
            records=[summary['rows'][d] for d in days];cell=cells[net,n,kind,u]
            require(cell['target_days']==days, 'prepared target selection')
            values=[r['online_update_seconds'] for r in records]
            require(values==cell['samples_online_seconds'], 'prepared online samples')
            close(cell['mean_online_seconds'],statistics.mean(values),'prepared online mean')
            close(cell['min_online_seconds'],min(values),'prepared online minimum')
            close(cell['max_online_seconds'],max(values),'prepared online maximum')
            close(cell['mean_elapsed_seconds'],statistics.mean(r['seconds'] for r in records),'prepared full mean')
            close(cell['mean_local_preparation_seconds'],statistics.mean(r['local_update_preparation_seconds_max_owner'] for r in records),'prepared local mean')
            close(cell['mean_online_MB'],statistics.mean(r['online_update_communication_MB_decimal'] for r in records),'prepared online traffic')
            close(cell['mean_total_MB'],statistics.mean(r['communication_MB_decimal'] for r in records),'prepared full traffic')
            close(cell['mean_total_MB'],cell['mean_online_MB']+cell['mean_readiness_MB'],'prepared traffic split')
            close(cell['mean_S_online_seconds'],statistics.mean(sm[d]['online_only_seconds'] for d in days),'prepared S online mean')
            close(cell['mean_R_online_seconds'],statistics.mean(rm[d]['online_only_seconds'] for d in days),'prepared R online mean')
            close(cell['mean_S_online_MB'],statistics.mean(sm[d]['online_only_sent_bytes']/1e6 for d in days),'prepared S online bytes')
            close(cell['mean_R_online_MB'],statistics.mean(rm[d]['online_only_sent_bytes']/1e6 for d in days),'prepared R online bytes')
        for role in ('S','R'):
            example=read(folder/f'examples/N{n}-{role}-prepared-example.json')
            require(example['synthetic_fixture_only'],'prepared example declaration')
            for item in example['examples']:
                p=item['polynomial_coefficients'];encrypted=item['encrypted_coefficients']
                require(len(p)==len(encrypted)==101,'prepared example vector dimensions')
                require(all(0<c<example['public_modulus']**2 for c in encrypted),'prepared example ciphertext range')
                for value in item['contents']:
                    require(buckets([value],config)==[item['bucket']],'prepared example own bucket')
                    q=2**255-19
                    alpha=hash_range(b'PUPSI-H-v1'+bytes.fromhex(config['hash_seed']),value.encode(),q//3)
                    result=0
                    for coefficient in reversed(p):result=(result*alpha+coefficient)%q
                    require(result==0,'prepared example real root');roots+=1
    require(states==327==done['states']==data['raw_elementwise_states_rechecked']==validation['states_verified'],'prepared recorded state total')
    require(len(data['network_phase_probes'])==6,'prepared network phase probes')
    return {'compact_states_checked':states,'synthetic_example_roots_rechecked':roots}


def check_active_cache(root):
    folder=root/'examples/active-cache-20261213'
    plan,done,validation,data=(read(folder/name) for name in ('plan.json','complete.json','validation.json','analysis.json'))
    require(done['passed'] and validation['passed'],'active run/audit status')
    require(plan['sizes']==[2**18,2**20,2**22],'active actual input sizes')
    require(plan['repetitions']==validation['samples_per_cell']==1,'active pilot sample count')
    states=0
    initial={x['N']:x for x in read(folder/'initial-RR22.json')}
    for n in plan['sizes']:
        path=folder/f'N{n}'
        cfg,summary,sm,rm=(read(path/name) for name in ('config.json','summary.json','S-metrics.json','R-metrics.json'))
        require(summary['exit_codes']=={'S':0,'R':0} and summary['status']=='passed','active exits')
        require(summary['source_sha256']==plan['source_sha256'],'active measured protocol hashes')
        require(cfg['initial_psi']=='rr22' and not cfg.get('preset_initial_state',False),'active genuine O0')
        require(cfg['benchmark_compact_outputs'] and cfg['offline_update_preparation'],'active output/timing profile')
        require(cfg['workers']==cfg['rr22_threads']==1 and cfg['rr22_ssp']==44,'active worker/thread/SSP scope')
        require(cfg['delta']==100 and cfg['m']==8*(n+64)//100,'active bucket parameters')
        require(len(cfg['benchmark_active_buckets'])==192,'active initial coverage count')
        require(read(folder/f'N{n}-coverage.json')['active_buckets']==cfg['benchmark_active_buckets'],'active coverage record')
        require(len(sm)==len(rm)==len(summary['rows'])==len(plan['labels'])+1,'active state count')
        for stream in (sm,rm):
            require(stream[0]['rr22']['set_size']==stream[0]['rr22']['peer_size']==n,'actual RR22 global input size')
            require(stream[0]['offline_initialization']['coefficient_encryptions']==192*101,'active precompute encryption count')
            for day,row in enumerate(stream):
                require(row['state']==day and row['peer_cache_bucket_count']==192,'active record state/cache')
                require(not row['cache_scope']['inactive_cache_work_executed'] and not row['cache_scope']['unmaterialized_buckets_queryable'],'active inactive-state boundary')
                if day:
                    close(row['seconds'],row['local_update_preparation_seconds']+row['update_readiness_sync_seconds']+row['online_only_seconds'],'active clock split')
                    require(row['sent_bytes']==row['update_readiness_sent_bytes']+row['online_only_sent_bytes'],'active traffic split')
                    label=plan['labels'][day-1]
                    require(row['fully_prepared_update_buckets']==label['u'],'active refreshed bucket count')
                    require(row['update_network_profile']==label['network'],'active network phase')
        require(sm[0]['rr22']['sent_bytes']==rm[0]['rr22']['received_bytes'] and rm[0]['rr22']['sent_bytes']==sm[0]['rr22']['received_bytes'],'active RR22 byte symmetry')
        for day,row in enumerate(rm):
            require('intersection' not in sm[day] and 'intersection_fingerprint' not in sm[day],'active receiver-only output')
            expected=n//2
            if day and plan['labels'][day-1]['measured']:
                label=plan['labels'][day-1];expected+=(label['insert']-label['delete'])//2
            require(row['intersection_fingerprint']['size']==expected==summary['rows'][day]['intersection_size'],'active expected cardinality')
            if day and not plan['labels'][day-1]['measured']:
                require(row['intersection_fingerprint']==rm[0]['intersection_fingerprint'],'active inverse restoration fingerprint')
        close(initial[n]['RR22_wrapper_seconds'],max(s[0]['components']['rr22_total_wall_seconds'] for s in (sm,rm)),'active RR22 wrapper')
        require(initial[n]['RR22_sent_bytes']==sm[0]['rr22']['sent_bytes']+rm[0]['rr22']['sent_bytes'],'active RR22 communication')
        for cell in (x for x in data['cells'] if x['N']==n):
            samples=cell['samples'];require(len(samples)==1,'active pilot is not repeated sampling')
            for sample in samples:
                d=sample['state'];a,b=sm[d],rm[d];label=plan['labels'][d-1]
                require(label['measured'] and label['kind']==cell['kind'] and label['u']==cell['u_per_party'] and label['network']==cell['network'],'active sample label')
                close(sample['online_seconds'],max(a['online_only_seconds'],b['online_only_seconds']),'active online sample')
                require(sample['online_sent_bytes']==a['online_only_sent_bytes']+b['online_only_sent_bytes'],'active communication sample')
                close(sample['local_preparation_seconds'],max(a['local_update_preparation_seconds'],b['local_update_preparation_seconds']),'active preparation sample')
                close(sample['S_online_seconds'],a['online_only_seconds'],'active S sample');close(sample['R_online_seconds'],b['online_only_seconds'],'active R sample')
            for key in ('online_seconds','online_sent_bytes','local_preparation_seconds','S_online_seconds','R_online_seconds'):
                close(cell[key+'_mean'],statistics.mean(x[key] for x in samples),'active sample aggregation')
        states+=len(sm)
    require(states==done['states']==validation['full_intersection_fingerprints_rechecked']==111,'active audited states')
    require(len(data['cells'])==validation['performance_cells']==54,'active cell count')
    return {'compact_states_checked':states,'performance_cells':54,'samples_per_cell':1,
            'omitted_raw_inputs_rehashed_by_this_checker':False}


def check_source_archives(root,catalog):
    checked=0
    for dataset in catalog['datasets']:
        directory=(root/dataset['data']).parent
        if not (directory/'source-archive.json').is_file():continue
        manifest=read(directory/'source-archive.json')
        archive=within_root(root,str((directory/manifest['file']).relative_to(root)))
        require(hashlib.sha256(archive.read_bytes()).hexdigest()==manifest['sha256'],'recorded source archive hash')
        require(archive.stat().st_size==manifest['bytes'],'recorded source archive size')
        plan=read(directory/'plan.json')
        with zipfile.ZipFile(archive) as z:
            require(z.testzip() is None,'recorded source ZIP integrity')
            for name,digest in plan['source_sha256'].items():
                require(hashlib.sha256(z.read('pupsi/'+name)).hexdigest()==digest,'recorded source module bytes')
            runner='active_cache_benchmark.py' if dataset['id']=='active-cache-20261213' else 'update_scale_benchmark.py'
            require(hashlib.sha256(z.read('scripts/'+runner)).hexdigest()==plan['runner_sha256'],'recorded source runner bytes')
        checked+=1
    return checked


def check(root):
    catalog = read(root / 'examples/catalog.json')
    for item in catalog['datasets']:
        value = read(within_root(root, item['data']))
        require(canonical_digest(value) == item['canonical_json_sha256'], f'catalog fingerprint: {item["id"]}')
        require(within_root(root, item['report']).is_file(), f'catalog report: {item["id"]}')
    demo = check_demo(root)
    network = check_network(root)
    additional_network = check_network(root, 'examples/local18-network-20261212')
    prepared=(check_prepared_updates(root) if any(x['id']=='prepared-updates-20261212' for x in catalog['datasets']) else None)
    active=(check_active_cache(root) if any(x['id']=='active-cache-20261213' for x in catalog['datasets']) else None)
    archives=check_source_archives(root,catalog)
    return {'passed': True, 'catalog_datasets': len(catalog['datasets']),
            'demo_elementwise_states_rechecked': demo,
            'latest_network_compact_summary_states_checked': network,
            'local18_network_compact_summary_states_checked': additional_network,
            'total_network_compact_summary_states_checked': network + additional_network,
            'prepared_update_checks':prepared,
            'active_cache_checks':active,
            'recorded_source_archives_checked':archives,
            'large_run_raw_intersections_rechecked': False,
            'local_document_links_checked': check_links(root),
            'scope': 'Demo raw element checks; network compact-summary/projection consistency; catalog fingerprints and local file links. Not a new protocol/performance run or privacy proof.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        report = check(args.root.resolve())
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f'CHECK FAILED: {error}\nMount the repository at /repo and pass --root /repo when running in Docker.\n')
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
