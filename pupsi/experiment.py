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
import time
from pathlib import Path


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


def expected_history(s, r):
    x, y = set(s['initial']), set(r['initial'])
    outputs = [sorted(x & y)]
    for a, b in zip(s['updates'], r['updates']):
        for current, change in ((x, a), (y, b)):
            minus, plus = set(change['minus']), set(change['plus'])
            if not minus <= current or plus & current:
                raise ValueError('invalid experiment workload')
            current.difference_update(minus)
            current.update(plus)
        outputs.append(sorted(x & y))
    return outputs


def synthetic_history(size, update_size, rounds, workload, seed):
    if size < 1 or update_size < 1 or rounds < 1:
        raise ValueError('synthetic sizes and rounds must be positive')
    rng = random.Random(seed)  # Workloads only. Cryptographic coins use secrets.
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
                plus = [f'round-{day}-shared-{j}' for j in range(update_size // 2)]
                plus += [f'round-{day}-{role}-{j}' for j in range(update_size - len(plus))]
            histories[role]['updates'].append({'minus': minus, 'plus': plus})
            current[role].difference_update(minus)
            current[role].update(plus)
    return histories['S'], histories['R']


def execute(directory, s, r, config, timeout=600):
    expected = expected_history(s, r)
    directory.mkdir(parents=True, exist_ok=False)
    (directory / 'S-input.json').write_text(json.dumps(s, indent=2))
    (directory / 'R-input.json').write_text(json.dumps(r, indent=2))
    # Workloads are committed before the random public hash seed is sampled.
    if 'hash_seed' not in config:
        config['hash_seed'] = secrets.token_hex(32)
    config['peer_port'], config['cloud_port'] = free_port(), free_port()
    while config['cloud_port'] == config['peer_port']:
        config['cloud_port'] = free_port()
    (directory / 'config.json').write_text(json.dumps(config, indent=2))
    processes, handles = {}, []
    try:
        for role in ('CS', 'S', 'R'):
            log = (directory / f'{role}.log').open('w')
            handles.append(log)
            cmd = [sys.executable, '-m', 'pupsi.role', '--role', role,
                   '--config', str(directory / 'config.json'), '--output', str(directory / f'{role}-metrics.json')]
            if role != 'CS':
                cmd += ['--input', str(directory / f'{role}-input.json')]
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
    metrics = {role: json.loads((directory / f'{role}-metrics.json').read_text()) for role in processes}
    got = [v['intersection'] for v in metrics['R']]
    if got != expected:
        raise AssertionError(f'intersection mismatch: got={got}, expected={expected}')
    if any('intersection' in v for role in ('S', 'CS') for v in metrics[role]):
        raise AssertionError('non-receiver was given intersection output')
    rows = []
    for day in range(config['days'] + 1):
        records = [v for values in metrics.values() for v in values if v['state'] == day]
        rows.append({'state': day, 'seconds': max(v['seconds'] for v in records if v['role'] in ('S', 'R')),
                     'sent_bytes_all_roles': sum(v['sent_bytes'] for v in records),
                     'communication_MB_decimal': sum(v['sent_bytes'] for v in records) / 1e6,
                     'correct': True, 'intersection_size': len(expected[day])})
    result = {'status': 'passed', 'config': config, 'rows': rows,
              'environment': {'python': sys.version, 'platform': platform.platform()},
              'exit_codes': {role: p.returncode for role, p in processes.items()},
              'notes': ['Research reference backend; not security audited.',
                        'Real Paillier, DH base OT, IKNP extension, garbled singleton equality.',
                        'No cleartext equality shortcut or ideal OT in measured protocol.',
                        'd=0 includes keygen, OT setup, cache exchange and masked cloud response.',
                        'Updates include refresh, matching, OT, communication and output recovery.',
                        'JSON/hex wire overhead and length frames included; MB=10^6 bytes.',
                        'Authenticated channels assumed; loopback TCP is not remote-deployment ready.',
                        'Inputs and plaintext verification oracle belong to the test harness only.']}
    # Source provenance, no private keys, random tapes, or mask values are logged.
    root = Path(__file__).parent
    result['source_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob('*.py'))}
    (directory / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS {directory}: every state verified; sender/receiver/cloud exit 0', flush=True)
    for row in rows:
        print(f"  state={row['state']} time={row['seconds']:.4f}s comm={row['communication_MB_decimal']:.6f}MB intersection={row['intersection_size']}", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='results')
    parser.add_argument('--scenario', choices=['mixed', 'empty', 'all'], default='mixed')
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--network', choices=['loopback', 'LAN', 'WAN200'], default='loopback')
    parser.add_argument('--s-input', help='Custom sender JSON; requires --r-input')
    parser.add_argument('--r-input', help='Custom receiver JSON')
    parser.add_argument('--nmax', type=int)
    parser.add_argument('--delta', type=int)
    parser.add_argument('--synthetic-size', type=int, help='Initial size of each different set; 50 percent overlap')
    parser.add_argument('--update-size', type=int, default=1)
    parser.add_argument('--rounds', type=int, default=2)
    parser.add_argument('--workload', choices=['insertion', 'deletion', 'mixed'], default='mixed')
    parser.add_argument('--dataset-seed', type=int, default=20261210)
    parser.add_argument('--paillier-bits', type=int, default=3072)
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
            latency, bandwidth = ('0.1ms', '1000mbit') if args.network == 'LAN' else ('40ms', '200mbit')
            subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem', 'delay', latency,
                            'rate', bandwidth, 'limit', '100000'], check=True)
            net_set = True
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
                          'nmax': nmax, 'delta': delta,
                          'm': max(1, 4 * nmax // delta), 'days': len(s['updates']),
                          'network': args.network, 'backend': 'python-paillier-yao-iknp-v1'}
                if args.synthetic_size is not None:
                    config['workload'] = {'initial_size_per_party': args.synthetic_size,
                                          'update_size_per_party': args.update_size,
                                          'kind': args.workload, 'dataset_seed': args.dataset_seed}
                execute(Path(args.output) / f'{name}-{repeat + 1}', s, r, config)
    finally:
        if net_set:
            subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)


if __name__ == '__main__':
    main()
