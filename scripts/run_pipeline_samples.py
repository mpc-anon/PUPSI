"""Seven short cases: retain cold-fill costs, misses and leftover inventory."""
import argparse
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-name', default='pipeline-samples-20261211')
    parser.add_argument('--baseline-image', default='pupsi:baseline-v4')
    parser.add_argument('--pipeline-image', default='pupsi:pipeline')
    args = parser.parse_args()
    if not args.output_name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.' for c in args.output_name):
        parser.error('output name must be a plain directory name')
    repo = Path(__file__).resolve().parents[1]
    root = repo / 'results' / args.output_name
    root.mkdir(parents=True, exist_ok=False)
    images = {key: subprocess.check_output(['docker', 'image', 'inspect', tag, '--format', '{{.Id}}'], text=True).strip()
              for key, tag in (('baseline-v4', args.baseline_image), ('pipeline', args.pipeline_image))}
    jobs = [{'kind': kind, 'mode': mode} for kind in ('insertion', 'mixed')
            for mode in ('baseline-v4', 'pipeline-only', 'pipeline-pool')]
    random.Random(20261212).shuffle(jobs)
    jobs.append({'kind': 'deletion', 'mode': 'pipeline-pool'})
    script = Path(__file__).with_name('pipeline_sample_case.py')
    plan = {'scope': 'one independent instance/configuration, 3 dependent epochs; screening only',
            'images': images, 'jobs': jobs, 'fixed': {'n0': 32, 'u': 1, 'nmax': 48, 'delta': 48,
                    'm': 4, 'days': 3, 'workers': 4, 'security_bits': 128, 'paillier_bits': 3072},
            'cold_start': 'No free initial fill; refill before inspecting current batch; all first-fill and replenishment costs included in seconds',
            'response': 'response_seconds excludes only randomizer generation, includes ordinary peer waits and any fresh fallback',
            'cache_capacity': '98 own-key factors and 4 peer-key factors per owner; capacity is not an update-size restriction',
            'case_script_sha256': hashlib.sha256(script.read_bytes()).hexdigest()}
    (root / 'plan.json').write_text(json.dumps(plan, indent=2))
    progress = []
    for job in jobs:
        label = f"{job['kind']}-{job['mode']}"
        image = images['baseline-v4' if job['mode'] == 'baseline-v4' else 'pipeline']
        command = ['docker', 'run', '--rm', '--cap-add', 'NET_ADMIN',
                   '--mount', f'type=bind,source={repo / "results"},target=/app/results',
                   '--mount', f'type=bind,source={repo / "examples/paper-local-20261210/raw"},target=/reference,readonly',
                   '--mount', f'type=bind,source={script},target=/app/sample_case.py,readonly',
                   '--entrypoint', 'python', image, '/app/sample_case.py', '--reference', '/reference',
                   '--output', f'results/{args.output_name}/{label}', '--kind', job['kind'], '--mode', job['mode']]
        print(f'START {label}', flush=True)
        start = time.monotonic()
        result = subprocess.run(list(map(str, command)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        (root / f'{label}.log').write_text(result.stdout)
        print(result.stdout, flush=True)
        result.check_returncode()
        progress.append({**job, 'label': label, 'wall_seconds': time.monotonic() - start})
        (root / 'progress.json').write_text(json.dumps(progress, indent=2))
        print(f'PROGRESS {len(progress)}/{len(jobs)}', flush=True)
    (root / 'complete.json').write_text(json.dumps({'all_passed': True, 'completed': len(progress),
                                                 'updates': len(progress)*3, 'states': len(progress)*4}, indent=2))


if __name__ == '__main__':
    main()
