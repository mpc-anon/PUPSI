import random
import unittest

from pupsi.private import transpose


class TransposeTests(unittest.TestCase):
    def test_bit_permutation_and_partial_blocks(self):
        rng = random.Random(20261211)
        for width in (1, 127, 128, 129):
            for rows in (0, 1, 7, 8, 9, 127, 128, 129, 255, 256, 257, 1024):
                columns = [rng.getrandbits(rows) for _ in range(width)]
                expected = [sum(((c >> j) & 1) << k for k, c in enumerate(columns))
                            for j in range(rows)]
                self.assertEqual(transpose(columns, rows), expected)
