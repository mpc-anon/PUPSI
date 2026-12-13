import json
import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from pupsi.channel import Channel,binary,encode_wire
from pupsi.crypto import SecretKey
from pupsi.experiment import execute,synthetic_history
from pupsi.parallel import LocalWorkers
from pupsi.role import Owner


class PreparedUpdateTests(unittest.TestCase):
    def test_preencoded_frame_preserves_exact_wire_and_counters(self):
        class Socket:
            def settimeout(self,*args):pass
            def setsockopt(self,*args):pass
            def sendall(self,frame):self.frame=frame
        message=[[3,[2**1023+17,2**2047+33]],b'example']
        data=json.dumps(encode_wire(message),default=binary,separators=(',',':')).encode()
        expected=struct.pack('!Q',len(data))+data
        frame=Channel.prepare_frame(message)
        self.assertEqual(frame,expected)
        sock=Socket();channel=Channel(sock);channel.send_prepared(frame)
        self.assertEqual(sock.frame,expected);self.assertEqual(channel.sent,len(expected))
        with self.assertRaises(ValueError):channel.send_prepared(frame[:-1])

    def test_prepared_refresh_is_bound_to_owner_and_single_consumption(self):
        c={'m':1,'delta':4,'nmax':4,'hash_seed':'52'*32}
        sk=SecretKey(1024,experimental_legacy=True)
        a=Owner('S',{'initial':['a','b']},c);b=Owner('S',{'initial':['a','b']},c)
        workers=LocalWorkers(1)
        try:
            for owner in (a,b):owner.initial_buckets();owner.sk=sk;owner.workers=workers
            p=a.prepare_refresh(set(),set())
            with self.assertRaisesRegex(ValueError,'another owner'):b.refresh(set(),set(),send=False,prepared=p)
            a.refresh(set(),set(),send=False,prepared=p)
            with self.assertRaisesRegex(ValueError,'already consumed'):a.refresh(set(),set(),send=False,prepared=p)
            future=a.prepare_refresh(set(),{'c'})
            a.buckets[0].add('unexpected')
            with self.assertRaisesRegex(ValueError,'stale'):a.refresh(set(),{'c'},send=False,prepared=future)
        finally:workers.close()

    @unittest.skipUnless(os.environ.get('PUPSI_RR22_BINARY') and os.environ.get('PUPSI_BENCHMARK_NETWORK_TEST'),
                         'requires native RR22 and NET_ADMIN benchmark test flag')
    def test_real_ready_boundary_and_continuous_network_phases(self):
        s,r=synthetic_history(32,2,4,'mixed',105)
        cfg=dict(security_bits=128,paillier_bits=1024,experimental_legacy_paillier=True,
            nmax=64,delta=100,m=5,bucket_expansion=8,days=4,workers=1,encrypt_chunk=16,
            evaluate_chunk=16,inline_decrypt_limit=1,resident_keys=True,
            precompute_updates=True,pipeline_updates=True,offline_update_preparation=True,
            benchmark_update_networks=['LAN','LAN','WAN200','WAN200'],randomizer_cache_buckets=0,
            network='LAN',initial_psi='rr22',rr22_binary=os.environ['PUPSI_RR22_BINARY'],
            rr22_ssp=44,rr22_threads=1,parallel_initial_buckets=True,initial_cache_offline=True,initial_cache_batch=256)
        subprocess.run(['tc','qdisc','add','dev','lo','root','netem','delay','0.1ms','rate','1000mbit','limit','100000'],check=True)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)/'protocol';result=execute(root,s,r,cfg,timeout=120)
                self.assertEqual(result['exit_codes'],{'S':0,'R':0})
                metrics=[json.loads((root/f'{role}-metrics.json').read_text()) for role in ('S','R')]
                for day in range(1,5):
                    for stream in metrics:
                        row=stream[day]
                        self.assertAlmostEqual(row['seconds'],row['local_update_preparation_seconds']+
                            row['update_readiness_sync_seconds']+row['online_only_seconds'],places=8)
                        self.assertEqual(row['sent_bytes'],row['update_readiness_sent_bytes']+row['online_only_sent_bytes'])
                        self.assertEqual(row['update_network_profile'],cfg['benchmark_update_networks'][day-1])
                        self.assertGreater(row['update_readiness_sent_bytes'],0)
                    self.assertEqual(result['rows'][day]['online_update_seconds'],max(m[day]['online_only_seconds'] for m in metrics))
                    self.assertEqual(result['rows'][day]['online_update_communication_MB_decimal'],sum(m[day]['online_only_sent_bytes'] for m in metrics)/1e6)
                self.assertIn('prepared_update_example',metrics[0][1])
                self.assertIn('prepared_update_example',metrics[1][1])
                self.assertEqual(sum('benchmark_network_evidence' in row for row in metrics[0]),2)
        finally:subprocess.run(['tc','qdisc','del','dev','lo','root'],check=True)


if __name__=='__main__':unittest.main()
