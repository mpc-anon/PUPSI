"""Exact same ciphertext product; compare single-process grouping sizes."""
import json,secrets,statistics,time
from pupsi.crypto import Q,SecretKey,modpow,multi_exponentiate

def main():
    sk=SecretKey(1024,experimental_legacy=True);pk=sk.pk
    bases=[sk.encrypt(secrets.randbelow(Q)) for _ in range(101)]
    alpha=secrets.randbelow(Q);powers=[];power=1
    for _ in bases:powers.append(power);power=power*alpha%Q
    reference=1
    for b,e in zip(bases,powers):reference=reference*modpow(b,e,pk.n2)%pk.n2
    timings={}
    for chunk in (8,16,32,64,101):
        samples=[]
        for _ in range(9):
            start=time.perf_counter();result=1
            for i in range(0,len(bases),chunk):
                result=result*multi_exponentiate(bases[i:i+chunk],powers[i:i+chunk],pk.n2)%pk.n2
            samples.append(time.perf_counter()-start)
            assert result==reference
        timings[str(chunk)]={'median_seconds':statistics.median(samples),'samples_seconds':samples}
    print(json.dumps({'scope':'single-process arithmetic microbenchmark, not end-to-end runtime',
        'degree':100,'paillier_bits':1024,'exact_ciphertext_product_verified':True,'timings':timings},indent=2))
if __name__=='__main__':main()
