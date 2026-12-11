"""Independent audit and descriptive summaries of seven screening instances."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', required=True)
    parser.add_argument('--microbench', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root, out = Path(args.suite), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    complete, plan = read(root / 'complete.json'), read(root / 'plan.json')
    assert complete == {'all_passed': True, 'completed': 7, 'updates': 21, 'states': 28}
    rows, fingerprints, sources = [], {}, {}
    for job in plan['jobs']:
        label = f"{job['version']}-{job['kind']}-d{job['delta']}"
        folder = root / label
        s = read(folder / 'summary.json')
        config = read(folder / 'config.json')
        assert s['status'] == 'passed' and set(s['exit_codes'].values()) == {0}
        assert (config['days'], config['nmax'], config['delta'], config['m'], config['workers']) == (
            3, 48, job['delta'], 4 * 48 // job['delta'], 4)
        assert config['precompute_updates'] and config['security_bits'] == 128 and config['paillier_bits'] == 3072
        assert not any(k in config for k in ('workload', 'dataset_seed', 'network_evidence'))
        sources.setdefault(job['version'], s['source_sha256'])
        assert sources[job['version']] == s['source_sha256']
        histories = [read(folder / f'{r}-input.json') for r in ('S', 'R')]
        signature = {'S': histories[0], 'R': histories[1], 'hash_seed': config['hash_seed']}
        fingerprints.setdefault(job['kind'], signature)
        assert fingerprints[job['kind']] == signature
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
        for role in ('S', 'R'):
            for state in metrics[role][1:]:
                assert abs(state['seconds'] - state['online_seconds'] - state['local_precompute_seconds']) < .01
        updates = s['rows'][1:]
        assert len(updates) == 3 and all(r['correct'] for r in updates)
        rows.append({**job, 'label': label, 'independent_instances': 1, 'update_epochs': 3,
                     'mean_full_seconds': statistics.mean(v['seconds'] for v in updates),
                     'mean_online_seconds': statistics.mean(v['online_seconds'] for v in updates),
                     'mean_precompute_max_owner_seconds': statistics.mean(v['local_precompute_seconds_max_owner'] for v in updates),
                     'mean_communication_MB_decimal': statistics.mean(v['communication_MB_decimal'] for v in updates),
                     'full_seconds_by_epoch': [v['seconds'] for v in updates],
                     'setup_seconds': s['rows'][0]['seconds'],
                     'cloud_update_states': 0,
                     'summary_sha256': hashlib.sha256((folder / 'summary.json').read_bytes()).hexdigest()})
    micro = read(Path(args.microbench))
    result = {'scope': 'one instance per configuration, three dependent epochs: screening only, no confidence intervals',
              'counts': complete, 'rows': rows, 'sources_by_version': sources, 'microbench': micro,
              'analysis_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (out / 'screening-analysis.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    labels = {'insertion': '添加', 'deletion': '删除', 'mixed': '混合增删（每方各删1增1）'}
    indexed = {(r['version'], r['kind'], r['delta']): r for r in rows}
    text = ['# PUPSI 更新优化：理论先行与少量抽样', '',
            '本次仅做算法筛选：每个配置1个独立实例、每实例3轮更新，共7个实例、21轮、28个含初始化的正确性核对状态。全部通过。',
            '每方初始32个元素，u=1，Nmax=48，3072位Paillier，128位统计目标，4个本地工作进程/方，LAN模拟；CS的记录均仅含d=0。',
            '同参数对照使用相同输入历史与公开哈希种子，但各自生成新密钥及随机数。本次不是论文最终重复统计，也不是全局最快证明。', '',
            '## 原语筛选（单进程，3个计时样本的中位数）', '',
            f"* 自有密钥CRT加密：{micro['public_encrypt_16']['median_seconds']/micro['own_key_crt_encrypt_16']['median_seconds']:.2f}倍；CRT解密：{micro['reference_decrypt_16']['median_seconds']/micro['crt_decrypt_16']['median_seconds']:.2f}倍。",
            '* 对方公钥的加密继续使用公开算法，不获取对方私钥；每个密文仍采用新的独立随机数。']
    for degree, value in micro['polynomials'].items():
        old, new = value['incremental']['median_seconds'], value['product_tree']['median_seconds']
        text.append(f'* {degree}次多项式构造：{old*1000:.3f} → {new*1000:.3f} ms，约{old/new:.2f}倍；为相同根集合的精确系数比较。')
    text += ['* 加密求值采用精确窗口多指数算法，并按16项分块并行；传输将大整数十进制和字节hex改为可逆base64编码。', '',
             '## 同参数完整协议对照（delta=63,m=3）', '',
             '| 工作负载 | 旧并行完整(s) | 新优化完整(s) | 完整加速比 | 新优化在线(s) | 旧/新通信(MB) |',
             '|---|---:|---:|---:|---:|---:|']
    for kind in ('insertion', 'deletion', 'mixed'):
        a, b = indexed['control-v3', kind, 63], indexed['optimized-v4', kind, 63]
        text.append(f"| {labels[kind]} | {a['mean_full_seconds']:.4f} | {b['mean_full_seconds']:.4f} | {a['mean_full_seconds']/b['mean_full_seconds']:.2f}x | {b['mean_online_seconds']:.4f} | {a['mean_communication_MB_decimal']:.4f} / {b['mean_communication_MB_decimal']:.4f} |")
    tuned = indexed['optimized-v4', 'insertion', 48]
    text += ['', '## 单独参数试验（不是纯算法加速）', '',
             f"保持Nmax=48及安全目标，将delta改为48、m=4。添加完整时间{tuned['mean_full_seconds']:.4f}s/轮，在线{tuned['mean_online_seconds']:.4f}s/轮，通信{tuned['mean_communication_MB_decimal']:.4f}MB/轮。",
             'Nmax<=delta使桶溢出在容量限制内确定性不可能，其他参数检查同样通过。该配置每桶49个系数，原配置64个；桶数、位置粒度和填充长度也发生改变，必须单独注明。', '',
             '## 计时与解释', '',
             '完整耗时包含本轮本地预计算；在线从各方准备完成开始，包含等待对方消息。准备与在线分别取S/R最大值，其和不一定等于完整最大值。',
             '仅用本轮自己的更新提前准备填充根、多项式、系数密文、候选顺序与匹配掩码；不预读未来轮次，也不把准备成本隐去。',
             '本次保留原有私有匹配/OT顺序和消息语义，未将有依赖的OT会话强行并行。加密求值仍等待所需的对方刷新缓存。',
             'CRT、乘积树和多指数均经等价测试；紧凑编码解码后协议对象相同。15项回归测试通过，不等于独立安全审计或侧信道防护认证。',
             '单实例的3轮是相关观测，不计算伪重复置信区间。桌面CPU调度、密钥与随机填充都会影响时间，不能把单组最小值写成稳定的论文性能。',
             '微基准的乘积树单项倍数不是整轮倍数：63次多项式原本仅约0.8ms，主要整体收益仍来自加解密、求值与编码。',
             '统计安全目标、密钥长度与集合容量未下调。更大规模、更多独立重复、更多网络环境尚未测量。', '']
    (out / 'report.md').write_text('\n'.join(text), encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False, 'axes.axisbelow': True})
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.7))
    kinds = ('insertion', 'deletion', 'mixed')
    x = np.arange(3)
    for axis, field, ylabel in zip(axes, ('mean_full_seconds', 'mean_online_seconds', 'mean_communication_MB_decimal'),
                                    ('Full update (s), incl. prep.', 'Online update (s), incl. peer wait', 'Application communication (MB)')):
        for version, offset, color, label in [('control-v3', -.18, '#A05C43', 'Previous parallel'),
                                               ('optimized-v4', .18, '#336B87', 'Optimized')]:
            axis.bar(x + offset, [indexed[version, k, 63][field] for k in kinds], width=.34, color=color, label=label)
        axis.set_xticks(x, ['Insert', 'Delete', 'Mixed'])
        axis.set_ylabel(ylabel)
        axis.grid(axis='y', alpha=.2)
        axis.set_ylim(0, axis.get_ylim()[1] * 1.15)
    axes[0].legend(fontsize=8)
    fig.suptitle('Screening only: N0=32, u=1, delta=63, m=3; one instance, 3 epochs', fontsize=11)
    fig.tight_layout()
    for extension in ('png', 'svg'):
        fig.savefig(out / f'optimization-screening.{extension}', dpi=300, bbox_inches='tight')
    plt.close(fig)
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
