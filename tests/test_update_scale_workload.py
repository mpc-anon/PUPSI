"""Independent state/bucket checks for the controlled large-update workload."""
import sys
import unittest
import importlib.util
import json
import tempfile
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from update_scale_benchmark import history,select_updates
from evidence_helpers import buckets


class UpdateScaleWorkloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sizes=[4096,8192];cls.seed='01'*32
        cls.selected,cls.audit=select_updates(cls.sizes,cls.seed)

    def test_distinct_routing_across_both_sizes(self):
        values=[x for group in self.selected.values() for x in group]
        self.assertEqual(len(values),192)
        self.assertEqual(len(set(values)),192)
        for n in self.sizes:
            self.assertEqual(len(buckets(values,{'hash_seed':self.seed,'m':8*(n+64)//100})),192)

    def test_targets_and_real_inverses_have_exact_expected_outputs(self):
        for n in self.sizes:
            hs=[]
            for role in ('S','R'):
                h,labels=history(n,role,self.selected);hs.append(h)
            base=[set(h['initial']) for h in hs];cur=[set(x) for x in base]
            intersection=base[0]&base[1]
            self.assertEqual(len(labels),54)
            self.assertEqual(sum(l['measured'] for l in labels),27)
            for i,label in enumerate(labels):
                for state,h in zip(cur,hs):
                    u=h['updates'][i]
                    self.assertEqual(len(u['minus'])+len(u['plus']),label['u'])
                    self.assertTrue(set(u['minus'])<=state)
                    self.assertFalse(state&set(u['plus']))
                    state.difference_update(u['minus']);state.update(u['plus'])
                if label['measured']:
                    deleted=set(self.selected['del-common'][:label['delete']//2])
                    inserted=set(self.selected['add-common'][:label['insert']//2])
                    self.assertEqual(cur[0]&cur[1],(intersection-deleted)|inserted)
                    if label['kind']=='mixed':
                        self.assertEqual(label['delete'],label['u']//2)
                        self.assertEqual(label['insert'],label['u']//2)
                else:self.assertEqual(cur,base)

    @unittest.skipUnless(importlib.util.find_spec('gmpy2'),'requires the normal protocol dependencies')
    def test_each_bootstrap_resets_network_after_previous_WAN_phase(self):
        import update_scale_benchmark as benchmark
        from pupsi.network import PROFILES
        state={'profile':None};starts=[]
        rates={PROFILES[p][1]:p for p in ('LAN','WAN200')}
        def tc(command,check):
            if command[2] in ('add','change'):state['profile']=rates[command[command.index('rate')+1]]
        def probe(profile):
            self.assertEqual(state['profile'],profile)
            return {'profile':profile,'unit_test_stub':True}
        def execute(folder,s,r,cfg,timeout):
            self.assertEqual(state['profile'],'LAN')
            self.assertEqual(cfg['network_evidence']['profile'],'LAN')
            starts.append(cfg['nmax']-64)
            # Simulate the earlier session ending under WAN. No protocol is
            # executed in this isolated environment-control regression test.
            state['profile']='WAN200'
            return {'rows':[None]*(len(s['updates'])+1)}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'suite'
            argv=['benchmark','--output',str(root),'--sizes','4096','8192',
                  '--offline-updates','--reuse-network-session']
            with patch.object(sys,'argv',argv),patch('subprocess.run',side_effect=tc),\
                    patch('pupsi.network.probe',side_effect=probe),patch('pupsi.experiment.execute',side_effect=execute):
                benchmark.main()
            self.assertEqual(starts,[4096,8192])
            self.assertTrue(json.loads((root/'plan.json').read_text())['reset_bootstrap_network_per_size'])
            for n in starts:self.assertEqual(json.loads((root/'resident'/f'N{n}-bootstrap-network.json').read_text())['profile'],'LAN')


if __name__=='__main__':unittest.main()
