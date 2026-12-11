import argparse,json,hashlib,statistics
from pathlib import Path
from analyze_same_buckets import read,buckets

def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.output);out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json');done=read(root/'complete.json');lo,hi=plan['sizes'];m=plan['config']['m']
    assert done=={'all_passed':True,'instances':2,'measured_updates':18,'restoration_updates':18,'states':38,'cloud_baseline_states':0}
    for name,h in plan['input_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
    initial=[];rows=[];outputs={};phase_sets={};configs={};histories={}
    for n in (lo,hi):
        folder=root/f'N{n}';c=read(folder/'config.json');configs[n]=c
        summary=read(folder/'summary.json');sm,rm=[read(folder/f'{r}-metrics.json') for r in ('S','R')]
        hs=[read(folder/f'{r}-input.json') for r in ('S','R')]
        histories[n]=hs
        assert hs==[read(root/f'committed-N{n}-{r}.json') for r in ('S','R')]
        assert summary['exit_codes']=={'S':0,'R':0} and summary['source_sha256']==plan['source_sha256']
        assert c['initial_cache_offline'] and c['workers']==16 and c['m']==m and c['delta']==100
        assert not c['preset_initial_state'] and 'preset_initial_intersection' not in hs[1]
        assert len(sm)==len(rm)==19 and all('intersection' not in x for x in sm)
        assert all(x[0]['offline_initialization']['prepared_buckets']==m and x[0]['offline_initialization']['coefficient_encryptions']==m*101 for x in (sm,rm))
        assert all('encryption_worker_seconds' not in x[0]['components'] for x in (sm,rm))
        assert 'intersection_size' not in sm[0]['rr22'] and rm[0]['rr22']['intersection_size']==lo//2
        assert sm[0]['rr22']['sent_bytes']==rm[0]['rr22']['received_bytes']
        assert rm[0]['rr22']['sent_bytes']==sm[0]['rr22']['received_bytes']
        initial.append({'n0':n,'precomputation_seconds':max(x[0]['offline_initialization']['seconds'] for x in (sm,rm)),
                        'd0_seconds':summary['rows'][0]['seconds'],'d0_MB':summary['rows'][0]['communication_MB_decimal'],
                        'RR22_core_seconds':max(x[0]['rr22']['core_seconds'] for x in (sm,rm)),
                        'exchange_seconds':max(x[0]['components']['rr22_cache_preparation_seconds'] for x in (sm,rm))})
        current=[set(h['initial']) for h in hs];baseline=[set(x) for x in current];outputs[n]=[]
        for day in range(19):
            if day:
                label=plan['round_labels'][day-1]
                if label['purpose']=='measured':assert current==baseline
                for cur,h in zip(current,hs):
                    change=h['updates'][day-1];assert set(change['minus'])<=cur and not cur&set(change['plus'])
                    assert len(change['minus'])==len(change['plus'])==label['u']//2
                    cur.difference_update(change['minus']);cur.update(change['plus']);assert len(cur)==n
                if label['purpose']!='measured':assert current==baseline
            assert rm[day]['intersection']==sorted(current[0]&current[1]);outputs[n].append(rm[day]['intersection'])
            assert sm[day]['peer_cache_bucket_count']==rm[day]['peer_cache_bucket_count']==m
            if not day or label['purpose']!='measured':continue
            phases={}
            for role,h,record in zip(('S','R'),hs,(sm[day],rm[day])):
                change=h['updates'][day-1];minus,plus=[buckets(change[k],c) for k in ('minus','plus')]
                phases[role]={'minus':minus,'plus':plus}
                expected=len(set(minus)|set(plus)) if role=='S' else len(minus)+len(plus)
                assert record['components']['refreshed_buckets']==expected
            key=(label['u'],label['rep'])
            if key in phase_sets:assert phases==phase_sets[key]
            else:phase_sets[key]=phases
            row=summary['rows'][day]
            assert abs(row['seconds']-max(sm[day]['seconds'],rm[day]['seconds']))<1e-9
            rows.append({'n0':n,**label,'seconds':row['seconds'],'MB':row['communication_MB_decimal'],'phase_buckets':phases})
    assert outputs[lo]==outputs[hi]
    for k in (0,1):assert histories[lo][k]['updates']==histories[hi][k]['updates']
    for key in plan['config']:assert configs[lo][key]==configs[hi][key]
    cells=[]
    for u in (16,64,256):
        cell={'total_per_party':u,'delete':u//2,'insert':u//2}
        for n in (lo,hi):
            group=[x for x in rows if x['n0']==n and x['u']==u];assert len(group)==3
            cell[str(n)]={'mean_seconds':statistics.mean(x['seconds'] for x in group),'seconds':[x['seconds'] for x in group],'mean_MB':statistics.mean(x['MB'] for x in group)}
        cells.append(cell)
    data={'verified':done,'initialization':initial,'cells':cells,'measured_rows':rows,'source_sha256':plan['source_sha256']}
    (out/'analysis.json').write_text(json.dumps(data,indent=2)+'\n')
    lines=['# 预计算、在线d=0、d>=1更新分阶段实测','',
           '双方先完成参数/密钥和base OT设置、本地桶多项式构造及全部系数加密，再同步进入在线d=0。d=0只执行真实RR22、交换预计算桶向量及同步。每方16个worker，本机共32个，delta100、共同桶数见配置、Paillier1024 legacy，RR22 ssp40四线程、LAN 0.2ms/1Gbps。没有云或预置交集。','',
           '| 每方初始N | 预计算(s) | 在线d=0(s) | RR22核心(s) | 缓存交换阶段(s) |','|---|---:|---:|---:|---:|']
    for x in initial:lines.append(f"| {x['n0']} | {x['precomputation_seconds']:.6f} | {x['d0_seconds']:.6f} | {x['RR22_core_seconds']:.6f} | {x['exchange_seconds']:.6f} |")
    lines+=['','预计算保留真实耗时和通信（公钥/base OT等离线交互），并非完全无交互的本地阶段。在线计时在双方均准备完成后重新开始，计入RR22包装、缓存编码/传输/解析和同步；未将已有缓存的生成加密重复计入。完整初始化总成本仍需包含预计算。','',
            f'| 每方总增删u | 删除+添加 | N0={lo}均值(s) | N0={hi}均值(s) |','|---|---|---:|---:|']
    for x in cells:lines.append(f"| {x['total_per_party']} | {x['delete']}+{x['insert']} | {x[str(lo)]['mean_seconds']:.6f} | {x[str(hi)]['mean_seconds']:.6f} |")
    lines+=['','两组更新元素、哈希、每个删除/插入阶段的桶编号集合、m和delta完全相同；O0大小相同且整个交集输出历史相同。每项3次会话内测量，每次一轮更新后真实逆向恢复基线，恢复时间不计入目标表。每轮更新包含新桶多项式/加密、求值/解密、匹配、OT、网络及增量交集维护；不包含初始化、全交集导出及oracle核验。','',
            '38个实际交集状态均核对通过。每组仅一个密钥实例，3次为会话内重复，不能据此证明严格常数时间。实测只支持固定参数与受影响桶时初始集合大小影响较小；更新开销仍依赖增删量、命中桶、delta、密码参数、并行资源和网络。整个组合不是128位安全承诺。','',
            '复现：Dockerfile.rr22构建镜像后，带--cap-add NET_ADMIN运行scripts/compare_rr22_mixed.py --offline-initialization --output <新目录>；分析运行scripts/analyze_offline_d0.py。']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps({'initialization':initial,'cells':cells},indent=2))

if __name__=='__main__':main()
