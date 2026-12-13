"""Paillier and padded bucket polynomials. Never use deterministic encryption."""
import hashlib
import math
import secrets
from dataclasses import dataclass
from functools import cached_property

import gmpy2
from Crypto.Util.number import getPrime


def modpow(a, b, n):
    return int(gmpy2.powmod(a, b, n))


@dataclass
class PublicKey:
    n: int

    @cached_property
    def n2(self):
        return self.n * self.n

    def random_unit(self):
        while True:
            r = secrets.randbelow(self.n - 1) + 1
            if math.gcd(r, self.n) == 1:
                return r

    def encrypt(self, value):
        if not 0 <= value < self.n:
            raise ValueError('plaintext outside Paillier domain')
        return ((1 + self.n * value) * modpow(self.random_unit(), self.n, self.n2)) % self.n2


class SecretKey:
    def __init__(self, bits=3072, *, experimental_legacy=False):
        if bits < 3072 and not (experimental_legacy and bits in (1024, 2048)):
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
        self._set_crt(p, q)

    def _set_crt(self, p, q):
        self.p, self.q = p, q
        self.p2, self.q2 = p * p, q * q
        self.p_inverse_q = pow(p, -1, q)
        self.p2_inverse_q2 = pow(self.p2, -1, self.q2)
        self.hp, self.hq = pow(-q, -1, p), pow(-p, -1, q)
        self.exp_p = self.pk.n % (p * (p - 1))
        self.exp_q = self.pk.n % (q * (q - 1))

    def _randomizer_power(self, r):
        # r is sampled uniformly in Z_n^*. Euler reduction is therefore valid.
        a = modpow(r, self.exp_p, self.p2)
        b = modpow(r, self.exp_q, self.q2)
        return a + self.p2 * ((b - a) * self.p2_inverse_q2 % self.q2)

    def encrypt(self, value):
        if not 0 <= value < self.pk.n:
            raise ValueError('plaintext outside Paillier domain')
        return (1 + self.pk.n * value) * self._randomizer_power(self.pk.random_unit()) % self.pk.n2

    def decrypt_reference(self, c):
        if not 0 < c < self.pk.n2 or math.gcd(c, self.pk.n) != 1:
            raise ValueError('invalid Paillier ciphertext')
        return ((modpow(c, self.lam, self.pk.n2) - 1) // self.pk.n * self.mu) % self.pk.n

    def decrypt(self, c):
        if not 0 < c < self.pk.n2 or math.gcd(c, self.pk.n) != 1:
            raise ValueError('invalid Paillier ciphertext')
        a = ((modpow(c, self.p - 1, self.p2) - 1) // self.p * self.hp) % self.p
        b = ((modpow(c, self.q - 1, self.q2) - 1) // self.q * self.hq) % self.q
        return a + self.p * ((b - a) * self.p_inverse_q % self.q)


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
    return bucket_from_encoding(encode(x, config), config)


def bucket_from_encoding(alpha, config):
    """Route an already encoded item without repeating its encoding hash."""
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
    return polynomial_from_roots(roots + list(dummy))


def multiply_mod_q(a, b):
    """Exact Kronecker convolution, with enough bits to prevent all carries."""
    if min(len(a), len(b)) <= 2:
        out = [0] * (len(a) + len(b) - 1)
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                out[i + j] = (out[i + j] + x * y) % Q
        return out
    bits = 2 * Q.bit_length() + min(len(a), len(b)).bit_length()
    packed = gmpy2.pack(a, bits) * gmpy2.pack(b, bits)
    out = [int(c % Q) for c in gmpy2.unpack(packed, bits)]
    return out + [0] * (len(a) + len(b) - 1 - len(out))


def polynomial_from_roots(roots):
    level = [[(-r) % Q, 1] for r in roots]
    if not level:
        return [1]
    while len(level) > 1:
        level = [multiply_mod_q(level[i], level[i + 1]) if i + 1 < len(level)
                 else level[i] for i in range(0, len(level), 2)]
    return level[0]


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


def multi_exponentiate(bases, exponents, modulus):
    """Exact windowed bucket multi-exponentiation in the ciphertext group."""
    if len(bases) != len(exponents) or any(e < 0 for e in exponents):
        raise ValueError('invalid multi-exponentiation inputs')
    bits = max((e.bit_length() for e in exponents), default=0)
    if bits == 0:
        return 1
    width = min(range(1, 7), key=lambda w: ((bits + w - 1) // w) *
                (len(bases) + 2 * ((1 << w) - 1) + w))
    mask = (1 << width) - 1
    mod = gmpy2.mpz(modulus)
    bases = [gmpy2.mpz(b) for b in bases]
    result = gmpy2.mpz(1)
    for shift in reversed(range(0, bits, width)):
        for _ in range(width):
            result = result * result % mod
        buckets = [gmpy2.mpz(1) for _ in range(1 << width)]
        for b, e in zip(bases, exponents):
            digit = (e >> shift) & mask
            if digit:
                buckets[digit] = buckets[digit] * b % mod
        running = gmpy2.mpz(1)
        for digit in range(mask, 0, -1):
            running = running * buckets[digit] % mod
            result = result * running % mod
    return int(result)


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
    cache_batch = config.get('initial_cache_batch', 1)
    if type(cache_batch) is not int or not 1 <= cache_batch <= 1024:
        raise ValueError('initial cache exchange batch must be between 1 and 1024')
    expansion = config.get('bucket_expansion', 4)
    if type(expansion) is not int or expansion < 4:
        raise ValueError('bucket expansion must be an integer at least four')
    if m != max(1, expansion * nmax // delta):
        raise ValueError('m must follow the declared bucket-expansion rule')
    lam = config['security_bits']
    if lam != 128:
        raise ValueError('this version supports the 128-bit statistical target only')
    tmax = (delta + 1) * (Q - 1)**2
    smax = m * (2 * delta + 1) * (2 * tmax // Q) * 2**(lam + 1)
    requested = config.get('paillier_bits', 3072)
    minimum = requested if config.get('experimental_legacy_paillier', False) and requested in (1024, 2048) else 3072
    for pk in keys:
        if pk.n.bit_length() < minimum or pk.n <= 2 * tmax:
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
