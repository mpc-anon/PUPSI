"""Small paired-input pipeline/cache experiment, including cold refill costs."""
import argparse
import json
import subprocess
from pathlib import Path

from pupsi.experiment import execute
from pupsi.network import PROFILES, probe
from pupsi.parallel import LocalWorkers


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--kind', choices=('insertion', 'deletion', 'mixed'), required=True)
    parser.add_argument('--mode', choices=('baseline-v4', 'pipeline-only', 'pipeline-pool'), required=True)
    args = parser.parse_args()
    source = Path(args.reference) / f'{args.kind}-N32-u1-LAN' / 'repetition-1'
    config = json.loads((source / 'config.json').read_text())
    histories = [json.loads((source / f'{role}-input.json').read_text()) for role in ('S', 'R')]
    for h in histories:
        h['updates'] = h['updates'][:3]
    is_v5 = hasattr(LocalWorkers, 'refill_randomizers')
    assert is_v5 == (args.mode != 'baseline-v4'), 'wrong image for case mode'
    config.update(days=3, delta=48, m=4, workers=4, precompute_updates=True,
                  pipeline_updates=args.mode != 'baseline-v4',
                  randomizer_cache_buckets=2 if args.mode == 'pipeline-pool' else 0,
                  randomizer_cache_masks=4,
                  backend='python-paillier-yao-iknp-v5-pipeline-one-use-cache' if is_v5
                          else 'python-paillier-yao-iknp-v4-crt-product-tree')
    delay, rate, _, _ = PROFILES['LAN']
    subprocess.run(['tc', 'qdisc', 'add', 'dev', 'lo', 'root', 'netem', 'delay', delay,
                    'rate', rate, 'limit', '100000'], check=True)
    try:
        config['network_evidence'] = probe('LAN')
        report = execute(Path(args.output), *histories, config, timeout=1200)
        cs = json.loads((Path(args.output) / 'CS-metrics.json').read_text())
        assert [r['state'] for r in cs] == [0]
        assert report['status'] == 'passed'
    finally:
        subprocess.run(['tc', 'qdisc', 'del', 'dev', 'lo', 'root'], check=True)


if __name__ == '__main__':
    main()
