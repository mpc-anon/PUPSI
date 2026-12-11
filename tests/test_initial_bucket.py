import unittest
from pupsi.crypto import SecretKey,encode,evaluate
from pupsi.parallel import LocalWorkers

class InitialBucketTests(unittest.TestCase):
    def test_worker_constructs_and_freshly_encrypts_owner_bucket(self):
        own=SecretKey(1024,experimental_legacy=True)
        peer=SecretKey(1024,experimental_legacy=True)
        c={'delta':100,'hash_seed':'12'*32}
        values=['a','b','c']
        workers=LocalWorkers(2,resident_keys=True,own_key=own,peer_key=peer.pk)
        try:
            result=workers.initial_bucket_async(values,'S',c).result()[0]
            plain=[own.decrypt(x) for x in result['encrypted']]
            self.assertEqual(plain,result['coefficients'])
            self.assertEqual(len(plain),101)
            for x in values:self.assertEqual(evaluate(plain,encode(x,c)),0)
        finally:workers.close()
