"""Small real-key primitive screening; not end-to-end paper measurements."""
import argparse
import hashlib
import json
import secrets
import statistics
import time
from pathlib import Path

from pupsi.crypto import Q, SecretKey, modpow, polynomial_from_roots, multi_exponentiate


def timing(function, repeats=3):
    function()  # excluded warmup
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        function()
        samples.append(time.perf_counter() - start)
    return {'median_seconds': statistics.median(samples), 'samples_seconds': samples}


def incremental(roots):
    p = [1]
    for r in roots:
        out = [0] * (len(p) + 1)
        for i, c in enumerate(p):
            out[i] = (out[i] - r * c) % Q
            out[i + 1] = (out[i + 1] + c) % Q
        p = out
    return p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    sk = SecretKey(3072)
    values = [secrets.randbelow(Q) for _ in range(16)]
    ciphertexts = [sk.pk.encrypt(v) for v in values]
    assert [sk.decrypt(c) for c in ciphertexts] == values
    result = {'scope': 'single-process primitive screening; three timed samples, median; real 3072-bit key',
              'public_encrypt_16': timing(lambda: [sk.pk.encrypt(v) for v in values]),
              'own_key_crt_encrypt_16': timing(lambda: [sk.encrypt(v) for v in values]),
              'reference_decrypt_16': timing(lambda: [sk.decrypt_reference(c) for c in ciphertexts]),
              'crt_decrypt_16': timing(lambda: [sk.decrypt(c) for c in ciphertexts]),
              'polynomials': {}, 'multiexp': {}}
    for degree in (63, 255, 1023):
        roots = [secrets.randbelow(Q) for _ in range(degree)]
        assert polynomial_from_roots(roots) == incremental(roots)
        result['polynomials'][degree] = {'incremental': timing(lambda: incremental(roots)),
                                          'product_tree': timing(lambda: polynomial_from_roots(roots))}
    bases = [sk.pk.encrypt(secrets.randbelow(Q)) for _ in range(64)]
    powers = [secrets.randbelow(Q) for _ in bases]
    for count in (8, 16, 32, 64):
        def naive():
            r = 1
            for b, e in zip(bases[:count], powers[:count]):
                r = r * modpow(b, e, sk.pk.n2) % sk.pk.n2
            return r
        def bucket():
            return multi_exponentiate(bases[:count], powers[:count], sk.pk.n2)
        assert naive() == bucket()
        result['multiexp'][count] = {'independent_powers': timing(naive), 'window_buckets': timing(bucket)}
    import pupsi
    result['source_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in sorted(Path(pupsi.__file__).parent.glob('*.py'))}
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
