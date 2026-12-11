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

## Local parallel scheduling revision

The v3 owner pool distributes independent Paillier encryptions, decryption
batches and encrypted-evaluation terms. Spawned workers belong to the same
trust boundary as their owner (including access to that owner's decryption
key when needed). They receive no sockets, cloud role, remote plaintext input
or harness generation seeds. Process separation is not a local OS sandbox.
Fresh randomizers are generated independently with secrets in each worker.

Prepared receiver insertion buckets are snapshots, not early state updates:
R deletes first, S publishes its combined refresh, matching/merge use R's
surviving state, and only then R installs and publishes insertion buckets.
Preparation is charged to full update time and separately exposed; online
measurements retain ordinary peer-readiness waits. CS remains initial-only.
This changes the scheduling and resource budget, not the algebra, public
padding capacity, cryptographic security parameters or disclosed bucket sets.

Regression tests exercise real spawned-worker encryption/decryption and
masked-evaluation algebra, and the separation of prepared insertion state
from the active surviving receiver state. End-to-end scenarios include
mixed updates, shared buckets, reinsertion, empty sets and no-op updates.
These checks do not substitute for an independent security audit.

## v4 exact arithmetic and encoding revision

Own-key encryption computes the same r^n mod n² through CRT modulo p²/q²,
with exponent reduction valid because each freshly sampled r belongs to
Z_n*. Peer-key encryption continues to use the public algorithm. Only the
owner's own local workers receive its factorization. CRT decryption uses
L_p(c^(p-1)) and L_q(c^(q-1)), followed by plaintext CRT recovery; reference
lambda decryption is retained for cross-checking.

Polynomial construction uses a balanced product tree and exact integer
packing. A packed digit has 2*bit_length(q)+bit_length(min_operand_length)
bits, exceeding every unreduced convolution coefficient bound, preventing
inter-digit carries. Reductions modulo q occur after each multiplication.
Windowed multi-exponentiation is checked against the exact product of
independent ciphertext powers, not only against decrypted plaintexts.

Wire encoding is a reversible transport change: large nonnegative integers
and byte strings use tagged base64 JSON. Frame lengths and actual sent bytes
are still counted. This does not hide the refreshed bucket indices. Old and
new roles must not be mixed. Neither CRT nor windowed arithmetic is claimed
constant-time or fault resistant by this reference implementation.

## v5 local scheduling and one-use randomness cache

Receiver deletion and insertion preparations share no mutable installed
state: only ciphertext/polynomial snapshot work overlaps. Messages and OT
sessions remain in their original order. No new readiness barrier is added.

Precomputed factors are exactly r^n mod n² with independent r sampled from
Z_n*. Multiplication by (1+n*m) gives the same Paillier ciphertext expression
as v4. Each factor is removed from its key-bound local pool before use; failed
sends/aborts do not refund it. Batch and pool objects reject normal Python
copying and serialization. Local workers generate factors but never receive
the pool object. API guards do not prevent a malicious owner from inspecting
its own memory; volatile storage does not promise forensic erasure.

Cache capacities are public performance settings, not per-batch input bounds;
refill amount uses only those settings and previous unused inventory before
the current batch is inspected. Misses use the ordinary fresh-randomness
algorithm online, with explicit counters and timing. Cache capacity therefore
does not narrow the accepted input domain or disclose a new exact update size.
No secret factors, masks, or key factorizations are persisted in evidence.

Full time includes cold fill and all replenishment. Response excludes only
factor precomputation; online time still includes peer readiness and any late
insertion completion. Per-key aggregate generated/consumed/remaining/miss
counts allow an independent lifecycle audit without exposing factors.
The cache remains opt-in, since moving computation earlier is not a decrease
in total work. Tests and accounting are not an independent security audit.

## v6 resident worker contexts and configurable task granularity

A spawned process pool can initialize once with its owner's private key and
peer's public key. Per-task requests use explicit key IDs and a flag selecting
the owner secret path; the worker refuses unregistered keys and refuses to
use the owner's private key under a peer key ID. No pool receives another
owner's private key, input history or sockets. Keys are resident within the
same trusted owner boundary that previously received them with each task.
This changes storage lifetime, not the party/corruption model.

Encryption/evaluation chunks and the small-decryption inline threshold are
public performance settings. Inline decryption uses the same validation and
CRT implementation. Randomizer pools remain parent-local, non-copyable and
one-use; resident worker jobs never carry pool instances. Tests cover key-ID
routing, rejection of unknown/peer-secret requests, exact arithmetic,
inline execution counts, and resident randomizer refill/fallback behavior.

Two-owner primitive selection is independently validated by full protocol
samples, including a deliberately retained case where the primitive winner
regressed end-to-end insertion time. No default worker-count increase is
inferred from the microbenchmark alone. Cold startup remains in setup/full
update measurements, rather than being hidden as free acceleration.

## v7 initialized-state benchmark and legacy experiment

Legacy 1024/2048-bit moduli require explicit opt-in; the default key-size
rejection and 3072-bit default remain. Statistical mask/collision/overflow
checks still run against the actual modulus. This does not provide 128-bit
computational security and must not be compared as a matched-security profile.

The preset-state mode is not the cloud PSI protocol. The harness supplies
the already allowed I0 to R only, commits both histories before hashing,
and withholds its generation seed from roles. Every cache polynomial is
freshly padded, encrypted, and exchanged; receiver cache validation checks
vector shape/index and the completed map must contain every bucket. Normal
real OT/garbling/masked matching then executes on that state. Measurements
characterize d>=1, not the missing d=0 cloud initialization.

Incremental intersection mutation replaces copying set expressions. Full
sorted intersection materialization is timed separately outside the update
clock. Independent verification still compares every recorded state to a
cleartext oracle after roles exit. Large raw logs/data are local artifacts;
Git contains the compact summary and parameter audit.
