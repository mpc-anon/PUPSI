"""Fast repeatable inspection of a saved synthetic prepared-update example.

This reads existing polynomial/ciphertext data; it does not execute or time PSI.
"""
import argparse
import hashlib
import json
from pathlib import Path
from evidence_helpers import hash_range,buckets


def inspect(example,config):
    if not example.get('synthetic_fixture_only'):raise ValueError('Not a declared synthetic fixture')
    q=2**255-19;n=example['public_modulus'];samples=[]
    for item in example['examples']:
        p=item['polynomial_coefficients'];encrypted=item['encrypted_coefficients']
        if len(p)!=config['delta']+1 or len(encrypted)!=len(p):raise ValueError('Invalid vector shape')
        if not all(0<c<n*n for c in encrypted):raise ValueError('Invalid ciphertext range')
        values=[]
        for x in item['contents']:
            if buckets([x],config)!=[item['bucket']]:raise ValueError('Item assigned to another bucket')
            a=hash_range(b'PUPSI-H-v1'+bytes.fromhex(config['hash_seed']),x.encode(),q//3)
            value=0
            for coefficient in reversed(p):value=(value*a+coefficient)%q
            if value!=0:raise ValueError('Advertised bucket item is not a polynomial root')
            values.append(value)
        samples.append({'bucket':item['bucket'],'real_items':len(item['contents']),
            'polynomial_degree':len(p)-1,'encrypted_coefficients':len(encrypted),
            'polynomial_coefficients_preview':[str(c) for c in p[:2]],'leading_coefficient':p[-1],
            'real_root_evaluations':values,
            'encrypted_coefficients_preview':[str(c)[:24]+'...' for c in encrypted[:2]]})
    return {'passed':True,'fixture_modulus_bits':n.bit_length(),'samples':samples,
        'protocol_executed':False,'scope':'Saved public synthetic fixture shape/range/real-root inspection; encryption correspondence comes from its original protocol run. No secret key or one-time masks are loaded.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--example',type=Path,required=True)
    p.add_argument('--config',type=Path,required=True);a=p.parse_args()
    e=json.loads(a.example.read_text(encoding='utf-8-sig'));c=json.loads(a.config.read_text(encoding='utf-8-sig'))
    result=inspect(e,c);result['example_sha256']=hashlib.sha256(a.example.read_bytes()).hexdigest()
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
