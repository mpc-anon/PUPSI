"""Paillier and padded bucket polynomials. Never use deterministic encryption."""
import hashlib
import math
import secrets
from dataclasses import dataclass

import gmpy2
from Crypto.Util.number import getPrime


def modpow(a, b, n):
    return int(gmpy2.powmod(a, b, n))


@dataclass
class PublicKey:
    n: int

    @property
    def n2(self):
        return self.n * self.n

    def encrypt(self, value):
        if not 0 <= value < self.n:
            raise ValueError('plaintext outside Paillier domain')
        while True:
            r = secrets.randbelow(self.n - 1) + 1
            if math.gcd(r, self.n) == 1:
                return ((1 + self.n * value) * modpow(r, self.n, self.n2)) % self.n2


class SecretKey:
    def __init__(self, bits=3072):
        if bits < 3072:
            raise ValueError('experiments require a Paillier modulus of at least 3072 bits')
        while True:
            p, q = getPrime(bits // 2), getPrime(bits - bits // 2)
            n = p * q
            lam = math.lcm(p - 1, q - 1)
            if p != q and n.bit_length() == bits and math.gcd(lam, n) == 1:
                break
        self.pk = PublicKey(n)
        self.lam = lam
        self.mu = pow(lam, -1, n)

    def decrypt(self, c):
        if not 0 < c < self.pk.n2 or math.gcd(c, self.pk.n) != 1:
            raise ValueError('invalid Paillier ciphertext')
        return ((modpow(c, self.lam, self.pk.n2) - 1) // self.pk.n * self.mu) % self.pk.n


Q = 2**255 - 19


def hash_range(domain, message, bound):
    """Rejection sampling for a domain-separated, unbiased hash-to-range."""
    limit = 2**512 - (2**512 % bound)
    counter = 0
    while True:
        z = int.from_bytes(hashlib.sha512(domain + counter.to_bytes(8, 'big') + message).digest(), 'big')
        if z < limit:
            return z % bound
        counter += 1


def encode(x, config):
    return hash_range(b'PUPSI-H-v1' + bytes.fromhex(config['hash_seed']), x.encode(), Q // 3)


def bucket(x, config):
    alpha = encode(x, config)
    return hash_range(b'PUPSI-h-v1' + bytes.fromhex(config['hash_seed']), alpha.to_bytes(32, 'big'), config['m'])


def polynomial(elements, owner, config):
    delta = config['delta']
    if len(elements) > delta:
        raise ValueError('bucket overflow: abort without hash reseeding or hidden retry')
    roots = [encode(x, config) for x in sorted(elements)]
    offset = (1 if owner == 'S' else 2) * (Q // 3)
    dummy = set()
    while len(dummy) < delta - len(roots):
        dummy.add(offset + secrets.randbelow(Q // 3))
    p = [1]
    for root in roots + list(dummy):
        out = [0] * (len(p) + 1)
        for i, coefficient in enumerate(p):
            out[i] = (out[i] - root * coefficient) % Q
            out[i + 1] = (out[i + 1] + coefficient) % Q
        p = out
    return p


def evaluate(p, x):
    result = 0
    for coefficient in reversed(p):
        result = (result * x + coefficient) % Q
    return result


def eval_encrypted(coefficients, alpha, pk):
    power, result = 1, 1
    for c in coefficients:
        result = result * modpow(c, power, pk.n2) % pk.n2
        power = power * alpha % Q
    return result


def encrypted_convolution(ciphertexts, scalars, pk, threshold=4):
    """Karatsuba convolution in the ciphertext group's integer module.

    Ciphertext-group multiplication is polynomial addition; scalar integer
    multiplication is ciphertext exponentiation. Negative intermediate terms
    use group inverses. The final plaintext is the SAME integer convolution
    modulo n; the protocol's fresh Enc(q*s) still rerandomizes every output.
    No cloud access to plaintext coefficients or secret keys is introduced.
    """
    if not ciphertexts or not scalars:
        return []
    needed = len(ciphertexts) + len(scalars) - 1
    size = 1 << (max(len(ciphertexts), len(scalars)) - 1).bit_length()
    modulus = pk.n2

    def rec(a, b):
        n = len(a)
        if n <= threshold:
            out = [1] * (2 * n - 1)
            for i, c in enumerate(a):
                for j, v in enumerate(b):
                    if c != 1 and v:
                        out[i + j] = out[i + j] * modpow(c, v, modulus) % modulus
            return out
        half = n // 2
        z0, z2 = rec(a[:half], b[:half]), rec(a[half:], b[half:])
        middle = rec([x * y % modulus for x, y in zip(a[:half], a[half:])],
                     [x + y for x, y in zip(b[:half], b[half:])])
        for k in range(len(middle)):
            middle[k] = middle[k] * int(gmpy2.invert(z0[k] * z2[k] % modulus, modulus)) % modulus
        out = [1] * (2 * n - 1)
        for offset, part in ((0, z0), (half, middle), (2 * half, z2)):
            for k, c in enumerate(part):
                out[offset + k] = out[offset + k] * c % modulus
        return out

    return rec(list(ciphertexts) + [1] * (size - len(ciphertexts)),
               list(scalars) + [0] * (size - len(scalars)))[:needed]


def check_parameters(config, keys):
    """Verify BOTH exact integer mask-budget inequalities from the manuscript."""
    nmax, days, delta, m = (config[k] for k in ('nmax', 'days', 'delta', 'm'))
    if min(nmax, delta, m) <= 0 or days < 0:
        raise ValueError('invalid size bounds')
    if m != max(1, 4 * nmax // delta):
        raise ValueError('m must follow the manuscript bucket-count rule')
    lam = config['security_bits']
    if lam != 128:
        raise ValueError('this version supports the 128-bit target only')
    tmax = (delta + 1) * (Q - 1)**2
    smax = m * (2 * delta + 1) * (2 * tmax // Q) * 2**(lam + 1)
    for pk in keys:
        if pk.n.bit_length() < 3072 or pk.n <= 2 * tmax:
            raise ValueError('Paillier modulus too small')
        if 3 * days * nmax * tmax * 2**(lam + 1) > pk.n - tmax:
            raise ValueError('update statistical masking budget violated')
    if 2 * tmax + Q * smax >= keys[1].n:
        raise ValueError('cloud mask wraparound bound violated')
    distinct = 2 * (days + 1) * nmax
    if distinct * (distinct - 1) * 2**lam > 2 * (Q // 3):
        raise ValueError('real encoding collision budget violated')
    if nmax * 2**lam > Q:
        raise ValueError('initial root-test error budget violated')
    # If Nmax<=delta, overflow is deterministically impossible. Otherwise
    # reject parameter sets failing the paper's union bound at 2^-128.
    mean = nmax / m
    overflow_log = math.log(2 * m * (days + 1)) - mean + (delta + 1) * (1 + math.log(mean / (delta + 1)))
    if nmax > delta and overflow_log > -lam * math.log(2):
        raise ValueError('bucket overflow bound exceeds 2^-128; increase capacity')
    return tmax, smax
