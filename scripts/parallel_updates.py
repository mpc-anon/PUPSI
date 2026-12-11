"""Run d>=1 local-parallel experiments; preserve all preparation costs.

Mount the original paper-local raw directory at --reference. This is a harness
only; no role or arithmetic worker receives another owner's input history.
"""
import argparse
import hashlib
import json
import random
import statistics
import subprocess
import time
from pathlib import Path

from pupsi.experiment import execute, scenarios
from pupsi.crypto import SecretKey
from pupsi.network import PROFILES, probe


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root, reference = Path(args.output), Path(args.reference)
    root.mkdir(parents=True, exist_ok=False)
    jobs = [(kind, rep, 'parallel4-precompute') for kind in ('insertion', 'deletion', 'mixed')
            for rep in (1, 2, 3)]
    jobs += [('insertion', rep, 'serial1-no-precompute') for rep in (1, 2, 3)]
    random.Random(20261211).shuffle(jobs)
    import pupsi
    module_root = Path(pupsi.__file__).parent
    plan = {'purpose': 'd>=1 parallel implementation comparison, not cross-protocol speedup',
            'jobs': jobs, 'workers_per_owner': 4, 'rounds': 8,
            'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sorted(module_root.glob('*.py'))},
            'harness_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'timing': 'seconds includes preparation + online; online starts at local readiness, including any peer wait',
            'preprocessing_policy': 'Only current own update batch; no future-round lookahead or key-independent free work',
            'cloud': 'CS exits after d=0; no CS updates or worker offload',
            'control': 'Fresh contemporaneous serial insertion control, 3 independent instances; historical controls for all kinds',
            'network': 'LAN simulated loopback; no competing benchmark instances'}
    (root / 'plan.json').write_text(json.dumps(plan, indent=2))
    rows = []
    latency, bandwidth, _, _ = PROFILES['LAN']
    subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem', 'delay', latency,
                    'rate', bandwidth, 'limit', '100000'], check=True)
    try:
        evidence = probe('LAN')
        (root / 'network-LAN.json').write_text(json.dumps(evidence, indent=2))
        # Correctness-only checks are explicitly excluded from performance groups.
        for name in ('mixed', 'empty'):
            s, r = scenarios(name)
            config = dict(security_bits=128, paillier_bits=3072, nmax=8, delta=8, m=4,
                          days=len(s['updates']), workers=4, precompute_updates=True,
                          network='LAN', backend=('python-paillier-yao-iknp-v4-crt-product-tree' if hasattr(SecretKey, '_set_crt')
                                   else 'python-paillier-yao-iknp-v3-local-parallel'))
            execute(root / 'excluded-functional-checks' / name, s, r, config)
        for kind, rep, mode in jobs:
            case = f'{kind}-N32-u1-LAN'
            source = reference / case / f'repetition-{rep}'
            config = read(source / 'config.json')
            s, r = [read(source / f'{role}-input.json') for role in ('S', 'R')]
            config.update(workers=4 if mode.startswith('parallel') else 1,
                          precompute_updates=mode.startswith('parallel'),
                          backend=('python-paillier-yao-iknp-v4-crt-product-tree' if hasattr(SecretKey, '_set_crt')
                                   else 'python-paillier-yao-iknp-v3-local-parallel'),
                          network_evidence=evidence)
            directory = root / case / mode / f'repetition-{rep}'
            print(f'START {case} {mode} repetition={rep}', flush=True)
            start = time.monotonic()
            report = execute(directory, s, r, config, timeout=1200)
            metrics = {role: read(directory / f'{role}-metrics.json') for role in ('S', 'R', 'CS')}
            assert [v['state'] for v in metrics['CS']] == [0], 'cloud participated after d=0'
            assert report['source_sha256'] == plan['source_sha256'], 'source drift'
            for role in ('S', 'R'):
                for state in metrics[role][1:]:
                    assert abs(state['seconds'] - state['online_seconds'] -
                               state['local_precompute_seconds'] - state['precompute_sync_seconds']) < 0.01
            updates = report['rows'][1:]
            row = {'kind': kind, 'mode': mode, 'repetition': rep,
                   'mean_full_update_seconds': statistics.mean(v['seconds'] for v in updates),
                   'mean_online_seconds': statistics.mean(v['online_seconds'] for v in updates),
                   'mean_local_precompute_seconds_max_owner': statistics.mean(v['local_precompute_seconds_max_owner'] for v in updates),
                   'mean_update_MB_decimal': statistics.mean(v['communication_MB_decimal'] for v in updates),
                   'setup_seconds': report['rows'][0]['seconds'],
                   'wall_seconds': time.monotonic() - start,
                   'cloud_update_states': 0,
                   'historical_full_update_seconds': statistics.mean(v['seconds'] for v in read(source / 'summary.json')['rows'][1:]),
                   'same_input_sha256': {role: hashlib.sha256((source / f'{role}-input.json').read_bytes()).hexdigest() for role in ('S', 'R')},
                   'same_public_hash_seed': config['hash_seed'],
                   'directory': str(directory)}
            rows.append(row)
            (root / 'progress.json').write_text(json.dumps(rows, indent=2))
            print(f"PROGRESS {len(rows)}/{len(jobs)} full={row['mean_full_update_seconds']:.4f}s online={row['mean_online_seconds']:.4f}s", flush=True)
        (root / 'complete.json').write_text(json.dumps({'all_passed': True, 'completed': len(rows),
                                                     'measured_updates': len(rows) * 8,
                                                     'verified_states': len(rows) * 9}, indent=2))
    finally:
        subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)


if __name__ == '__main__':
    main()
