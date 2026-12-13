# Full-set RR22 with an active cache region

## Experiment design

Run native RR22 on the two complete, distinct initial sets X0 and Y0. The
receiver obtains the genuine global O0 = X0 intersect Y0. RR22 does not need
the bucket polynomials used by the later update protocol.

For a subsequent controlled update, operate only in a declared active region
(the logical first block). Its bucket IDs may differ across N. All other buckets
remain unchanged and are never queried. No physical sixteen-copy allocation is
needed: unused copies would have no effect on this execution. They do not supply
RR22 inputs or its intersection.

```mermaid
flowchart TD
    X[Complete real X0 and Y0] --> R[Native RR22]
    R --> O[Real global O0 at receiver]
    X --> A[Correct initial contents of all queried buckets]
    A --> C[Valid encrypted caches for the active partition]
    C --> U[Actual updates confined to partition 0]
    O --> U
    U --> V[Compare complete updated intersection with independent oracle]
    F[Replicated inactive cache fixtures] -. storage illustration only .-> U
```

### Timing and communication boundaries

Each owner locally prepares the current affected-bucket polynomials, fresh
coefficient encryptions, candidate encodings/masks and serialized refresh
frames. Both owners run concurrently, then perform a readiness synchronization.
The online interval starts after both are ready and includes refreshed-cache
transmission, dependent evaluations, decryption, matching/OT, incremental result
maintenance and the final synchronization. Full-round, preparation, readiness
and online counters are all retained.

Precomputing ciphertexts does not remove their later transmission cost:
`B_online = B_refresh + B_evaluation + B_OT_and_circuits + B_online_sync`.
Initial RR22/cache exchange and the readiness barrier have separate counters.
Use actual serialized application-frame lengths for reported traffic. Formula
estimates must also include base64/JSON, bucket IDs and frame headers. Different
bucket indices and random ciphertext widths may cause small byte differences
between otherwise equal workloads. No inactive-cache traffic is manufactured
or multiplied by sixteen. LAN/WAN changes elapsed time rather than the logical
message requirements; each run still records its actual bytes.

## Conditions for a correct active-partition test

- Partition/routing rules must keep every update candidate and every cache
  lookup inside the active region. Count both parties' matching lookups, not
  just the buckets whose coefficients are refreshed.
- Every queried bucket must represent its actual complete initial contents
  under the agreed routing, public key and encoding. Include unchanged items
  that collide with update items; RR22's O0 cannot repair an invalid polynomial.
- For an ordinary global hash table, derive active-bucket contents from the
  complete initial input. Copying an arbitrary small-set cache into that table
  does not establish this condition. Independent partitioning needs an explicit
  public partition rule and corresponding input assignment.
- Preserve the real receiver state O0. Update it using actual protocol results,
  then check the whole result against Xd intersect Yd. Do not replace the result
  by a local intersection or a harness-supplied answer.
- Inactive placeholders must never be queried. A reduced-cache harness should
  fail on an unmaterialized lookup rather than silently using fixture data.
- Do not clone live private keys, OT counters or random tapes into purported
  independent sessions. Prepared cryptographic material is consumed once.

Unchanged intersections outside partition 0 stay in the receiver's result.
If partitioning is disjoint and updates remain in partition 0, only that
partition's contribution can change. The global oracle still checks this fact.

## What to measure and claim

| Quantity | Measurement scope |
|---|---|
| Initial O0 | Actual full-set RR22 elapsed time and traffic at the stated N |
| Active cache preparation | Actual polynomial construction and encryption for the materialized region |
| Initial cache transfer | Actual transferred bytes; omitted background caches are disclosed |
| Update | Actual two-party elapsed time and sent bytes for partition 0 |
| Replicated inactive fixtures | Storage illustration; no simulated network bytes reported as measured |

With fixed delta, update count, touched-bucket count and primitive parameters,
the update's cryptographic work is mainly determined by the active workload.
To test sensitivity to N, repeat at different *real* initial sizes while
controlling those quantities and query coverage. Report measured differences;
larger resident state, routing and result maintenance may affect elapsed time.
A first-partition experiment alone does not establish exact independence from N
or sixteen-process throughput. Its communication is not multiplied by sixteen
when only that partition communicates.

Full RR22 plus correct active caches is a reduced-cache experiment. It does not
measure complete global cache preparation, exchange, memory residency or updates
in an arbitrary partition. Keep these omitted costs separate from d>=1 timing.
Functional correctness checks do not replace a privacy/composition proof for
the initialization variant.

### Why the controlled comparison isolates update work

Let b count refreshed bucket vectors across both owners and all publication
steps, and u count changes per party. With delta, key size, matching parameters
and update type fixed, coefficient traffic has b*(delta+1) ciphertexts; candidate
evaluation, decryption and matching/OT operate on the update candidates. Existing
O0 is maintained incrementally. There is no full-input PSI or scan of all m
cache entries in the online update. In this distinct-bucket workload b=2*u.

Bucket-ID encoding still depends weakly on m (roughly log2(m) bits), and actual
memory/cache behavior affects wall time. Therefore the structural claim is
fixed cryptographic work for fixed affected buckets/candidates, rather than
bit-for-bit identical communication or guaranteed identical elapsed time for
all N. Measured message counters include those small indexing/encoding costs.

## Implementation and reproduction

[active_cache_benchmark.py](../scripts/active_cache_benchmark.py) implements this
explicit benchmark mode. It reuses yesterday's public routing seed and nested
synthetic input family. A larger N retains the old common and owner-private IDs,
then appends pseudorandom-looking SHA256-derived IDs. The initial overlap is N/2.
Inputs are reproducible synthetic fixtures, not independent random trials.

The runner selects the same update items across N while controlling bucket
counts. It publicly declares the union of all queried buckets in this test.
This disclosure includes future routing and is a benchmark assumption, not an
unmentioned privacy guarantee. Each selected bucket includes *all* colliding
initial items from the full input. Each role keeps its full logical input; the
receiver keeps the full genuine O0. All input items are routed; inactive bucket
contents, encoding lookup entries, polynomials and ciphertexts are not retained.
The ordinary complete-cache mode remains the default.

`benchmark_active_buckets` enables guarded reduced caches only with genuine
RR22 and offline initial preparation. Initialization requires exactly that
coverage; refreshes, received entries and matching lookups reject uncovered
buckets. No placeholder ciphertext can be queried. `benchmark_compact_outputs`
records the size and SHA256 of the complete sorted intersection instead of
repeating millions of IDs in every output. The independent harness computes
each expected full intersection from its own cleartext histories and compares
the fingerprint. The current harness caches expected fingerprints of repeated
logical states, keyed by both parties' complete membership on every updatable
item; all other membership is invariant. This saves repeated oracle sorting in
inverse rounds/network phases. It never supplies a result to protocol roles.
Each actual receiver state is still fully fingerprinted, and the separate raw
audit recomputes all complete intersections. Sorting, hashing and serialization
occur outside update timers. The recorded December 13 source archive predates
this harness-only memoization and the clarification of generic summary notes;
neither changes the recorded online protocol or measurements.

Run from the repository root after rebuilding the normal image:

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" --mount "type=bind,source=$($PWD.Path)/examples,target=/examples,readonly" pupsi:rr22 scripts/active_cache_benchmark.py --seed-file /examples/prepared-updates-20261212/selection.json --sizes 262144 1048576 4194304 --repetitions 1 --output /results/active-cache-001
```

For a short smoke run replace the sizes by `4096 8192` and add `--networks LAN`.
Use a fresh output name. One repetition is a pilot, not a confidence interval;
set `--repetitions 3` for three within-session samples. By default both LAN and
WAN200 are run in one live session per N, with real inverse updates between
targets and continuously advancing OT state. Network profiles are reset and
probed before each size and update phase.

Each party performs u=16/32/64 changes, with exactly u distinct touched buckets;
the two parties' touched sets overlap by u/2. Mixed u means u/2 deletions and
u/2 insertions. Delta stays 100, m=floor(8*(N+64)/100). Online elapsed is the
slower party's actual time, and traffic is the sum of both parties' actual sent
bytes. The initial cache and current-update preparation are separate costs.
Only the union required by these workloads is encrypted, without padding it to
1024 buckets or constructing unused replicas.

`analysis.json` contains samples and per-party/combined means; `report.md` is the
readable table. `N*/summary.json`, role metrics and logs retain input sizes,
source hashes, actual native RR22 metrics and the phase timing/byte counters.
Coverage and bootstrap network probes are beside the runs. Large raw inputs
stay in ignored `results/`; curated evidence is published separately after checks.

For all current regression tests, including real network phase changes:

```powershell
docker run --rm --cap-add NET_ADMIN -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 -e PUPSI_BENCHMARK_NETWORK_TEST=1 pupsi:rr22 -m unittest discover -s tests -v
```

After the run, independently audit raw inputs, every complete intersection,
global initial bucket loads, prepared sample roots and phase/byte accounting:

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/audit_active_cache.py --suite /results/active-cache-001 --output /results/active-cache-001-verified
```

The audit writes a small curated evidence directory and CSV. It does not rerun
the protocol or alter the original measurements. Use a fresh output directory.

The earlier [prepared-update measurements](PREPARED_UPDATES.md) at real
N = 2^14, 2^16 and 2^18 use complete caches, genuine RR22 and exact per-round
intersection checks. They remain the measured performance evidence. Copied
fixtures do not relabel those runs as N = 2^18, 2^20 or 2^22. The new runner
must actually execute RR22 at a stated larger N before a full-input claim is made.
