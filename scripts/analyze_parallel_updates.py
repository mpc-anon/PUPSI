"""Audit completed d>=1 parallel runs and export a scoped report and figure."""
import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def stats(values):
    assert len(values) == 3
    mean, sd = statistics.mean(values), statistics.stdev(values)
    return {'mean': mean, 'sample_sd': sd, 'ci95_half': 4.302652729911275 * sd / math.sqrt(3),
            'independent_instances': 3, 'values': values}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', required=True)
    parser.add_argument('--reference', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root, reference, out = map(Path, (args.suite, args.reference, args.output))
    out.mkdir(parents=True, exist_ok=True)
    complete, plan, progress = [read(root / f'{name}.json') for name in ('complete', 'plan', 'progress')]
    assert complete == {'all_passed': True, 'completed': 12, 'measured_updates': 96, 'verified_states': 108}
    assert len(progress) == 12
    audited = []
    for kind, rep, mode in plan['jobs']:
        case = f'{kind}-N32-u1-LAN'
        directory = root / case / mode / f'repetition-{rep}'
        original = reference / case / f'repetition-{rep}'
        summary = read(directory / 'summary.json')
        assert summary['source_sha256'] == plan['source_sha256']
        assert summary['status'] == 'passed' and set(summary['exit_codes'].values()) == {0}
        config = read(directory / 'config.json')
        assert all(x not in config for x in ('workload', 'dataset_seed', 'network_evidence'))
        assert config['hash_seed'] == read(original / 'config.json')['hash_seed']
        assert (config['nmax'], config['delta'], config['m'], config['days'], config['paillier_bits']) == (48, 63, 3, 8, 3072)
        assert config['workers'] == (4 if mode.startswith('parallel') else 1)
        assert config['precompute_updates'] == mode.startswith('parallel')
        x, y = set(), set()
        histories = [read(directory / f'{role}-input.json') for role in ('S', 'R')]
        for role in ('S', 'R'):
            assert read(directory / f'{role}-input.json') == read(original / f'{role}-input.json')
        x, y = [set(h['initial']) for h in histories]
        expected = [sorted(x & y)]
        for a, b in zip(histories[0]['updates'], histories[1]['updates']):
            for current, change in ((x, a), (y, b)):
                assert set(change['minus']) <= current and not set(change['plus']) & current
                current.difference_update(change['minus'])
                current.update(change['plus'])
            expected.append(sorted(x & y))
        metrics = {role: read(directory / f'{role}-metrics.json') for role in ('S', 'R', 'CS')}
        assert expected == [v['intersection'] for v in metrics['R']]
        assert [v['state'] for v in metrics['CS']] == [0]
        assert not any('intersection' in v for role in ('S', 'CS') for v in metrics[role])
        for role in ('S', 'R'):
            for state in metrics[role][1:]:
                assert abs(state['seconds'] - state['online_seconds'] - state['local_precompute_seconds']) < .01
        updates = summary['rows'][1:]
        row = {'kind': kind, 'mode': mode, 'repetition': rep,
               'full_seconds': statistics.mean(v['seconds'] for v in updates),
               'online_seconds': statistics.mean(v['online_seconds'] for v in updates),
               'local_precompute_max_owner_seconds': statistics.mean(v['local_precompute_seconds_max_owner'] for v in updates),
               'communication_MB': statistics.mean(v['communication_MB_decimal'] for v in updates),
               'setup_seconds': summary['rows'][0]['seconds'],
               'historical_seconds': statistics.mean(v['seconds'] for v in read(original / 'summary.json')['rows'][1:])}
        audited.append(row)
    groups = []
    for kind, mode in sorted({(r['kind'], r['mode']) for r in audited}):
        rows = [r for r in audited if r['kind'] == kind and r['mode'] == mode]
        groups.append({'kind': kind, 'mode': mode,
                       **{field: stats([r[field] for r in rows]) for field in
                          ('full_seconds', 'online_seconds', 'local_precompute_max_owner_seconds',
                           'communication_MB', 'setup_seconds', 'historical_seconds')}})
    result = {'scope': plan['purpose'], 'counts': complete, 'groups': groups, 'runs': audited,
              'protocol_source_sha256': plan['source_sha256'],
              'analysis_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (out / 'parallel-analysis.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    words = {'insertion': '添加', 'deletion': '删除', 'mixed': '每方各删1个并添加1个'}
    parallel = {r['kind']: r for r in groups if r['mode'].startswith('parallel')}
    control = next(r for r in groups if r['mode'].startswith('serial'))
    lines = ['# PUPSI d≥1 本地并行与预计算实测', '',
             '每方初始32个元素，每方每轮u=1，8轮；Nmax=48、δ=63、m=3，3072位Paillier。',
             '双方各4个本地工作进程，单个实例串行运行，LAN模拟环境。云端只参与初始化d=0，所有12次运行的CS记录都只有状态0。',
             '每个配置3次独立密钥/随机数运行；与原数据复用相同输入历史和公开分桶种子，保留完整原始输出。', '',
             '| 工作负载 | 原版历史完整耗时(s) | 并行版完整耗时(s) | 并行版本地准备(s) | 并行版在线耗时(s) | 通信(MB) |',
             '|---|---:|---:|---:|---:|---:|']
    for kind in ('insertion', 'deletion', 'mixed'):
        g = parallel[kind]
        lines.append(f"| {words[kind]} | {g['historical_seconds']['mean']:.4f} | {g['full_seconds']['mean']:.4f} ± {g['full_seconds']['ci95_half']:.4f} | {g['local_precompute_max_owner_seconds']['mean']:.4f} | {g['online_seconds']['mean']:.4f} | {g['communication_MB']['mean']:.6f} |")
    ratio = control['full_seconds']['mean'] / parallel['insertion']['full_seconds']['mean']
    lines += ['', f"本次另做了3次同期单进程、无提前计算的添加对照，完整耗时 {control['full_seconds']['mean']:.4f} ± {control['full_seconds']['ci95_half']:.4f} s/轮；并行版完整耗时比为 {ratio:.2f} 倍。该比值是本机实现优化结果，不是跨协议加速比。", '',
              '时间解释：完整耗时包含本轮本地预计算及在线执行；在线耗时从各方本地准备完成开始，包含等待对方消息。没有新增“准备完成”网络屏障。',
              '本地准备仅使用本轮自己的更新输入，不偷用未来轮次历史；提前生成新鲜填充根、多项式、系数密文、候选顺序与匹配掩码密文。',
              '对方多项式刷新完成后才能做的加密求值仍在在线阶段；真实私有匹配和OT也保留在线依赖。',
              '各轮先按角色计时再取S/R较大值；表中的准备和在线分别取较大值，它们不保证能直接相加为完整时间。',
              '± 表示以3个独立实例的8轮均值计算的95% Student-t区间半宽（df=2），未将8轮当作独立重复。',
              '原版历史对照与本次测量时间不同；删除和混合未增加新的单进程对照，所以其历史比值只作描述性观察。',
              '工作进程与其所属方共享信任边界，不共享另一方输入。独立进程使用spawn启动，不继承通信套接字；每个密文使用独立随机化。',
              'R的最终插入多项式可提前准备，但其明文状态、缓存发布和交集维护仍按论文顺序安装；测试覆盖同桶删除/插入和重新插入。',
              '主进程RSS不包含子进程；各子进程累计RSS高水位在原始角色记录中单独保存，不能直接当作同时内存总峰值。',
              '本次只有N0=32、u=1、8轮，不能外推大规模集合或大批量更新。功能测试通过不等于独立密码学安全审计。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    latex = [r'\begin{table}[t]', r'\centering',
             r'\caption{Local parallel update characterization, $d\geq1$, $N_0=32$, $u=1$, LAN. '
             r'Four arithmetic workers per owner; cloud participates only at $d=0$. '
             r'Full time includes preparation. Intervals are 95\% Student-$t$ over three independent instance means.}',
             r'\begin{tabular}{lrrrr}', r'\hline',
             r'Workload & Full time (s) & Local prep. (s) & Online (s) & Comm. (MB) \\', r'\hline']
    for kind in ('insertion', 'deletion', 'mixed'):
        g = parallel[kind]
        latex.append(f"{kind} & ${g['full_seconds']['mean']:.3f} \\pm {g['full_seconds']['ci95_half']:.3f}$ & "
                     f"{g['local_precompute_max_owner_seconds']['mean']:.3f} & {g['online_seconds']['mean']:.3f} & "
                     f"{g['communication_MB']['mean']:.4f} " + r'\\')
    latex += [r'\hline', r'\end{tabular}', r'\end{table}', '',
              r'Preparation uses only the current local batch. Online time starts at each owner\textquotesingle s '
              r'local readiness and includes waits for peer messages. The columns take S/R maxima separately, '
              r'so their sum need not equal the full-time maximum. Mixed updates delete and insert one element '
              r'per owner per epoch. These small reference-backend results do not establish large-scale scalability '
              r'or an advantage over another protocol.']
    (out / 'parallel-results.tex').write_text('\n'.join(latex) + '\n', encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False, 'axes.axisbelow': True})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    xs = np.arange(3)
    kinds = ('insertion', 'deletion', 'mixed')
    axes[0].bar(xs - .18, [parallel[k]['historical_seconds']['mean'] for k in kinds], width=.34,
                yerr=[parallel[k]['historical_seconds']['ci95_half'] for k in kinds], capsize=3,
                label='Original historical full time', color='#A05C43')
    axes[0].bar(xs + .18, [parallel[k]['full_seconds']['mean'] for k in kinds], width=.34,
                yerr=[parallel[k]['full_seconds']['ci95_half'] for k in kinds], capsize=3,
                label='Parallel full incl. preparation', color='#336B87')
    axes[1].bar(xs - .18, [parallel[k]['local_precompute_max_owner_seconds']['mean'] for k in kinds],
                width=.34, label='Local preparation (max owner)', color='#758765')
    axes[1].bar(xs + .18, [parallel[k]['online_seconds']['mean'] for k in kinds], width=.34,
                yerr=[parallel[k]['online_seconds']['ci95_half'] for k in kinds], capsize=3,
                label='Online incl. peer readiness wait', color='#6B7DB8')
    for axis in axes:
        axis.set_xticks(xs, ['Insertion', 'Deletion', 'Mixed'])
        axis.set_ylabel('Seconds per update')
        axis.grid(axis='y', alpha=.2)
        axis.legend(fontsize=8, loc='upper left')
        axis.set_ylim(0, axis.get_ylim()[1] * 1.2)
    fig.suptitle('d >= 1: N0=32, u=1, 4 workers per owner; cloud only at d=0', fontsize=11)
    fig.tight_layout()
    for extension in ('png', 'svg'):
        fig.savefig(out / f'parallel-updates.{extension}', dpi=300, bbox_inches='tight')
    plt.close(fig)
    print(json.dumps(groups, indent=2))


if __name__ == '__main__':
    main()
