import unittest

from pupsi.crypto import Q, PublicKey, bucket, encode, encrypted_convolution, evaluate, modpow, polynomial
from pupsi.experiment import expected_history, public_role_config, scenarios, synthetic_history


class PolynomialTests(unittest.TestCase):
    def setUp(self):
        self.config = {'delta': 8, 'm': 4, 'hash_seed': '42' * 32}

    def test_membership_and_disjoint_dummy_domains(self):
        real = {'alice', 'bob', 'carol'}
        for owner in ('S', 'R'):
            p = polynomial(real, owner, self.config)
            self.assertEqual(len(p), 9)
            self.assertEqual(p[-1], 1)
            for x in real:
                self.assertEqual(evaluate(p, encode(x, self.config)), 0)
            self.assertNotEqual(evaluate(p, encode('not-a-member', self.config)), 0)
        ps, pr = polynomial(set(), 'S', self.config), polynomial(set(), 'R', self.config)
        self.assertNotEqual(ps, pr)

    def test_overflow_is_explicit_failure(self):
        with self.assertRaisesRegex(ValueError, 'overflow'):
            polynomial(set(map(str, range(9))), 'S', self.config)

    def test_encrypted_karatsuba_matches_exact_ciphertext_convolution(self):
        # Tiny modulus tests algebra only; protocol experiments enforce 3072 bits.
        pk = PublicKey(101 * 113)
        for na, nb in ((1, 1), (4, 4), (5, 3), (8, 8), (9, 17), (17, 17)):
            encrypted = [pk.encrypt((j * 11) % 97) for j in range(na)]
            scalars = [(j * 17) % 103 for j in range(nb)]
            expected = [1] * (na + nb - 1)
            for i, c in enumerate(encrypted):
                for j, v in enumerate(scalars):
                    expected[i + j] = expected[i + j] * modpow(c, v, pk.n2) % pk.n2
            self.assertEqual(encrypted_convolution(encrypted, scalars, pk), expected)

    def test_expected_multiround_semantics(self):
        s, r = scenarios('mixed')
        self.assertEqual(expected_history(s, r), [['c', 'd'], ['g'], ['b', 'e', 'g'], ['b', 'c', 'e'], ['b', 'c', 'e']])
        s, r = scenarios('empty')
        self.assertEqual(expected_history(s, r), [[], ['z'], [], ['z']])

    def test_synthetic_workloads_have_distinct_sets_and_valid_updates(self):
        for kind in ('insertion', 'deletion', 'mixed'):
            s, r = synthetic_history(8, 2, 3, kind, 123)
            self.assertNotEqual(set(s['initial']), set(r['initial']))
            self.assertEqual(len(set(s['initial']) & set(r['initial'])), 4)
            self.assertEqual(len(expected_history(s, r)), 4)
            for history in (s, r):
                for change in history['updates']:
                    self.assertEqual(len(change['minus']), 0 if kind == 'insertion' else 2)
                    self.assertEqual(len(change['plus']), 0 if kind == 'deletion' else 2)

    def test_dataset_seed_and_workload_metadata_are_not_role_inputs(self):
        harness = {'nmax': 48, 'delta': 63, 'm': 3, 'hash_seed': 'ab' * 32,
                   'workload': {'dataset_seed': 123, 'initial_size_per_party': 16},
                   'network_evidence': {'profile': 'LAN'}, 'secret_fixture': 'do-not-send'}
        public = public_role_config(harness)
        self.assertEqual(public, {'nmax': 48, 'delta': 63, 'm': 3, 'hash_seed': 'ab' * 32})
        self.assertNotIn('123', repr(public))


if __name__ == '__main__':
    unittest.main()
