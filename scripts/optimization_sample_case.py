"""One small real protocol case, usable by both frozen v3 and optimized v4."""
import argparse
import json
import subprocess
from pathlib import Path

from pupsi.crypto import SecretKey
from pupsi.experiment import execute
from pupsi.network import PROFILES, probe


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--kind', choices=('insertion', 'deletion', 'mixed'), required=True)
    parser.add_argument('--delta', type=int, default=63)
    args = parser.parse_args()
    source = Path(args.reference) / f'{args.kind}-N32-u1-LAN' / 'repetition-1'
    config = json.loads((source / 'config.json').read_text())
    histories = [json.loads((source / f'{role}-input.json').read_text()) for role in ('S', 'R')]
    for h in histories:
        h['updates'] = h['updates'][:3]
    config.update(days=3, delta=args.delta, m=4 * 48 // args.delta,
                  workers=4, precompute_updates=True,
                  backend='python-paillier-yao-iknp-v4-crt-product-tree' if hasattr(SecretKey, '_set_crt')
                          else 'python-paillier-yao-iknp-v3-local-parallel')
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
