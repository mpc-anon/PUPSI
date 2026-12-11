"""Predeclared local prototype suite. No extrapolated large-N table entries."""
import argparse
import hashlib
import json
import os
import platform
import random
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .experiment import execute, synthetic_history
from .network import PROFILES, probe


def environment():
    cpu = Path('/proc/cpuinfo').read_text()
    model = next((line.split(':', 1)[1].strip() for line in cpu.splitlines() if line.startswith('model name')), 'unknown')
    return {'cpu_model': model, 'logical_processors': os.cpu_count(),
            'platform': platform.platform(), 'memory': Path('/proc/meminfo').read_text().splitlines()[:3],
            'cpu_quota': Path('/sys/fs/cgroup/cpu.max').read_text().strip() if Path('/sys/fs/cgroup/cpu.max').exists() else None,
            'thread_policy': 'One protocol thread per role; no CPU affinity pinning; no concurrent benchmark instances.'}


def run_suite(root, repetitions=3, groups=None):
    root.mkdir(parents=True, exist_ok=False)
    cases = []
    for workload in ('insertion', 'deletion'):
        for size, batch in ((8, 1), (16, 1), (32, 1), (32, 2)):
            cases.append({'id': f'{workload}-N{size}-u{batch}-LAN', 'workload': workload,
                          'size': size, 'batch': batch, 'network': 'LAN'})
    for network in ('WAN200', 'WAN50', 'WAN5'):
        cases.append({'id': f'insertion-N32-u2-{network}', 'workload': 'insertion',
                      'size': 32, 'batch': 2, 'network': network})
    cases.append({'id': 'mixed-N32-u1-LAN', 'workload': 'mixed', 'size': 32, 'batch': 1, 'network': 'LAN'})
    if groups:
        cases = [c for c in cases if c['network'] in groups]
    plan = {'scope': 'Local prototype characterization; NOT the manuscript 2^18--2^22 comparison grid.',
            'created_Asia_Shanghai': datetime.now(timezone(timedelta(hours=8))).isoformat(),
            'fixed_parameters': {'nmax': 48, 'delta': 63, 'm': 3, 'days': 8, 'security_bits': 128,
                                 'paillier_bits': 3072, 'backend': 'python-paillier-yao-iknp-v2-karatsuba'},
            'cases': cases, 'repetitions': repetitions, 'complete_instance_warmups': 1,
            'environment': environment(),
            'analysis': '95% Student-t intervals use independent per-instance 8-round means, not 8*r pseudo-replicates.',
            'input_policy': '128-bit hex identifiers; 50% initial overlap; insertion overlap 50% over 8 rounds; inputs before hashing.',
            'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))}}
    (root / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    records = []

    def one(case, repetition, evidence, directory):
        config = dict(plan['fixed_parameters'])
        seed = 20261210 + repetition
        config.update(network=case['network'], network_evidence=evidence,
                      workload={'initial_size_per_party': case['size'], 'update_size_per_party': case['batch'],
                                'kind': case['workload'], 'dataset_seed': seed, 'dataset_version': 'v3'})
        s, r = synthetic_history(case['size'], case['batch'], 8, case['workload'], seed)
        start = time.perf_counter()
        print(f"START {case['id']} repetition={repetition} output={directory}", flush=True)
        execute(directory, s, r, config, timeout=1200)
        return {'case': case['id'], 'repetition': repetition, 'directory': str(directory),
                'elapsed_wall_seconds': time.perf_counter() - start}

    for profile in ('LAN', 'WAN200', 'WAN50', 'WAN5'):
        group = [case for case in cases if case['network'] == profile]
        if not group:
            continue
        latency, bandwidth, _, _ = PROFILES[profile]
        subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem', 'delay', latency,
                        'rate', bandwidth, 'limit', '100000'], check=True)
        try:
            evidence = probe(profile)
            (root / f'network-{profile}.json').write_text(json.dumps(evidence, indent=2))
            if profile == 'LAN':
                warm = {'id': 'warmup', 'size': 16, 'batch': 1, 'workload': 'mixed', 'network': 'LAN'}
                one(warm, 0, evidence, root / 'excluded-warmup')
            jobs = [(case, r) for case in group for r in range(1, repetitions + 1)]
            random.Random(20261210).shuffle(jobs)
            for case, rep in jobs:
                record = one(case, rep, evidence, root / case['id'] / f'repetition-{rep}')
                records.append(record)
                (root / 'progress.json').write_text(json.dumps(records, indent=2))
                print(f'PROGRESS {len(records)}/{len(cases) * repetitions}', flush=True)
        finally:
            subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)
    (root / 'complete.json').write_text(json.dumps({'completed': len(records), 'expected': len(cases) * repetitions,
                                                  'all_passed': True}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='results/paper-local')
    parser.add_argument('--repetitions', type=int, default=3)
    parser.add_argument('--profiles', nargs='+', choices=list(PROFILES))
    args = parser.parse_args()
    if args.repetitions < 3:
        parser.error('paper-local suite requires at least three independent repetitions')
    run_suite(Path(args.output), args.repetitions, args.profiles)
