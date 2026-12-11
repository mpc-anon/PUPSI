"""Independent exact-integer audit; no secret keys or protocol helper calls."""
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit('Usage: python audit_parameters.py <completed-or-running-suite-directory>')
root = Path(sys.argv[1])
plan = json.loads((root / 'plan.json').read_text())
c = plan['fixed_parameters']
q = 2**255 - 19
lam, nmax, days, delta, m = (c[k] for k in ('security_bits', 'nmax', 'days', 'delta', 'm'))
n_min = 1 << (c['paillier_bits'] - 1)
tmax = (delta + 1) * (q - 1)**2
cloud_numerator = m * (2 * delta + 1) * ((2 * tmax) // q)
smax = cloud_numerator * (1 << (lam + 1))
cloud = Fraction(cloud_numerator, smax + 1)
update = Fraction(3 * days * nmax * tmax, n_min - tmax)
distinct = 2 * (days + 1) * nmax
collision = Fraction(distinct * (distinct - 1), 2 * (q // 3))
initial = Fraction(nmax, q)
overflow = (Fraction(0) if delta >= nmax else
            2 * m * (days + 1) * Fraction(math.comb(nmax, delta + 1), m**(delta + 1)))
checks = {'bucket_count': m == max(1, c.get('bucket_expansion', 4) * nmax // delta),
          'dummy_domains_large_enough': q // 3 >= delta,
          'initial_integer_no_wrap_for_every_key_of_declared_bits': 2 * tmax + q * smax < n_min,
          'update_integer_no_wrap': n_min > 2 * tmax,
          'cloud_mask_budget': cloud <= Fraction(1, 1 << (lam + 1)),
          'update_mask_budget': update <= Fraction(1, 1 << (lam + 1)),
          'combined_mask_budget': cloud + update <= Fraction(1, 1 << lam),
          'encoding_collision_budget': collision <= Fraction(1, 1 << lam),
          'initial_root_error_budget': initial <= Fraction(1, 1 << lam),
          'overflow_union_subset_budget': overflow <= Fraction(1, 1 << lam)}
if not all(checks.values()):
    raise AssertionError(checks)
def bound(value):
    return {'exact_numerator': str(value.numerator), 'exact_denominator': str(value.denominator),
            'negative_log2_upper_bound': None if value.numerator == 0 else math.log2(value.denominator) - math.log2(value.numerator)}
record = {'scope': 'Arithmetic/capacity checks only; not a cryptographic security audit.',
          'checks': checks, 'q_hex': hex(q), 'Tmax_hex': hex(tmax), 'smax_hex': hex(smax),
          'Paillier_modulus_minimum_used_for_conservative_checks_hex': hex(n_min),
          'explanation': f'Using 2^{c["paillier_bits"]-1} gives conservative arithmetic bounds without exporting keys; modulus bit length is not computational security strength.',
          'statistical_bounds': {'cloud_masks': bound(cloud), 'updates_all_rounds': bound(update),
                                 'encoding_collision': bound(collision), 'initial_root_false_positive': bound(initial), 'bucket_overflow_union_subsets': bound(overflow)}}
(root / 'independent-parameter-audit.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(checks, indent=2))
