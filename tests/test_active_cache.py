import hashlib
import json
import os
import tempfile
import unittest
import sys
from pathlib import Path

from pupsi.crypto import bucket, bucket_from_encoding, encode
from pupsi.evidence import intersection_fingerprint
from pupsi.experiment import execute, expected_history, synthetic_history
from pupsi.role import Owner


class ActiveCacheTests(unittest.TestCase):
    def test_cached_oracle_matches_full_outputs_across_inverse_and_repeated_states(self):
        s,r=synthetic_history(128,4,3,'mixed',182)
        for h in (s,r):
            forward=h['updates'][0]
            inverse={'minus':list(forward['plus']),'plus':list(forward['minus'])}
            h['updates']=[forward,inverse,forward,inverse,{'minus':[],'plus':[]}]
        full=expected_history(s,r)
        compact=expected_history(s,r,compact=True)
        self.assertEqual(compact,[intersection_fingerprint(set(values)) for values in full])
        self.assertEqual(compact[0],compact[2]);self.assertEqual(compact[1],compact[3])
        compact[0]['size']=-1
        self.assertNotEqual(compact[0],compact[2])

    def test_large_workload_has_equal_coverage_without_generating_large_inputs(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from active_cache_benchmark import active_coverage, controlled_rounds
        from update_scale_benchmark import history, initial, select_updates
        seed='fabde823df8ea6e99a23508a02429c9b65e7fdf272b0d5171528d18033b9d4d3'
        sizes=[2**18,2**20,2**22]
        selected,_=select_updates(sizes,seed)
        hs=[]
        for role in ('S','R'):
            h,labels=history(4096,role,selected,1);hs.append(h)
            self.assertTrue(set(initial(4096,role)) <= set(initial(8192,role)))
        for n in sizes:
            cfg={'hash_seed':seed,'m':8*(n+64)//100}
            self.assertEqual(len(active_coverage(hs,cfg)),192)
            checks=controlled_rounds(hs,labels,cfg)
            self.assertEqual(len(checks),18)
            self.assertEqual({x['touched_buckets_per_party'] for x in checks},{16,32,64})

    def test_encoded_routing_and_canonical_evidence(self):
        cfg={'hash_seed':'a1'*32,'m':43}
        for x in ('a','b','different'):
            self.assertEqual(bucket(x,cfg),bucket_from_encoding(encode(x,cfg),cfg))
        self.assertEqual(intersection_fingerprint({'b','a'}),{
            'size':2,'sorted_utf8_lines_sha256':hashlib.sha256(b'a\nb\n').hexdigest()})

    def test_keeps_all_real_colliders_and_rejects_uncovered_access(self):
        cfg={'hash_seed':'13'*32,'m':16,'delta':100,'nmax':100,
             'initial_psi':'rr22','initial_cache_offline':True,'benchmark_active_buckets':[0,3]}
        values=[f'item-{i}' for i in range(100)]
        owner=Owner('S',{'initial':values},cfg);owner.initial_buckets()
        self.assertEqual(set(owner.buckets),{0,3})
        for j in (0,3):self.assertEqual(owner.buckets[j],{x for x in values if bucket(x,cfg)==j})
        with self.assertRaisesRegex(ValueError,'unmaterialized'):owner.require_active([4])
        absent=next(x for x in values if bucket(x,cfg) not in (0,3))
        with self.assertRaisesRegex(ValueError,'unmaterialized'):owner.prepare_refresh({absent},set())
        class UncoveredPeer:
            def recv(self):return [[4,[1]*101]]
        owner.peer=UncoveredPeer()
        with self.assertRaisesRegex(ValueError,'unmaterialized'):owner.receive_refresh()
        for bad in ([],[3,0],[0,0],[16]):
            with self.assertRaises(ValueError):Owner('S',{'initial':values},{**cfg,'benchmark_active_buckets':bad}).initial_buckets()

    @unittest.skipUnless(os.environ.get('PUPSI_RR22_BINARY'),'native RR22 required')
    def test_real_full_and_reduced_caches_produce_same_complete_intersections(self):
        s,r=synthetic_history(128,2,3,'mixed',180)
        cfg=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
            nmax=192,delta=100,m=15,bucket_expansion=8,days=3,workers=1,hash_seed='17'*32,
            initial_psi='rr22',rr22_binary=os.environ['PUPSI_RR22_BINARY'],rr22_ssp=44,rr22_threads=1,
            initial_cache_offline=True,parallel_initial_buckets=True,initial_cache_batch=256,
            offline_update_preparation=True,precompute_updates=True,pipeline_updates=True,
            benchmark_compact_outputs=True,resident_keys=True)
        coverage=sorted({bucket(x,cfg) for h in (s,r) for c in h['updates'] for phase in ('minus','plus') for x in c[phase]})
        self.assertLess(len(coverage),cfg['m'])
        with tempfile.TemporaryDirectory() as tmp:
            records=[]
            for name,extra in (('full',{}),('reduced',{'benchmark_active_buckets':coverage})):
                folder=Path(tmp)/name
                result=execute(folder,s,r,{**cfg,**extra},timeout=180)
                self.assertEqual(result['exit_codes'],{'S':0,'R':0})
                metrics={role:json.loads((folder/f'{role}-metrics.json').read_text()) for role in ('S','R')}
                for stream in metrics.values():
                    self.assertEqual(stream[0]['peer_cache_bucket_count'],len(coverage) if extra else cfg['m'])
                    self.assertEqual(stream[0]['rr22']['set_size'],128)
                records.append(metrics)
            self.assertEqual([x['intersection_fingerprint'] for x in records[0]['R']],
                             [x['intersection_fingerprint'] for x in records[1]['R']])
            for day in range(1,4):
                for role in ('S','R'):
                    a,b=records[0][role][day],records[1][role][day]
                    self.assertEqual(a['fully_prepared_update_buckets'],b['fully_prepared_update_buckets'])
                    self.assertLess(abs(a['online_only_sent_bytes']-b['online_only_sent_bytes']),500)


if __name__=='__main__':unittest.main()
