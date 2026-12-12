"""Owner-local arithmetic workers. No worker owns a channel or peer input.

Spawn avoids inheriting another process's sockets or random-generator state.
Each ciphertext still uses an independent secrets-generated randomizer.
"""
import multiprocessing
import os
import resource
import time
from concurrent.futures import ProcessPoolExecutor

from .crypto import PublicKey, modpow, multi_exponentiate, polynomial
from .randomizers import RandomizerBatch, RandomizerPool


_OWN_KEY = None
_PUBLIC_KEYS = {}


def _initialize_keys(own_key, peer_key):
    global _OWN_KEY, _PUBLIC_KEYS
    _OWN_KEY = own_key
    _PUBLIC_KEYS = {own_key.pk.n: own_key.pk, peer_key.n: peer_key}
    for pk in _PUBLIC_KEYS.values():
        _ = pk.n2


def _arithmetic(operation, arguments):
    if operation.endswith('_resident'):
        operation = operation[:-len('_resident')]
        if operation == 'decrypt':
            n, values = arguments
            if _OWN_KEY is None or _OWN_KEY.pk.n != n:
                raise ValueError('resident decryption key mismatch')
            arguments = _OWN_KEY, values
        else:
            n = arguments[0]
            if n not in _PUBLIC_KEYS:
                raise ValueError('key not registered in this owner worker')
            if operation == 'evaluate_terms':
                arguments = _PUBLIC_KEYS[n].n2, arguments[1]
            else:
                _, values, use_secret = arguments
                if use_secret and (_OWN_KEY is None or _OWN_KEY.pk.n != n):
                    raise ValueError('resident encryption key mismatch')
                arguments = n, values, _OWN_KEY if use_secret else None
    if operation == 'initial_bucket':
        sk, elements, role, config = arguments
        sk = sk if sk is not None else _OWN_KEY
        if sk is None:
            raise ValueError('owner key required for initial bucket')
        start = time.perf_counter()
        coefficients = polynomial(elements, role, config)
        constructed = time.perf_counter()
        encrypted = [sk.encrypt(v) for v in coefficients]
        result = {'coefficients': coefficients, 'encrypted': encrypted,
                  'polynomial_worker_seconds': constructed-start,
                  'encryption_worker_seconds': time.perf_counter()-constructed}
    elif operation == 'encrypt':
        n, values, sk = arguments
        encryptor = sk if sk is not None else (_PUBLIC_KEYS.get(n) or PublicKey(n))
        if sk is not None and sk.pk.n != n:
            raise ValueError('local encryption key mismatch')
        result = [encryptor.encrypt(v) for v in values]
    elif operation == 'randomizers':
        n, count, sk = arguments
        pk = _PUBLIC_KEYS.get(n) or PublicKey(n)
        if sk is not None and sk.pk.n != n:
            raise ValueError('local randomizer key mismatch')
        result = [(sk._randomizer_power(pk.random_unit()) if sk is not None
                   else modpow(pk.random_unit(), n, pk.n2)) for _ in range(count)]
    elif operation == 'decrypt':
        sk, values = arguments
        result = [sk.decrypt(v) for v in values]
    elif operation == 'evaluate_terms':
        n2, pairs = arguments
        if len(pairs) >= 4:
            result = multi_exponentiate([c for c, _ in pairs], [e for _, e in pairs], n2)
        else:
            result = 1
            for c, power in pairs:
                result = result * modpow(c, power, n2) % n2
    else:
        raise ValueError('unknown local arithmetic operation')
    return result, os.getpid(), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class Pending:
    def __init__(self, owner, jobs, flatten=True):
        self.owner, self.jobs, self.flatten = owner, jobs, flatten

    def result(self):
        results = []
        for job in self.jobs:
            value, pid, rss = job.result() if self.owner.pool else job
            if self.owner.pool:
                self.owner.peak_rss[pid] = max(rss, self.owner.peak_rss.get(pid, 0))
            if self.flatten:
                results.extend(value)
            else:
                results.append(value)
        return results


class LocalWorkers:
    def __init__(self, workers, *, encrypt_chunk=8, evaluate_chunk=16,
                 inline_decrypt_limit=0, resident_keys=False, own_key=None, peer_key=None):
        if not 1 <= workers <= 16:
            raise ValueError('local workers must be between 1 and 16')
        if not 1 <= encrypt_chunk <= 256 or not 1 <= evaluate_chunk <= 256:
            raise ValueError('task chunks must be between 1 and 256')
        if not 0 <= inline_decrypt_limit <= 64:
            raise ValueError('invalid inline decryption threshold')
        if resident_keys and (own_key is None or peer_key is None or own_key.pk.n == peer_key.n):
            raise ValueError('resident workers require distinct own and peer keys')
        self.encrypt_chunk, self.evaluate_chunk = encrypt_chunk, evaluate_chunk
        self.inline_decrypt_limit, self.resident_keys = inline_decrypt_limit, resident_keys
        self.own_key, self.peer_key = own_key, peer_key
        initialization = ({'initializer': _initialize_keys, 'initargs': (own_key, peer_key)}
                          if resident_keys else {})
        self.pool = (ProcessPoolExecutor(max_workers=workers,
                     mp_context=multiprocessing.get_context('spawn'), **initialization) if workers > 1 else None)
        self.peak_rss = {}
        self.randomizer_pools = {}
        self.randomizer_fallbacks = {}
        self.inline_decryptions = 0

    def submit(self, operation, arguments):
        if self.pool:
            return self.pool.submit(_arithmetic, operation, arguments)
        return _arithmetic(operation, arguments)

    def submit_keyed(self, operation, pk, values, sk=None):
        if sk is not None and sk.pk.n != pk.n:
            raise ValueError('local encryption key mismatch')
        if self.pool and self.resident_keys:
            if pk.n not in (self.own_key.pk.n, self.peer_key.n):
                raise ValueError('key not registered in this owner pool')
            if sk is not None and sk.pk.n != self.own_key.pk.n:
                raise ValueError('another owner private key is not permitted')
            return self.submit(operation + '_resident', (pk.n, values, sk is not None))
        return self.submit(operation, (pk.n, values, sk))

    def encrypt_async(self, pk, values, sk=None):
        if sk is not None and sk.pk.n != pk.n:
            raise ValueError('local encryption key mismatch')
        if pk.n in self.randomizer_pools:
            # Combining a precomputed factor with a message is inexpensive;
            # consume in the sole parent, never copy a pool into workers.
            pool = self.randomizer_pools[pk.n]
            used = min(len(pool), len(values))
            prefix = pool.encrypt(pk, values[:used])
            missing = values[used:]
            self.randomizer_fallbacks[pk.n] = self.randomizer_fallbacks.get(pk.n, 0) + len(missing)
            # A miss retains the original fresh online algorithm and is counted.
            # Cache capacity never restricts the protocol's accepted input set.
            pending = Pending(self, [self.submit_keyed('encrypt', pk, missing[i:i + self.encrypt_chunk], sk)
                                    for i in range(0, len(missing), self.encrypt_chunk)])
            return PrefixPending(prefix, pending)
        return Pending(self, [self.submit_keyed('encrypt', pk, values[i:i + self.encrypt_chunk], sk)
                             for i in range(0, len(values), self.encrypt_chunk)])

    def initial_bucket_async(self, elements, role, config):
        key = None if self.pool and self.resident_keys else self.own_key
        return Pending(self, [self.submit('initial_bucket', (key, elements, role, config))], flatten=False)

    def encrypt(self, pk, values, sk=None):
        return self.encrypt_async(pk, values, sk=sk).result()

    def decrypt(self, sk, values):
        if self.resident_keys and sk.pk.n != self.own_key.pk.n:
            raise ValueError('another owner decryption key is not permitted')
        if len(values) <= self.inline_decrypt_limit:
            self.inline_decryptions += len(values)
            return [sk.decrypt(v) for v in values]
        if self.pool and self.resident_keys:
            return Pending(self, [self.submit('decrypt_resident', (sk.pk.n, values[i:i + 8]))
                                  for i in range(0, len(values), 8)]).result()
        return Pending(self, [self.submit('decrypt', (sk, values[i:i + 8]))
                              for i in range(0, len(values), 8)]).result()

    def evaluate_and_mask(self, pk, polynomials, alphas, masks, q, encrypted_masks=None):
        if not len(polynomials) == len(alphas) == len(masks):
            raise ValueError('evaluation batch length mismatch')
        if encrypted_masks is not None and len(encrypted_masks) != len(masks):
            raise ValueError('encrypted mask batch length mismatch')
        pending = []
        for coefficients, alpha in zip(polynomials, alphas):
            power, pairs = 1, []
            for c in coefficients:
                pairs.append((c, power))
                power = power * alpha % q
            # A sole process gains no parallelism from splitting a polynomial.
            # One joint product shares window squarings across all coefficients.
            # Worker pools retain their task granularity for actual parallelism.
            chunk = self.evaluate_chunk if self.pool else max(1, len(pairs))
            if self.pool and self.resident_keys:
                jobs = [self.submit('evaluate_terms_resident', (pk.n, pairs[i:i + chunk]))
                        for i in range(0, len(pairs), chunk)]
            else:
                jobs = [self.submit('evaluate_terms', (pk.n2, pairs[i:i + chunk]))
                        for i in range(0, len(pairs), chunk)]
            pending.append(Pending(self, jobs, flatten=False))
        if encrypted_masks is None:
            encrypted_masks = self.encrypt_async(pk, masks).result()
        results = []
        for terms, mask in zip(pending, encrypted_masks):
            value = mask
            for term in terms.result():
                value = value * term % pk.n2
            results.append(value)
        return results

    def close(self):
        for pool in self.randomizer_pools.values():
            pool.clear()
        if self.pool:
            self.pool.shutdown(wait=True, cancel_futures=True)

    def refill_randomizers(self, own_key, peer_key, own_target, peer_target, sk):
        # Targets are public cache sizes, independent of current/future data.
        if own_key.n == peer_key.n:
            raise ValueError('randomizer caches require distinct owner keys')
        batches = []
        for pk, target, secret in ((peer_key, peer_target, None), (own_key, own_target, sk)):
            pool = self.randomizer_pools.setdefault(pk.n, RandomizerPool(pk))
            count = max(0, target - len(pool))
            pending = Pending(self, [self.submit_keyed('randomizers', pk, min(self.encrypt_chunk, count - i), secret)
                                    for i in range(0, count, self.encrypt_chunk)])
            batches.append((pool, RandomizerBatch(pk.n, pending)))
        for pool, batch in batches:
            pool.load(batch)

    def randomizer_counters(self):
        # Only aggregate usage, never factors, randomizers, or plaintext masks.
        return {str(n): {**pool.counters(), 'fresh_online_fallbacks': self.randomizer_fallbacks.get(n, 0)}
                for n, pool in self.randomizer_pools.items()}


class PrefixPending:
    def __init__(self, values, pending):
        self.values, self.pending = values, pending

    def result(self):
        return self.values + self.pending.result()
