"""Six short trials to validate primitive-level worker choices end to end."""
import argparse
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--selection', required=True)
    parser.add_argument('--output-name', default='worker-samples-20261211')
    parser.add_argument('--baseline-image', default='pupsi:baseline-v5')
    parser.add_argument('--tuned-image', default='pupsi:worker-tuned')
    args = parser.parse_args()
    if not args.output_name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.' for c in args.output_name):
        parser.error('output name must be a plain directory name')
    repo = Path(__file__).resolve().parents[1]
    root = repo / 'results' / args.output_name
    root.mkdir(parents=True, exist_ok=False)
    selection = Path(args.selection).resolve()
    sweep = json.loads(selection.read_text())
    images = {name: subprocess.check_output(['docker', 'image', 'inspect', tag, '--format', '{{.Id}}'], text=True).strip()
              for name, tag in (('baseline-v5', args.baseline_image), ('tuned-v6', args.tuned_image))}
    jobs = [{'kind': kind, 'mode': mode} for kind in ('insertion', 'mixed')
            for mode in ('baseline-v5', 'resident-only-v6', 'selected-v6')]
    random.Random(20261214).shuffle(jobs)
    script = Path(__file__).with_name('worker_sample_case.py')
    plan = {'scope': 'one instance/configuration, 3 dependent epochs; descriptive screening only',
            'images': images, 'jobs': jobs, 'selected': sweep['selected'],
            'selection_sha256': hashlib.sha256(selection.read_bytes()).hexdigest(),
            'case_script_sha256': hashlib.sha256(script.read_bytes()).hexdigest(),
            'fixed': {'n0': 32, 'nmax': 48, 'delta': 48, 'm': 4, 'days': 3,
                      'u': 1, 'paillier_bits': 3072, 'security_bits': 128,
                      'pipeline_updates': True, 'randomizer_cache_buckets': 0}}
    (root / 'plan.json').write_text(json.dumps(plan, indent=2))
    (root / 'worker-sweep.json').write_bytes(selection.read_bytes())
    progress = []
    for job in jobs:
        label = f"{job['kind']}-{job['mode']}"
        image = images['baseline-v5' if job['mode'] == 'baseline-v5' else 'tuned-v6']
        command = ['docker', 'run', '--rm', '--cap-add', 'NET_ADMIN',
                   '--mount', f'type=bind,source={repo / "results"},target=/app/results',
                   '--mount', f'type=bind,source={repo / "examples/paper-local-20261210/raw"},target=/reference,readonly',
                   '--mount', f'type=bind,source={script},target=/app/sample_case.py,readonly',
                   '--mount', f'type=bind,source={selection},target=/app/selection.json,readonly',
                   '--entrypoint', 'python', image, '/app/sample_case.py', '--reference', '/reference',
                   '--selection', '/app/selection.json', '--output', f'results/{args.output_name}/{label}',
                   '--kind', job['kind'], '--mode', job['mode']]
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
