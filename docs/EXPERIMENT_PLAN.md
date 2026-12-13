# Experiment plan and protocol implementation boundary

This page retains the complete-cache measurements and their explicitly ideal
sixteen-partition model. For the separately implemented full-input RR22 with
only queried caches prepared, read [the active-cache experiment](ACTIVE_PARTITION_EXPERIMENT.md).
For known-next-batch local work outside online timing, read the
[prepared-update boundary](PREPARED_UPDATES.md). Do not combine those profiles'
initialization or timing scopes into one unqualified number.

## Research question and units

After genuine initial PSI and complete encrypted cache exchange, how does
update latency depend on changed elements and touched buckets, compared
with the initial set size? Separate measured local evidence from an ideal
sixteen-partition performance model.

N is the initial size **per party**. u is deletions plus insertions **per
party**; if both parties make u changes, the combined workload is 2u.
The sender and receiver execute concurrently. Do not divide their observed
wall time by two. For each round report the slower owner, bidirectional
sent bytes, and stage timings. MB means 10^6 bytes.
The byte counter covers serialized application frames and native RR22
stream traffic; it excludes TCP/IP headers, ACK packets and retransmissions.

## Stages and accounting

| Stage | Time boundary | Communication boundary | Counted again in d>=1? |
|---|---|---|---|
| Precomputation | Initial bucket construction, polynomial generation, initial coefficient encryption, key generation and primitive setup, ending at the precompute barrier | Public-key/base-OT setup traffic is recorded separately; initial full-cache transfer is excluded | No; only additional work actually done in a later round is charged there |
| Initial online computation, d=0 | From the post-precompute barrier through RR22 O0, complete cache exchange and completion synchronization | RR22 plus initial complete-cache exchange | No |
| Update, d>=1 | From availability of the current update through refreshed cache installation, all matches, intersection merge and completion synchronization | All update refresh, matching, ssPMT, OT and synchronization traffic | Yes, for that round only |

1. Precomputation: each party forms its own buckets and padded polynomials,
   generates its own Paillier key, freshly encrypts its own complete cache,
   and establishes public keys/base OT. Record this time separately.
2. Online d=0: native RR22 returns O0 only to the receiver; the parties
   exchange complete encrypted bucket caches. Both stages are real and
   included in d=0. The cloud is absent in this selected initialization.
3. Updates d>=1: use those actual O0 and caches. Include local preparation,
   all coefficient encryption, evaluation, decryption, ssPMT/OT, messages,
   synchronization and incremental intersection maintenance in round time.
   Full sorted output enumeration and the harness oracle are outside it.

Data-dependent refreshed polynomials cannot be precomputed before an
unknown update arrives. Data-independent Paillier randomizer powers may
be prepared beforehand, but each factor is consumed once and its refill
cost must be separately disclosed. The current comparison disables that
cache; it does not hide update encryption under initial preparation.

The manuscript's original d=0 uses a cloud. Replacing it by RR22 plus
cache exchange is an explicitly chosen initialization variant, not an
execution of the manuscript's original cloud initialization. Correct
initial intersection and valid caches establish the functional invariant
required for updates. A privacy/composition argument for this replacement
must be stated separately.

## Local measurements and ideal sixteen-way model

| Assumed global N per party | Measured local N | Local arithmetic workers per owner |
|---|---:|---:|
| 2^18 | 2^14 | 1 |
| 2^20 | 2^16 | 1 |
| 2^22 | 2^18 | 1 |

The [additional local 2^18 LAN/WAN report](../examples/local18-network-20261212/report.md)
completes the third row. The corresponding 2^22 values are still ideal
sixteen-partition projections, not a measured global execution.

For prescribed balanced global workloads, measure local one-element
insertion/deletion and mixed changes of two/four elements. Global u=16
assigns one change to every partition; u=32 assigns two; u=64 assigns four.
For u=4/8 only four/eight partitions are active and other measured idle
rounds still contribute traffic. Across partitions, total additions equal
total deletions in the current mixed workload. A one-element local update
is either an insertion or a deletion, not a fractional mixed update.

Ideal elapsed reference = maximum relevant local case mean. Estimated
communication = sum of all assumed partition messages. Neither time is
divided by sixteen. There is no further division for the two owners.
This estimates a partitioned architecture with independent instances,
not sixteen workers applied automatically to one monolithic protocol.

For sixteen identical-cost replicas in stage s, write
`T_s,ideal = T_s,local` and `B_s,estimated = 16 * B_s,local`.
For different local cases, use `max_i(T_s,i)` and `sum_i(B_s,i)`.
Apply these formulas separately to precomputation, online d=0 and each
update; do not transfer initial costs into an update or call their sum
the update latency. Separate initial setup bytes from d=0 bytes.

### Meaning of copying a cache sixteen times

Replicating a measured cache's size sixteen times is an accounting model.
It does not require allocating sixteen physical copies. If only one local
instance was transmitted, the sixteen-copy byte count is estimated global
communication, not measured network traffic. Generating sixteen copies
in memory would not change that distinction.

A correctness test must execute native RR22, real cache exchange and the
subsequent updates for the measured instance, then compare every output to
the independent oracle. Merely copying O0 or cache bytes is not this test.
Sixteen duplicate inputs in the same element domain still have the same
set cardinality as one input, not sixteen times as many distinct elements.
They also do not test independent partition state, routing or composition.
Never fork a prepared session's private keys/random tapes/OT counters into
supposedly independent live sessions. Correctness reported here is local
protocol correctness under tested workloads; global execution is modeled.

The implementation uses one **arithmetic process** per owner. This should
not be described as a measured sixteen-process run or as proof that every
runtime/helper thread is absent. The recorded `seconds` is wall time and
includes local communication and waits. It may serve as an ideal parallel
elapsed reference, but must not be relabeled pure computation time.

Disjoint consistently routed inputs, independent keys/randomness/OT
states, sufficient cores per owner, and correct union of partition outputs
are assumptions. Partition cardinalities and traffic can add leakage and
need explicit treatment. Random updates need not balance: particularly
for u=16, some partitions may receive multiple changes. The model does
not implement or validate a full sixteen-instance composition.

Local times include communication. Shared-link contention and global
coordination are excluded from the ideal reference. Initial exchange
traffic is large and must obey the shared physical link's bandwidth.
Initial/precompute timings and update timings must remain separate.

### LAN and WAN measurements with the latest code

The current refresh runs the two recorded local sizes under LAN (0.2 ms
target RTT, 1000 Mbit/s) and WAN200 (80 ms target RTT, 200 Mbit/s). Each
profile has a separate full precomputation, real RR22/cache d=0 and real
update history. Network shaping is actually applied inside each container
and checked with RTT/payload probes. Suites run sequentially to avoid
cross-suite CPU contention. Inputs are identical across profiles; fresh
keys and public hash randomness are used in each suite.

All stages use the latest full-polynomial evaluation and bucket grouping.
Prepared initial caches are transferred in public batches of 256 buckets,
independent of the single arithmetic process. This amortizes network round
trips without omitting ciphertexts or changing bucket contents. The final
partial batch and all peer cache entries are checked. Precomputation and
update accounting boundaries are unchanged. Randomizer pools remain off.

Use scripts/analyze_network_profiles.py only after each suite passes
scripts/analyze_single_partition.py. Keep measured LAN/WAN local results
and ideal sixteen-partition estimates in separate report sections. A WAN
profile changes elapsed latency; it does not justify multiplying the
application byte count by a bandwidth or delay factor.

## Controlled workload and correctness gates

Use different sender/receiver sets with half common elements. Commit
histories before choosing public hash randomness. Keep delta=100 and the
declared bucket expansion rule; do not search for favorable hash seeds.
Changing N changes m. Check touched bucket counts and overlap patterns
explicitly; numerical bucket identities cannot be called equal when m
differs. Overflow is an explicit error, never a hidden retry.

Measure three repetitions per local case and retain individual samples.
Every measured round has a real inverse round restoring the logical
baseline. Cryptographic randomness, ciphertexts and OT counters are not
rolled back. Verify all receiver intersections against an independent
set oracle; verify the sender gets no intersection output. Preserve
source hashes, committed inputs, configuration, logs, network evidence,
and all restoration rounds. Repetitions are within one evolving session;
they are not independent-key trials or confidence intervals.

Protocol mapping for d>=1:

| Manuscript operation | Implementation | Required invariant |
|---|---|---|
| Poly / Refresh | crypto.polynomial; Owner.prepare_refresh/refresh | Fresh dummy roots and fresh coefficient encryption; unchanged buckets retained |
| Receiver deletion version | Owner.run, first refresh | Match against receiver after deletion, before insertion |
| Sender final version | Owner.run, sender combined refresh | Sender applies both deletions and insertions |
| Three matching batches | Owner.match | Sender deletions, sender insertions, receiver insertions; correct cached version |
| Masked encrypted evaluation | LocalWorkers.evaluate_and_mask | Same integer ciphertext product and original mask distribution |
| ssPMT and selective delivery | private garbled equality + IKNP OT | Equal shares identify a match; output only to receiver |
| Intersection merge | Owner.run | Remove receiver/peer deletions; union both insertion contributions |
| Receiver insertion refresh | Owner.run, final refresh | Install future prepared snapshot only at the specified step |

Local preparation can overlap between owners; publishing messages and
using a peer cache still obey data dependencies. Do not collapse the
receiver's two refreshes when its deletion and insertion touch the same
bucket: intermediate and final versions have different protocol roles.

Functional checks and exact algebra comparisons do not prove privacy.
Paillier1024 is the explicit legacy performance profile; these numbers
do not establish 128-bit computational security. RR22 SSP44 reserves four
union-bound bits for sixteen SSP40 instances; this alone does not prove
the complete partitioned construction secure.

## Optimization order

1. Preserve exact arithmetic while changing evaluation grouping: a sole
   process handles the entire encrypted polynomial in one windowed
   multi-exponentiation; real worker pools retain configurable chunks.
2. Group inserted elements by bucket once per refresh step. This removes
   repeated full insertion scans and repeated hash computation across
   affected buckets. Reconstruct the entire affected polynomial with
   fresh padding, as required by the protocol.
3. Next investigate single-use randomizer precomputation with explicit
   offline/refill accounting. Its online improvement is not free total
   computation reduction. Existing guarded pools provide a starting point.
4. Then profile the native arithmetic and private matching backend.
   Faster native OT/garbling may reduce matching cost and traffic, but is
   a separate primitive integration requiring exact output, session-state
   and security-model validation. No unmeasured speedup is claimed.

Do not remove encryption freshness, padding, masks, ssPMT or OT to make
results faster. Do not compare projected PUPSI latency to actual full-size
RR22 latency as if both were measured under identical resources.
