"""Small N=32/1024 comparison AFTER real cloud O0; no preset state."""
import argparse
import hashlib
import json
import math
import secrets
import subprocess
import time
from pathlib import Path

import pupsi
from pupsi.crypto import bucket
from pupsi.experiment import execute, synthetic_history
from pupsi.network import PROFILES, probe


def workload(n):
    s, r = synthetic_history(n, 1, 1, 'insertion', 20261211)
    for role, h in zip(('S', 'R'), (s, r)):
        h['updates'] = []
        for day, count in enumerate((16, 64, 256, 1024)):
            names = [f'batch-{day}-shared-{j}' for j in range(count // 2)]
            names += [f'batch-{day}-{role}-{j}' for j in range(count // 2)]
            values = [hashlib.sha256(x.encode()).digest()[:16].hex() for x in names]
            h['updates'].append({'minus': [], 'plus': values})
    return s, r


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=False)
    workloads = {n: workload(n) for n in (32, 1024)}
    hashes = {}
    for n, histories in workloads.items():
        for role, h in zip(('S', 'R'), histories):
            path = root / f'committed-N{n}-{role}.json'
            path.write_text(json.dumps(h, indent=2))
            hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    seed = secrets.token_hex(32)  # histories fixed before public hash, no retry
    base = dict(security_bits=128, paillier_bits=1024,
                experimental_legacy_paillier=True, preset_initial_state=False,
                delta=100, bucket_expansion=8, days=4, workers=4, cloud_workers=4,
                encrypt_chunk=16, evaluate_chunk=16, inline_decrypt_limit=1,
                resident_keys=True, precompute_updates=True, pipeline_updates=True,
                randomizer_cache_buckets=0, hash_seed=seed, network='LAN',
                backend='real-cloud-O0-batch-insert-packed-IKNP')
    plan = {'scope': 'Small screening: actual cloud O0, then four consecutive insertion batches per party.',
            'sizes': [32, 1024], 'batches': [16, 64, 256, 1024],
            'capacity': 'Nmax=N0+16+64+256+1024; m=floor(8*Nmax/100), fixed for all rounds',
            'parameter_variant': 'Explicit expansion 8, manuscript default 4 unchanged; statistical checks retained.',
            'config': base, 'input_sha256': hashes,
            'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sorted(Path(pupsi.__file__).parent.glob('*.py'))}}
    (root / 'plan.json').write_text(json.dumps(plan, indent=2))
    delay, rate, _, _ = PROFILES['LAN']
    subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem',
                    'delay', delay, 'rate', rate, 'limit', '100000'], check=True)
    progress = []
    try:
        evidence = probe('LAN')
        (root / 'network.json').write_text(json.dumps(evidence, indent=2))
        for n, histories in workloads.items():
            config = {**base, 'nmax': n + 1360, 'network_evidence': evidence}
            config['m'] = 8 * config['nmax'] // 100
            loads = []
            for role, h in zip(('S', 'R'), histories):
                current = set(h['initial'])
                for day in range(5):
                    if day:
                        current.update(h['updates'][day - 1]['plus'])
                    counts = [0] * config['m']
                    for value in current:
                        counts[bucket(value, config)] += 1
                    assert max(counts) <= 100, 'overflow: abort, never reseed'
                    loads.append({'role': role, 'state': day, 'size': len(current),
                                  'maximum_bucket_occupancy': max(counts)})
            mean = config['nmax'] / config['m']
            bits = -(math.log(2*config['m']*5) - mean + 101*(1+math.log(mean/101))) / math.log(2)
            assert bits >= 128
            (root / f'capacity-N{n}.json').write_text(json.dumps(
                {'nmax': config['nmax'], 'm': config['m'], 'delta': 100,
                 'chernoff_union_bound_bits': bits, 'actual_bucket_loads': loads}, indent=2))
            print(f'START N={n} Nmax={config["nmax"]} m={config["m"]}; actual cloud O0 first', flush=True)
            start = time.monotonic()
            result = execute(root / f'N{n}', *histories, config, timeout=1800)
            assert set(result['exit_codes']) == {'S', 'R', 'CS'}
            progress.append({'n': n, 'seconds': time.monotonic()-start,
                             'states_verified': len(result['rows'])})
            (root / 'progress.json').write_text(json.dumps(progress, indent=2))
        (root / 'complete.json').write_text(json.dumps(
            {'all_passed': True, 'instances': 2, 'updates': 8, 'states': 10}, indent=2))
    finally:
        subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)


if __name__ == '__main__':
    main()
