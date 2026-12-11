"""Short, paired-owner screening of process count, chunking and IPC policy."""
import argparse
import hashlib
import json
import random
import secrets
import statistics
import time
from pathlib import Path

from pupsi.crypto import Q, SecretKey, eval_encrypted
from pupsi.parallel import LocalWorkers


def timed(function, count):
    function()
    samples = []
    for _ in range(count):
        start = time.perf_counter()
        function()
        samples.append(time.perf_counter() - start)
    return {'median_seconds': statistics.median(samples), 'samples_seconds': samples}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = [SecretKey(3072), SecretKey(3072)]
    values = [[secrets.randbelow(Q) for _ in range(98)] for _ in keys]
    configs = [{'workers': w, 'encrypt_chunk': c, 'resident_keys': True}
               for w in (2, 4, 6) for c in (4, 7, 8, 16)]
    configs.append({'workers': 4, 'encrypt_chunk': 8, 'resident_keys': False})
    random.Random(20261213).shuffle(configs)
    rows = []
    for config in configs:
        pools = [LocalWorkers(config['workers'], encrypt_chunk=config['encrypt_chunk'],
                 resident_keys=config['resident_keys'], own_key=keys[i], peer_key=keys[1-i].pk)
                 for i in range(2)]
        def encrypt_pair(size):
            pending = [pool.encrypt_async(keys[i].pk, values[i][:size], sk=keys[i])
                       for i, pool in enumerate(pools)]
            return [p.result() for p in pending]
        try:
            start = time.perf_counter()
            warm = encrypt_pair(49)
            startup = time.perf_counter() - start
            assert [keys[i].decrypt(warm[i][0]) for i in (0, 1)] == [v[0] for v in values]
            a = timed(lambda: encrypt_pair(49), 3)
            b = timed(lambda: encrypt_pair(98), 3)
            row = {**config, 'pool_startup_and_warmup_seconds': startup,
                   'two_owners_49_coefficients': a, 'two_owners_98_coefficients': b,
                   'score': a['median_seconds'] + b['median_seconds']}
            rows.append(row)
            print(json.dumps({'completed': len(rows), 'of': len(configs), **config,
                              'score': round(row['score'], 4)}), flush=True)
        finally:
            for pool in pools:
                pool.close()
    selected = min((r for r in rows if r['resident_keys']), key=lambda r: r['score'])
    pool = LocalWorkers(selected['workers'], encrypt_chunk=selected['encrypt_chunk'],
                        resident_keys=True, own_key=keys[0], peer_key=keys[1].pk)
    evaluations = []
    try:
        pool.encrypt(keys[0].pk, [1] * 49, sk=keys[0])
        coefficients = keys[1].pk and [keys[1].encrypt(v) for v in values[1][:49]]
        alpha, mask = secrets.randbelow(Q), secrets.randbelow(Q)
        encrypted_mask = keys[1].encrypt(mask)
        def evaluate():
            return pool.evaluate_and_mask(keys[1].pk, [coefficients], [alpha], [mask], Q,
                                          encrypted_masks=[encrypted_mask])
        expected = (keys[1].decrypt(eval_encrypted(coefficients, alpha, keys[1].pk)) + mask) % keys[1].pk.n
        for chunk in (8, 12, 16, 25, 49):
            pool.evaluate_chunk = chunk
            assert keys[1].decrypt(evaluate()[0]) == expected
            evaluations.append({'evaluate_chunk': chunk, **timed(evaluate, 5)})
        c = keys[0].encrypt(37)
        pool.inline_decrypt_limit = 0
        remote = timed(lambda: pool.decrypt(keys[0], [c]), 7)
        pool.inline_decrypt_limit = 1
        local = timed(lambda: pool.decrypt(keys[0], [c]), 7)
        assert pool.decrypt(keys[0], [c]) == [37]
    finally:
        pool.close()
    import pupsi
    result = {'scope': 'primitive screening, two simultaneous owner pools; no end-to-end speedup claim',
              'selection_rule': 'minimize sum of two-owner 49 and 98 coefficient medians among resident configurations',
              'key_bits': 3072, 'configs': rows, 'evaluation_configs': evaluations,
              'single_decryption_pool': remote, 'single_decryption_inline': local,
              'selected': {'workers': selected['workers'], 'encrypt_chunk': selected['encrypt_chunk'],
                           'evaluate_chunk': min(evaluations, key=lambda r: r['median_seconds'])['evaluate_chunk'],
                           'resident_keys': True,
                           'inline_decrypt_limit': int(local['median_seconds'] < remote['median_seconds'])},
              'source_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in sorted(Path(pupsi.__file__).parent.glob('*.py'))}}
    path.write_text(json.dumps(result, indent=2))
    print('SELECTED ' + json.dumps(result['selected']), flush=True)


if __name__ == '__main__':
    main()
