import unittest

from pupsi.parallel import LocalWorkers
from test_randomizers import toy_key


class WorkerTuningTests(unittest.TestCase):
    def test_resident_keys_chunks_inline_and_randomizer_fallback(self):
        own, peer = toy_key(), toy_key(107, 109)
        for workers in (1, 2):
            local = LocalWorkers(workers, own_key=own, peer_key=peer.pk,
                                 resident_keys=True, encrypt_chunk=3,
                                 evaluate_chunk=5, inline_decrypt_limit=1)
            try:
                values = list(range(17))
                encrypted = local.encrypt(own.pk, values, sk=own)
                self.assertEqual(local.decrypt(own, encrypted), values)
                self.assertEqual(local.decrypt(own, encrypted[:1]), [0])
                self.assertEqual(local.inline_decryptions, 1)
                public_encrypted = local.encrypt(peer.pk, [37])
                self.assertEqual(peer.decrypt(public_encrypted[0]), 37)
                evaluated = local.evaluate_and_mask(own.pk, [encrypted], [2], [11], 2**255 - 19)
                expected = (sum(v * 2**i for i, v in enumerate(values)) + 11) % own.pk.n
                self.assertEqual(own.decrypt(evaluated[0]), expected)
                local.refill_randomizers(own.pk, peer.pk, 3, 2, own)
                c = local.encrypt(own.pk, [1, 2, 3, 4], sk=own)
                self.assertEqual(local.decrypt(own, c), [1, 2, 3, 4])
                self.assertEqual(local.randomizer_counters()[str(own.pk.n)]['fresh_online_fallbacks'], 1)
                with self.assertRaises(ValueError):
                    local.decrypt(peer, public_encrypted)
                with self.assertRaises(ValueError):
                    local.encrypt(own.pk, [1], sk=peer)
                if workers > 1:
                    unknown = toy_key(127, 131)
                    with self.assertRaises(ValueError):
                        local.encrypt(unknown.pk, [1])
            finally:
                local.close()

    def test_worker_requests_reference_key_ids_not_private_key_objects(self):
        # Inspect submitted requests without starting a pool: only the
        # initializer may carry the owner key; per-task payloads use IDs.
        own, peer = toy_key(), toy_key(107, 109)
        local = LocalWorkers(1, resident_keys=True, own_key=own, peer_key=peer.pk)
        calls = []
        local.pool = True
        local.submit = lambda operation, args: calls.append((operation, args))
        local.submit_keyed('encrypt', own.pk, [1, 2], own)
        local.submit_keyed('randomizers', peer.pk, 3)
        self.assertEqual(calls, [('encrypt_resident', (own.pk.n, [1, 2], True)),
                                 ('randomizers_resident', (peer.pk.n, 3, False))])
        local.pool = None
        local.close()
