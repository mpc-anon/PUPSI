import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from single_partition_model import history,CASES
from analyze_single_partition import ALLOCATIONS


class SinglePartitionTests(unittest.TestCase):
    def test_histories_restore_baseline_and_have_expected_intersections(self):
        histories=[history(32,role)[0] for role in ('S','R')]
        labels=history(32,'S')[1]
        current=[set(h['initial']) for h in histories]
        baseline=[set(x) for x in current]
        self.assertEqual(len(current[0]&current[1]),16)
        self.assertNotEqual(current[0],current[1])
        for day,label in enumerate(labels):
            for cur,h in zip(current,histories):
                change=h['updates'][day]
                self.assertEqual(len(change['minus']),label['delete'])
                self.assertEqual(len(change['plus']),label['insert'])
                self.assertTrue(set(change['minus'])<=cur)
                self.assertFalse(set(change['plus'])&cur)
                cur.difference_update(change['minus']);cur.update(change['plus'])
            if label['measured']:
                difference={'idle':0,'add1':1,'delete1':-1,'mixed2':0,'mixed4':-1}[label['case']]
                self.assertEqual(len(current[0]&current[1]),16+difference)
            else:self.assertEqual(current,baseline)

    def test_projection_allocations_preserve_equal_global_add_delete_budgets(self):
        cases={name:(d,a) for name,d,a in CASES}
        for total,allocation in ALLOCATIONS.items():
            self.assertEqual(sum(allocation.values()),16)
            self.assertEqual(sum(count*cases[name][0] for name,count in allocation.items()),total//2)
            self.assertEqual(sum(count*cases[name][1] for name,count in allocation.items()),total//2)

if __name__=='__main__':unittest.main()
