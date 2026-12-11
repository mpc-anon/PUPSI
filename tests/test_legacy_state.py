import unittest

from pupsi.crypto import SecretKey, check_parameters
from pupsi.experiment import expected_history, scenarios


class LegacyStateTests(unittest.TestCase):
    def test_1024_requires_explicit_experimental_opt_in_and_keeps_exact_arithmetic(self):
        with self.assertRaises(ValueError):
            SecretKey(1024)
        sk = SecretKey(1024, experimental_legacy=True)
        self.assertEqual(sk.pk.n.bit_length(), 1024)
        for m in (0, 1, 2**255 - 20, sk.pk.n - 1):
            c = sk.encrypt(m)
            self.assertEqual(sk.decrypt(c), m)
            self.assertEqual(sk.decrypt_reference(c), m)
        config = dict(nmax=2**18+3, days=3, delta=255, m=4*(2**18+3)//255,
                      security_bits=128, paillier_bits=1024)
        with self.assertRaises(ValueError):
            check_parameters(config, [sk.pk, sk.pk])
        config['experimental_legacy_paillier'] = True
        check_parameters(config, [sk.pk, sk.pk])

    def test_incremental_intersection_merge_is_identical_to_set_expression(self):
        # Regression for overlapping deletion contributions and additions.
        for initial in (set(), {'a', 'b', 'c'}):
            for own_deleted in (set(), {'a'}):
                for peer_deleted in (set(), {'a', 'b'}):
                    for additions in ((set(), set()), ({'a', 'd'}, {'b', 'e'})):
                        expected = (initial - own_deleted - peer_deleted) | additions[0] | additions[1]
                        value = set(initial)
                        identity = id(value)
                        value.difference_update(own_deleted)
                        value.difference_update(peer_deleted)
                        value.update(additions[0])
                        value.update(additions[1])
                        self.assertEqual(value, expected)
                        self.assertEqual(id(value), identity)
