"""Independent correctness, selection and timing audit for worker screening."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root, out = Path(args.suite), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    complete, plan, sweep = [read(root / f'{name}.json') for name in ('complete', 'plan', 'worker-sweep')]
    assert complete == {'all_passed': True, 'completed': 6, 'updates': 18, 'states': 24}
    assert hashlib.sha256((root / 'worker-sweep.json').read_bytes()).hexdigest() == plan['selection_sha256']
    winner = min((r for r in sweep['configs'] if r['resident_keys']), key=lambda r: r['score'])
    selected = sweep['selected']
    assert all(selected[k] == winner[k] for k in ('workers', 'encrypt_chunk', 'resident_keys'))
    assert selected['evaluate_chunk'] == min(sweep['evaluation_configs'], key=lambda r: r['median_seconds'])['evaluate_chunk']
    assert selected['inline_decrypt_limit'] == int(sweep['single_decryption_inline']['median_seconds'] < sweep['single_decryption_pool']['median_seconds'])
    rows, paired, sources = [], {}, {}
    for job in plan['jobs']:
        label = f"{job['kind']}-{job['mode']}"
        folder = root / label
        summary, config = read(folder / 'summary.json'), read(folder / 'config.json')
        assert summary['status'] == 'passed' and set(summary['exit_codes'].values()) == {0}
        assert len(summary['rows']) == 4 and all(r['correct'] for r in summary['rows'])
        assert (config['nmax'], config['delta'], config['m'], config['days'], config['security_bits'], config['paillier_bits']) == (48, 48, 4, 3, 128, 3072)
        assert config['pipeline_updates'] and config['precompute_updates'] and config['randomizer_cache_buckets'] == 0
        assert not any(k in config for k in ('dataset_seed', 'workload', 'network_evidence'))
        family = 'v5' if job['mode'] == 'baseline-v5' else 'v6'
        sources.setdefault(family, summary['source_sha256'])
        assert sources[family] == summary['source_sha256']
        if family == 'v6':
            profile = selected if job['mode'] == 'selected-v6' else {
                'workers': 4, 'encrypt_chunk': 8, 'evaluate_chunk': 16,
                'resident_keys': True, 'inline_decrypt_limit': 0}
            assert all(config[k] == v for k, v in profile.items())
        else:
            assert config['workers'] == 4
        histories = [read(folder / f'{role}-input.json') for role in ('S', 'R')]
        signature = {'histories': histories, 'hash_seed': config['hash_seed']}
        paired.setdefault(job['kind'], signature)
        assert paired[job['kind']] == signature
        x, y = [set(h['initial']) for h in histories]
        expected = [sorted(x & y)]
        for a, b in zip(histories[0]['updates'], histories[1]['updates']):
            for state, change in ((x, a), (y, b)):
                assert set(change['minus']) <= state and not set(change['plus']) & state
                state.difference_update(change['minus'])
                state.update(change['plus'])
            expected.append(sorted(x & y))
        metrics = {r: read(folder / f'{r}-metrics.json') for r in ('S', 'R', 'CS')}
        assert expected == [v['intersection'] for v in metrics['R']]
        assert [v['state'] for v in metrics['CS']] == [0]
        assert not any('intersection' in v for r in ('S', 'CS') for v in metrics[r])
        for role in ('S', 'R'):
            inline = 0
            for day, state in enumerate(metrics[role][1:]):
                assert not state['randomizer_inventory']
                assert abs(state['seconds'] - state['response_seconds']) < .01
                assert abs(state['response_seconds'] - state['online_seconds'] - state['local_precompute_seconds']) < .01
                if family == 'v6':
                    batches = ([histories[1]['updates'][day]['plus']] if role == 'S' else
                               [histories[0]['updates'][day]['minus'], histories[0]['updates'][day]['plus']])
                    inline += sum(len(b) for b in batches if len(b) <= config['inline_decrypt_limit'])
                    assert state['inline_decryption_count'] == inline
        updates = summary['rows'][1:]
        rows.append({**job, 'label': label,
                     'mean_full_seconds': statistics.mean(r['seconds'] for r in updates),
                     'full_seconds_by_epoch': [r['seconds'] for r in updates],
                     'mean_communication_MB': statistics.mean(r['communication_MB_decimal'] for r in updates),
                     'setup_seconds': summary['rows'][0]['seconds'],
                     'observed_worker_pids': {role: len(metrics[role][-1]['local_worker_peak_rss_mb_by_pid']) for role in ('S', 'R')},
                     'inline_decryptions': {role: metrics[role][-1].get('inline_decryption_count', 0) for role in ('S', 'R')},
                     'summary_sha256': hashlib.sha256((folder / 'summary.json').read_bytes()).hexdigest()})
    assert sources['v6'] == sweep['source_sha256']
    result = {'scope': plan['scope'], 'counts': complete, 'selected': selected,
              'rows': rows, 'sources_by_version': sources, 'sweep': sweep,
              'analysis_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (out / 'worker-analysis.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    (out / 'selected-worker-profile.json').write_text(json.dumps(selected, indent=2), encoding='utf-8')
    indexed = {(r['kind'], r['mode']): r for r in rows}
    words = {'insertion': '添加', 'mixed': '混合增删'}
    names = {'baseline-v5': 'v5对照', 'resident-only-v6': '仅密钥常驻', 'selected-v6': '筛选配置+单元素本地解密'}
    text = ['# PUPSI 多进程与任务分块筛选', '',
            '先做两方同时运行的原语筛选，再做6个完整协议短实例。每个完整配置只有1个独立实例、3轮更新，共18轮、24个含初始化状态，全部与独立明文交集一致。',
            '固定每方初始32个元素、u=1、Nmax=48、delta=48、m=4、3072位Paillier、128位统计目标、LAN模拟。流水线开启，随机化材料池关闭；全时间包括本轮准备与在线执行。云端仅d=0参与。', '',
            f"候选配置：{selected['workers']}进程/方、加密每批{selected['encrypt_chunk']}个系数、加密求值每批{selected['evaluate_chunk']}项、密钥常驻、最多{selected['inline_decrypt_limit']}个密文时本地解密。", '',
            '## 先验筛选规则与实测', '',
            '进程数2/4/6 × 加密分块4/7/8/16，另加4进程8分块非驻留对照。各自同时提交双方49和98个系数的加密任务，包含派发/收集开销；冷启动单独记录，不纳入稳态原语计时。每负载3个计时样本，选择两个中位数之和最低的常驻配置。',
            f"13个候选中的入选评分为{winner['score']:.4f}s。该评分是两种原语负载的中位数之和，不是一轮协议时间；选择存在小样本噪声和硬件依赖。",
            f"单密文解密：进程池中位数{sweep['single_decryption_pool']['median_seconds']*1000:.3f}ms，本地主进程{sweep['single_decryption_inline']['median_seconds']*1000:.3f}ms。单次节省不足毫秒，不能夸大为整轮巨大收益。", '',
            '## 同输入完整更新', '',
            '| 工作负载 | 模式 | 完整时间(s/轮) | 通信(MB/轮) |', '|---|---|---:|---:|']
    for kind in ('insertion', 'mixed'):
        for mode in names:
            r = indexed[kind, mode]
            text.append(f"| {words[kind]} | {names[mode]} | {r['mean_full_seconds']:.4f} | {r['mean_communication_MB']:.6f} |")
    text += ['', '## 结果解释', '']
    for kind in ('insertion', 'mixed'):
        a, r, s = [indexed[kind, mode]['mean_full_seconds'] for mode in names]
        text.append(f"* {words[kind]}：仅常驻相对对照比值{a/r:.2f}x，筛选配置相对对照比值{a/s:.2f}x。只有一次完整实例，不能认定为稳定加速倍数。")
        if s >= a:
            text.append('  该负载中筛选候选未改善完整时间；原语筛选不能替代端到端验证，不将它称为该负载的最快配置。')
    text += ['', '实现变化：进程初始化只传本方私钥和对方公钥，不传对方私钥、集合输入或套接字；随后任务用密钥标识定位本方工作进程的常驻对象，减少重复序列化。进程池仍按spawn隔离；密钥驻留仅在原有本方可信边界内，不构成OS沙箱或独立安全审计。',
             '可分别设置进程数、加密分块、求值分块和本地解密阈值，保留旧方式用于对照。材料池一次性消费与跨密钥拒绝接口仍适用，未减少密钥位数或改变协议顺序。',
             '19项回归通过。每方设置的是最大进程数；实际PID数单独记录，任务少时未必同时用满。原语冷启动排除在稳态微基准之外，但完整协议初始化仍包含启动开销，首轮额外启动也照实计入更新时间。',
             '不比较不同调度下起点不同的旧online_seconds作为加速结论；本报告使用包含本轮全部工作的seconds。桌面调度/频率未固定，没有宣称全局最优或跨硬件适用。', '']
    (out / 'report.md').write_text('\n'.join(text), encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    vals = np.array([[next(r['score'] for r in sweep['configs'] if r['resident_keys'] and r['workers'] == w and r['encrypt_chunk'] == c)
                      for c in (4, 7, 8, 16)] for w in (2, 4, 6)])
    plot = axes[0].imshow(vals, cmap='Blues_r', aspect='auto')
    axes[0].set_xticks(range(4), [4, 7, 8, 16])
    axes[0].set_yticks(range(3), [2, 4, 6])
    axes[0].set_xlabel('Encryption chunk size')
    axes[0].set_ylabel('Workers per owner')
    axes[0].set_title('Two-owner primitive score (s; lower better)', fontsize=10)
    for i in range(3):
        for j in range(4):
            fraction = (vals[i, j] - vals.min()) / max(1e-12, vals.max() - vals.min())
            axes[0].text(j, i, f'{vals[i,j]:.3f}', ha='center', va='center',
                         color='white' if fraction < .5 else 'black')
    x = np.arange(2)
    for mode, shift, color, label in [('baseline-v5', -.24, '#A05C43', 'v5 control'),
                                       ('resident-only-v6', 0, '#336B87', 'Resident only'),
                                       ('selected-v6', .24, '#758765', 'Selected profile')]:
        axes[1].bar(x + shift, [indexed[k, mode]['mean_full_seconds'] for k in ('insertion', 'mixed')],
                    width=.23, color=color, label=label)
    axes[1].set_xticks(x, ['Insertion', 'Mixed'])
    axes[1].set_ylabel('Full update seconds incl. preparation')
    axes[1].set_ylim(0, axes[1].get_ylim()[1] * 1.25)
    axes[1].legend(fontsize=8)
    axes[1].set_title('End-to-end screening, one instance/mode', fontsize=10)
    fig.tight_layout()
    for ext in ('png', 'svg'):
        fig.savefig(out / f'worker-comparison.{ext}', dpi=300, bbox_inches='tight')
    plt.close(fig)
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
