"""Same-history exploratory C++ baseline. Run AFTER PUPSI suite, not concurrently.

Full intersection values are not exposed by the unmodified author binary;
we check every day's reported +/- counts. This distinction is preserved in
the report. No same-security or same-output-policy speedup is inferred.
"""
import argparse
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path

IMAGE = 'ghcr.io/qqqqyyy/fastupsi@sha256:47610af00af65d354f8523305ab8bb61649d53bece2fcc7b989ce9c2f94da586'
CONTAINER = 'pupsi-fastupsi-context'


def docker(*args):
    return subprocess.check_output(['docker', *map(str, args)], stderr=subprocess.STDOUT, text=True)


def data_file(history, initial_intersection):
    out = io.BytesIO()
    updates = history['updates']
    add = len(updates[0]['plus'])
    delete = len(updates[0]['minus'])
    out.write(f"{len(history['initial'])} {len(updates)} {add} {delete}\n".encode())

    def vector(items):
        out.write(f'{len(items)}\n'.encode())
        for x in items:
            raw = bytes.fromhex(x)
            if len(raw) != 16:
                raise ValueError('baseline adapter requires 128-bit hex IDs')
            out.write(raw)
        out.write(b'\n')

    vector(history['initial'])
    vector(sorted(initial_intersection))
    for change in updates:
        if len(change['plus']) != add or len(change['minus']) != delete:
            raise ValueError('baseline binary requires fixed daily batch counts')
        vector(change['plus'])
    for change in updates:
        vector(change['minus'])
    return out.getvalue()


def expected_counts(s, r):
    x, y = set(s['initial']), set(r['initial'])
    previous = x & y
    out = []
    for a, b in zip(s['updates'], r['updates']):
        for current, change in ((x, a), (y, b)):
            current.difference_update(change['minus'])
            current.update(change['plus'])
        now = x & y
        out.append([len(previous - now), len(now - previous)])
        previous = now
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    suite, output = Path(args.suite), Path(args.output)
    if not (suite / 'complete.json').exists():
        raise RuntimeError('PUPSI suite must finish first; avoid competing measurements')
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    docker('run', '-d', '--name', CONTAINER, '--cap-add', 'NET_ADMIN', IMAGE, 'sleep', 'infinity')
    try:
        docker('cp', str(Path(__file__).with_name('fastupsi-run.sh')), CONTAINER + ':/tmp/fastupsi-run.sh')
        for workload in ('insertion', 'deletion'):
            for batch in (1, 2):
                case = f'{workload}-N32-u{batch}-LAN'
                for rep in range(1, 4):
                    directory = suite / case / f'repetition-{rep}'
                    s, r = [json.loads((directory / f'{role}-input.json').read_text()) for role in ('S', 'R')]
                    truth = expected_counts(s, r)
                    initial_intersection = set(s['initial']) & set(r['initial'])
                    for protocol in ('tree', 'cuckoo'):
                        dest = output / case / f'{protocol}-{rep}'
                        dest.mkdir(parents=True)
                        for i, history in enumerate((s, r)):
                            file = dest / f'party{i}.txt'
                            file.write_bytes(data_file(history, initial_intersection))
                            docker('cp', file, f'{CONTAINER}:/home/fastupsi/build/party{i}.txt')
                        status = docker('exec', CONTAINER, 'bash', '/tmp/fastupsi-run.sh', protocol, workload, 'LAN')
                        for i in (0, 1):
                            docker('cp', f'{CONTAINER}:/tmp/pupsi-baseline-p{i}.log', dest / f'party{i}.log')
                        log = (dest / 'party0.log').read_text()
                        for i in (0, 1):
                            observed = [[int(a), int(b)] for _, a, b in re.findall(r'\[Day (\d+)\]: -(\d+), \+(\d+)', (dest / f'party{i}.log').read_text())]
                            if observed != truth:
                                raise AssertionError(f'baseline daily-count mismatch in {dest}, party {i}: {observed} != {truth}')
                        times = re.findall(r'^day\s+7\s+([0-9.]+)', log, re.M)
                        communication = re.findall(r'\[Comm\.\(MB\)\].*total = ([0-9.]+)', log)
                        if len(times) != 1 or len(communication) != 1:
                            raise ValueError('cannot parse author performance log')
                        row = {'case': case, 'protocol': protocol, 'repetition': rep, 'days': 8,
                               'mean_update_seconds': float(times[0]) / 8000,
                               'mean_update_MB_decimal_approx': float(communication[0]) * 1024**2 / 8 / 1e6,
                               'daily_delta_counts_verified': True,
                               'full_intersection_values_independently_verified': False,
                               'author_timer_source_precision': 'cumulative milliseconds printed to 0.1ms',
                               'author_comm_source_precision': 'total MiB printed to 0.001 MiB',
                               'identical_inputs_sha256': {role: hashlib.sha256((directory / f'{role}-input.json').read_bytes()).hexdigest() for role in ('S', 'R')},
                               'image': IMAGE, 'exit_status': status.strip(),
                               'comparison_limitations': ['PUPSI Python vs author C++', 'one-sided vs two-sided output',
                                                          'PUPSI statistical target 128 vs author declared 40',
                                                          'bucket-index update leakage differs',
                                                          'different serialization and byte counters; approximate communication conversion']}
                        (dest / 'measurement.json').write_text(json.dumps(row, indent=2))
                        rows.append(row)
                        print(f"BASELINE {case} {protocol} rep={rep}: {row['mean_update_seconds']:.6f}s", flush=True)
        (output / 'summary.json').write_text(json.dumps(rows, indent=2))
    finally:
        docker('stop', CONTAINER)


if __name__ == '__main__':
    main()
