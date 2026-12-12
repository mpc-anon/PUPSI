import json
import os
from pathlib import Path
import tempfile
import unittest

from pupsi.experiment import execute, synthetic_history


class RR22Tests(unittest.TestCase):
    def test_real_backend_rejects_oracle_preset(self):
        s,r=synthetic_history(8,1,1,'mixed',91)
        c=dict(paillier_bits=1024,initial_psi='rr22',preset_initial_state=True)
        with tempfile.TemporaryDirectory() as temporary:
            target=Path(temporary)/'run'
            with self.assertRaisesRegex(ValueError,'preset'):
                execute(target,s,r,c)
            self.assertFalse(target.exists())

    def test_unknown_initialization_cannot_be_silently_labeled_real(self):
        s,r=synthetic_history(8,1,1,'mixed',92)
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError,'unknown'):
                execute(Path(temporary)/'run',s,r,dict(paillier_bits=1024,initial_psi='ideal'))

    @unittest.skipUnless(os.environ.get('PUPSI_RR22_BINARY'),'native RR22 binary not configured')
    def test_native_initialization_then_real_updates_and_no_cloud(self):
        s,r=synthetic_history(32,2,2,'mixed',93)
        c=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
               nmax=64,delta=100,m=2,days=2,workers=2,encrypt_chunk=16,
               evaluate_chunk=16,inline_decrypt_limit=1,resident_keys=True,
               precompute_updates=True,pipeline_updates=True,randomizer_cache_buckets=0,
               network='loopback',initial_psi='rr22',rr22_binary=os.environ['PUPSI_RR22_BINARY'],
               rr22_ssp=40,rr22_threads=2,parallel_initial_buckets=True,initial_cache_offline=True,
               initial_cache_batch=1)
        with tempfile.TemporaryDirectory() as temporary:
            target=Path(temporary)/'run'
            result=execute(target,s,r,c,timeout=120)
            self.assertEqual(set(result['exit_codes']),{'S','R'})
            self.assertFalse((target/'CS-metrics.json').exists())
            self.assertNotIn('preset_initial_intersection',json.loads((target/'R-input.json').read_text()))
            a=json.loads((target/'S-metrics.json').read_text())[0]['rr22']
            b=json.loads((target/'R-metrics.json').read_text())[0]['rr22']
            self.assertNotIn('intersection_size',a)
            self.assertEqual(b['intersection_size'],16)
            self.assertEqual(a['sent_bytes'],b['received_bytes'])
            self.assertEqual(b['sent_bytes'],a['received_bytes'])
