import unittest
import json

from pupsi.channel import binary, unbinary, encode_wire

from pupsi.crypto import Q, SecretKey, modpow, multiply_mod_q, polynomial_from_roots, multi_exponentiate,encode,evaluate
from pupsi.parallel import LocalWorkers
from pupsi.role import Owner


class OptimizedAlgebraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sk = SecretKey(3072)

    def test_crt_matches_exact_randomizer_and_reference_decryption(self):
        sk = self.sk
        for r in (2, 3, 17, sk.pk.n - 1):
            self.assertEqual(sk._randomizer_power(r), modpow(r, sk.pk.n, sk.pk.n2))
        for m in (0, 1, Q - 1, Q, sk.pk.n // 2, sk.pk.n - 1):
            for encryptor in (sk.pk, sk):
                c = encryptor.encrypt(m)
                self.assertEqual(sk.decrypt(c), m)
                self.assertEqual(sk.decrypt_reference(c), m)
        for bad in (0, sk.pk.n, sk.pk.n2):
            with self.assertRaises(ValueError):
                sk.decrypt(bad)

    def test_spawned_own_key_encryption_uses_correct_crt_key(self):
        workers = LocalWorkers(2)
        try:
            values = [0, 1, Q, self.sk.pk.n - 1] * 4
            encrypted = workers.encrypt(self.sk.pk, values, sk=self.sk)
            self.assertEqual(workers.decrypt(self.sk, encrypted), values)
        finally:
            workers.close()

    def test_product_tree_equals_incremental_roots(self):
        for degree in (0, 1, 7, 63, 255):
            roots = [((j + 1)**5 * (Q // 257)) % Q for j in range(degree)]
            reference = [1]
            for r in roots:
                out = [0] * (len(reference) + 1)
                for i, c in enumerate(reference):
                    out[i] = (out[i] - r * c) % Q
                    out[i + 1] = (out[i + 1] + c) % Q
                reference = out
            self.assertEqual(polynomial_from_roots(roots), reference)

    def test_packed_convolution_at_maximum_coefficients_and_zero(self):
        for a, b in (([Q - 1] * 63, [Q - 1] * 65), ([0] * 8, [0] * 9)):
            reference = [0] * (len(a) + len(b) - 1)
            for i, x in enumerate(a):
                for j, y in enumerate(b):
                    reference[i + j] = (reference[i + j] + x * y) % Q
            self.assertEqual(multiply_mod_q(a, b), reference)

    def test_windowed_multiexp_is_exact_ciphertext_product(self):
        modulus = self.sk.pk.n2
        for size in (0, 1, 8, 16, 64):
            bases = [self.sk.encrypt(j) for j in range(size)]
            exponents = [((j + 7)**19 * (Q // 257)) % Q for j in range(size)]
            reference = 1
            for b, e in zip(bases, exponents):
                reference = reference * modpow(b, e, modulus) % modulus
            self.assertEqual(multi_exponentiate(bases, exponents, modulus), reference)

    def test_compact_wire_preserves_protocol_objects(self):
        message = {'key': self.sk.pk.n, 'ciphertexts': [self.sk.encrypt(1)],
                   'bytes': bytes(range(256)), 'flags': [True, False, 0, -1, 2**256 - 1],
                   'nested': [None, 'hello', {'state': 7}]}
        encoded = json.dumps(encode_wire(message), default=binary, separators=(',', ':'))
        self.assertEqual(json.loads(encoded, object_hook=unbinary), message)
        legacy = json.dumps(message, default=lambda x: {'$bytes': x.hex()}, separators=(',', ':'))
        self.assertLess(len(encoded), len(legacy))

    def test_single_process_full_polynomial_is_exact_masked_ciphertext(self):
        sk=self.sk;pk=sk.pk;local=LocalWorkers(1,evaluate_chunk=16)
        try:
            coefficients=[sk.encrypt((j+1)**3%Q) for j in range(101)]
            alpha=Q-17;mask=sk.encrypt(37);power=1;reference=mask
            for c in coefficients:
                reference=reference*modpow(c,power,pk.n2)%pk.n2
                power=power*alpha%Q
            calls=[];submit=local.submit
            def observe(operation,arguments):
                calls.append(operation)
                return submit(operation,arguments)
            local.submit=observe
            actual=local.evaluate_and_mask(pk,[coefficients],[alpha],[37],Q,encrypted_masks=[mask])
            self.assertEqual(actual,[reference])
            self.assertEqual(calls,['evaluate_terms'])
            with self.assertRaises(ValueError):local.evaluate_and_mask(pk,[coefficients],[],[],Q)
            with self.assertRaises(ValueError):local.evaluate_and_mask(pk,[coefficients],[alpha],[37],Q,encrypted_masks=[])
        finally:local.close()

    def test_colliding_bucket_refresh_and_deferred_receiver_snapshot(self):
        c={'m':1,'delta':8,'nmax':8,'hash_seed':'52'*32}
        owner=Owner('R',{'initial':['a','b','c']},c)
        owner.initial_buckets();owner.sk=self.sk;owner.workers=LocalWorkers(1)
        try:
            first=owner.prepare_refresh({'a','b'},set())
            last=owner.prepare_refresh(set(),{'d','e'},base_minus={'a','b'})
            self.assertEqual(owner.elements,{'a','b','c'})
            self.assertEqual(last['contents'],{0:{'c','d','e'}})
            owner.refresh({'a','b'},set(),send=False,prepared=first)
            entries=owner.refresh(set(),{'d','e'},send=False,prepared=last)
            self.assertEqual(owner.buckets,{0:{'c','d','e'}})
            self.assertEqual(owner.elements,{'c','d','e'})
            self.assertEqual(len(entries),1)
            self.assertEqual(len(entries[0][1]),9)
            self.assertEqual([self.sk.decrypt(v) for v in entries[0][1]],owner.polys[0])
            for x in owner.elements:self.assertEqual(evaluate(owner.polys[0],encode(x,c)),0)
        finally:owner.workers.close()
