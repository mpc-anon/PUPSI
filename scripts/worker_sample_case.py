"""Full update trial for the worker-pool screening, with no material cache."""
import argparse
import json
import subprocess
from pathlib import Path

from pupsi.experiment import execute
from pupsi.network import PROFILES, probe


def main():
    parser = argparse.ArgumentParser()
    for name in ('reference', 'output', 'kind', 'mode', 'selection'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    assert args.kind in ('insertion', 'mixed')
    assert args.mode in ('baseline-v5', 'resident-only-v6', 'selected-v6')
    source = Path(args.reference) / f'{args.kind}-N32-u1-LAN' / 'repetition-1'
    config = json.loads((source / 'config.json').read_text())
    histories = [json.loads((source / f'{role}-input.json').read_text()) for role in ('S', 'R')]
    for h in histories:
        h['updates'] = h['updates'][:3]
    selected = json.loads(Path(args.selection).read_text())['selected']
    profile = (selected if args.mode == 'selected-v6' else
               {'workers': 4, 'encrypt_chunk': 8, 'evaluate_chunk': 16,
                'inline_decrypt_limit': 0, 'resident_keys': args.mode != 'baseline-v5'})
    config.update(days=3, delta=48, m=4, precompute_updates=True,
                  pipeline_updates=True, randomizer_cache_buckets=0,
                  backend='python-paillier-yao-iknp-v5-pipeline-one-use-cache' if args.mode == 'baseline-v5'
                          else 'python-paillier-yao-iknp-v6-resident-worker-tuning', **profile)
    delay, rate, _, _ = PROFILES['LAN']
    subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem', 'delay', delay,
                    'rate', rate, 'limit', '100000'], check=True)
    try:
        config['network_evidence'] = probe('LAN')
        execute(Path(args.output), *histories, config, timeout=1200)
        cs = json.loads((Path(args.output) / 'CS-metrics.json').read_text())
        assert [r['state'] for r in cs] == [0]
    finally:
        subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)


if __name__ == '__main__':
    main()
