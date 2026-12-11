import copy
import math
import pickle
import unittest

from pupsi.crypto import PublicKey, SecretKey
from pupsi.parallel import LocalWorkers
from pupsi.randomizers import RandomizerBatch, RandomizerPool


def toy_key(p=101, q=113):
    sk = SecretKey.__new__(SecretKey)
    sk.pk = PublicKey(p * q)
    sk.lam = math.lcm(p - 1, q - 1)
    sk.mu = pow(sk.lam, -1, sk.pk.n)
    sk._set_crt(p, q)
    return sk


class Values:
    def __init__(self, values):
        self.values = values

    def result(self):
        return self.values


class RandomizerTests(unittest.TestCase):
    def test_one_use_key_binding_exhaustion_and_no_serialization(self):
        sk = toy_key()
        pool = RandomizerPool(sk.pk)
        batch = RandomizerBatch(sk.pk.n, Values([sk._randomizer_power(2)]))
        for value in (pool, batch):
            for operation in (copy.copy, copy.deepcopy, pickle.dumps):
                with self.assertRaises(TypeError):
                    operation(value)
        pool.load(batch)
        with self.assertRaises(RuntimeError):
            pool.load(batch)
        with self.assertRaises(ValueError):
            pool.encrypt(toy_key(107, 109).pk, [1])
        self.assertEqual(len(pool), 1)
        encrypted = pool.encrypt(sk.pk, [37])
        self.assertEqual(sk.decrypt(encrypted[0]), 37)
        self.assertEqual(pool.counters(), {'generated': 1, 'consumed': 1, 'remaining': 0})
        with self.assertRaises(RuntimeError):
            pool.encrypt(sk.pk, [37])

    def test_refill_reuses_only_unused_inventory_and_counts_fresh_fallback(self):
        sk, peer = toy_key(), toy_key(107, 109)
        for workers in (1, 2):
            local = LocalWorkers(workers)
            try:
                local.refill_randomizers(sk.pk, peer.pk, 3, 2, sk)
                a = local.encrypt(sk.pk, [7, 8], sk=sk)
                b = local.encrypt(peer.pk, [9])
                self.assertEqual([sk.decrypt(c) for c in a], [7, 8])
                self.assertEqual(peer.decrypt(b[0]), 9)
                local.refill_randomizers(sk.pk, peer.pk, 3, 2, sk)
                stats = local.randomizer_counters()
                self.assertEqual(stats[str(sk.pk.n)]['generated'], 5)
                self.assertEqual(stats[str(peer.pk.n)]['generated'], 3)
                # Public cache capacity is not an input limit: one miss uses
                # fresh encryption, with an explicit accounting entry.
                c = local.encrypt(sk.pk, [1, 2, 3, 4], sk=sk)
                self.assertEqual([sk.decrypt(v) for v in c], [1, 2, 3, 4])
                stats = local.randomizer_counters()[str(sk.pk.n)]
                self.assertEqual(stats['fresh_online_fallbacks'], 1)
                self.assertEqual(stats['generated'] - stats['consumed'], stats['remaining'])
                self.assertEqual(stats['remaining'], 0)
            finally:
                local.close()
