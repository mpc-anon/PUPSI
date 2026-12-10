# Implementation-to-manuscript review

Reference: user-supplied `PUPSI_Masked_Reviewed_Final/main.tex` and its compiled
PDF, **Updatable Private Set Intersection via Local Polynomial Refreshes**.
This is an implementation traceability review, not an independent security
proof, constant-time audit or production certification.

| Manuscript item | Implemented behavior | Check |
|---|---|---|
| Owner state / peer cache | Owner keeps roots/polynomials/key; peer receives coefficients encrypted under owner key | Separate S/R processes and source inspection |
| Fixed degree and dummy domains | Degree delta, independent padding, disjoint real/S-dummy/R-dummy intervals | Polynomial membership and overflow tests |
| Initial separate cloud upload | Both uploads use R key; cache and upload encryptions are independent | Source trace and every d=0 intersection checked |
| Initial convolution and q*s masks | Fresh Paillier encryption of q*s for every coefficient; field reduction at R | End-to-end output checks and integer parameter checks |
| Equivalent convolution optimization | Karatsuba in the ciphertext-group integer module; no plaintext cloud shortcut | Exact ciphertext equality against naive convolution, varied padded lengths |
| Update order | R deletions; combined S refresh; X-minus/X-plus vs surviving R; Y-plus vs new S; R insertions | Every state checked against separate oracle |
| Singleton ssPMT | Complementary membership shares from garbled equality; no cleartext residue exchange | Real TCP OT/equality tests, both choices and unequal values |
| Selective output delivery | S-to-R OT for sender-owned candidates; share release to R for R-owned candidates | Receiver-only outputs checked by harness |
| Masks / no wrap | Exact inequalities checked before each instance; fresh randomness per operation | 3072-bit modulus enforced; mask budgets not relaxed |
| Sender metadata to R | Separate S insertion/deletion batch counts; union of S refresh indices | Source trace of list sizes and refresh messages |
| Receiver metadata to S | Separate R deletion/insertion index sets; R insertion count; no explicit R deletion count | Source trace; fixed-size encrypted vectors |
| Fixed-history hashing model | Histories are written before public hash seed is sampled; no hidden overflow retries | Harness and saved inputs/configurations |

Bucket arrays use zero-based indices internally; manuscript index j equals
the code index plus one. Candidate circuit positions likewise implement the
public singleton index implicitly rather than comparing a serialized index.

## Issues corrected before the final paper-local data batch

1. Initial code rebuilt a whole-set encoding map during matching and checked
   the entire set after refresh. The revised owner keeps an incremental local
   encoding map and validates affected buckets. This removes unintended
   global scans; full intersection maintenance/output still has its actual cost.
2. Initial bucket construction was outside the setup timer. It is now inside.
3. Initial code passed the synthetic dataset seed in a shared experiment
   configuration. A participant could reconstruct test inputs from that seed.
   The harness now passes an allowlisted public configuration only; generation
   seeds and actual workload metadata remain in harness-only records.
   Role argv uses opaque temporary paths rather than case names containing N/u.
4. The development batch started before the metadata correction was stopped
   and marked `ABANDONED.txt`. Its observations are excluded in their entirety
   from final paper analysis. Prior GitHub v1 smoke numbers are not final data.

## Remaining boundaries

- Tests cannot prove implementation security. The custom Yao/OT backend has
  not been independently audited or established constant-time.
- The reference uses loopback TCP and logical process separation. It is not
  an OS sandbox or authenticated remote deployment; the harness necessarily
  knows the synthetic inputs for verification.
- Real-input collision guarantees rely on the declared random-oracle model
  and the probability bounds. Detected intra-owner collisions abort; the
  implementation cannot inspect another owner's private set for collisions.
- Timing/OS side channels and malicious participants are outside the model.
- New source changes after an experiment require new measurements or a clear
  version distinction. The analyzer rejects mixed source hashes and harness
  metadata found in role configuration.
- Small prototype results do not establish the original large-scale claims.
