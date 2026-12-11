"""Check fixed variables, baseline restoration, exact bucket IDs and outputs."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path


def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))


def hash_range(domain,message,bound):
    limit=2**512-(2**512%bound)
    for counter in range(100):
        z=int.from_bytes(hashlib.sha512(domain+counter.to_bytes(8,'big')+message).digest(),'big')
        if z<limit:return z%bound
    raise AssertionError('unexpected rejection length')


def buckets(values,c):
    seed=bytes.fromhex(c['hash_seed']);q=2**255-19
    ids=set()
    for value in values:
        alpha=hash_range(b'PUPSI-H-v1'+seed,value.encode(),q//3)
        ids.add(hash_range(b'PUPSI-h-v1'+seed,alpha.to_bytes(32,'big'),c['m']))
    return sorted(ids)


def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.output);out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json');complete=read(root/'complete.json')
    assert complete=={'all_passed':True,'instances':2,'measured_updates':30,'restoration_updates':30,'states':62}
    for name,digest in plan['input_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
    capacity=read(root/'capacity.json');assert capacity['chernoff_union_bound_bits']>=128
    configs={};histories={};outputs={};rows=[];initial=[];restores=[]
    for n in (128,264):
        folder=root/f'N{n}';c=read(folder/'config.json');configs[n]=c
        summary=read(folder/'summary.json');sm,rm,cm=(read(folder/f'{r}-metrics.json') for r in ('S','R','CS'))
        assert not c['preset_initial_state'] and c['m']==41 and c['delta']==100 and c['nmax']==520
        assert summary['source_sha256']==plan['source_sha256'] and summary['exit_codes']=={'S':0,'R':0,'CS':0}
        assert len(sm)==len(rm)==31 and len(cm)==1 and cm[0]['state']==0
        outputs[n]=[x['intersection'] for x in rm]
        assert all('intersection' not in x for x in sm+cm)
        hs=[read(folder/f'{r}-input.json') for r in ('S','R')];histories[n]=hs
        assert hs==[read(root/f'committed-N{n}-{r}.json') for r in ('S','R')]
        baseline=[set(h['initial']) for h in hs];current=[set(x) for x in baseline]
        assert len(baseline[0])==len(baseline[1])==n and len(baseline[0]&baseline[1])==64
        maximum=max(x['maximum_bucket_occupancy'] for x in capacity['actual_bucket_loads'][str(n)])
        assert maximum<=100
        initial.append({'n0':n,'cloud_O0_seconds':summary['rows'][0]['seconds'],
                        'initial_MB':summary['rows'][0]['communication_MB_decimal'],
                        'O0_size':64,'maximum_bucket_occupancy':maximum})
        for day in range(31):
            if day:
                label=plan['round_labels'][day-1]
                before=[set(x) for x in current]
                for cur,h in zip(current,hs):
                    change=h['updates'][day-1]
                    assert set(change['minus'])<=cur and not cur&set(change['plus'])
                    cur.difference_update(change['minus']);cur.update(change['plus'])
                if label['purpose']=='measured':assert before==baseline
                else:assert current==baseline
            assert rm[day]['intersection']==sorted(current[0]&current[1])
            assert sm[day]['peer_cache_bucket_count']==rm[day]['peer_cache_bucket_count']==41
            if not day:continue
            row=summary['rows'][day]
            assert abs(row['seconds']-max(sm[day]['seconds'],rm[day]['seconds']))<1e-9
            assert row['sent_bytes_all_roles']==sm[day]['sent_bytes']+rm[day]['sent_bytes']
            if label['purpose']!='measured':
                restores.append({'n0':n,'state':day,'seconds':row['seconds'],'MB':row['communication_MB_decimal']});continue
            ids={}
            for role,h,record in zip(('S','R'),hs,(sm[day],rm[day])):
                change=h['updates'][day-1];ids[role]=buckets(change['minus']+change['plus'],c)
                assert ids[role]==capacity['update_bucket_sets'][role][day-1]
                assert len(ids[role])==record['components']['refreshed_buckets']
            rows.append({'n0':n,'state':day,**label,'seconds':row['seconds'],
                         'MB':row['communication_MB_decimal'],'affected_bucket_ids':ids,
                         'coefficient_encryptions_both_owners':101*sum(map(len,ids.values()))})
    common=[k for k in plan['config'] if k not in ('peer_port','cloud_port')]
    assert all(configs[128][k]==configs[264][k] for k in common)
    assert outputs[128]==outputs[264]
    for role in range(2):
        assert set(histories[128][role]['initial'])<=set(histories[264][role]['initial'])
        assert histories[128][role]['updates']==histories[264][role]['updates']
    cells=[]
    for kind,u in plan['cases']:
        small=[x for x in rows if x['n0']==128 and x['kind']==kind and x['u']==u]
        large=[x for x in rows if x['n0']==264 and x['kind']==kind and x['u']==u]
        assert len(small)==len(large)==3
        ids=small[0]['affected_bucket_ids']
        assert all(x['affected_bucket_ids']==ids for x in small+large)
        values={}
        for n,items in ((128,small),(264,large)):
            times=[x['seconds'] for x in items]
            values[str(n)]={'mean_seconds':statistics.mean(times),'median_seconds':statistics.median(times),
                            'min_seconds':min(times),'max_seconds':max(times),'seconds':times,
                            'mean_MB':statistics.mean(x['MB'] for x in items)}
        cells.append({'kind':kind,'u_per_party':u,'affected_bucket_ids':ids,
                      'affected_buckets_S':len(ids['S']),'affected_buckets_R':len(ids['R']),
                      'results':values,'N264_over_N128_mean_time':values['264']['mean_seconds']/values['128']['mean_seconds']})
    result={'verified':complete,'same_initial_intersection':64,'same_intersections_at_every_state':True,'same_bucket_count':41,'delta':100,
            'initialization':initial,'cells':cells,'measured_rows':rows,'restoration_rows':restores,
            'source_sha256':plan['source_sha256']}
    (out/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# 相同更新元素、相同桶集合的受控实验','',
           '每方初始128与264元素；后者包含前者，加上的136个元素在双方互不相交，因此两组初始交集均为64，所有后续状态的交集内容也完全相同。两组分别真实执行云端O0；云仅在state0参与。桶数41、delta100、Nmax520、哈希、更新元素、更新顺序、并行配置和网络条件相同。输入历史先承诺落盘，再采样公共哈希，没有为命中桶挑选元素或重试种子。','',
           '每项为一轮目标更新；每次测量后实际执行逆向更新，将双方集合和交集恢复至准确初始状态，恢复成本另列，不计入目标更新耗时。每项测量3次，使用同一组内密钥/OT会话；两组密钥独立。缓存随机性和OT计数器正常前进，不克隆或复用一次性相关材料。这不是三个独立密钥实例，不能据此做显著性结论。','',
           '| 操作 | 每方更新u | 相同影响桶 S/R | N0=128 平均(s) | N0=264 平均(s) | 时间比264/128 |',
           '|---|---:|---:|---:|---:|---:|']
    for cell in cells:
        lines.append(f"| {cell['kind']} | {cell['u_per_party']} | {cell['affected_buckets_S']}/{cell['affected_buckets_R']} | {cell['results']['128']['mean_seconds']:.6f} | {cell['results']['264']['mean_seconds']:.6f} | {cell['N264_over_N128_mean_time']:.3f} |")
    lines+=['','每个操作内不只是影响桶的数量一致，而是S/R各自的完整桶编号集合也一致，见analysis.json；并且两组每方真实缓存同样41桶×101系数，桶刷新加密计数逐轮核对。每方删除256不适用于128元素基线，未测试该格。','',
            '更新时间包含当轮桶多项式、加密、求值、解密、私有匹配、OT、通信、增量交集维护及同步；取S/R最大墙钟。不含初始化、独立oracle核验、完整交集排序导出及文件落盘。应用层通信包含Base64/JSON和长度帧，不含TCP/IP头，MB=10^6字节。','',
            '配置：显式legacy 1024位Paillier（不是128位计算安全）、q=2^255-19、双方各4工作进程、云4工作进程、加密批次16、真实IKNP+四行乱码相等电路、8行打包转置、LAN模拟0.2ms/1Gbps。未集成Free-XOR/half-gates或原生OT。随机化池关闭。','',
            '桶扩张8为显式参数变体，原论文/代码默认4保持不变；两组使用相同Nmax，确保相同m，未关闭任何容量检查。','']
    for x in initial:
        lines.append(f"* 初始N0={x['n0']}: 真实O0阶段{x['cloud_O0_seconds']:.3f}s，通信{x['initial_MB']:.3f}MB；全历史最大桶占用{x['maximum_bucket_occupancy']}/100。")
    lines+=['',f"每组双方所有31状态的桶溢出Chernoff联合界≤2^-{capacity['chernoff_union_bound_bits']:.2f}；两组再取联合界≤2^-{capacity['chernoff_union_bound_bits']-1:.2f}。独立精确组合数审计另存。62个实际交集状态和所有基线恢复逐一核对通过。",'',
            '此实验只隔离这两个小规模、当前参考后端的初始规模影响；不同密钥、系统调度和缓存温度仍可能带来差异。不能由近似相同耗时推出严格常数时间、任意大集合性能或Liu2026优势。','',
            '复现：构建Dockerfile，挂载源码为/src并设PYTHONPATH=/src，加--cap-add NET_ADMIN，运行python scripts/compare_same_buckets.py --output results/same-buckets-NEW（新目录）；分析运行python scripts/analyze_same_buckets.py --suite results/same-buckets-NEW --output results/same-buckets-NEW-analysis。']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'initialization':initial,'cells':cells},indent=2))


if __name__=='__main__':main()
