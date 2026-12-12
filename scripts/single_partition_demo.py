"""A readable, real single-partition RR22/cache/update correctness demo."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from pupsi.experiment import execute, scenarios


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='New output directory; existing evidence is never overwritten.')
    args = parser.parse_args()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=False)

    sender, receiver = scenarios('mixed')
    readable = copy.deepcopy({'S': sender, 'R': receiver})
    encoded = copy.deepcopy(readable)
    letters = set()
    for history in readable.values():
        letters.update(history['initial'])
        for change in history['updates']:
            letters.update(change['minus'])
            letters.update(change['plus'])
    identifiers = {x: hashlib.sha256(('PUPSI-live-demo/' + x).encode()).digest()[:16].hex()
                   for x in sorted(letters)}
    labels = {value: key for key, value in identifiers.items()}
    for history in encoded.values():
        history['initial'] = [identifiers[x] for x in history['initial']]
        for change in history['updates']:
            for phase in ('minus', 'plus'):
                change[phase] = [identifiers[x] for x in change[phase]]
    (root / 'inputs.json').write_text(json.dumps(readable, indent=2) + '\n')
    (root / 'label-map.json').write_text(json.dumps(identifiers, indent=2) + '\n')

    config = dict(
        security_bits=128, paillier_bits=1024, experimental_legacy_paillier=True,
        nmax=8, delta=100, m=1, bucket_expansion=8, days=4, workers=1,
        resident_keys=True, initial_psi='rr22', preset_initial_state=False,
        rr22_binary='/opt/rr22-visa-build/pupsi_rr22', rr22_threads=1, rr22_ssp=44,
        initial_cache_offline=True, parallel_initial_buckets=True, initial_cache_batch=256,
        encrypt_chunk=16, evaluate_chunk=16, inline_decrypt_limit=1,
        precompute_updates=True, pipeline_updates=True, randomizer_cache_buckets=0,
        network='loopback', backend='single-partition-readable-correctness-demo')
    print('ONE REAL PARTITION; one arithmetic process per owner; no preset O0.', flush=True)
    print('S initial = {a,b,c,d}; R initial = {c,d,e,f}', flush=True)
    print('Native RR22 -> complete encrypted cache -> real updates -> exact oracle check.', flush=True)
    print('Letters are harness labels; protocol roles use their own 128-bit IDs.', flush=True)
    summary = execute(root / 'protocol', encoded['S'], encoded['R'], config, timeout=180)
    metrics = {role: json.loads((root / 'protocol' / f'{role}-metrics.json').read_text())
               for role in ('S', 'R')}
    if summary['exit_codes'] != {'S': 0, 'R': 0}:
        raise AssertionError('A protocol role did not exit successfully')
    if (root / 'protocol' / 'CS-metrics.json').exists():
        raise AssertionError('Cloud must be absent in the selected RR22 initialization')
    if 'preset_initial_intersection' in json.loads((root / 'protocol' / 'R-input.json').read_text()):
        raise AssertionError('Preset intersection is forbidden')

    current = {role: set(h['initial']) for role, h in readable.items()}
    rows = []
    show = lambda values: '{' + ','.join(values) + '}'
    print('\nd   S after update    R after update    Actual R output   Exact match')
    for day, record in enumerate(metrics['R']):
        changes = {role: ({'minus': [], 'plus': []} if day == 0 else h['updates'][day - 1])
                   for role, h in readable.items()}
        if day:
            for role in ('S', 'R'):
                current[role].difference_update(changes[role]['minus'])
                current[role].update(changes[role]['plus'])
        actual = sorted(labels[x] for x in record['intersection'])
        expected = sorted(current['S'] & current['R'])
        if actual != expected:
            raise AssertionError(f'Wrong intersection at state {day}')
        if 'intersection' in metrics['S'][day]:
            raise AssertionError('Sender must not receive intersection output')
        if any(metrics[role][day]['peer_cache_bucket_count'] != 1 for role in ('S', 'R')):
            raise AssertionError('Incomplete peer cache')
        if any(metrics[role][day]['local_worker_peak_rss_mb_by_pid'] for role in ('S', 'R')):
            raise AssertionError('This demo must not start an arithmetic worker pool')
        row = {'d': day, 'changes': changes, 'S': sorted(current['S']), 'R': sorted(current['R']),
               'expected_intersection': expected, 'actual_receiver_intersection': actual, 'correct': True}
        rows.append(row)
        print(f"{day:<3} {show(row['S']):<17} {show(row['R']):<17} {show(actual):<17} PASS")
    if len(rows) != 5:
        raise AssertionError('Initial state and four update states must all be present')
    result = {'passed': True, 'fresh_protocol_execution': True, 'partitions_measured': 1,
              'arithmetic_processes_per_party': 1, 'm': 1, 'delta': 100,
              'initial_inputs': readable, 'states': rows, 'exit_codes': summary['exit_codes'],
              'inputs_sha256': hashlib.sha256((root / 'inputs.json').read_bytes()).hexdigest(),
              'source_sha256': summary['source_sha256'],
              'scope': 'Functional correctness demo; loopback, legacy Paillier1024. Not a performance or privacy proof.'}
    (root / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    lines = ['# Single-partition input/output check', '',
             '| d | S deletes | S inserts | S after update | R deletes | R inserts | R after update | Actual R intersection | Check |',
             '|---|---|---|---|---|---|---|---|---|']
    for row in rows:
        change = row['changes']
        cells = (change['S']['minus'], change['S']['plus'], row['S'],
                 change['R']['minus'], change['R']['plus'], row['R'], row['actual_receiver_intersection'])
        lines.append('| ' + str(row['d']) + ' | ' + ' | '.join(show(x) for x in cells) + ' | PASS |')
    (root / 'inputs-outputs.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\nPASS: all 5 element-level intersections match; only R gets output.')
    print('S exit=0; R exit=0. All updates hit the same bucket, including both R refresh versions.')
    print('Public readable records: inputs.json, result.json, label-map.json, inputs-outputs.md.')


if __name__ == '__main__':
    main()
