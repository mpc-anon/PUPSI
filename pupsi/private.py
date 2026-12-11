"""Semi-honest reference primitives, with real OT and garbled equality.

P-256 DH base OT -> 128-column IKNP -> chosen-message OT.
The singleton ssPMT interface is implemented with a batched equality circuit.
No process receives both parties' equality inputs or their secret keys.
This is unaudited research code, not a production cryptographic library.
"""
import hashlib
import secrets

from Crypto.PublicKey import ECC

G = ECC.construct(curve='P-256', d=1).pointQ
ORDER = int(ECC._curves['P-256'].order)


def xor(a, b):
    if len(a) != len(b):
        raise ValueError('XOR length mismatch')
    return bytes(x ^ y for x, y in zip(a, b))


def point_bytes(p):
    if p.is_point_at_infinity():
        raise ValueError('infinity is not an OT public point')
    return int(p.x).to_bytes(32, 'big') + int(p.y).to_bytes(32, 'big')


def point_load(b):
    if len(b) != 64:
        raise ValueError('invalid P-256 encoding')
    return ECC.EccPoint(int.from_bytes(b[:32], 'big'), int.from_bytes(b[32:], 'big'), curve='P-256')


def pad(domain, sid, index, material, length):
    return hashlib.shake_256(domain + sid + index.to_bytes(8, 'big') + material).digest(length)


def base_send(ch, pairs, sid):
    a = secrets.randbelow(ORDER - 1) + 1
    A = a * G
    raw_a = point_bytes(A)
    ch.send(raw_a)
    bs = ch.recv()
    if len(bs) != len(pairs):
        raise ValueError('base OT batch mismatch')
    ciphertexts = []
    for j, (raw_b, pair) in enumerate(zip(bs, pairs)):
        B = point_load(raw_b)
        ciphertexts.append([
            xor(pair[0], pad(b'base-OT-0', sid, j, raw_a + raw_b + point_bytes(a * B), len(pair[0]))),
            xor(pair[1], pad(b'base-OT-1', sid, j, raw_a + raw_b + point_bytes(a * (B + (-A))), len(pair[1])))])
    ch.send(ciphertexts)


def base_recv(ch, choices, sid):
    raw_a = ch.recv()
    A = point_load(raw_a)
    scalars = [secrets.randbelow(ORDER - 1) + 1 for _ in choices]
    bs = [point_bytes(b * G + (A if choice else 0 * G)) for b, choice in zip(scalars, choices)]
    ch.send(bs)
    ciphertexts = ch.recv()
    if len(ciphertexts) != len(choices):
        raise ValueError('base OT response mismatch')
    return [xor(pair[c], pad(b'base-OT-' + str(c).encode(), sid, j,
                            raw_a + bs[j] + point_bytes(scalars[j] * A), len(pair[c])))
            for j, (pair, c) in enumerate(zip(ciphertexts, choices))]


_TRANSPOSE_BYTE = tuple(sum(((v >> b) & 1) << (128 * b) for b in range(8))
                        for v in range(256))
_TRANSPOSE_MASK = (1 << 128) - 1


def transpose(columns, rows):
    # Same bit permutation as IKNP's reference transpose. Pack eight rows
    # into disjoint 128-bit lanes; no correlations or OT messages change.
    # Like the existing Python backend, this is not constant-time code.
    if len(columns) != 128 or rows < 8:
        return [sum(((c >> j) & 1) << k for k, c in enumerate(columns)) for j in range(rows)]
    result = []
    for offset in range(0, rows, 8):
        block = 0
        for k, column in enumerate(columns):
            block |= _TRANSPOSE_BYTE[(column >> offset) & 255] << k
        result.extend((block >> (128 * j)) & _TRANSPOSE_MASK
                      for j in range(min(8, rows - offset)))
    return result


class OT:
    """S is extended-OT sender, R is receiver. Base OT has reverse roles."""
    def __init__(self, ch, role, sid):
        self.ch, self.role, self.sid = ch, role, sid
        self.counter = 0
        if role == 'S':
            self.s = secrets.randbits(128)
            self.selected = base_recv(ch, [(self.s >> i) & 1 for i in range(128)], sid)
        else:
            self.pairs = [(secrets.token_bytes(16), secrets.token_bytes(16)) for _ in range(128)]
            base_send(ch, self.pairs, sid)

    def _session(self):
        self.counter += 1
        return self.sid + self.counter.to_bytes(8, 'big')

    def send(self, messages):
        sid = self._session()
        n = len(messages)
        us = self.ch.recv()
        if len(us) != 128:
            raise ValueError('IKNP columns mismatch')
        size = (n + 7) // 8
        columns = []
        for k, (seed, u) in enumerate(zip(self.selected, us)):
            v = int.from_bytes(pad(b'IKNP-expand', sid, k, seed, size), 'little')
            columns.append(v ^ (u if (self.s >> k) & 1 else 0))
        rows = transpose(columns, n)
        encrypted = []
        for j, (pair, row) in enumerate(zip(messages, rows)):
            if len(pair[0]) != len(pair[1]):
                raise ValueError('OT messages must have equal lengths')
            encrypted.append([xor(message, pad(b'IKNP-output', sid, j,
                                              (row ^ (self.s if c else 0)).to_bytes(16, 'little'), len(message)))
                              for c, message in enumerate(pair)])
        self.ch.send(encrypted)

    def recv(self, choices):
        sid = self._session()
        n, size = len(choices), (len(choices) + 7) // 8
        if any(c not in (0, 1) for c in choices):
            raise ValueError('OT choice must be a bit')
        r = sum(c << j for j, c in enumerate(choices))
        ts, us = [], []
        for k, (seed0, seed1) in enumerate(self.pairs):
            t = int.from_bytes(pad(b'IKNP-expand', sid, k, seed0, size), 'little')
            z = int.from_bytes(pad(b'IKNP-expand', sid, k, seed1, size), 'little')
            ts.append(t)
            us.append(t ^ z ^ r)
        self.ch.send(us)
        encrypted = self.ch.recv()
        if len(encrypted) != n:
            raise ValueError('IKNP message count mismatch')
        rows = transpose(ts, n)
        return [xor(pair[c], pad(b'IKNP-output', sid, j, row.to_bytes(16, 'little'), len(pair[c])))
                for j, (pair, c, row) in enumerate(zip(encrypted, choices, rows))]


def labels():
    # Point-and-permute bit is independent of the wire's semantic bit.
    zero, one = secrets.token_bytes(16), secrets.token_bytes(16)
    return zero, one[:-1] + bytes([(one[-1] & 254) | (1 - (zero[-1] & 1))])


def garble_equality(ch, ot, values, bits, sid):
    """S gets bS; R will get bR with bS xor bR = non-equality."""
    gates, s_inputs, r_pairs, outputs, shares = [], [], [], [], []

    def gate(left, right, fn):
        out = labels()
        gid = len(gates)
        table = [None] * 4
        for a in (0, 1):
            for b in (0, 1):
                position = 2 * (left[a][-1] & 1) + (right[b][-1] & 1)
                table[position] = xor(out[fn(a, b)], pad(b'Yao-gate', sid, gid, left[a] + right[b], 16))
        gates.append(table)
        return out

    for value in values:
        acc = None
        for k in range(bits):
            a, b = labels(), labels()
            s_inputs.append(a[(value >> k) & 1])
            r_pairs.append(b)
            eq = gate(a, b, lambda x, y: 1 ^ x ^ y)
            acc = eq if acc is None else gate(acc, eq, lambda x, y: x & y)
        share = secrets.randbits(1)
        shares.append(share)
        # eq=1 => bR=share. eq=0 => bR=1 xor share.
        permutation = [None, None]
        for eq in (0, 1):
            permutation[acc[eq][-1] & 1] = share ^ (1 - eq)
        outputs.append(permutation)
    ch.send({'gates': gates, 'inputs': s_inputs, 'decode': outputs, 'n': len(values), 'bits': bits})
    ot.send(r_pairs)
    return shares


def evaluate_equality(ch, ot, values, bits, sid):
    circuit = ch.recv()
    if circuit['n'] != len(values) or circuit['bits'] != bits:
        raise ValueError('equality dimensions mismatch')
    choices = [(v >> k) & 1 for v in values for k in range(bits)]
    r_inputs = iter(ot.recv(choices))
    s_inputs = iter(circuit['inputs'])
    gid = 0

    def gate(a, b):
        nonlocal gid
        table = circuit['gates'][gid]
        index = 2 * (a[-1] & 1) + (b[-1] & 1)
        out = xor(table[index], pad(b'Yao-gate', sid, gid, a + b, 16))
        gid += 1
        return out

    shares = []
    for j in range(len(values)):
        acc = None
        for _ in range(bits):
            eq = gate(next(s_inputs), next(r_inputs))
            acc = eq if acc is None else gate(acc, eq)
        shares.append(circuit['decode'][j][acc[-1] & 1])
    if gid != len(circuit['gates']):
        raise ValueError('unexpected trailing gates')
    return shares
