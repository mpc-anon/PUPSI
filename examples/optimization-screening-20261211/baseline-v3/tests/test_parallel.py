"""Algebra and future-state isolation regressions; tiny keys are tests only."""
import math
import unittest

from pupsi.crypto import Q, PublicKey, SecretKey, eval_encrypted, evaluate, encode
from pupsi.parallel import LocalWorkers
from pupsi.role import Owner


def algebra_key():
    sk = SecretKey.__new__(SecretKey)
    sk.pk = PublicKey(101 * 113)
    sk.lam = math.lcm(100, 112)
    sk.mu = pow(sk.lam, -1, sk.pk.n)
    return sk


class ParallelTests(unittest.TestCase):
    def test_spawn_encryption_decryption_and_masked_evaluation(self):
        sk = algebra_key()
        for count in (1, 2):
            workers = LocalWorkers(count)
            try:
                coefficients = [3, 5, 7] * 6
                encrypted = workers.encrypt(sk.pk, coefficients)
                self.assertEqual(workers.decrypt(sk, encrypted), coefficients)
                self.assertNotEqual(encrypted, workers.encrypt(sk.pk, coefficients))
                alpha, mask = 2, 17
                got = workers.evaluate_and_mask(sk.pk, [encrypted], [alpha], [mask], Q)
                reference = eval_encrypted(encrypted, alpha, sk.pk)
                self.assertEqual(sk.decrypt(got[0]), (sk.decrypt(reference) + mask) % sk.pk.n)
            finally:
                workers.close()

    def test_prepared_receiver_insertion_does_not_change_surviving_state(self):
        config = {'delta': 8, 'm': 1, 'nmax': 8, 'hash_seed': '42' * 32}
        owner = Owner('R', {'initial': ['a', 'b'], 'updates': []}, config)
        owner.initial_buckets()
        # Real q-sized plaintexts need a large enough modulus; no prime/keygen
        # is needed for this snapshot-only encryption test.
        owner.sk = type('KeyHolder', (), {'pk': PublicKey(2**1024 - 109)})()
        owner.workers = LocalWorkers(1)
        try:
            deletion = owner.prepare_refresh({'a'}, set())
            insertion = owner.prepare_refresh(set(), {'c'}, base_minus={'a'})
            self.assertEqual(owner.elements, {'a', 'b'})
            self.assertNotIn(encode('c', config), owner.encoding_to_element)
            owner.refresh({'a'}, set(), send=False, prepared=deletion)
            self.assertEqual(owner.elements, {'b'})
            self.assertNotIn(encode('c', config), owner.encoding_to_element)
            owner.refresh(set(), {'c'}, send=False, prepared=insertion)
            self.assertEqual(owner.elements, {'b', 'c'})
            for x in ('b', 'c'):
                self.assertEqual(evaluate(owner.polys[0], encode(x, config)), 0)
            self.assertNotEqual(evaluate(owner.polys[0], encode('a', config)), 0)
        finally:
            owner.workers.close()


if __name__ == '__main__':
    unittest.main()
