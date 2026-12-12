# PUPSI: local polynomial refreshes

## Sixteen-worker RR22 profile: build and verify

Current default update totals are **4, 8, 16, 32 and 64 per party** (equal deletion/insertion halves). Larger-update reports are historical measurements, not the default run profile.

Current English performance reports:

- [Experiment plan, accounting, protocol mapping and optimization priorities](docs/EXPERIMENT_PLAN.md)
- [Single-process algorithm optimization: measured before/after](examples/single-eval-optimization-20261212/report.md)
- [Single-process partition measurements and ideal sixteen-partition model](docs/SINGLE_PARTITION_MODEL.md)
- [Measured local results and clearly labeled parallel projections](examples/single-partition-20261212/report.md)
- [Current small updates (4–64) versus full RR22 reruns](examples/small-updates-vs-rr22-20261211/rr22-comparison.md)
- [Experiment guide and configurable update budgets](docs/EXPERIMENT_GUIDE.md)
- [Historical totals 512 and 1,024, initial N=4,096 and 65,536](examples/offline-updates5121024-20261211/report.md)
- [Controlled updates, initial N=4,096 and 65,536](examples/offline-4096-65536-20261211/report.md)
- [Controlled updates, initial N=128 and 264](examples/offline-d0-updates-20261211/report.md)
- [Sixteen-worker functional verification](examples/release16-20261211/report.md)

Recorded numerical results and raw logs are preserved. Historical reports
may retain their original language; current reports and new report output
are in English.

The following profile uses 16 owner-local processes per party to construct
and encrypt buckets, records precomputation separately, computes O0 with
native RR22 and exchanges the complete cache at d=0. d>=1 reuses the cache
and changes only affected buckets. Both parties share this host's CPU.

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 pupsi:rr22 -m unittest discover -s tests -v
docker run --rm -e PYTHONPATH=/app/scripts:/app:/opt/pupsi-python --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/verify_16_workers.py --output /results/verify16-NEW
```

Use a new output directory each time. The end-to-end check uses 4096
elements per party, verifies sixteen actual worker PIDs for each owner,
all 327 cached buckets, native RR22 output, and one mixed update with
eight deletions plus eight insertions per party against the oracle.
The raw keys and OT random tapes are never exported. This check does not
generate or measure the untested 2^18/2^20 cache profiles.

Research reference implementation for **Updatable Private Set Intersection via
Local Polynomial Refreshes**, based on the user-supplied
`PUPSI_Masked_Reviewed_Final/main.tex` manuscript. The primary profile now
uses **native RR22 for O0, precomputed encrypted bucket caches and local
updates**. The original cloud initialization with coefficient masks is
retained as a separate baseline; update matching masks remain active.

This repository is an executable reference backend, not a production security
certification or an optimized C++ implementation. Performance claims require
the actual reports produced by the commands below. No manuscript placeholder
has been filled with invented measurements.

**Measurement revision (2026-12-10).** The current harness separates its
synthetic-data seed and workload metadata from protocol-role inputs, and uses
opaque temporary invocation paths. Earlier v1 smoke reports under
`examples/reports/` are retained as development history, not paper evidence.
The revised paper-local suite records source hashes, actual network probes,
stage timings and independent per-instance repetitions. Full multi-party
functional checks remain distinct from an independent security audit.

## Fixed-delta scale test and explicit legacy modulus profile

### Native RR22 initialization and mixed updates

`initial_cache_offline=True` defines the explicit precomputation boundary:
keys/base OT setup and local initial polynomial/encryption work finish
before an owner synchronization. State-0 timing then restarts and includes
only RR22, exchange of all prepared bucket ciphertexts and synchronization.
State-0 metrics retain `offline_initialization` costs separately. In this
mode `rr22_cache_preparation_seconds` measures the cache exchange phase;
without the flag it also includes local construction/encryption.
Subsequent rounds use the real resulting O0 and peer caches, with fresh
refreshed buckets and normal advancing OT state.

Use `scripts/compare_rr22_mixed.py --offline-initialization --output <fresh>`
and `scripts/analyze_offline_d0.py` to reproduce the controlled test. Both
initial sizes use the same deletion and insertion bucket ID sets, not just
equal bucket counts. These are single-round target measurements with real
inverse updates restoring the logical baseline between repetitions.

Add `--sizes 4096 65536` for the larger controlled pair. Both sizes reserve
the same m from Nmax=max(520,larger size), delta=100 and expansion 8; the
larger set adds owner-disjoint elements so both groups have the same O0.
Update element lists and complete per-phase bucket ID sets are identical.
Each group builds its initial cache once and continues using current cache
versions throughout the session. Cross-process-restart state persistence
is not implemented; experiment logs never export private keys or OT tapes.

Update totals are configurable. The current recommended small-update
profile compares cached updates with full RR22 reruns:

```powershell
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/compare_rr22_mixed.py --offline-initialization --sizes 4096 65536 --update-sizes 4 8 16 32 64 --repetitions 3 --rr22-update-baseline --timeout 1800 --output /results/small-updates-NEW
```

`u` is the **total per party**, with `u/2` deletions and `u/2` insertions.
Thus u=1,024 means 512 deletions and 512 insertions per party. Totals must
be distinct positive multiples of four, and `u/2` must fit the smaller
initial set. Every target remains one update round, followed by a separately
recorded inverse update restoring the baseline. Each new experiment process
builds its own initial state once; state is reused within that session.
Different experiment runs use fresh keys/hash seeds, so appended samples
must be identified as separate runs rather than presented as one session.

`parallel_initial_buckets=True` moves each initial bucket's polynomial
construction and its fresh Paillier encryption into an owner-local worker
job. It is opt-in; the previous initialization path remains the default.
`scripts/initial_parallel_scale.py` measures full real RR22/cache readiness
at N=4096 and 65536 with 16 workers per owner (32 sharing this host).
Batch size is twice the worker count, so all configured workers can receive
bucket jobs while memory and network frames remain bounded. All initial
buckets are still created/exchanged; this is not sparse-cache sampling.
Analyze using `scripts/analyze_initial_parallel.py`.

These are T(N,16) measurements, not single-process calibrations. The ideal
T(2^20,16) approximately T(2^16,1) requires sixteen effective exclusive
cores and ignores communication/coordination overhead; it cannot use a
T(2^16,16) value on the right-hand side.

`Dockerfile.rr22` builds the author's standard semi-honest RR22/Baxos PSI
using pinned vendored source archives and the recorded libOTe compatibility
patch. See `native/rr22/README.md` for exact sources, parameters and commands.
The native receiver computes O0 from its own input; no oracle intersection
is supplied. Both owners then build and exchange every encrypted bucket
and execute the existing PUPSI updates. The RR22 backend launches no cloud.

Run `scripts/compare_rr22_mixed.py` for small N=128/264, delta=100, m=41.
The default per-party mixed budgets 4/8/16/32/64 mean equal deletion and
insertion halves. Historical 16/64/256 runs require those explicit totals.
The two sizes have identical deletion, insertion and union bucket ID sets,
and identical intersection histories. Three within-session repetitions
restore the original sets through actual inverse updates after each target
round. Restoration costs are retained separately. Full cloud d=0 baselines
are measured in the same runtime/network for initialization comparison.

RR22 uses statistical parameter 40; PUPSI's internal masking budget remains
128, with an explicit legacy Paillier-1024 performance profile. The combined
system is not a 128-bit statistical/computational security claim. This is
an executable modular prototype, not a composition security proof. Core
native PSI, wrapper overhead, complete cache readiness and update timing
are reported separately. RR22 and cache preparation currently run sequentially.

### Cloud-first small batch screening

For a tighter control of initial-size effects, use
`scripts/compare_same_buckets.py`. Both groups have m=41, delta=100,
Nmax=520, the same public hash and identical update values. Initial sets
have 128 versus 264 elements per owner, but both initial intersections have
64 elements. Each group really obtains O0 from the cloud, then performs
three repetitions of insertion u=16/64/256 and deletion u=16/64. Every target
round is followed by a real inverse update restoring the exact baseline;
restoration costs are recorded separately. Cache randomness and OT counters
continue normally. No state cloning or correlation reuse is used.

Every target starts from the same baseline sets within its group. A group
uses one independent key/session instance, so repetitions are within-session
measurements, not independent-key trials. u=256 deletion is invalid for the
128-element baseline and is omitted. Input histories are fixed before the
shared public hash, and the analyzer verifies identical full affected-bucket
ID sets across groups, not just their cardinality. Both groups retain every
encrypted cache bucket and execute real matching and OT.

Run the same Docker command below with `scripts/compare_same_buckets.py`
and a fresh results directory. Analyze with
`scripts/analyze_same_buckets.py --suite <directory> --output <analysis>`.

`scripts/compare_batch_updates.py` runs real cloud-assisted O0 for both
N0=32 and 1024, then four consecutive insertion rounds of 16, 64, 256 and
1024 elements **per party**. It never substitutes a preset initial intersection.
Each sequence uses fixed delta=100, Nmax=N0+1360, and an explicitly declared
`bucket_expansion=8`, giving m=111 and 190. This is a capacity-parameter
variant; the manuscript default expansion remains 4. All integer-mask,
encoding and bucket-overflow checks remain active. Input histories are
committed before the public hash; overflow aborts without reseeding.

Cloud bucket jobs can use `cloud_workers` processes (default 1, screening 4).
Each job receives only public parameters and encrypted coefficients, never
an owner's secret key. Cloud computation remains entirely at state 0.
`cloud_compute_elapsed_seconds` is the parallel elapsed phase; convolution
and mask component counters sum individual bucket-job elapsed times and
must not be summed to estimate parallel completion time.

IKNP's 128-column transpose now packs eight rows at a time, preserving the
same bit permutation, correlations and wire messages. This speeds up a
local operation, not a claimed fivefold protocol speedup. Equality still
uses the original four-row garbling; Free-XOR/half-gates and a native OT
backend have not been integrated. Python operations are not constant-time.

```powershell
docker build -t pupsi:batch .
docker run --rm --cap-add NET_ADMIN -e PYTHONPATH=/src --mount "type=bind,source=$($PWD.Path),target=/src" -w /src --entrypoint python pupsi:batch scripts/compare_batch_updates.py --output results/batch-NEW
python scripts/analyze_batch_updates.py --suite results/batch-NEW --output results/batch-NEW-analysis
```

Use a fresh results directory. This is one instance per N0, one observation
per batch size, intended as small screening, not a stable mean or large-N
performance claim. Initialization and complete output export are separated
from update timing. Actual output contents at all states are independently
verified. Network shaping is confined to the disposable container's loopback.

The normal modulus remains 3072 bits. The explicit opt-in
`--paillier-bits 1024 --experimental-legacy-paillier` enables a **legacy
performance experiment**, not 128-bit computational security. The retained
`security_bits=128` configuration field controls statistical masking/error
budgets only. See NIST SP800-57 Part1 Rev5 Table2 for the distinction between
IFC modulus size and security strength; it is not a Paillier certification.

`--preset-initial-state` is a distinct initialized-state benchmark mode:
trusted test setup supplies I0 only to R, instead of executing the cloud PSI
at d=0. Both owners really construct and exchange **every** encrypted cache
bucket, stream batches of eight to bound memory, and execute the real d>=1
protocol. No generation seed/other owner's input is provided to a role.
It is not a full-cloud-initialization reproduction. Full mode remains the
default and is separately regression checked.

Intersection maintenance now uses in-place difference/update operations,
removing full-intersection copies from update timing. Full intersection
sorting for audit output is outside update timing and separately recorded
in `output_materialization_seconds_outside_update`; JSON output/verification
are also outside the timer. Do not claim all output I/O is independent of N.

[`examples/fixed-delta-scale-20261211/`](examples/fixed-delta-scale-20261211/)
contains the scoped report and summary. With delta=255, N=32 used m=1 and
N=262144 used m=4112; every large owner cached 1,052,672 real ciphertexts.
The large valid-state preparation took 434.28 seconds. Incremental insertion
was 0.2033 s/epoch, compared with 0.1444/0.1998 s for the small before/after
controls; deletion was 0.1413 s, versus 0.1106/0.1573 s. Each phase has only
3 epochs, and the large case only one independent instance. These samples
support the locality hypothesis, not exact equality or a Liu2026 speedup.

To reproduce the scale experiment, mount `scripts/fixed_delta_scale.py` into
the protocol image, run it with `--output` pointing to a fresh writable
results directory, and add NET_ADMIN for LAN simulation. The script fixes
delta, uses actual distinct equal-size input sets, prepares the complete
cache and excludes no preselected update observations. Raw large data are
kept in the local delivery archive rather than duplicated in Git.
Analyze a complete run with `scripts/analyze_fixed_delta_scale.py`.

## Worker scheduling revision

Each owner's spawned worker pool can initialize with **its own private key and
its peer's public key once**. Task requests then reference key IDs rather than
serializing private-key objects repeatedly. No initializer receives the other
owner's private key, an input history, sockets or the experiment's dataset
seed. Workers remain inside their owner's existing trust boundary; resident
keys are not OS isolation or secure memory erasure.

The CLI exposes `--resident-keys` (default on), `--encrypt-chunk` (default 8),
`--evaluate-chunk` (default 16), and `--inline-decrypt-limit` (default 1).
At or below the threshold, actual CRT decryption runs in the owner's parent
process rather than taking an IPC round trip. Use `--no-resident-keys
--inline-decrypt-limit 0` to retain the older task dispatch strategy.

Evidence and the archived v5 build context are in
[`examples/worker-screening-20261211/`](examples/worker-screening-20261211/).
Two-owner primitive screening chose 6 workers and encryption chunks of 16,
but full protocol screening found that profile slower for insertion than
4-worker resident execution. **The default remains 4 workers**, with the
6-worker profile available explicitly for workload-specific experiments.
The small full-protocol samples were 0.4158/0.4039/0.4511 s for insertion and
0.7668/0.7302/0.7106 s for mixed updates (old/resident-only/selected profile).
These are one-instance screening observations, not stable speedup claims.

Reproduce from the repository root:

```powershell
docker build -t pupsi:baseline-v5 examples/worker-screening-20261211/baseline-v5
docker build -t pupsi:worker-tuned .
# Reuse the recorded primitive selection for paired protocol checks:
python scripts/run_worker_samples.py --selection examples/worker-screening-20261211/worker-sweep.json --output-name worker-NEW
python scripts/analyze_worker_samples.py --suite results/worker-NEW --output results/worker-NEW-analysis
```

To repeat primitive selection, mount `scripts/worker_sweep.py` into the tuned
image, invoke it with `--output` pointing to a writable results mount, and pass
that new JSON to the protocol runner. Selection runs both owners at once for
49- and 98-coefficient batches; cold pool startup is recorded separately.
For a failed registry mirror use the pinned direct-registry build override
shown in the experiment PowerShell scripts. Full protocol initialization and
any workers first spawned during updates retain their actual startup costs.

## Pipeline and one-use randomizer cache

The CLI enables `--pipeline-updates` by default. R publishes its deletion
refresh once its first-stage preparation is ready while its future insertion
ciphertexts continue in its local worker pool. The insertion snapshot is
installed only after private matching and intersection maintenance, preserving
publication order and the active surviving receiver state.

The optional randomizer cache is **off by default**. Enable it with
`--randomizer-cache-buckets 2 --randomizer-cache-masks 4`. At delta=48 this
stores up to 98 own-key randomization factors and 4 peer-key factors per owner.
These are public capacity settings, not an update-size limit. Cache misses
use fresh ordinary encryption and are explicitly counted. No current or
future batch contents determine refill targets; only capacity and previously
unused inventory do. Factors are key-bound and removed before use, retained
only in volatile owner-local memory, and excluded from serialization/logging.
The non-copyable API is not protection against a malicious process reading
its own memory or a claim of secure erasure.

Timing fields now distinguish:

- `seconds`: full per-update cost, including cold randomizer fill, refill,
  current-batch preparation, online processing and ordinary peer waits.
- `response_seconds`: time after that owner's randomizer refill finishes,
  including its batch-specific preparation and any wait for the peer.
- `online_seconds`: time after that owner's first-stage preparation is ready;
  includes any remaining deferred insertion wait.
- `randomizer_precompute_seconds`: explicitly charged refill time.

The legacy `online_seconds` boundary changes with scheduling: pipeline
execution starts while insertion preparation is still in flight, so that
field can rise even when full time falls. Use full time and response time
for comparisons between modes, rather than comparing the legacy field.
Do not add independently maximized S/R phase columns. A lower response time
with the cache does not imply less total computation; unused ending stock is
retained in the accounting. See
[`examples/pipeline-screening-20261211/report.md`](examples/pipeline-screening-20261211/report.md).
The screening uses one instance/configuration, three epochs, with cold costs
included. The v4 baseline is archived as a separate build context.

```powershell
docker build -t pupsi:baseline-v4 examples/pipeline-screening-20261211/baseline-v4
docker build -t pupsi:pipeline .
python scripts/run_pipeline_samples.py --output-name pipeline-NEW
python scripts/analyze_pipeline_samples.py --suite results/pipeline-NEW --output results/pipeline-NEW-analysis
```

For broken local registry mirrors, use the pinned direct-registry base-image
override documented below. Cloud CS remains initial-only at d=0.

## Optimized screening revision (2026-12-11)

The current CLI backend adds own-key CRT Paillier encryption, CRT decryption,
exact GMP product-tree polynomial construction, windowed ciphertext
multi-exponentiation, and reversible compact wire encoding (base64 instead of
decimal big integers / hexadecimal bytes). Fresh randomness, public-key-only
operations on peer keys, protocol message order and security parameters are
preserved. The ciphertext objects and arithmetic results are unchanged after
decoding; v3 and v4 wire formats must not be mixed between roles.

Small screening evidence is under
[`examples/optimization-screening-20261211/`](examples/optimization-screening-20261211/).
At fixed delta=63,m=3, full update samples (including preparation) changed
from 1.1513 to 0.5549 s for insertion, 1.0196 to 0.6593 s for deletion, and
2.1919 to 0.8850 s for mixed delete+insert. Online samples are reported
separately in the [screening report](examples/optimization-screening-20261211/report.md).
The separate valid delta=48,m=4 insertion trial averaged 0.4058 s full and
0.0965 s online. That includes a parameter change, not only algorithm changes.
Each configuration has **one independent instance and three update epochs**;
these are descriptive samples, without inferential confidence intervals or a
claim of globally optimal performance. The original paused 8/12 v3 batch is
not relabeled as complete. The optional delta=48,m=4 trial is reported
separately from the same-parameter delta=63,m=3 algorithm comparison.

Reproduce the screening from the repository root (Docker + Python on host):

```powershell
docker build -t pupsi:baseline-v3 examples/optimization-screening-20261211/baseline-v3
docker build -t pupsi:optimized .
python scripts/run_optimization_samples.py --output-name screening-NEW
```

If your registry mirror fails, add the pinned direct-registry `PYTHON_IMAGE`
override used in `scripts/parallel-experiments.ps1`. The archived baseline
contains the exact previous parallel source and tests. The runner pins local
image IDs at launch, runs one instance at a time, and refuses to overwrite
existing output directories.

For descriptive analysis, install `requirements-analysis.txt`, then run:

```powershell
python scripts/analyze_optimization_samples.py --suite results/screening-NEW --microbench examples/optimization-screening-20261211/microbench.json --output results/screening-NEW-analysis
```

The microbench JSON above is the recorded primitive screening, not new
measurements. To rerun it, mount `scripts/optimization_microbench.py` into the
optimized image and execute it with `--output` pointing to a results mount.

## Parallel updates (d >= 1)

The current experiment CLI defaults to `--workers 4 --precompute-updates`.
Each owner has its own pool of four arithmetic processes, started with
`spawn`; workers do not own sockets or receive the other owner's input history.
Cloud CS **exits after d=0** and performs no update work.

Before publishing the current batch, each owner prepares fresh padded bucket
polynomials, coefficient ciphertexts, candidate permutations and encrypted
matching masks locally. R can prepare its future insertion polynomial on a
snapshot excluding its deletions, while retaining the surviving receiver state
until the protocol's matching and intersection merge finish. No future-round
input is used for preparation. Ciphertext exponentiations within an evaluation
are distributed across workers; fresh randomizers are retained for every
Paillier encryption. Publication and OT message order stay sequential where
required by dependencies. No additional preparation barrier is inserted.

`seconds` includes **local preparation and online execution**. The new
`online_seconds` begins at that owner's local readiness, and includes any wait
for peer data. Role records also expose `local_precompute_seconds`. S/R maxima
are taken separately; do not add max(preparation) and max(online) and expect
exact equality to max(full). Worker cumulative RSS peaks are reported by PID,
separately from parent RSS, rather than hidden from memory accounting.

Use `--workers 1 --no-precompute-updates` for a contemporary serial control.
Run the d>=1 comparison, with three independent runs per configuration:

```powershell
./scripts/parallel-experiments.ps1
```

This runs 9 parallel insertion/deletion/mixed instances and 3 fresh serial
insertion controls, 8 updates each, against identical recorded inputs and
public hash seeds. Correctness-only mixed/reinsertion/empty checks are excluded
from timing groups. Historical serial reports remain under
`examples/paper-local-20261210/`; they were published at commit `74d3a88` and
are never overwritten or relabeled as parallel measurements. Check out that
commit in a separate clone to reproduce the original serial code.

To analyze a completed comparison, install `requirements-analysis.txt` and run:

```powershell
python scripts/analyze_parallel_updates.py --suite results/YOUR_RUN --reference examples/paper-local-20261210/raw --output results/YOUR_RUN_ANALYSIS
```

## What runs

Three independent processes execute sender `S`, designated receiver `R`, and
initial-only cloud `CS`. Only R receives the intersection. Each input holder
loads only its own input file; cloud sees encrypted uploads and the receiver
public key. The test harness checks outputs against a separate plaintext
oracle **after the protocol exits**. The oracle is never called by protocol
roles.

The implementation includes:

- Degree-delta monic bucket polynomials, freshly padded from disjoint dummy
  domains; peer caches contain owner-key Paillier ciphertexts.
- Independent cache and cloud-upload encryptions, Paillier encrypted
  convolution, fresh `Enc(q*s)` cloud masks, decryption and root testing at d=0.
- Receiver deletion refresh, combined sender refresh, three private matching
  calls in the manuscript order, and receiver insertion refresh.
- Bounded integer masks and explicit no-wrap/statistical-budget checks.
- Real singleton ssPMT via a Yao equality circuit, 128-column semi-honest IKNP
  chosen-message OT extension and P-256 DH base OT. There is no plaintext
  equality shortcut or ideal/trusted-party OT in the measured path.
- Output-share-controlled encoding delivery; sender is not given membership
  bits or intersection results.
- Explicit overflow/collision failure; no hidden hash retries.

The paper leaves the concrete ssPMT and OT backend unspecified. This version
instantiates the singleton interface with equality circuits, rather than claiming
to implement an optimized general ssPMT construction from a cited paper.
The custom cryptographic code has not been independently audited, is not
constant-time throughout, and supports only the semi-honest research setting.

## Docker quickstart

```sh
docker build -t pupsi:reference .
docker run --rm --entrypoint python pupsi:reference -m unittest discover -s tests -v
docker run --rm -v "${PWD}/results:/app/results" pupsi:reference --scenario all
```

PowerShell uses the same commands above. Run them from the repository root.
`results/mixed-1` and `results/empty-1` include configuration, role logs,
per-role timing/byte records and `summary.json`. Output directories must be
new: a run refuses to overwrite evidence. Use `--output results/run2` to rerun.

For example:

```sh
docker run --rm -v "${PWD}/results:/app/results" pupsi:reference --output results/repeat --repeat 3
docker run --rm --cap-add NET_ADMIN -v "${PWD}/results:/app/results" pupsi:reference --output results/lan --network LAN
docker run --rm --cap-add NET_ADMIN -v "${PWD}/results:/app/results" pupsi:reference --output results/wan --network WAN200
```

`loopback` is the default and has **no simulated LAN latency/bandwidth**.
LAN uses tc netem with 0.1 ms per-direction delay and 1 Gbit/s; WAN200 uses
40 ms per-direction delay and 200 Mbit/s. Shaping applies to loopback inside
this isolated container, including role coordination and initial cloud traffic.
`NET_ADMIN` is required only for shaped networks. Network configuration failure
aborts; it is not silently ignored. Do not use `--network host` for these runs.

If a locally configured Docker Hub mirror fails, use Docker's official registry
explicitly with the configurable base-image argument:

```sh
docker build --build-arg PYTHON_IMAGE=registry-1.docker.io/library/python:3.12.12-slim-bookworm -t pupsi:reference .
```

## Workloads and parameters

`mixed` checks nonempty different initial sets, matching and nonmatching
updates, simultaneous sender/receiver deletions, simultaneous insertions,
later reinsertion, and a no-op round. `empty` checks empty initial sets and
empty candidate batches. The default uses Nmax=8, delta=8, m=4 and four or
three update rounds, a 255-bit prime field, a 128-bit target, 3072-bit Paillier
moduli, P-256 base OT and 128-bit garbled labels. Nmax<=delta makes bucket
overflow impossible for these tiny correctness workloads; they are not
large-scale performance experiments.

Generate two different synthetic sets (50% initial overlap) and measure pure
insertion, pure deletion or mixed changes:

```sh
docker run --rm --cap-add NET_ADMIN -v "${PWD}/results:/app/results" pupsi:reference \
  --synthetic-size 8 --update-size 1 --rounds 2 --workload deletion --network LAN --output results/delete-lan
```

Use `--workload insertion` for insertions and `--repeat 3` for repeated runs.
`--dataset-seed` fixes only the synthetic inputs; cryptographic randomness and
public hash seeds remain fresh. Nmax is inferred from the workload, and delta
defaults to `min(Nmax,256)`. Explicit `--nmax`/`--delta` override these values.
At larger scales, inspect the checked bucket-overflow bound and actual initial
Paillier/cloud cost before launching a full matrix.

Supply your own two JSON input files using:

```sh
docker run --rm -v "${PWD}/inputs:/inputs:ro" -v "${PWD}/results:/app/results" pupsi:reference \
  --s-input /inputs/s.json --r-input /inputs/r.json --nmax 128 --delta 128 --output results/custom
```

Each file has this format (the histories must have the same number of rounds):

```json
{"initial": ["alice", "bob"], "updates": [{"minus": ["alice"], "plus": ["carol"]}]}
```

History files are written before sampling the public hash seed. Bucket count
follows `m=floor(4*Nmax/delta)`. Parameter checks cover key sizes, initial and
update mask budgets, no-wrap, encoding collisions, root-test error and the
paper's bucket-overflow bound. Parameters failing these checks are rejected;
do not reduce security just to make a benchmark finish faster.

## Measurement and interpretation

The completed, revised dataset is in
[`examples/paper-local-20261210/`](examples/paper-local-20261210/).
It contains **36 independent runs, 288 measured updates and 324 verified states**
(12 configurations, 3 runs each, 8 updates per run), plus an excluded warmup.
Initial sizes are 8, 16 and 32 per party, with fixed Nmax=48, delta=63, m=3.
This is **local prototype characterization**, not the manuscript's proposed
2^18--2^22 experiments. Older smoke data are development history only.

At N0=32, u=1, LAN, the measured mean full-update time is 3.3273 seconds
for insertion and 3.1452 seconds for deletion; corresponding communication is
0.5222 and 0.3799 decimal MB per update. Three independent run means are the
statistical units; 95% Student-t intervals and all raw samples are included.
No FastUPSI advantage or large-scale scalability is established.

- [Chinese interpretation and limitations](examples/paper-local-20261210/report.txt)
- [Workbook](examples/paper-local-20261210/PUPSI-measurements.xlsx)
- [LaTeX table and methods](examples/paper-local-20261210/paper-results.tex)
- [Raw records and hashes](examples/paper-local-20261210/manifest-sha256.json)

Run a fresh full suite in PowerShell (takes roughly an hour on this laptop):

```powershell
./scripts/paper-experiments.ps1
```

Recalculate statistics and figures from the committed raw dataset using Docker:

```powershell
New-Item -ItemType Directory -Force results
docker build -f Dockerfile.analysis -t pupsi:analysis .
docker run --rm --mount "type=bind,source=$($PWD.Path)/examples/paper-local-20261210/raw,target=/data,readonly" --mount "type=bind,source=$($PWD.Path)/results,target=/output" pupsi:analysis --suite /data --output /output/reanalysis
```

If a local registry mirror fails, use the direct-registry base-image override
in `scripts/paper-experiments.ps1`. The separate FastUPSI exploratory batch
failed its two-party exit check during one deletion run; partial logs and
failure evidence are preserved under `baseline-context/`, without a complete
comparison table or speedup claim.

- State 0 timing includes key generation, base-OT setup, encrypted caches,
  cloud coefficient masking/convolution, and intersection recovery. Inputs
  are already in memory; TCP listeners/connections and public role handshake
  are established before the timer.
- Update timing includes fresh bucket polynomials, all encryptions, private
  matching, garbled circuits, OT extension, transmission and output recovery.
  Reusable base OT is set up at state 0; each extension has a fresh session
  domain. End-of-phase synchronization is included.
- A round's reported time is the maximum S/R elapsed time. Communication is
  the sum of actual bytes sent by all roles, once per transmission. JSON,
  decimal big integers, hexadecimal byte encoding and length headers are
  included. MB means **10^6 bytes**, unlike FastUPSI's 1024^2 log convention.
- `process_peak_rss_mb` is a cumulative Linux process high-water mark,
  not a phase-local memory measurement.
- The Python backend, serialization and equality circuits have significant
  overhead. Do not attribute their timing to an optimized implementation,
  compare different workloads, or claim to outperform FastUPSI from tiny tests.

## Leakage and deployment boundary

The implementation follows the manuscript's asymmetric metadata:

- R learns sender deletion/insertion batch sizes and the union of affected
  sender bucket indices.
- S learns receiver insertion batch size and separate receiver deletion and
  insertion bucket-index sets; no separate receiver deletion count is sent.
- CS participates only at d=0. Both owners know public parameters/keys.
- Only R receives the intersection and its history.

Padding/encryption do not hide the explicitly transmitted refreshed indices.
The manuscript assumes fixed input histories, semi-honest static single-party
corruption, no collusion and authenticated channels. Local experiments use
loopback TCP; TLS/authentication and remote-network deployment are not provided.
Timing/OS side channels and malicious security are outside this backend.

## Source map

| File | Manuscript component |
|---|---|
| `pupsi/crypto.py` | bucket polynomials, Paillier, field encoding, parameter inequalities |
| `pupsi/private.py` | singleton ssPMT and selective-delivery OT |
| `pupsi/role.py` | initial cloud phase, Refresh, Match, update merge |
| `pupsi/channel.py` | counted transport |
| `pupsi/experiment.py` | workload generation, independent role processes, correctness oracle, reports |
| `tests/` | polynomial semantics, real OT and shared-equality checks |

Primitive references: [Chou–Orlandi OT](https://eprint.iacr.org/2015/267),
[IKNP](https://doi.org/10.1007/978-3-540-45146-4_9), and standard Yao
point-and-permute garbling (SHAKE256 domain-separated dual-label pads).
Security of the complete implementation is not established by passing tests.

## Publication

The original manuscript PDF/LaTeX is deliberately not bundled in this code
repository. Code and synthetic test histories contain no production datasets
or credentials. No license is assigned on the author's behalf; select a code
license before inviting downstream reuse. Measured experiment files are
retained locally; curated verified summaries are included under `examples/`.
