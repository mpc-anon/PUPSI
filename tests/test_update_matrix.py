import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from compare_rr22_mixed import workload,validate_workload
from pupsi.experiment import expected_history
from pupsi.crypto import bucket


class UpdateMatrixTests(unittest.TestCase):
    def test_larger_updates_restore_sets_and_match_phase_bucket_ids(self):
        small,labels=workload(1024,1024,[512,1024],2)
        large,other=workload(2048,1024,[512,1024],2)
        self.assertEqual(labels,other)
        self.assertEqual(expected_history(*small),expected_history(*large))
        c={'hash_seed':'52'*32,'m':163}
        for a,b in zip(small,large):
            self.assertEqual(a['updates'],b['updates'])
            baseline=set(a['initial']);current=set(baseline)
            for change,label in zip(a['updates'],labels):
                self.assertEqual(len(change['minus'])+len(change['plus']),label['u'])
                self.assertEqual(len(change['minus']),len(change['plus']))
                current.difference_update(change['minus']);current.update(change['plus'])
                if label['purpose']=='restore-baseline':self.assertEqual(current,baseline)
            for x,y in zip(a['updates'],b['updates']):
                for phase in ('minus','plus'):
                    self.assertEqual({bucket(v,c) for v in x[phase]},
                                     {bucket(v,c) for v in y[phase]})

    def test_invalid_delete_budgets_fail_before_protocol_launch(self):
        for sizes,reps in [([512],3),([2],3),([16,16],3),([16],0)]:
            with self.assertRaises(ValueError):validate_workload(128,sizes,reps)
