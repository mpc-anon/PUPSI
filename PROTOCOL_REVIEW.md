# Protocol implementation and verification

Reference manuscript: **Updatable Private Set Intersection via Local
Polynomial Refreshes**, user-supplied PUPSI_Masked_Reviewed_Final/main.tex.
The [recorded manuscript hash](examples/single-eval-optimization-20261212/manuscript-review.json)
identifies the source reviewed for the latest update optimization.

## Current implementation

| Protocol component | Source | Preserved behavior |
|---|---|---|
| Bucket representation | pupsi/crypto.py | Monic degree-delta polynomial; fresh dummy roots in disjoint owner domains |
| Initial cache | pupsi/role.py | Each owner encrypts every coefficient under its own key; peer holds its cache |
| Selected initialization | pupsi/rr22.py and native/rr22 | Real RR22 O0 only to R, followed by complete encrypted cache exchange |
| Original cloud initialization | pupsi/role.py, cloud_run/cloud_bucket | Retained separate baseline: encrypted convolution, coefficient masks and R recovery |
| Update snapshots | Owner.prepare_refresh/refresh | Fresh padded polynomial and encryption for each affected bucket; retain unchanged buckets |
| Update order | Owner.run | R deletion; S combined refresh; three matches; intersection merge; R insertion |
| Encrypted evaluation | LocalWorkers.evaluate_and_mask | Exact integer ciphertext product with unchanged fresh mask distribution |
| Private matching | pupsi/private.py | P-256 base OT, semi-honest IKNP and garbled singleton equality |
| Selective delivery | Owner.match | Share-controlled OT or share release; only R obtains matches |
| Intersection maintenance | Owner.run | Incremental deletion and union of insertion contributions |
| Accounting/oracle | pupsi/experiment.py | Independently checked outputs; no oracle supplied to measured protocol roles |

The RR22 initialization is an explicit replacement for the manuscript's
cloud d=0. Correct O0 and caches establish the functional update invariant;
privacy of that replacement requires a separate composition argument.
Likewise, the ideal sixteen-partition model is not a measured or proven
sixteen-instance construction. See [stage accounting](docs/EXPERIMENT_PLAN.md).

## Correctness checks

- Compare every state with the independent cleartext set intersection.
- Confirm only R records intersection output; roles load only their own inputs.
- Check exact CRT encryption/decryption and ciphertext multi-exponentiation
  against reference arithmetic, including full 101-coefficient evaluation.
- Test real TCP OT choices, repeated sessions and equal/unequal residues.
- Test colliding bucket updates and the receiver's deferred insertion snapshot.
- Check inverse updates restore logical sets without rolling back randomness
  or OT counters; validate committed inputs, source hashes and cache counts.
- Reject overflow, invalid histories, encoding collisions and batch-shape errors.

The latest recorded unit run passed 34 tests. The optimization comparison
checked all 62 states across its before/after runs. Historical results keep
original source hashes; a new source version does not rewrite old timings.

## Leakage and security scope

R learns S deletion/insertion batch sizes and S's union of affected indices.
S learns R insertion batch size and separate deletion/insertion affected
indices; no separate R deletion count is sent. Encryption and fresh padding
do not conceal these explicitly transmitted indices. Only R gets the output.
Additional partition metadata needs its own leakage treatment.

The implementation assumes semi-honest parties and authenticated channels;
loopback TCP provides logical local role separation, not authenticated remote
deployment or OS isolation. Timing side channels and malicious security are
outside scope. Custom Python garbling/OT has not been independently audited.

The internal masking target is not the computational strength of Paillier.
The default cryptographic constructor requires 3072-bit moduli; measured
Paillier1024 runs require explicit legacy opt-in and are not 128-bit
computational-security evidence. RR22 SSP40/44 is declared per experiment.
Parameter inequalities and actual overflow checks remain active.

Tests establish observed functional and algebraic behavior; they are not a
proof of privacy, constant-time execution, partition composition or optimality.
The manuscript and author credentials are not bundled in this repository.
