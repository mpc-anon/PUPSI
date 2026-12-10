"""Exercise both OT choices and shared equality over real TCP processes."""
import multiprocessing as mp
import secrets
import socket
import unittest

from pupsi.channel import Channel, connect, listener
from pupsi.private import OT, evaluate_equality, garble_equality


def party(port, role, queue):
    try:
        if role == 'S':
            server = listener(port)
            ch = Channel(server.accept()[0])
            server.close()
        else:
            ch = connect(port)
        sid = b'private-primitive-test-session-v1'
        ot = OT(ch, role, sid)
        for turn in range(2):
            # Both choices, independent rows, both short and multi-block payloads.
            if role == 'S':
                ot.send([(bytes([i % 256]) * 33, bytes([(i + 1) % 256]) * 33) for i in range(129)])
            else:
                choices = [(i + turn) % 2 for i in range(129)]
                got = ot.recv(choices)
                expected = [bytes([(i + c) % 256]) * 33 for i, c in enumerate(choices)]
                if got != expected:
                    raise AssertionError('chosen-message OT mismatch')
        values = [0, 1, 2**254, 2**255 - 20] if role == 'S' else [0, 2, 2**254, 2**255 - 21]
        if role == 'S':
            shares = garble_equality(ch, ot, values, 255, sid + b'/equality')
        else:
            shares = evaluate_equality(ch, ot, values, 255, sid + b'/equality')
        # Shares are collected by a test-only parent, not exchanged by the parties.
        queue.put((role, shares, None))
        ch.sock.close()
    except Exception as e:
        queue.put((role, None, repr(e)))
        raise


class PrivateTests(unittest.TestCase):
    def test_ot_reuse_and_equalities(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        ctx = mp.get_context('spawn')
        queue = ctx.Queue()
        processes = [ctx.Process(target=party, args=(port, role, queue)) for role in ('S', 'R')]
        try:
            for p in processes:
                p.start()
            results = [queue.get(timeout=90) for _ in processes]
            for p in processes:
                p.join(timeout=10)
                self.assertEqual(p.exitcode, 0)
            self.assertTrue(all(error is None for _, _, error in results), results)
            shares = {role: value for role, value, _ in results}
            self.assertEqual([a ^ b for a, b in zip(shares['S'], shares['R'])], [0, 1, 0, 1])
        finally:
            for p in processes:
                if p.is_alive():
                    p.terminate()
                    p.join()


if __name__ == '__main__':
    unittest.main()
