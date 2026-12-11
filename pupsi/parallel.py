"""Owner-local arithmetic workers. No worker owns a channel or peer input.

Spawn avoids inheriting another process's sockets or random-generator state.
Each ciphertext still uses an independent secrets-generated randomizer.
"""
import multiprocessing
import os
import resource
from concurrent.futures import ProcessPoolExecutor

from .crypto import PublicKey, modpow, multi_exponentiate


def _arithmetic(operation, arguments):
    if operation == 'encrypt':
        n, values, sk = arguments
        encryptor = sk if sk is not None else PublicKey(n)
        if sk is not None and sk.pk.n != n:
            raise ValueError('local encryption key mismatch')
        result = [encryptor.encrypt(v) for v in values]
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

    def submit(self, operation, arguments):
        if self.pool:
            return self.pool.submit(_arithmetic, operation, arguments)
        return _arithmetic(operation, arguments)

    def encrypt_async(self, pk, values, sk=None):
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
        if self.pool:
            self.pool.shutdown(wait=True, cancel_futures=True)
