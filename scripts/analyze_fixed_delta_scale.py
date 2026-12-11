"""Audit full-cache, valid-initial-state experiments without cloud d=0 PSI."""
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
    plan, complete = read(root / 'plan.json'), read(root / 'complete.json')
    assert complete == {'all_passed': True, 'instances': 3, 'updates': 18, 'states': 21}
    for name, digest in plan['committed_inputs_sha256'].items():
        n, role = name.split('/')
        assert hashlib.sha256((root / 'committed-inputs' / n / f'{role}-input.json').read_bytes()).hexdigest() == digest
    rows = []
    for label, n in plan['jobs']:
        folder = root / label
        s, config = read(folder / 'summary.json'), read(folder / 'config.json')
        assert s['source_sha256'] == plan['source_sha256']
        assert s['status'] == 'passed' and s['exit_codes'] == {'S': 0, 'R': 0}
        assert config['preset_initial_state'] and config['experimental_legacy_paillier']
        assert config['paillier_bits'] == 1024 and config['delta'] == 255 and config['days'] == 6
        assert config['m'] == max(1, 4*config['nmax']//255)
        assert config['hash_seed'] == plan['config']['hash_seed']
        assert not any(name in config for name in ('dataset_seed','workload','preset_initial_intersection'))
        histories = [read(folder / f'{role}-input.json') for role in ('S','R')]
        for role, history in zip(('S','R'), histories):
            committed = read(root / 'committed-inputs' / f'N{n}' / f'{role}-input.json')
            assert history['initial'] == committed['initial'] and history['updates'] == committed['updates']
        assert 'preset_initial_intersection' not in histories[0]
        x, y = [set(h['initial']) for h in histories]
        assert len(x) == len(y) == n and x != y
        expected = [sorted(x & y)]
        assert histories[1]['preset_initial_intersection'] == expected[0]
        for a,b in zip(histories[0]['updates'],histories[1]['updates']):
            for state,change in ((x,a),(y,b)):
                assert set(change['minus']) <= state and not set(change['plus']) & state
                state.difference_update(change['minus']);state.update(change['plus'])
            expected.append(sorted(x&y))
        metrics={role:read(folder/f'{role}-metrics.json') for role in ('S','R')}
        assert expected == [r['intersection'] for r in metrics['R']]
        assert not any('intersection' in r for r in metrics['S'])
        for role in ('S','R'):
            assert all(r['peer_cache_bucket_count']==config['m'] for r in metrics[role])
            for r in metrics[role][1:]:
                assert r['components']['refreshed_buckets']==1
                assert r['randomizer_inventory']=={}
                assert abs(r['seconds']-r['response_seconds'])<.01
        for kind,start,end in [('insertion',1,4),('deletion',4,7)]:
            updates=s['rows'][start:end]
            rows.append({'case':label,'n':n,'m':config['m'],'delta':255,'kind':kind,
                         'mean_update_seconds':statistics.mean(r['seconds'] for r in updates),
                         'seconds_by_epoch':[r['seconds'] for r in updates],
                         'mean_update_MB_decimal':statistics.mean(r['communication_MB_decimal'] for r in updates),
                         'mean_receiver_output_materialization_seconds_outside_update':statistics.mean(r['output_materialization_seconds_outside_update'] for r in metrics['R'][start:end]),
                         'cache_preparation_seconds_not_cloud_psi':s['rows'][0]['seconds'],
                         'cache_preparation_MB_decimal':s['rows'][0]['communication_MB_decimal'],
                         'peer_ciphertexts_per_owner':config['m']*256,
                         'refreshed_buckets_per_owner':1,'coefficient_encryptions_both_owners_per_epoch':512})
    result={'scope':plan['scope'],'security':plan['security'],'counts':complete,
            'source_sha256':plan['source_sha256'],'rows':rows,
            'analysis_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (out/'scale-analysis.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    lines=['# 固定delta，32与262144元素的真实缓存更新实验','',
           '范围：只验证从有效初始状态出发的d>=1更新，不执行云端d=0求交集。可信测试准备阶段仅向R提供I0；双方真实生成、加密、交换每一个桶的系数，不是只生成受影响桶或理想化OT。',
           '配置：Paillier模数1024位（显式legacy实验，不代表128位计算安全）、q=2^255-19、delta=255、每方4工作进程、每批16系数、密钥常驻、流水线开启、随机化缓存关闭、LAN模拟。security_bits=128仅用于统计预算。',
           '每方集合元素数量相等但内容不同，初始交集为一半。先3轮各添加1元素，再3轮各删除1元素。小档Nmax=64,m=1；大档Nmax=262147,m=4112。输入历史全部落盘后才采样公开哈希；两档共用该种子，独立生成新密钥与随机数。',
           '时间包括当轮多项式准备、重新加密、真实私有匹配、通信和增量交集维护；不包括初始状态准备，以及把整个交集排序导出或独立oracle验证。输出物化另行计时，最终JSON落盘也不在更新计时内。','',
           '| 实例 | 每方初始N | 桶数m | 操作 | 更新时间(s/轮) | 通信(MB/轮) | 全交集排序组装(s/轮，计时外) |',
           '|---|---:|---:|---|---:|---:|---:|']
    for r in rows:
        lines.append(f"| {r['case']} | {r['n']} | {r['m']} | {r['kind']} | {r['mean_update_seconds']:.6f} | {r['mean_update_MB_decimal']:.6f} | {r['mean_receiver_output_materialization_seconds_outside_update']:.6f} |")
    lines += ['','每轮双方各刷新1桶，共重新加密512个系数；这一计数在大小两档都相同。大档每方真实缓存1052672个密文，小档256个。桶号位数、内存访问和系统调度仍可能造成小差异，因此不要求秒数完全相等。','']
    for kind in ('insertion','deletion'):
        small=[r['mean_update_seconds'] for r in rows if r['n']==32 and r['kind']==kind]
        large=next(r['mean_update_seconds'] for r in rows if r['n']==2**18 and r['kind']==kind)
        lines.append(f"* {kind}：大档/两个小档实例均值之比={large/statistics.mean(small):.3f}。小档前后各1实例，大档只有1实例，每阶段3轮；不作显著性或稳定常数时间断言。")
    lines += ['','## 初始状态准备成本（不是云端初始PSI耗时）','']
    for label,n in plan['jobs']:
        r=next(r for r in rows if r['case']==label)
        lines.append(f"* {label}: {r['cache_preparation_seconds_not_cloud_psi']:.3f}s，实际发送{r['cache_preparation_MB_decimal']:.3f}MB；含密钥、基础OT、多项式和全部加密缓存交换。")
    lines += ['','交集维护已改为原地difference_update/update，避免每轮复制整个O。完整输出导出仍随交集大小增长，不能把核心更新近似平坦解读为所有本地I/O均与N无关。',
              '两组容量的独立精确组合数桶溢出上界及整数掩码预算另行保存；统计预算通过并不会提高1024位模数的计算安全。按NIST SP800-57 Part1 Rev5表2中的整数分解参数对照，1024位不是128位计算安全级别；该表针对RSA等IFC，不构成Paillier认证：https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf。',
              '本实验只覆盖N=32和2^18、u=1。未测试2^20/2^22、u=16/64/256，也不能据此宣称优于Liu2026。21项回归及真实预置状态的空集/混合/重新插入检查通过，不等于独立安全审计。','']
    (out/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    jobs = [label for label, _ in plan['jobs']]
    x = np.arange(3)
    for kind, color in [('insertion','#336B87'),('deletion','#A05C43')]:
        values = [next(r['mean_update_seconds'] for r in rows if r['case']==label and r['kind']==kind) for label in jobs]
        axes[0].plot(x, values, marker='o', color=color, label=kind.capitalize())
    axes[0].set_ylabel('Incremental update seconds incl. batch preparation')
    axes[0].set_ylim(0, axes[0].get_ylim()[1]*1.15)
    axes[0].set_xticks(x,['N=32\nbefore','N=262144','N=32\nafter'])
    axes[0].legend(fontsize=8)
    axes[0].grid(axis='y',alpha=.2)
    setup=[next(r['cache_preparation_seconds_not_cloud_psi'] for r in rows if r['case']==label) for label in jobs]
    axes[1].bar(x,setup,color='#758765')
    axes[1].set_yscale('log')
    axes[1].set_ylabel('Valid-state preparation seconds (log scale)')
    axes[1].set_xticks(x,['N=32\nbefore','N=262144','N=32\nafter'])
    axes[1].set_title('Real full encrypted-cache exchange; not cloud PSI',fontsize=9)
    for i,value in enumerate(setup):
        axes[1].text(i,value*1.15,f'{value:.2f}s',ha='center',fontsize=9)
    axes[1].set_ylim(.5,max(setup)*2)
    fig.suptitle('Fixed delta=255, one update/party; experimental 1024-bit modulus',fontsize=11)
    fig.tight_layout()
    for extension in ('png','svg'):
        fig.savefig(out/f'fixed-delta-scale.{extension}',dpi=300,bbox_inches='tight')
    plt.close(fig)
    print(json.dumps(rows,indent=2))


if __name__=='__main__':
    main()
