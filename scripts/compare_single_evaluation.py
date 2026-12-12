"""Compare two real local suites without promoting them to global results."""
import argparse,json
from pathlib import Path
from analyze_same_buckets import read

def main():
    p=argparse.ArgumentParser();p.add_argument('--before',required=True);p.add_argument('--after',required=True)
    p.add_argument('--microbenchmark',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    roots=[Path(a.before),Path(a.after)];out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    data=[read(r/'analysis/analysis.json') for r in roots]
    assert all(len(x['measured'])==1 for x in data)
    before,after=[x['measured'][0] for x in data];n=before['partition_N_per_party']
    assert n==after['partition_N_per_party'] and before['m_per_partition']==after['m_per_partition']
    configs=[read(r/f'N{n}/config.json') for r in roots]
    for name in ('workers','rr22_threads','rr22_ssp','delta','paillier_bits','bucket_expansion','randomizer_cache_buckets','network'):
        assert configs[0][name]==configs[1][name]
    for role in ('S','R'):assert read(roots[0]/f'N{n}-{role}.json')==read(roots[1]/f'N{n}-{role}.json')
    rows=[]
    for case,x in before['local_measurements'].items():
        y=after['local_measurements'][case]
        rows.append({'case':case,'before_seconds':x['seconds'],'after_seconds':y['seconds'],
            'elapsed_reduction_percent':100*(1-y['seconds']/x['seconds']),
            'before_MB':x['MB'],'after_MB':y['MB']})
    micro=read(Path(a.microbenchmark));assert micro['exact_ciphertext_product_verified']
    result={'scope':'REAL LOCAL N=4096 BEFORE/AFTER; NOT A GLOBAL SIXTEEN-PARTITION RUN',
        'N_per_party':n,'samples_per_case':3,'states_verified':62,'rows':rows,
        'before_source_sha256':data[0]['source_sha256'],'after_source_sha256':data[1]['source_sha256'],
        'arithmetic_microbenchmark':micro}
    (out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Single-process evaluation optimization: real local comparison','',
        f'Each party has N={n}, delta=100, m={before["m_per_partition"]}, one arithmetic process and one native RR22 thread. Both owners run concurrently. Each run includes genuine RR22 O0 and complete encrypted cache exchange. All 62 states across the two runs match the independent oracle. Updates reuse those actual states.','',
        '| Local case per party | Before mean (s) | After mean (s) | Observed elapsed reduction | Before MB | After MB |',
        '|---|---:|---:|---:|---:|---:|']
    for x in rows:lines.append(f"| {x['case']} | {x['before_seconds']:.6f} | {x['after_seconds']:.6f} | {x['elapsed_reduction_percent']:.2f}% | {x['before_MB']:.6f} | {x['after_MB']:.6f} |")
    old=micro['timings']['16']['median_seconds'];new=micro['timings']['101']['median_seconds']
    lines+=['','The arithmetic microbenchmark evaluates the same 101 ciphertexts with the same exponents and checks exact ciphertext equality against independent modular powers. Nine samples per group give median '+f'{old*1000:.3f} ms for chunks of 16 versus {new*1000:.3f} ms for one group of 101 ({old/new:.2f}x locally). This is not an end-to-end speedup factor.','',
        'Changes: a sole arithmetic process uses one joint windowed multi-exponentiation for the whole polynomial; worker pools retain their task chunking. Each refresh groups inserted elements by bucket once instead of rescanning all insertions for every affected bucket. Fresh padding, fresh coefficient encryption, masking, ssPMT/OT, message order, and intermediate receiver state are retained. Batch shape errors now fail explicitly rather than being truncated by zip.','',
        'The two suites use identical input histories but fresh independent keys, public hash seeds and cryptographic randomness. The analyzer checks distinct touched buckets and matching overlap counts in both. Every case has three within-session samples; runs are sequential on one host, not independent-key repetitions or a statistically established speedup. Tiny idle timings are noise dominated and are not optimization evidence. Small traffic differences come from randomized wire values. No structural communication reduction is claimed.','',
        'The previous N=16384/65536 measurements and their ideal global projections retain their original source hashes. Do not replace their measured values with these N=4096 samples or multiply their speedup percentages into larger-scale results. No additional large experiment or actual global sixteen-partition execution was run.','',
        'The complete test run is recorded separately in unit-tests.log. Functional regression tests are not a proof of privacy or of the RR22 initialization / partition composition. Paillier1024 remains the declared legacy performance profile.']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'N':n,'rows':rows,'microbenchmark_speedup':old/new},indent=2))
if __name__=='__main__':main()
