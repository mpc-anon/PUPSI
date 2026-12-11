"""Real full-cache update-state benchmark; does NOT run cloud PSI at d=0.

All plaintext histories are committed before the shared public hash seed.
Only R is given I0 by trusted test setup. Every encrypted peer bucket is real.
"""
import argparse
import hashlib
import json
import random
import secrets
import subprocess
import time
from pathlib import Path

from pupsi.experiment import execute, synthetic_history
from pupsi.network import PROFILES, probe


def history(size):
    s, r = synthetic_history(size, 1, 3, 'insertion', 20261211)
    # Fixed independent histories; each later deletion removes an old item.
    for index, h in enumerate((s, r)):
        deleted = random.Random(20261211 + index).sample(sorted(h['initial']), 3)
        h['updates'] += [{'minus': [x], 'plus': []} for x in deleted]
    return s, r


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=False)
    inputs = {n: history(n) for n in (32, 2**18)}
    commits = {}
    for n, parties in inputs.items():
        folder = root / 'committed-inputs' / f'N{n}'
        folder.mkdir(parents=True)
        for role, data in zip(('S', 'R'), parties):
            path = folder / f'{role}-input.json'
            path.write_text(json.dumps(data, indent=2))
            commits[f'N{n}/{role}'] = hashlib.sha256(path.read_bytes()).hexdigest()
    seed = secrets.token_hex(32)  # after all histories above are committed
    jobs = [('small-before', 32), ('large', 2**18), ('small-after', 32)]
    config = dict(security_bits=128, paillier_bits=1024, experimental_legacy_paillier=True,
                  preset_initial_state=True, delta=255, days=6, workers=4,
                  encrypt_chunk=16, evaluate_chunk=16, inline_decrypt_limit=1,
                  resident_keys=True, precompute_updates=True, pipeline_updates=True,
                  randomizer_cache_buckets=0, hash_seed=seed, network='LAN',
                  backend='python-paillier-yao-iknp-v7-incremental-update-state')
    import pupsi
    plan = {'scope': 'd>=1 valid-state benchmark, NOT full cloud PSI initialization reproduction',
            'initial_state': 'Trusted test setup supplies I0 to R only; all encrypted cache buckets are generated/exchanged',
            'security': '1024-bit Paillier is experimental legacy; security_bits=128 is statistical only',
            'config': config, 'jobs': jobs, 'committed_inputs_sha256': commits,
            'update_history': '3 epochs insert one per party, then 3 epochs delete one per party',
            'output_boundary': 'incremental intersection maintenance timed; full sorting/JSON output and oracle verification excluded',
            'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sorted(Path(pupsi.__file__).parent.glob('*.py'))}}
    (root / 'plan.json').write_text(json.dumps(plan, indent=2))
    delay, rate, _, _ = PROFILES['LAN']
    subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem', 'delay', delay,
                    'rate', rate, 'limit', '100000'], check=True)
    progress = []
    try:
        evidence = probe('LAN')
        (root / 'network.json').write_text(json.dumps(evidence, indent=2))
        for label, n in jobs:
            c = {**config, 'nmax': max(64, n + 3)}
            c['m'] = max(1, 4 * c['nmax'] // c['delta'])
            c['network_evidence'] = evidence
            print(f'START {label} N={n} delta=255 m={c["m"]}', flush=True)
            start = time.monotonic()
            execute(root / label, *inputs[n], c, timeout=3600)
            progress.append({'case': label, 'n': n, 'm': c['m'], 'wall_seconds': time.monotonic()-start})
            (root / 'progress.json').write_text(json.dumps(progress, indent=2))
            print(f'PROGRESS {len(progress)}/{len(jobs)}', flush=True)
        (root / 'complete.json').write_text(json.dumps({'all_passed': True, 'instances': 3,
                                                     'updates': 18, 'states': 21}, indent=2))
    finally:
        subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)


if __name__ == '__main__':
    main()
