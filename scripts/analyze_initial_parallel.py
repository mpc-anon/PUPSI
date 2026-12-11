import argparse,json,hashlib
from pathlib import Path

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))

def main():
    p=argparse.ArgumentParser();p.add_argument('--suite',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    root,out=Path(a.suite),Path(a.output);out.mkdir(parents=True,exist_ok=True)
    plan=read(root/'plan.json');assert read(root/'complete.json')=={'passed':True,'states':2,'sizes':[4096,65536]}
    for name,digest in plan['input_sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
    rows=[]
    for n in (4096,65536):
        folder=root/f'N{n}';summary=read(folder/'summary.json');c=read(folder/'config.json')
        assert c['workers']==16 and c['parallel_initial_buckets'] and c['initial_psi']=='rr22'
        assert summary['source_sha256']==plan['source_sha256'] and summary['exit_codes']=={'S':0,'R':0}
        inputs=[read(folder/f'{r}-input.json') for r in ('S','R')]
        assert all(not x['updates'] and len(x['initial'])==n for x in inputs)
        s,r=[read(folder/f'{role}-metrics.json')[0] for role in ('S','R')]
        assert r['intersection']==sorted(set(inputs[0]['initial'])&set(inputs[1]['initial']))
        assert 'intersection' not in s and 'intersection_size' not in s['rr22']
        assert s['peer_cache_bucket_count']==r['peer_cache_bucket_count']==c['m']==8*n//100
        assert all(len(x['local_worker_peak_rss_mb_by_pid'])==16 for x in (s,r))
        rows.append({'n_per_party':n,'workers_per_party':16,'total_arithmetic_workers':32,
                     'm':c['m'],'ciphertexts_per_party':c['m']*101,
                     'RR22_core_seconds':max(x['rr22']['core_seconds'] for x in (s,r)),
                     'full_initialization_seconds':summary['rows'][0]['seconds'],
                     'cache_construction_encryption_exchange_seconds':max(x['components']['rr22_cache_preparation_seconds'] for x in (s,r)),
                     'actual_initial_MB':summary['rows'][0]['communication_MB_decimal'],
                     'owner_parent_peak_RSS_MB':[x['process_peak_rss_mb'] for x in (s,r)],
                     'worker_polynomial_elapsed_sum_seconds':[x['components']['polynomial_worker_seconds'] for x in (s,r)],
                     'worker_encryption_elapsed_sum_seconds':[x['components']['encryption_worker_seconds'] for x in (s,r)]})
    (out/'analysis.json').write_text(json.dumps({'rows':rows,'verified':True,'source_sha256':plan['source_sha256']},indent=2)+'\n')
    lines=['# 每方16进程的完整初始化实测','',
           '双方各16个算术工作进程（本机共32个）同时构造并加密各自桶；接收者真实RR22求O0，再生成并交换所有初始加密桶，未跳过未命中的桶。桶数按各档Nmax设置，delta100、m=floor(8Nmax/100)，仅d=0、不预留后续增长。','',
           '| 每方元素数 | 每方桶数 | 每方密文数 | RR22核心(s) | 缓存构造/加密/交换(s) | 完整初始化(s) | 总通信(MB) |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for x in rows:lines.append(f"| {x['n_per_party']} | {x['m']} | {x['ciphertexts_per_party']} | {x['RR22_core_seconds']:.6f} | {x['cache_construction_encryption_exchange_seconds']:.3f} | {x['full_initialization_seconds']:.3f} | {x['actual_initial_MB']:.3f} |")
    lines+=['','构造桶多项式和该桶101个系数的真实Paillier加密合并为一个owner-local工作进程任务。一次最多32桶提交，批量交换控制峰值内存。每个工作进程仅持本方私钥和对方公钥；未接收另一方输入或私钥。每个密文使用新随机性。每方16个实际worker PID及全桶缓存数量均核对。','',
            '完整初始化包含密钥生成、自有更新base OT准备、RR22包装、全桶多项式/加密及交换和同步；两组真实交集均经独立oracle逐元素核验。不含进程启动前的输入生成、最终完整交集排序/JSON落盘和oracle时间。RR22和缓存仍顺序执行，不宣称两者已流水重叠。','',
            '运行配置：原生RR22/Baxos 4线程、ssp40；Paillier1024为显式legacy性能参数；掩码预算128不代表整个组合128位安全。双方各16worker运行在同一台i5-1340P/16逻辑线程主机，共享CPU；不等同于双方各自拥有16个独占核心。LAN模拟0.2ms/1Gbps。','',
            '本报告两档都是16进程真实测量；未测单进程2^16、2^18或2^20。理想公式T(2^20,16)≈T(2^16,1)不能把右边换成这里的T(2^16,16)。worker分项为各任务墙钟之和，含被调度等待，不能当作单进程CPU时间或直接用于16倍加速推断。每档仅1个独立实例，是性能筛查。','',
            '复现：构建Dockerfile.rr22，运行scripts/initial_parallel_scale.py --output <新目录>，加--cap-add NET_ADMIN；分析用scripts/analyze_initial_parallel.py。源模块SHA256保存于原始plan/summary及analysis。']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps(rows,indent=2))

if __name__=='__main__':main()
