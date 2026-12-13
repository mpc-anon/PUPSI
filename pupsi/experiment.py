"""Run isolated roles, verify every output against a separate cleartext oracle.

The oracle is used only AFTER processes terminate, never inside the protocol.
"""
import argparse
import hashlib
import json
import os
import platform
import random
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .network import PROFILES, probe


PUBLIC_CONFIG_FIELDS = ('security_bits', 'paillier_bits', 'nmax', 'delta', 'm',
                        'days', 'hash_seed', 'peer_port', 'cloud_port', 'network', 'backend', 'workers', 'precompute_updates',
                        'pipeline_updates', 'randomizer_cache_buckets', 'randomizer_cache_masks',
                        'encrypt_chunk', 'evaluate_chunk', 'inline_decrypt_limit', 'resident_keys',
                        'experimental_legacy_paillier', 'preset_initial_state', 'computational_security_profile',
                        'bucket_expansion', 'cloud_workers', 'initial_psi',
                        'rr22_binary', 'rr22_port', 'rr22_ssp', 'rr22_threads', 'parallel_initial_buckets', 'initial_cache_offline',
                        'initial_cache_batch', 'offline_update_preparation', 'benchmark_update_networks',
                        'benchmark_active_buckets', 'benchmark_compact_outputs')


def public_role_config(config):
    """The harness knows both histories; protocol roles MUST NOT get its seed."""
    return {name: config[name] for name in PUBLIC_CONFIG_FIELDS if name in config}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def scenarios(name):
    if name == 'mixed':
        return (
            {'initial': ['a', 'b', 'c', 'd'], 'updates': [
                {'minus': ['c'], 'plus': ['g']}, {'minus': ['a'], 'plus': ['e']},
                {'minus': ['g'], 'plus': ['c']}, {'minus': [], 'plus': []}]},
            {'initial': ['c', 'd', 'e', 'f'], 'updates': [
                {'minus': ['c', 'd'], 'plus': ['g']}, {'minus': ['f'], 'plus': ['b']},
                {'minus': ['g'], 'plus': ['c']}, {'minus': [], 'plus': []}]})
    if name == 'empty':
        return (
            {'initial': [], 'updates': [{'minus': [], 'plus': ['z']},
                                       {'minus': ['z'], 'plus': []}, {'minus': [], 'plus': ['z']}]},
            {'initial': [], 'updates': [{'minus': [], 'plus': ['z']},
                                       {'minus': [], 'plus': []}, {'minus': [], 'plus': []}]})
    raise ValueError(name)


def expected_history(s, r, compact=False):
    from .evidence import intersection_fingerprint
    x, y = set(s['initial']), set(r['initial'])
    touched={v for h in (s,r) for change in h['updates'] for phase in ('minus','plus') for v in change[phase]} if compact else set()
    cached={}
    def materialize():
        if not compact:
            return sorted(x & y)
        # Untouched membership is invariant. This signature therefore identifies
        # the COMPLETE logical input pair, not merely the current intersection.
        # Cache repeated target/inverse/network states in the harness only.
        signature=(frozenset(x & touched),frozenset(y & touched))
        if signature not in cached:
            cached[signature]=intersection_fingerprint(x & y)
        return dict(cached[signature])
    outputs = [materialize()]
    for a, b in zip(s['updates'], r['updates']):
        for current, change in ((x, a), (y, b)):
            minus, plus = set(change['minus']), set(change['plus'])
            if not minus <= current or plus & current:
                raise ValueError('invalid experiment workload')
            current.difference_update(minus)
            current.update(plus)
        outputs.append(materialize())
    return outputs


def synthetic_history(size, update_size, rounds, workload, seed):
    if size < 1 or update_size < 1 or rounds < 1:
        raise ValueError('synthetic sizes and rounds must be positive')
    rng = random.Random(seed)  # Workloads only. Cryptographic coins use secrets.
    def identifier(label):
        return hashlib.sha256(f'PUPSI-dataset-v3/{seed}/{label}'.encode()).digest()[:16].hex()
    common = [f'initial-shared-{j}' for j in range(size // 2)]
    current = {role: set(common + [f'initial-{role}-{j}' for j in range(size - len(common))]) for role in ('S', 'R')}
    histories = {role: {'initial': sorted(current[role]), 'updates': []} for role in current}
    for day in range(rounds):
        for role in ('S', 'R'):
            minus, plus = [], []
            if workload in ('deletion', 'mixed'):
                if update_size > len(current[role]):
                    raise ValueError('not enough elements for requested deletions')
                minus = rng.sample(sorted(current[role]), update_size)
            if workload in ('insertion', 'mixed'):
                shared_count = update_size // 2 + (update_size % 2 if day % 2 == 0 else 0)
                plus = [f'round-{day}-shared-{j}' for j in range(shared_count)]
                plus += [f'round-{day}-{role}-{j}' for j in range(update_size - len(plus))]
            histories[role]['updates'].append({'minus': minus, 'plus': plus})
            current[role].difference_update(minus)
            current[role].update(plus)
    for history in histories.values():
        history['initial'] = [identifier(x) for x in history['initial']]
        for change in history['updates']:
            for kind in ('minus', 'plus'):
                change[kind] = [identifier(x) for x in change[kind]]
    return histories['S'], histories['R']


def execute(directory, s, r, config, timeout=600):
    compact = config.get('benchmark_compact_outputs', False)
    if compact and (config.get('preset_initial_state', False) or config.get('initial_psi') != 'rr22'):
        raise ValueError('compact benchmark evidence requires real RR22, not preset state')
    expected = expected_history(s, r, compact=compact)
    config['computational_security_profile'] = ('experimental-legacy-not-128-bit-computational-security'
        if config['paillier_bits'] < 3072 else 'reference-3072-or-larger-modulus')
    if config.get('preset_initial_state', False):
        r = {**r, 'preset_initial_intersection': expected[0]}
    initial_psi = config.get('initial_psi', 'cloud')
    if initial_psi not in ('cloud', 'rr22'):
        raise ValueError('unknown initial PSI backend')
    if initial_psi == 'rr22' and config.get('preset_initial_state', False):
        raise ValueError('real RR22 initialization cannot use a preset intersection')
    roles = ('S', 'R') if config.get('preset_initial_state', False) or initial_psi == 'rr22' else ('CS', 'S', 'R')
    directory.mkdir(parents=True, exist_ok=False)
    (directory / 'S-input.json').write_text(json.dumps(s, indent=2))
    (directory / 'R-input.json').write_text(json.dumps(r, indent=2))
    # Workloads are committed before the random public hash seed is sampled.
    if 'hash_seed' not in config:
        config['hash_seed'] = secrets.token_hex(32)
    config['peer_port'], config['cloud_port'] = free_port(), free_port()
    while config['cloud_port'] == config['peer_port']:
        config['cloud_port'] = free_port()
    if initial_psi == 'rr22':
        config['rr22_port'] = free_port()
        while config['rr22_port'] in (config['peer_port'], config['cloud_port']):
            config['rr22_port'] = free_port()
    (directory / 'config.json').write_text(json.dumps(public_role_config(config), indent=2))
    (directory / 'experiment-metadata.json').write_text(json.dumps(config, indent=2))
    # Opaque invocation paths also keep case labels (N/u/workload) out of
    # participants' argv. These are logical local roles, not OS sandboxes.
    runtime_context = tempfile.TemporaryDirectory(prefix='pupsi-protocol-')
    runtime = Path(runtime_context.name)
    (runtime / 'config.json').write_text(json.dumps(public_role_config(config)))
    (runtime / 'S-input.json').write_text(json.dumps(s))
    (runtime / 'R-input.json').write_text(json.dumps(r))
    processes, handles = {}, []
    launches = {}
    try:
        for role in roles:
            log = (runtime / f'{role}.log').open('w')
            handles.append(log)
            cmd = [sys.executable, '-m', 'pupsi.role', '--role', role,
                   '--config', str(runtime / 'config.json'), '--output', str(runtime / f'{role}-metrics.json')]
            if role != 'CS':
                cmd += ['--input', str(runtime / f'{role}-input.json')]
            launches[role] = cmd
            processes[role] = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        deadline = time.monotonic() + timeout
        while True:
            codes = {role: p.poll() for role, p in processes.items()}
            if any(code not in (None, 0) for code in codes.values()):
                raise RuntimeError(f'role failed: {codes}; inspect {directory}/*.log')
            if all(code == 0 for code in codes.values()):
                break
            if time.monotonic() > deadline:
                raise TimeoutError('experiment exceeded time limit')
            time.sleep(0.1)
    finally:
        for p in processes.values():
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGTERM)
                p.wait(timeout=5)
        for h in handles:
            h.close()
        for file in runtime.iterdir():
            if file.name.endswith('.log') or file.name.endswith('-metrics.json'):
                (directory / file.name).write_bytes(file.read_bytes())
        (directory / 'role-launches.json').write_text(json.dumps(launches, indent=2))
        runtime_context.cleanup()
    metrics = {role: json.loads((directory / f'{role}-metrics.json').read_text()) for role in processes}
    got = [v['intersection_fingerprint' if compact else 'intersection'] for v in metrics['R']]
    if got != expected:
        raise AssertionError(f'intersection mismatch: got={got}, expected={expected}')
    if any('intersection' in v or 'intersection_fingerprint' in v for role in ('S', 'CS') if role in metrics for v in metrics[role]):
        raise AssertionError('non-receiver was given intersection output')
    rows = []
    for day in range(config['days'] + 1):
        records = [v for values in metrics.values() for v in values if v['state'] == day]
        rows.append({'state': day, 'seconds': max(v['seconds'] for v in records if v['role'] in ('S', 'R')),
                     'sent_bytes_all_roles': sum(v['sent_bytes'] for v in records),
                     'communication_MB_decimal': sum(v['sent_bytes'] for v in records) / 1e6,
                     'correct': True, 'intersection_size': expected[day]['size'] if compact else len(expected[day])})
        if day > 0:
            owner_records = [v for v in records if v['role'] in ('S', 'R')]
            rows[-1]['response_seconds'] = max(v['response_seconds'] for v in owner_records)
            rows[-1]['randomizer_precompute_seconds_max_owner'] = max(v['randomizer_precompute_seconds'] for v in owner_records)
            rows[-1]['online_seconds'] = max(v['online_seconds'] for v in owner_records)
            rows[-1]['local_precompute_seconds_max_owner'] = max(v['local_precompute_seconds'] for v in owner_records)
            if config.get('offline_update_preparation',False):
                rows[-1]['online_update_seconds']=max(v['online_only_seconds'] for v in owner_records)
                rows[-1]['online_update_communication_MB_decimal']=sum(v['online_only_sent_bytes'] for v in owner_records)/1e6
                rows[-1]['local_update_preparation_seconds_max_owner']=max(v['local_update_preparation_seconds'] for v in owner_records)
                rows[-1]['update_readiness_sync_seconds_max_owner']=max(v['update_readiness_sync_seconds'] for v in owner_records)
                rows[-1]['update_readiness_communication_MB_decimal']=sum(v['update_readiness_sent_bytes'] for v in owner_records)/1e6
            if config.get('benchmark_update_networks') is not None:
                assert len({v['update_network_profile'] for v in owner_records})==1
                rows[-1]['update_network_profile']=owner_records[0]['update_network_profile']
    result = {'status': 'passed', 'config': config, 'rows': rows,
              'environment': {'python': sys.version, 'platform': platform.platform()},
              'exit_codes': {role: p.returncode for role, p in processes.items()},
              'notes': ['Research reference backend; not security audited.',
                        'Real Paillier, DH base OT, IKNP extension, garbled singleton equality.',
                        'No cleartext equality shortcut or ideal OT in measured protocol.',
                        ('PRESET MODE: only R receives harness-supplied I0; not a real initial PSI measurement.'
                         if config.get('preset_initial_state',False) else
                         'Initial intersection is computed by native RR22.' if initial_psi=='rr22' else
                         'Initial intersection uses the cloud reference backend.'),
                        ('Initial cache/key/primitive preparation has a separate offline boundary.'
                         if config.get('initial_cache_offline',False) else
                         'Initial preparation is included in d=0 elapsed.'),
                        'security_bits is a statistical parameter; a legacy modulus does not provide 128-bit computational security.',
                        'Incremental intersection maintenance is timed; full sorted output serialization/verification is outside update timing.',
                        'Full update seconds include randomizer refill, batch preparation and online execution. Response excludes only randomizer refill.',
                        ('Prepared online clocks start after mutual readiness; local preparation and readiness are separate.'
                         if config.get('offline_update_preparation',False) else
                         'Online time includes ordinary peer/deferred-preparation waits without an extra readiness barrier.'),
                        'Randomizer cache misses use fresh online encryption, are counted, and never reuse a factor.',
                        'Randomizer cache targets depend only on public cache sizes and previously unused inventory.',
                        'Updates include refresh, matching, OT, communication and output recovery.',
                        'CS exits after d=0; no cloud messages or arithmetic at d>=1.',
                        'Worker RSS values are per-process cumulative peaks, not simultaneous total memory.',
                        'Actual reversible wire encoding and length frames included; MB=10^6 bytes.',
                        'Authenticated channels assumed; loopback TCP is not remote-deployment ready.',
                        'Inputs and plaintext verification oracle belong to the test harness only.']}
    result['measurement_scope'] = {
        'initial_psi': initial_psi,
        'cache_mode': 'reduced-active-cache-benchmark' if config.get('benchmark_active_buckets') is not None else 'complete',
        'output_verification': 'full-intersection-size-and-SHA256' if compact else 'full-elementwise-list',
        'online_boundary': 'after-mutual-preparation-ready' if config.get('offline_update_preparation') else 'full-update-round'}
    # Source provenance, no private keys, random tapes, or mask values are logged.
    root = Path(__file__).parent
    result['source_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob('*.py'))}
    (directory / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS {directory}: every state verified; all launched roles exit 0', flush=True)
    for row in rows:
        print(f"  state={row['state']} time={row['seconds']:.4f}s comm={row['communication_MB_decimal']:.6f}MB intersection={row['intersection_size']}", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='results')
    parser.add_argument('--scenario', choices=['mixed', 'empty', 'all'], default='mixed')
    parser.add_argument('--encrypt-chunk', type=int, choices=range(1,257), default=8)
    parser.add_argument('--evaluate-chunk', type=int, choices=range(1,257), default=16)
    parser.add_argument('--inline-decrypt-limit', type=int, choices=range(0,65), default=1)
    parser.add_argument('--resident-keys', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--workers', type=int, choices=range(1, 17), default=4)
    parser.add_argument('--pipeline-updates', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--randomizer-cache-buckets', type=int, choices=range(0, 17), default=0)
    parser.add_argument('--randomizer-cache-masks', type=int, choices=range(0, 1025), default=4)
    parser.add_argument('--precompute-updates', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--network', choices=['loopback', *PROFILES], default='loopback')
    parser.add_argument('--s-input', help='Custom sender JSON; requires --r-input')
    parser.add_argument('--r-input', help='Custom receiver JSON')
    parser.add_argument('--nmax', type=int)
    parser.add_argument('--delta', type=int)
    parser.add_argument('--synthetic-size', type=int, help='Initial size of each different set; 50 percent overlap')
    parser.add_argument('--update-size', type=int, default=1)
    parser.add_argument('--rounds', type=int, default=2)
    parser.add_argument('--workload', choices=['insertion', 'deletion', 'mixed'], default='mixed')
    parser.add_argument('--dataset-seed', type=int, default=20261210)
    parser.add_argument('--experimental-legacy-paillier', action='store_true')
    parser.add_argument('--preset-initial-state', action='store_true')
    parser.add_argument('--paillier-bits', type=int, default=3072)
    parser.add_argument('--timeout', type=int, default=1200)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error('repeat must be positive')
    if bool(args.s_input) != bool(args.r_input):
        parser.error('s-input and r-input must be provided together')
    if args.s_input and args.synthetic_size:
        parser.error('choose custom inputs or generated inputs, not both')
    net_set = False
    try:
        if args.network != 'loopback':
            latency, bandwidth, _, _ = PROFILES[args.network]
            subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem', 'delay', latency,
                            'rate', bandwidth, 'limit', '100000'], check=True)
            net_set = True
        network_evidence = probe(args.network)
        names = ['mixed', 'empty'] if args.scenario == 'all' else [args.scenario]
        if args.s_input:
            names = ['custom']
        if args.synthetic_size is not None:
            names = [args.workload]
        for name in names:
            for repeat in range(args.repeat):
                if args.synthetic_size is not None:
                    s, r = synthetic_history(args.synthetic_size, args.update_size, args.rounds, args.workload, args.dataset_seed)
                elif name == 'custom':
                    s, r = [json.loads(Path(p).read_text()) for p in (args.s_input, args.r_input)]
                else:
                    s, r = scenarios(name)
                if len(s['updates']) != len(r['updates']):
                    raise ValueError('parties have different round counts')
                nmax = args.nmax
                if nmax is None:
                    if args.synthetic_size is not None:
                        nmax = args.synthetic_size + (args.rounds * args.update_size if args.workload == 'insertion' else 0)
                    else:
                        nmax = 8
                delta = args.delta if args.delta is not None else min(nmax, 256)
                config = {'security_bits': 128, 'paillier_bits': args.paillier_bits,
                          'experimental_legacy_paillier': args.experimental_legacy_paillier,
                          'preset_initial_state': args.preset_initial_state,
                          'nmax': nmax, 'delta': delta,
                          'm': max(1, 4 * nmax // delta), 'days': len(s['updates']),
                          'network': args.network, 'workers': args.workers,
                          'precompute_updates': args.precompute_updates,
                          'encrypt_chunk': args.encrypt_chunk, 'evaluate_chunk': args.evaluate_chunk,
                          'inline_decrypt_limit': args.inline_decrypt_limit, 'resident_keys': args.resident_keys,
                          'pipeline_updates': args.pipeline_updates,
                          'randomizer_cache_buckets': args.randomizer_cache_buckets,
                          'randomizer_cache_masks': args.randomizer_cache_masks,
                          'backend': 'python-paillier-yao-iknp-v7-incremental-update-state'}
                if args.synthetic_size is not None:
                    config['workload'] = {'initial_size_per_party': args.synthetic_size,
                                          'update_size_per_party': args.update_size,
                                          'kind': args.workload, 'dataset_seed': args.dataset_seed}
                config['network_evidence'] = network_evidence
                execute(Path(args.output) / f'{name}-{repeat + 1}', s, r, config, timeout=args.timeout)
    finally:
        if net_set:
            subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)


if __name__ == '__main__':
    main()
