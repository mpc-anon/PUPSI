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


def check(root):
    catalog = read(root / 'examples/catalog.json')
    for item in catalog['datasets']:
        value = read(within_root(root, item['data']))
        require(canonical_digest(value) == item['canonical_json_sha256'], f'catalog fingerprint: {item["id"]}')
        require(within_root(root, item['report']).is_file(), f'catalog report: {item["id"]}')
    demo = check_demo(root)
    network = check_network(root)
    additional_network = check_network(root, 'examples/local18-network-20261212')
    return {'passed': True, 'catalog_datasets': len(catalog['datasets']),
            'demo_elementwise_states_rechecked': demo,
            'latest_network_compact_summary_states_checked': network,
            'local18_network_compact_summary_states_checked': additional_network,
            'total_network_compact_summary_states_checked': network + additional_network,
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
