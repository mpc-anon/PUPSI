"""Audit one-use accounting and distinguish latency from lifecycle cost."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def bucket(element, config):
    q = 2**255 - 19
    seed = bytes.fromhex(config['hash_seed'])
    def ranged(domain, data, bound):
        limit = 2**512 - (2**512 % bound)
        i = 0
        while True:
            x = int.from_bytes(hashlib.sha512(domain + i.to_bytes(8, 'big') + data).digest(), 'big')
            if x < limit:
                return x % bound
            i += 1
    alpha = ranged(b'PUPSI-H-v1' + seed, element.encode(), q // 3)
    return ranged(b'PUPSI-h-v1' + seed, alpha.to_bytes(32, 'big'), config['m'])


def audit_inventory(histories, metrics, config):
    final = {}
    for role, history in zip(('S', 'R'), histories):
        coefficients = masks = 0
        keys = None
        for change, state in zip(history['updates'], metrics[role][1:]):
            minus = {bucket(x, config) for x in change['minus']}
            plus = {bucket(x, config) for x in change['plus']}
            refreshed = len(minus | plus) if role == 'S' else len(minus) + len(plus)
            assert state['components']['refreshed_buckets'] == refreshed
            coefficients += refreshed * (config['delta'] + 1)
            masks += len(change['plus']) + (len(change['minus']) if role == 'S' else 0)
            inventory = state['randomizer_inventory']
            assert len(inventory) == 2
            # Refill installs peer then own key; verify cross-role identity below.
            peer, own = list(inventory)
            if keys is None:
                keys = peer, own
            assert keys == (peer, own)
            for value in inventory.values():
                assert value['generated'] - value['consumed'] == value['remaining'] >= 0
                assert value['fresh_online_fallbacks'] >= 0
            assert inventory[own]['consumed'] + inventory[own]['fresh_online_fallbacks'] == coefficients
            assert inventory[peer]['consumed'] + inventory[peer]['fresh_online_fallbacks'] == masks
        final[role] = {'peer_key': keys[0], 'own_key': keys[1],
                       'inventory': metrics[role][-1]['randomizer_inventory']}
    assert final['S']['peer_key'] == final['R']['own_key']
    assert final['R']['peer_key'] == final['S']['own_key']
    # Public keys are already present in raw evidence; the summary needs counts only.
    return {role: {kind: final[role]['inventory'][final[role][kind + '_key']]
                   for kind in ('own', 'peer')} for role in ('S', 'R')}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root, out = Path(args.suite), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    complete, plan = read(root / 'complete.json'), read(root / 'plan.json')
    assert complete == {'all_passed': True, 'completed': 7, 'updates': 21, 'states': 28}
    rows, paired_inputs, source_maps = [], {}, {}
    for job in plan['jobs']:
        label = f"{job['kind']}-{job['mode']}"
        folder = root / label
        summary, config = read(folder / 'summary.json'), read(folder / 'config.json')
        assert summary['status'] == 'passed' and set(summary['exit_codes'].values()) == {0}
        assert all(r['correct'] for r in summary['rows']) and len(summary['rows']) == 4
        assert (config['nmax'], config['delta'], config['m'], config['days'], config['workers'],
                config['security_bits'], config['paillier_bits']) == (48, 48, 4, 3, 4, 128, 3072)
        assert not any(k in config for k in ('dataset_seed', 'workload', 'network_evidence'))
        family = 'v4' if job['mode'] == 'baseline-v4' else 'v5'
        source_maps.setdefault(family, summary['source_sha256'])
        assert source_maps[family] == summary['source_sha256']
        if family == 'v5':
            assert config['pipeline_updates'] and config['precompute_updates']
            assert config['randomizer_cache_buckets'] == (2 if job['mode'] == 'pipeline-pool' else 0)
        histories = [read(folder / f'{role}-input.json') for role in ('S', 'R')]
        signature = {'histories': histories, 'hash_seed': config['hash_seed']}
        paired_inputs.setdefault(job['kind'], signature)
        assert paired_inputs[job['kind']] == signature
        x, y = [set(h['initial']) for h in histories]
        expected = [sorted(x & y)]
        for a, b in zip(histories[0]['updates'], histories[1]['updates']):
            for state, change in ((x, a), (y, b)):
                assert set(change['minus']) <= state and not set(change['plus']) & state
                state.difference_update(change['minus'])
                state.update(change['plus'])
            expected.append(sorted(x & y))
        metrics = {r: read(folder / f'{r}-metrics.json') for r in ('S', 'R', 'CS')}
        assert expected == [r['intersection'] for r in metrics['R']]
        assert [r['state'] for r in metrics['CS']] == [0]
        assert not any('intersection' in state for r in ('S', 'CS') for state in metrics[r])
        for role in ('S', 'R'):
            for state in metrics[role][1:]:
                response = state.get('response_seconds', state['seconds'])
                offline = state.get('randomizer_precompute_seconds', 0)
                assert abs(state['seconds'] - response - offline) < .01
                assert abs(response - state['local_precompute_seconds'] - state['online_seconds']) < .01
        inventory = audit_inventory(histories, metrics, config) if job['mode'] == 'pipeline-pool' else {}
        updates = summary['rows'][1:]
        def mean(field, fallback=None):
            return statistics.mean(r.get(field, r[fallback] if fallback else 0) for r in updates)
        rows.append({**job, 'label': label,
                     'mean_lifecycle_seconds': mean('seconds'),
                     'mean_response_seconds': mean('response_seconds', 'seconds'),
                     'mean_randomizer_generation_max_owner_seconds': mean('randomizer_precompute_seconds_max_owner'),
                     'mean_online_seconds': mean('online_seconds'),
                     'mean_batch_preparation_seconds': mean('local_precompute_seconds_max_owner'),
                     'mean_communication_MB': mean('communication_MB_decimal'),
                     'lifecycle_seconds_by_epoch': [r['seconds'] for r in updates],
                     'response_seconds_by_epoch': [r.get('response_seconds', r['seconds']) for r in updates],
                     'inventory_audit': inventory,
                     'summary_sha256': hashlib.sha256((folder / 'summary.json').read_bytes()).hexdigest()})
    result = {'scope': plan['scope'], 'counts': complete, 'sources_by_version': source_maps, 'rows': rows,
              'analysis_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (out / 'pipeline-analysis.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    indexed = {(r['kind'], r['mode']): r for r in rows}
    words = {'insertion': '添加', 'mixed': '混合增删', 'deletion': '删除'}
    modes = {'baseline-v4': 'v4对照', 'pipeline-only': '仅流水线', 'pipeline-pool': '流水线+材料池'}
    lines = ['# PUPSI 流水线与一次性材料池：短样本验证', '',
             '每方初始32个元素、u=1、Nmax=48、delta=48、m=4、4个本地工作进程/方、3072位Paillier、128位统计目标、LAN模拟。',
             '每个配置1个独立实例、3轮更新，共7个实例、21轮、28个含初始化的核对状态，全部通过。CS记录均只含d=0。',
             '添加和混合各比较v4对照、仅流水线、流水线加材料池；删除只做材料池诊断，没有同期对照，不能据此声称删除加速。', '',
             '| 工作负载 | 模式 | 全成本时间(s) | 响应时间(s) | 旧交互计时字段(s) | 随机化生成(s) |',
             '|---|---|---:|---:|---:|---:|']
    for kind in ('insertion', 'mixed', 'deletion'):
        for mode in modes:
            r = indexed.get((kind, mode))
            if r:
                lines.append(f"| {words[kind]} | {modes[mode]} | {r['mean_lifecycle_seconds']:.4f} | {r['mean_response_seconds']:.4f} | {r['mean_online_seconds']:.4f} | {r['mean_randomizer_generation_max_owner_seconds']:.4f} |")
    lines += ['', '时间边界：全成本从每轮随机化补池前开始，包含首次填池、补池、本轮准备、在线计算、通信和等待。响应从本方补池完成开始，仍包含等对方的时间；在线从本方首阶段准备好开始，包含等待后台插入桶完成。',
              '各列分别取S/R最大值后求3轮均值，所以分阶段列不能简单相加为全成本。随机化生成在当前批次内容被读取前完成，容量不根据当前/未来元素决定。', '',
              '旧字段online_seconds的起点随调度变化：流水线允许首阶段准备好后就推进，把后台插入计算计入该窗口，所以该字段可能增大而全成本下降。不同模式的性能比较应使用全成本和response_seconds，不能直接比较这个旧交互计时字段。',
              '## 结果解释', '']
    for kind in ('insertion', 'mixed'):
        a, p, c = [indexed[kind, mode] for mode in modes]
        lines.append(f"* {words[kind]}：仅流水线全成本相对对照比值{a['mean_lifecycle_seconds']/p['mean_lifecycle_seconds']:.2f}x；材料池响应相对对照比值{a['mean_lifecycle_seconds']/c['mean_response_seconds']:.2f}x，材料池全成本比值{a['mean_lifecycle_seconds']/c['mean_lifecycle_seconds']:.2f}x。三者是不同指标，不能互换。")
        if c['mean_lifecycle_seconds'] >= a['mean_lifecycle_seconds']:
            lines.append('  该短样本中材料池没有降低全成本；其价值主要在于提前安排计算、减少批次到达后的等待，不能称为总计算量减少。')
    lines += ['', '## 一次性与容量核对', '',
              '每方目标库存为98个自有密钥随机化因子、4个对方公钥因子。未消费库存留到下轮；只补足缺口，不跨密钥使用，不落盘，不复制/序列化材料池。',
              '每次加密先移除所用因子；失败或取消不退回。缓存不足的剩余明文走原有新鲜加密，显式计数并计入响应成本，因此缓存容量不是更新批量上限。',
              '因为补池不查看本轮内容，下一轮即使是无更新，也可能为上一轮消耗补充库存；这类成本同样保留。材料池适合存在空闲预计算时间的部署，不是无条件的吞吐优化。',
              '逐轮独立核对：生成数−消费数=余量；消费数+在线回退数=根据真实输入和公开哈希独立算出的系数/掩码加密数量；两个参与方的公钥身份交叉一致。材料因子和私钥未写入日志。', '']
    for kind in ('insertion', 'mixed', 'deletion'):
        r = indexed[kind, 'pipeline-pool']
        for role in ('S', 'R'):
            own, peer = r['inventory_audit'][role]['own'], r['inventory_audit'][role]['peer']
            lines.append(f"* {words[kind]} {role}：自有生成/消费/剩余={own['generated']}/{own['consumed']}/{own['remaining']}，对方公钥因子={peer['generated']}/{peer['consumed']}/{peer['remaining']}，在线回退总数={own['fresh_online_fallbacks']+peer['fresh_online_fallbacks']}。")
    lines += ['', '流水线保留消息顺序：R先删除，S发布合并刷新，执行私有匹配并维护交集，最后R安装/发布插入桶；只提前计算尚未安装的快照，不提前改变R的存活集合。',
              '17项原语与缓存回归、空集合/重新插入/无更新/小缓存回退功能检查通过。非复制接口保证正常API一次性消费，不能抵御同一可信进程主动读取/复制私有内存；不声称安全擦除、OS沙箱或独立密码学审计。',
              '每配置只有1个实例，3轮相互关联，不计算伪重复置信区间。不能证明全局最快，也不能外推大规模吞吐。材料池默认关闭，可用开关选择，避免把延迟改善误当成免费性能。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False, 'axes.axisbelow': True})
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    x = np.arange(2)
    for axis, metric, title in zip(axes, ('mean_lifecycle_seconds', 'mean_response_seconds'),
                                   ('Full cost incl. cold fill/refill', 'Response after local randomizer readiness')):
        for mode, shift, color, label in [('baseline-v4', -.24, '#A05C43', 'v4 control'),
                                           ('pipeline-only', 0, '#336B87', 'Pipeline'),
                                           ('pipeline-pool', .24, '#758765', 'Pipeline + cache')]:
            axis.bar(x + shift, [indexed[kind, mode][metric] for kind in ('insertion', 'mixed')],
                     width=.23, color=color, label=label)
        axis.set_xticks(x, ['Insertion', 'Mixed'])
        axis.set_ylabel('Seconds per update')
        axis.set_title(title, fontsize=10)
        axis.set_ylim(0, axis.get_ylim()[1] * 1.2)
        axis.grid(axis='y', alpha=.2)
    axes[0].legend(fontsize=8)
    fig.suptitle('Screening: one instance/mode, 3 epochs; same inputs and delta=48', fontsize=11)
    fig.tight_layout()
    for ext in ('png', 'svg'):
        fig.savefig(out / f'pipeline-comparison.{ext}', dpi=300, bbox_inches='tight')
    plt.close(fig)
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
