"""Small screening only: 3 paired cases plus one explicitly labeled parameter trial."""
import argparse
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path


def docker(*args):
    return subprocess.check_output(['docker', *map(str, args)], text=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-name', default='optimization-samples-20261211')
    parser.add_argument('--control-image', default='pupsi:baseline-v3')
    parser.add_argument('--optimized-image', default='pupsi:optimized')
    args = parser.parse_args()
    if not args.output_name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.' for c in args.output_name):
        parser.error('output name must be a plain directory name')
    repo = Path(__file__).resolve().parents[1]
    result_root = repo / 'results'
    root = result_root / args.output_name
    root.mkdir(parents=True, exist_ok=False)
    images = {name: docker('image', 'inspect', tag, '--format', '{{.Id}}').strip()
              for name, tag in [('control-v3', args.control_image), ('optimized-v4', args.optimized_image)]}
    jobs = [{'version': v, 'kind': k, 'delta': 63} for v in images
            for k in ('insertion', 'deletion', 'mixed')]
    random.Random(20261211).shuffle(jobs)
    jobs.append({'version': 'optimized-v4', 'kind': 'insertion', 'delta': 48})
    case_script = Path(__file__).with_name('optimization_sample_case.py')
    plan = {'scope': 'screening only, one instance per case, three dependent update epochs; no inferential CI',
            'images': images, 'jobs': jobs, 'rounds': 3, 'workers_per_owner': 4,
            'fixed': 'N0=32 u=1 Nmax=48 Paillier=3072 statistical target=128 LAN',
            'parameter_trial': 'delta=48,m=4 is a distinct valid padding/bucket configuration; do not label its effect algorithm-only',
            'case_script_sha256': hashlib.sha256(case_script.read_bytes()).hexdigest()}
    (root / 'plan.json').write_text(json.dumps(plan, indent=2))
    progress = []
    for job in jobs:
        label = f"{job['version']}-{job['kind']}-d{job['delta']}"
        command = ['run', '--rm', '--cap-add', 'NET_ADMIN',
                   '--mount', f'type=bind,source={result_root},target=/app/results',
                   '--mount', f'type=bind,source={repo / "examples/paper-local-20261210/raw"},target=/reference,readonly',
                   '--mount', f'type=bind,source={case_script},target=/app/sample_case.py,readonly',
                   '--entrypoint', 'python', images[job['version']], '/app/sample_case.py',
                   '--reference', '/reference', '--output', f'results/{args.output_name}/{label}',
                   '--kind', job['kind'], '--delta', str(job['delta'])]
        print(f'START {label}', flush=True)
        start = time.monotonic()
        completed = subprocess.run(['docker', *map(str, command)], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True)
        (root / (label + '.log')).write_text(completed.stdout)
        print(completed.stdout, flush=True)
        completed.check_returncode()
        summary = json.loads((root / label / 'summary.json').read_text())
        assert summary['status'] == 'passed'
        progress.append({**job, 'label': label, 'wall_seconds': time.monotonic() - start})
        (root / 'progress.json').write_text(json.dumps(progress, indent=2))
        print(f'PROGRESS {len(progress)}/{len(jobs)}', flush=True)
    (root / 'complete.json').write_text(json.dumps({'all_passed': True, 'completed': len(progress),
                                                 'updates': len(progress)*3, 'states': len(progress)*4}, indent=2))


if __name__ == '__main__':
    main()
