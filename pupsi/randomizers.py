"""Volatile, owner-local, key-bound one-use Paillier randomization factors.

No factors are serialized or logged. After restart the cache must be discarded.
This is a trusted-owner API invariant, not memory erasure or an OS sandbox.
"""
from collections import deque


class NonCopyable:
    def __copy__(self):
        raise TypeError('one-use material must not be copied')

    def __deepcopy__(self, memo):
        raise TypeError('one-use material must not be copied')

    def __getstate__(self):
        raise TypeError('one-use material must not be serialized')


class RandomizerBatch(NonCopyable):
    def __init__(self, n, pending):
        self.n, self._pending, self._taken = n, pending, False

    def take(self):
        if self._taken:
            raise RuntimeError('randomizer batch already consumed')
        self._taken = True
        pending, self._pending = self._pending, None
        return pending.result()


class RandomizerPool(NonCopyable):
    def __init__(self, pk):
        self.n = pk.n
        self._factors = deque()
        self.generated = self.consumed = 0

    def __len__(self):
        return len(self._factors)

    def load(self, batch):
        if batch.n != self.n:
            raise ValueError('randomizer batch belongs to another key')
        factors = batch.take()
        self._factors.extend(factors)
        self.generated += len(factors)

    def encrypt(self, pk, values):
        if pk.n != self.n:
            raise ValueError('randomizer pool belongs to another key')
        if any(not 0 <= v < pk.n for v in values):
            raise ValueError('plaintext outside Paillier domain')
        if len(values) > len(self._factors):
            raise RuntimeError('randomizer pool exhausted; no silent online refill')
        # Remove before use; a failed send or aborted update never refunds coins.
        result = []
        for value in values:
            factor = self._factors.popleft()
            self.consumed += 1
            result.append((1 + pk.n * value) * factor % pk.n2)
        return result

    def counters(self):
        return {'generated': self.generated, 'consumed': self.consumed,
                'remaining': len(self._factors)}

    def clear(self):
        self._factors.clear()
