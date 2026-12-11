"""Owner-local arithmetic workers. No worker owns a channel or peer input.

Spawn avoids inheriting another process's sockets or random-generator state.
Each ciphertext still uses an independent secrets-generated randomizer.
"""
import multiprocessing
import os
import resource
from concurrent.futures import ProcessPoolExecutor

from .crypto import PublicKey, modpow, multi_exponentiate
from .randomizers import RandomizerBatch, RandomizerPool


def _arithmetic(operation, arguments):
    if operation == 'encrypt':
        n, values, sk = arguments
        encryptor = sk if sk is not None else PublicKey(n)
        if sk is not None and sk.pk.n != n:
            raise ValueError('local encryption key mismatch')
        result = [encryptor.encrypt(v) for v in values]
    elif operation == 'randomizers':
        n, count, sk = arguments
        pk = PublicKey(n)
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
    def __init__(self, workers):
        if not 1 <= workers <= 16:
            raise ValueError('local workers must be between 1 and 16')
        self.pool = (ProcessPoolExecutor(max_workers=workers,
                     mp_context=multiprocessing.get_context('spawn')) if workers > 1 else None)
        self.peak_rss = {}
        self.randomizer_pools = {}
        self.randomizer_fallbacks = {}

    def submit(self, operation, arguments):
        if self.pool:
            return self.pool.submit(_arithmetic, operation, arguments)
        return _arithmetic(operation, arguments)

    def encrypt_async(self, pk, values, sk=None):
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
            pending = Pending(self, [self.submit('encrypt', (pk.n, missing[i:i + 8], sk))
                                    for i in range(0, len(missing), 8)])
            return PrefixPending(prefix, pending)
        return Pending(self, [self.submit('encrypt', (pk.n, values[i:i + 8], sk))
                             for i in range(0, len(values), 8)])

    def encrypt(self, pk, values, sk=None):
        return self.encrypt_async(pk, values, sk=sk).result()

    def decrypt(self, sk, values):
        return Pending(self, [self.submit('decrypt', (sk, values[i:i + 8]))
                              for i in range(0, len(values), 8)]).result()

    def evaluate_and_mask(self, pk, polynomials, alphas, masks, q, encrypted_masks=None):
        pending = []
        for coefficients, alpha in zip(polynomials, alphas):
            power, pairs = 1, []
            for c in coefficients:
                pairs.append((c, power))
                power = power * alpha % q
            pending.append(Pending(self, [self.submit('evaluate_terms', (pk.n2, pairs[i:i + 16]))
                                          for i in range(0, len(pairs), 16)], flatten=False))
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
            pending = Pending(self, [self.submit('randomizers', (pk.n, min(8, count - i), secret))
                                    for i in range(0, count, 8)])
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
