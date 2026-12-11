"""Independent file-level oracle and measured-phase accounting for small batches."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--suite', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root, out = Path(args.suite), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    plan, complete = read(root/'plan.json'), read(root/'complete.json')
    assert complete == {'all_passed': True, 'instances': 2, 'updates': 8, 'states': 10}
    for name, digest in plan['input_sha256'].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == digest
    rows, initial = [], []
    for n in (32, 1024):
        folder = root/f'N{n}'
        config, summary = read(folder/'config.json'), read(folder/'summary.json')
        assert not config['preset_initial_state'] and config['delta'] == 100
        assert config['nmax'] == n+1360 and config['m'] == 8*(n+1360)//100
        assert summary['source_sha256'] == plan['source_sha256']
        assert summary['exit_codes'] == {'CS': 0, 'S': 0, 'R': 0}
        s, r = read(folder/'S-input.json'), read(folder/'R-input.json')
        assert s == read(root/f'committed-N{n}-S.json')
        assert r == read(root/f'committed-N{n}-R.json')
        sm, rm, cm = (read(folder/f'{role}-metrics.json') for role in ('S','R','CS'))
        assert len(sm) == len(rm) == 5 and len(cm) == 1 and cm[0]['state'] == 0
        assert all('intersection' not in x for x in sm+cm)
        assert all(x['peer_cache_bucket_count'] == config['m'] for x in sm+rm)
        current = [set(s['initial']), set(r['initial'])]
        assert sorted(current[0]&current[1]) == rm[0]['intersection']
        capacity = read(root/f'capacity-N{n}.json')
        maximum = max(v['maximum_bucket_occupancy'] for v in capacity['actual_bucket_loads'])
        assert maximum <= 100 and capacity['chernoff_union_bound_bits'] >= 128
        initial.append({'n0': n, 'm': config['m'], 'nmax': config['nmax'],
                        'cloud_O0_seconds': summary['rows'][0]['seconds'],
                        'initial_MB': summary['rows'][0]['communication_MB_decimal'],
                        'initial_intersection_size': len(rm[0]['intersection']),
                        'cloud_workers': cm[0]['cloud_workers'],
                        'cloud_compute_elapsed_seconds': cm[0]['components']['cloud_compute_elapsed_seconds'],
                        'maximum_bucket_occupancy_all_states': maximum,
                        'overflow_upper_bound_bits': capacity['chernoff_union_bound_bits']})
        for day, u in enumerate((16,64,256,1024),1):
            for cur,h in zip(current,(s,r)):
                change = h['updates'][day-1]
                assert not change['minus'] and len(change['plus']) == u
                assert not cur & set(change['plus'])
                cur.update(change['plus'])
            assert rm[day]['intersection'] == sorted(current[0]&current[1])
            a,b,record = sm[day],rm[day],summary['rows'][day]
            assert abs(record['seconds']-max(a['seconds'],b['seconds'])) < 1e-9
            assert record['sent_bytes_all_roles'] == a['sent_bytes']+b['sent_bytes']
            refreshed = [x['components']['refreshed_buckets'] for x in (a,b)]
            assert all(0 <= x <= min(u,config['m']) for x in refreshed)
            rows.append({'n0':n, 'm':config['m'], 'state':day, 'u_per_party':u,
                         'size_before_per_party':len(current[0])-u,
                         'size_after_per_party':len(current[0]),
                         'update_seconds':record['seconds'],
                         'update_MB':record['communication_MB_decimal'],
                         'refreshed_buckets_S':refreshed[0], 'refreshed_buckets_R':refreshed[1],
                         'refreshed_coefficient_encryptions_both_owners':sum(refreshed)*101,
                         'private_match_wall_seconds_by_role':{
                             who:x['components']['private_match_wall_seconds']
                             for who,x in (('S',a),('R',b))}})
    ratios=[]
    for u in (16,64,256,1024):
        small,large = (next(x for x in rows if x['n0']==n and x['u_per_party']==u) for n in (32,1024))
        ratios.append({'u':u,'N1024_over_N32_time':large['update_seconds']/small['update_seconds'],
                       'N1024_over_N32_communication':large['update_MB']/small['update_MB']})
    result={'scope':plan['scope'],'verified':complete,'initialization':initial,
            'rows':rows,'ratios':ratios,'source_sha256':plan['source_sha256']}
    (out/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# 云端先求O0，再比较批量插入','',
           '每方初始规模32和1024，集合内容不同且初始交集占一半。真实云端O0完成后，连续四轮每方插入16、64、256、1024元素；不是每轮重置初始集合，表中N0为整个序列的初始规模。无预置交集、无理想OT。每档仅1实例，每个批量仅1轮，属于筛查而非稳定均值。','',
           '配置：delta=100、显式legacy 1024位Paillier、q=2^255-19、双方各4工作进程、云4工作进程、真实IKNP+乱码相等电路、8行打包转置、LAN模拟0.2ms/1Gbps。未使用Free-XOR/half-gates或原生OT后端；随机化池关闭。1024位不代表128位计算安全。','',
           '容量在初始化前一次确定：Nmax=N0+1360，m=floor(8*Nmax/100)，分别111/190桶，四轮期间不改变m。8倍扩张为显式实验参数变体，原论文默认4倍仍为代码默认；没有关闭桶溢出检查。输入历史写盘承诺后才采样公共哈希，不因占用或速度重试哈希。','',
           '| 初始N0 | m | 每方更新u | 更新前大小 | 更新后大小 | 更新(s) | 通信(MB) | 刷新桶 S/R |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for x in rows:
        lines.append(f"| {x['n0']} | {x['m']} | {x['u_per_party']} | {x['size_before_per_party']} | {x['size_after_per_party']} | {x['update_seconds']:.6f} | {x['update_MB']:.6f} | {x['refreshed_buckets_S']}/{x['refreshed_buckets_R']} |")
    lines+=['','更新时间包含当轮多项式、加密、求值、解密、私有匹配、OT、通信及增量交集维护；取S/R两方墙钟最大值。初始化和完整交集排序导出、JSON落盘、oracle核验不计入；每轮均独立核对正确输出。通信统计应用层实际发送的编码字节和8字节长度帧，不包括TCP/IP头部，MB=10^6字节。','',
            '## 真实初始化成本（单列，不计入更新）','']
    for x in initial:
        lines.append(f"* N0={x['n0']}: O0阶段{x['cloud_O0_seconds']:.3f}s，{x['initial_MB']:.3f}MB；初始交集{x['initial_intersection_size']}；所有状态最大桶占用{x['maximum_bucket_occupancy_all_states']}/100；两方五状态Chernoff联合上界≤2^-{x['overflow_upper_bound_bits']:.2f}。")
    lines+=['','固定delta时，单元素多项式度数固定；但批量更新刷新的是桶的并集。较小m更容易让多个更新落在同桶，从而共用一次桶刷新。因此整体开销并非严格独立于m；私有匹配仍随候选数量增长。不能把两档的所有时间差都归因于初始N，也不能从这两个小档外推2^18以上或声称优于Liu2026。','',
            '云仅在state0出现；云的桶间任务并行，输入仅为密文与公参，未接收任何所有者私钥。云记录的卷积/掩码分项为各桶worker墙钟之和，不能相加当作并行总耗时；使用cloud_compute_elapsed_seconds读取云阶段实际经过时间。','',
            '复现：构建Dockerfile后，把源码挂载为/src，设置PYTHONPATH=/src，加--cap-add NET_ADMIN；运行python scripts/compare_batch_updates.py --output results/batch-NEW（新目录）。分析用python scripts/analyze_batch_updates.py --suite results/batch-NEW --output results/batch-NEW-analysis。']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'initialization':initial,'rows':rows,'ratios':ratios},indent=2))


if __name__=='__main__':
    main()
