"""Analyze COMPLETE real runs; export JSON, standalone figures and LaTeX.

Independent experimental units are complete instances, NOT individual epochs.
No missing configuration is filled or extrapolated. CSV/XLSX are optional
downstream views of analysis.json, not a second calculation authority.
"""
import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path


T95 = {2: 4.302652729911275, 3: 3.182446305284263, 4: 2.7764451051977987,
       5: 2.570581835636314, 6: 2.4469118487916806, 7: 2.3646242510102993,
       8: 2.306004135204166, 9: 2.2621571628540993}


def describe(values):
    n = len(values)
    if n - 1 not in T95:
        raise ValueError('supported independent repetitions: 3 through 10')
    mean, sd = statistics.mean(values), statistics.stdev(values)
    half = T95[n - 1] * sd / math.sqrt(n)
    return {'mean': mean, 'sample_sd': sd, 'ci95_half_width': half,
            'ci95_lower': mean - half, 'ci95_upper': mean + half,
            'n_independent_instances': n, 'values': values}


def read(path):
    return json.loads(path.read_text())


def source_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_outputs(directory, roles, summary):
    a, b = read(directory / 'S-input.json'), read(directory / 'R-input.json')
    x, y = set(a['initial']), set(b['initial'])
    sizes = [(len(x), len(y))]
    expected = [sorted(x & y)]
    for ca, cb in zip(a['updates'], b['updates']):
        for current, change in ((x, ca), (y, cb)):
            if not set(change['minus']) <= current or set(change['plus']) & current:
                raise AssertionError('invalid recorded history')
            current.difference_update(change['minus'])
            current.update(change['plus'])
        sizes.append((len(x), len(y)))
        expected.append(sorted(x & y))
    if expected != [row['intersection'] for row in roles['R']]:
        raise AssertionError('independent output re-verification failed')
    if [len(v) for v in expected] != [row['intersection_size'] for row in summary['rows']]:
        raise AssertionError('summary intersection-size mismatch')
    return sizes


def analyze(root):
    plan, complete = read(root / 'plan.json'), read(root / 'complete.json')
    expected_runs = len(plan['cases']) * plan['repetitions']
    if not complete['all_passed'] or complete['completed'] != expected_runs:
        raise AssertionError('suite incomplete; refuse a final analysis')
    cases, runs, rounds, components, evidence = [], [], [], [], {}
    for case in plan['cases']:
        case_runs = []
        for repetition in range(1, plan['repetitions'] + 1):
            directory = root / case['id'] / f'repetition-{repetition}'
            summary = read(directory / 'summary.json')
            if summary['status'] != 'passed' or set(summary['exit_codes'].values()) != {0}:
                raise AssertionError('unsuccessful role included')
            if summary['source_sha256'] != plan['source_sha256']:
                raise AssertionError('mixed protocol source versions')
            for key, value in plan['fixed_parameters'].items():
                if summary['config'][key] != value:
                    raise AssertionError(f'parameter drift: {key}')
            if len(summary['rows']) != 9 or any(not row['correct'] for row in summary['rows']):
                raise AssertionError('missing or incorrect state')
            roles = {role: read(directory / f'{role}-metrics.json') for role in ('S', 'R', 'CS')}
            role_config = read(directory / 'config.json')
            if any(name in role_config for name in ('workload', 'dataset_seed', 'network_evidence')):
                raise AssertionError('harness metadata leaked into role configuration')
            sizes = verify_outputs(directory, roles, summary)
            updates = summary['rows'][1:]
            record = {'case': case['id'], 'repetition': repetition,
                      'mean_update_seconds': statistics.mean(row['seconds'] for row in updates),
                      'mean_update_bytes': statistics.mean(row['sent_bytes_all_roles'] for row in updates),
                      'setup_seconds': summary['rows'][0]['seconds'],
                      'setup_bytes': summary['rows'][0]['sent_bytes_all_roles'],
                      'total_0to8_seconds': sum(row['seconds'] for row in summary['rows']),
                      'initial_size_S': sizes[0][0], 'initial_size_R': sizes[0][1],
                      'final_size_S': sizes[-1][0], 'final_size_R': sizes[-1][1],
                      'peak_rss_MiB': {role: max(v['process_peak_rss_mb'] for v in values) for role, values in roles.items()},
                      'input_sha256': {role: source_hash(directory / f'{role}-input.json') for role in ('S', 'R')},
                      'summary_sha256': source_hash(directory / 'summary.json')}
            case_runs.append(record)
            runs.append(record)
            evidence[f"{case['id']}/{repetition}"] = record['summary_sha256']
            for row, size in zip(summary['rows'], sizes):
                day = row['state']
                rr = {'case': case['id'], 'N0': case['size'], 'u': case['batch'], 'network': case['network'],
                      'repetition': repetition, **row, 'size_S': size[0], 'size_R': size[1]}
                for role in ('S', 'R', 'CS'):
                    role_row = next((v for v in roles[role] if v['state'] == day), None)
                    rr[f'{role}_process_peak_rss_MiB'] = role_row['process_peak_rss_mb'] if role_row else None
                rounds.append(rr)
            for role, values in roles.items():
                for row in values:
                    categories = row.get('components', {})
                    accounted = sum(v for name, v in categories.items() if name.endswith('_seconds'))
                    residual = row['seconds'] - accounted
                    if residual < -0.01:
                        raise AssertionError('overlapping component timings cannot be stacked')
                    components.append({'case': case['id'], 'repetition': repetition, 'role': role,
                                       'state': row['state'], 'seconds': row['seconds'],
                                       'other_or_wait_seconds': max(0, residual),
                                       'process_peak_rss_MiB': row['process_peak_rss_mb'], **categories})
        cases.append({**case, 'mean_update_seconds': describe([r['mean_update_seconds'] for r in case_runs]),
                      'mean_update_MB_decimal': describe([r['mean_update_bytes'] / 1e6 for r in case_runs]),
                      'setup_seconds': describe([r['setup_seconds'] for r in case_runs]),
                      'setup_MB_decimal': describe([r['setup_bytes'] / 1e6 for r in case_runs]),
                      'total_0to8_seconds': describe([r['total_0to8_seconds'] for r in case_runs]),
                      'peak_rss_MiB_max_over_runs': {role: max(r['peak_rss_MiB'][role] for r in case_runs) for role in ('S', 'R', 'CS')}})
    networks = {name: read(root / f'network-{name}.json') for name in sorted({c['network'] for c in cases})}
    # Fixed-width PAYLOAD arithmetic only, not measured large-N performance.
    nmax, delta = 2**22 + 8 * 2**12, 255
    m = 4 * nmax // delta
    count = m * (6 * delta + 5)
    original_grid_estimate = {'kind': 'analytical_payload_estimate_not_measurement', 'nmax': nmax, 'delta': delta, 'm': m,
                              'paillier_modulus_bits': 3072, 'fixed_ciphertext_bytes': 768,
                              'initial_ciphertext_count': count, 'initial_ciphertext_payload_GB_decimal': count * 768 / 1e9,
                              'excludes': 'public keys, OT, metadata and JSON/hex serialization overhead',
                              'note': 'Illustrative delta=255, not a parameter already selected by the manuscript. One capacity for the original grid. No runtime extrapolation.'}
    return {'plan': plan, 'case_statistics': cases, 'run_means': runs, 'rounds': rounds,
            'components': components, 'networks': networks, 'verified_summary_sha256': evidence,
            'original_grid_payload_estimate': original_grid_estimate,
            'counts': {'independent_measured_runs': len(runs), 'measured_updates': sum(r['state'] > 0 for r in rounds),
                       'verified_states_including_initial': len(rounds), 'excluded_complete_warmup_runs': 1}}


def latex(data, output):
    repetition_count = data['plan']['repetitions']
    lines = [r'% Measured local prototype results. Original large-N table remains unmeasured.',
             r'\begin{table*}[t]', r'\centering\small',
             rf'\caption{{Local PUPSI prototype measurements. {repetition_count} independent runs, eight updates per run. '
             r'Time intervals use independent run means (95\% Student-$t$). $N_{\max}=48$, $\delta=63$, $m=3$.}',
             r'\label{tab:pupsi-local-measured}', r'\begin{tabular}{llrrrllr}', r'\hline',
             r'Workload & Network & $N_0$ & $u$ & Runs & Update time (s) & Comm. (MB) & Setup (s) \\', r'\hline']
    for row in data['case_statistics']:
        t, comm, setup = row['mean_update_seconds'], row['mean_update_MB_decimal'], row['setup_seconds']
        lines.append(f"{row['workload']} & {row['network']} & {row['size']} & {row['batch']} & {t['n_independent_instances']} & "
                     f"${t['mean']:.3f} \\pm {t['ci95_half_width']:.3f}$ & {comm['mean']:.4f} & {setup['mean']:.2f} " + r'\\')
    lines += [r'\hline', r'\end{tabular}', r'\end{table*}', '',
              r'\paragraph{Scope and implementation.} '
              r'These measurements characterize a Python/GMP reference backend with 3072-bit Paillier, '
              r'a 255-bit prime field, P-256 base OT, 128-column IKNP extension and garbled singleton equality. '
              r'Selective encoding delivery uses 33-byte OT messages ($\chi=264$ bits). '
              r'Each role uses one protocol thread on an Intel Core i5-1340P laptop under Windows/WSL2/Docker. '
              r'Only the receiver obtains the intersection. Inputs are distinct 128-bit identifiers, '
              r'with 50\% initial overlap; insertion overlap is 50\% over the eight-round history. '
              r'In mixed rows each party deletes $u$ and inserts $u$ elements per epoch. '
              r'Every reported state was checked against an independent cleartext oracle after execution.', '',
              r'\paragraph{Measurement boundaries.} '
              r'State establishment includes key generation, initial bucket construction, base OT, both cache exchanges, '
              r'cloud encryption/convolution/masking and intersection recovery. Updates include refreshed polynomial '
              r'encryption, masked evaluation, private equality, selective OT delivery, communication and result maintenance. '
              r'One complete warm-up instance is excluded. No observations or outliers are discarded. '
              r'Communication counts actual framed application messages, including JSON/hex overhead, with MB=$10^6$ bytes.', '',
              r'\paragraph{Interpretation limits.} '
              r'The measured set sizes are 8--32 elements per party. These results do not establish million-element '
              r'scalability or a speedup over previous protocols. The original $2^{18}$--$2^{22}$ grid remains unmeasured. '
              r'Changing the prototype experimental range also requires revising the abstract and comparative claims. '
              r'Passing functional tests does not independently validate the cryptographic security of the implementation.']
    (output / 'paper-results.tex').write_text('\n'.join(lines) + '\n')


def plots(data, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False,
                         'axes.spines.right': False, 'savefig.dpi': 300, 'axes.axisbelow': True})
    colors = {'insertion': '#336B87', 'deletion': '#A05C43'}
    cases = data['case_statistics']

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(output / f'{name}.png', bbox_inches='tight')
        fig.savefig(output / f'{name}.svg', bbox_inches='tight')
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for workload in ('insertion', 'deletion'):
        rows = sorted([c for c in cases if c['workload'] == workload and c['network'] == 'LAN' and c['batch'] == 1], key=lambda c: c['size'])
        x = [c['size'] for c in rows]
        for ax, metric, scale in ((axes[0], 'mean_update_seconds', 1), (axes[1], 'mean_update_MB_decimal', 1)):
            ax.errorbar(x, [c[metric]['mean'] * scale for c in rows],
                        yerr=[c[metric]['ci95_half_width'] * scale for c in rows],
                        marker='o', capsize=4, label=workload.capitalize(), color=colors[workload])
            ax.set_xlabel('Initial elements per party (u = 1)')
            ax.set_xticks(x)
            ax.set_ylim(bottom=0)
            ax.grid(axis='y', alpha=.2)
    for axis, metric in zip(axes, ('mean_update_seconds', 'mean_update_MB_decimal')):
        selected = [c for c in cases if c['workload'] in ('insertion', 'deletion') and c['network'] == 'LAN' and c['batch'] == 1]
        axis.set_ylim(0, 1.12 * max(c[metric]['ci95_upper'] for c in selected))
    axes[0].set_ylabel('Full update time (seconds)')
    axes[1].set_ylabel('Application communication (MB)')
    axes[0].legend(frameon=False)
    fig.suptitle('Local prototype, fixed public capacity: Nmax = 48, delta = 63, m = 3', fontsize=11)
    save(fig, 'size-sweep')

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for workload, shift in (('insertion', -.15), ('deletion', .15)):
        rows = sorted([c for c in cases if c['workload'] == workload and c['network'] == 'LAN' and c['size'] == 32], key=lambda c: c['batch'])
        xs = np.array([c['batch'] for c in rows], dtype=float)
        for ax, metric in zip(axes, ('mean_update_seconds', 'mean_update_MB_decimal')):
            ax.bar(xs + shift, [c[metric]['mean'] for c in rows], width=.28,
                   yerr=[c[metric]['ci95_half_width'] for c in rows], capsize=4,
                   color=colors[workload], label=workload.capitalize())
            ax.set_xticks(xs)
            ax.set_xlabel('Updates per party per round (N0 = 32)')
            ax.grid(axis='y', alpha=.2)
    axes[0].set_ylabel('Full update time (seconds)')
    axes[1].set_ylabel('Application communication (MB)')
    axes[0].legend(frameon=False)
    save(fig, 'batch-sweep')

    rows = [next(c for c in cases if c['workload'] == 'insertion' and c['size'] == 32 and c['batch'] == 2 and c['network'] == n)
            for n in ('LAN', 'WAN200', 'WAN50', 'WAN5')]
    fig, ax = plt.subplots(figsize=(6, 3.8))
    ax.bar(range(4), [c['mean_update_seconds']['mean'] for c in rows],
           yerr=[c['mean_update_seconds']['ci95_half_width'] for c in rows], capsize=4, color='#336B87')
    ax.set_xticks(range(4), ['LAN\n1 Gbps', 'WAN\n200 Mbps', 'WAN\n50 Mbps', 'WAN\n5 Mbps'])
    ax.set_ylabel('Full insertion update time (seconds)')
    ax.set_title(f"N0 = 32, u = 2; mean and 95% CI across {data['plan']['repetitions']} instances")
    ax.grid(axis='y', alpha=.2)
    save(fig, 'network-sweep')

    names = ['refresh_local_seconds', 'encrypted_evaluation_and_mask_seconds', 'match_decryption_seconds',
             'private_match_wall_seconds', 'other_or_wait_seconds']
    labels = ['Refresh locally', 'Encrypted eval + mask', 'Decrypt', 'Private match (incl. wait)', 'Other / wait']
    fig, ax = plt.subplots(figsize=(9, 4.5))
    xlabels, matrix = [], []
    for workload in ('insertion', 'deletion'):
        case = f'{workload}-N32-u1-LAN'
        for role in ('S', 'R'):
            rows = [r for r in data['components'] if r['case'] == case and r['role'] == role and r['state'] > 0]
            matrix.append([statistics.mean(r.get(name, 0) for r in rows) for name in names])
            xlabels.append(f'{workload.capitalize()}\n{role}')
    matrix = np.array(matrix)
    bottom = np.zeros(4)
    palette = ['#336B87', '#9C7956', '#768966', '#677AB5', '#C8CDD1']
    for i, (label, color) in enumerate(zip(labels, palette)):
        ax.bar(range(4), matrix[:, i], bottom=bottom, label=label, color=color)
        bottom += matrix[:, i]
    ax.set_xticks(range(4), xlabels)
    ax.set_ylabel('Per-role elapsed seconds (updates)')
    ax.set_title('Stage timings within each role; do not sum S and R bars')
    ax.legend(frameon=False, ncol=2, fontsize=9.5, loc='upper left', bbox_to_anchor=(0, -.16))
    ax.grid(axis='y', alpha=.2)
    save(fig, 'stage-breakdown')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    data = analyze(Path(args.suite))
    data['analysis_script_sha256'] = source_hash(Path(__file__))
    (output / 'analysis.json').write_text(json.dumps(data, indent=2) + '\n')
    latex(data, output)
    plots(data, output)
    print(json.dumps(data['counts'], indent=2))
    print(json.dumps(data['original_grid_payload_estimate'], indent=2))


if __name__ == '__main__':
    main()
