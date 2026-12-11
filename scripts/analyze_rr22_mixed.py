"""Audit real native RR22 output, complete caches and same-phase bucket sets."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path

from analyze_same_buckets import read,buckets


def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.output);out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json');complete=read(root/'complete.json');capacity=read(root/'capacity.json')
    assert complete=={'all_passed':True,'instances':2,'measured_updates':18,'restoration_updates':18,'states':38,'cloud_baseline_states':2}
    for name,h in plan['input_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
    initial=[];rows=[];restores=[];histories={};outputs={};configs={}
    for n in (128,264):
        folder=root/f'N{n}';c=read(folder/'config.json');configs[n]=c
        summary=read(folder/'summary.json');sm,rm=(read(folder/f'{role}-metrics.json') for role in ('S','R'))
        assert summary['source_sha256']==plan['source_sha256'] and summary['exit_codes']=={'S':0,'R':0}
        assert c['initial_psi']=='rr22' and not c['preset_initial_state'] and c['delta']==100 and c['m']==41
        assert not (folder/'CS-metrics.json').exists()
        assert len(sm)==len(rm)==19 and all('intersection' not in x for x in sm)
        hs=[read(folder/f'{role}-input.json') for role in ('S','R')];histories[n]=hs
        assert hs==[read(root/f'committed-N{n}-{role}.json') for role in ('S','R')]
        assert 'preset_initial_intersection' not in hs[1]
        sn,rn=sm[0]['rr22'],rm[0]['rr22']
        assert 'intersection_size' not in sn and rn['intersection_size']==64
        assert sn['set_size']==rn['set_size']==sn['peer_size']==rn['peer_size']==n
        assert sn['sent_bytes']==rn['received_bytes'] and rn['sent_bytes']==sn['received_bytes']
        assert sn['ssp']==rn['ssp']==40 and sn['threads']==rn['threads']==4
        baseline=[set(h['initial']) for h in hs];current=[set(x) for x in baseline]
        assert len(baseline[0]&baseline[1])==64
        outputs[n]=[x['intersection'] for x in rm]
        maximum=max(x['maximum_bucket_occupancy'] for x in capacity['actual_bucket_loads'][str(n)])
        assert maximum<=100 and capacity['chernoff_union_bound_bits']>=128
        cloud=root/f'cloud-N{n}';csum=read(cloud/'summary.json');cr=read(cloud/'R-metrics.json');cc=read(cloud/'CS-metrics.json')
        assert csum['source_sha256']==plan['source_sha256'] and csum['exit_codes']=={'CS':0,'S':0,'R':0}
        assert len(cr)==len(cc)==1 and cr[0]['intersection']==rm[0]['intersection']
        for role,h in zip(('S','R'),hs):assert read(cloud/f'{role}-input.json')=={'initial':h['initial'],'updates':[]}
        initial.append({'n0':n,'rr22_core_seconds':max(sn['core_seconds'],rn['core_seconds']),
                        'rr22_helper_wall_seconds':max(x[0]['components']['rr22_total_wall_seconds'] for x in (sm,rm)),
                        'rr22_library_MB':(sn['sent_bytes']+rn['sent_bytes'])/1e6,
                        'rr22_and_full_cache_ready_seconds':summary['rows'][0]['seconds'],
                        'cache_preparation_seconds':max(x[0]['components']['rr22_cache_preparation_seconds'] for x in (sm,rm)),
                        'rr22_total_initial_MB':summary['rows'][0]['communication_MB_decimal'],
                        'cloud_initial_seconds':csum['rows'][0]['seconds'],
                        'cloud_initial_MB':csum['rows'][0]['communication_MB_decimal'],
                        'cloud_compute_elapsed_seconds':cc[0]['components']['cloud_compute_elapsed_seconds'],
                        'maximum_bucket_occupancy':maximum,'O0_size':64})
        for day in range(19):
            if day:
                label=plan['round_labels'][day-1];before=[set(x) for x in current]
                for cur,h in zip(current,hs):
                    change=h['updates'][day-1];assert len(change['minus'])==len(change['plus'])==label['u']//2
                    assert set(change['minus'])<=cur and not cur&set(change['plus'])
                    cur.difference_update(change['minus']);cur.update(change['plus']);assert len(cur)==n
                if label['purpose']=='measured':assert before==baseline
                else:assert current==baseline
            assert rm[day]['intersection']==sorted(current[0]&current[1])
            assert sm[day]['peer_cache_bucket_count']==rm[day]['peer_cache_bucket_count']==41
            if not day:continue
            record=summary['rows'][day]
            assert abs(record['seconds']-max(sm[day]['seconds'],rm[day]['seconds']))<1e-9
            assert record['sent_bytes_all_roles']==sm[day]['sent_bytes']+rm[day]['sent_bytes']
            if label['purpose']!='measured':
                restores.append({'n0':n,'state':day,'seconds':record['seconds'],'MB':record['communication_MB_decimal']});continue
            phase={};counts={}
            for role,h,m in zip(('S','R'),hs,(sm[day],rm[day])):
                change=h['updates'][day-1]
                minus,plus=(buckets(change[k],c) for k in ('minus','plus'))
                union=sorted(set(minus)|set(plus))
                assert union==capacity['update_bucket_sets'][role][day-1]
                counts[role]=len(union) if role=='S' else len(minus)+len(plus)
                assert m['components']['refreshed_buckets']==counts[role]
                phase[role]={'minus':minus,'plus':plus,'union':union}
            rows.append({'n0':n,'state':day,**label,'seconds':record['seconds'],
                         'MB':record['communication_MB_decimal'],'phase_bucket_ids':phase,
                         'refresh_bucket_counts':counts,'coefficient_encryptions':101*sum(counts.values())})
    assert outputs[128]==outputs[264]
    for key in plan['config']:assert configs[128][key]==configs[264][key]
    for k in (0,1):
        assert histories[128][k]['updates']==histories[264][k]['updates']
        assert set(histories[128][k]['initial'])<=set(histories[264][k]['initial'])
    cells=[]
    for u in (16,64,256):
        items=[x for x in rows if x['u']==u];phase=items[0]['phase_bucket_ids']
        assert all(x['phase_bucket_ids']==phase for x in items)
        values={}
        for n in (128,264):
            group=[x for x in items if x['n0']==n];assert len(group)==3
            times=[x['seconds'] for x in group]
            values[str(n)]={'mean_seconds':statistics.mean(times),'median_seconds':statistics.median(times),
                            'seconds':times,'mean_MB':statistics.mean(x['MB'] for x in group)}
        cells.append({'total_update_per_party':u,'delete_per_party':u//2,'insert_per_party':u//2,
                      'phase_bucket_ids':phase,'refresh_bucket_counts':items[0]['refresh_bucket_counts'],
                      'results':values,'N264_over_N128_mean_time':values['264']['mean_seconds']/values['128']['mean_seconds']})
    result={'verified':complete,'initialization':initial,'mixed_cells':cells,'measured_rows':rows,
            'restoration_rows':restores,'same_intersection_every_state':True,
            'source_sha256':plan['source_sha256'],'native_binary_sha256':plan['native_binary_sha256']}
    (out/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# RR22初始化与同桶混合更新：小规模真实实验','',
           '只运行每方128和264元素，没有运行2^18或2^20。两组真实调用作者RR22/Baxos实现，仅R得到O0，随后真实生成并交换所有41桶×101个加密系数，再运行PUPSI更新。主实验只有S/R两个角色，没有CS进程，没有预置交集。独立明文oracle仅供实验结束后核验。','',
           '| 每方初始大小 | RR22核心(s) | RR22进程包装阶段(s) | RR22+全部缓存就绪(s) | 同环境云初始化(s) |',
           '|---|---:|---:|---:|---:|']
    for x in initial:lines.append(f"| {x['n0']} | {x['rr22_core_seconds']:.6f} | {x['rr22_helper_wall_seconds']:.6f} | {x['rr22_and_full_cache_ready_seconds']:.6f} | {x['cloud_initial_seconds']:.6f} |")
    lines+=['','核心时间为原生协议init/run/flush，不含输入文件读取、连接、输出写盘和进程启动；包装阶段包含这些开销。完整就绪阶段还含密钥、自有更新OT基础设置、全桶生成加密及交换；本版RR22和缓存顺序执行，尚未将这两步流水化。云基线在相同运行镜像、参数、初始集合、哈希及网络下重新执行真实完整d=0，仅作为初始化对照，未进入主实验更新。','',
            '| 每方总更新 | 删除+添加 | N0=128均值(s) | N0=264均值(s) | 时间比264/128 |',
            '|---|---|---:|---:|---:|']
    for x in cells:lines.append(f"| {x['total_update_per_party']} | {x['delete_per_party']}+{x['insert_per_party']} | {x['results']['128']['mean_seconds']:.6f} | {x['results']['264']['mean_seconds']:.6f} | {x['N264_over_N128_mean_time']:.3f} |")
    lines+=['','每组每项3次会话内测量；每个目标更新从相同初始集合出发，随后以真实逆向更新恢复基线。恢复耗时保存但不计入目标表。密钥/OT计数器不回滚，不复用一次性相关材料。两组初始交集64且整个输出交集历史完全一致；两组删除、新增及联合桶编号集合逐项完全相同。','',
            '混合更新的R先刷新删除桶，再刷新插入桶；同一个桶若两阶段都命中，会刷新两次。S合并刷新删除/插入桶并集。因此除桶并集外，也核对每个阶段的桶编号及实际刷新次数，不能只比较联合桶数量。','',
            '固定参数：delta100、m41、Nmax520、显式扩张8（原默认4不变）、每方4工作进程、加密批次16、LAN模拟0.2ms/1Gbps、IKNP+四行乱码相等电路、8行打包转置、随机化池关闭。时间包含当轮多项式、加密、求值、解密、匹配、OT、通信和增量交集维护；不含初始化、全交集导出、JSON落盘及oracle核验。','',
            'RR22为Visa-Research归档源码的标准半诚实Baxos PSI，4线程、ssp40、沿用配套libOTe默认LPN编码器。仅做mMultType/mMalType字段重命名和configure参数顺序兼容；未改PSI协议逻辑。完整编译与哈希来源见native/rr22。RR22统计参数40，PUPSI内部掩码预算128，Paillier为1024位legacy实验配置；整个组合不能标为128位计算/统计安全。库的实际编码器枚举值保存在两方rr22指标中，没有启用insecure Silver选项。','',
            '原生RR22传输统计取库socket计数，PUPSI传输统计取应用层编码帧计数；均不含TCP/IP头。完整缓存的字节和建立时间未从初始化总成本中隐去。', '',
            '38个主实验状态、2个云基线状态全部核对正确；两方 native sent/received 计数交叉相等，仅接收者获得交集。每组一个独立密钥实例，3次是会话内重复，不作独立密钥显著性或大规模外推。']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'initialization':initial,'mixed_cells':cells},indent=2))


if __name__=='__main__':main()
