"""Dependency-free fixture IDs and independent bucket routing for audit scripts.

Keep this routing implementation separate from protocol crypto.py so audits
recompute the recorded bucket assignment independently.
"""
import hashlib
import json


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def identifier(label):
    # Preserve the original direct-RR22 comparison's exact input family.
    return hashlib.sha256(('same-bucket-screen-v1/'+label).encode()).digest()[:16].hex()


def hash_range(domain, message, bound):
    limit=2**512-(2**512%bound)
    for counter in range(100):
        z=int.from_bytes(hashlib.sha512(domain+counter.to_bytes(8,'big')+message).digest(),'big')
        if z<limit:
            return z%bound
    raise AssertionError('unexpected rejection length')


def buckets(values, config):
    seed=bytes.fromhex(config['hash_seed'])
    q=2**255-19
    ids=set()
    for value in values:
        alpha=hash_range(b'PUPSI-H-v1'+seed,value.encode(),q//3)
        ids.add(hash_range(b'PUPSI-h-v1'+seed,alpha.to_bytes(32,'big'),config['m']))
    return sorted(ids)
