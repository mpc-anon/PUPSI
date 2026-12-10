import unittest

from pupsi.crypto import Q, bucket, encode, evaluate, polynomial
from pupsi.experiment import expected_history, scenarios, synthetic_history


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


if __name__ == '__main__':
    unittest.main()
