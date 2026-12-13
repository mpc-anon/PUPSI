# What each block does

For a map before reading source, open the [visual guide](VISUAL_GUIDE.md).

Start with `scripts/single_partition_demo.py`, which is the readable caller,
then follow `pupsi/experiment.py` into the independent protocol roles in
`pupsi/role.py`. Protocol calculations and the test oracle are separate.

## Execution and data flow

This diagram describes the complete-cache profile. The separately labeled
[active-cache experiment](ACTIVE_PARTITION_EXPERIMENT.md) prepares only queried
caches; its initialization/storage scope is smaller.

```mermaid
flowchart TD
    A[Harness: prepare each party's input] --> B[Precompute own buckets, polynomials, encryption and primitive setup]
    B --> C[Online d=0: native RR22 gives O0 only to R]
    C --> D[Exchange complete encrypted bucket caches]
    D --> E[Current update: R deletes, S applies both changes]
    E --> F[Three private matching batches]
    F --> G[R merges intersection and installs insertion refresh]
    G --> E
    G --> H[After execution: harness checks every output and writes reports]
```

Each owner holds its own real elements, plaintext polynomials and secret key.
Its peer stores the corresponding coefficient vectors encrypted under that
owner's public key. A changed bucket is freshly padded and reencrypted;
unchanged buckets retain their valid cached vectors. The current code reuses
this state within one session, not across process restarts.

## Core protocol modules

| File | Responsibility | Functions/classes to start with |
|---|---|---|
| `pupsi/role.py` | Owner state and prescribed protocol order; retained original cloud baseline | `Owner.run`, `initial_buckets`, `prepare_refresh`, `refresh`, `receive_refresh`, `match` |
| `pupsi/crypto.py` | Element encoding, buckets, padded polynomials, Paillier and parameter checks | `encode`, `bucket`, `polynomial`, `SecretKey`, `multi_exponentiate`, `check_parameters` |
| `pupsi/parallel.py` | Owner-local arithmetic scheduling | `LocalWorkers.encrypt`, `decrypt`, `evaluate_and_mask` |
| `pupsi/private.py` | P-256 base OT, IKNP extension, garbled singleton equality | `OT`, `garble_equality`, `evaluate_equality` |
| `pupsi/rr22.py` | Write own canonical IDs, call native RR22, validate returned output | `initial_intersection` |
| `native/rr22/bridge.cpp` | Execute native sender/receiver PSI and record stream bytes/time | `main` |
| `pupsi/channel.py` | Framed message transport, synchronization and application-byte counters | `Channel.send`, `recv`, `barrier` |
| `pupsi/network.py` | Network constants and actual RTT/payload probe | `PROFILES`, `probe` |
| `pupsi/randomizers.py` | Optional key-bound one-use Paillier randomization factors | `RandomizerPool`; disabled in current primary measurements |

`parallel.py` directly computes when workers=1; real worker pools use spawned
processes. Its sole-process evaluation combines the full polynomial in a
joint multi-exponentiation. CRT encryption/decryption and a product tree
with exact packed polynomial multiplication are in `crypto.py`.

## The three stages inside Owner.run

1. **Precomputation:** partition local input into buckets, generate own keys,
   establish public keys/base OT, construct padded polynomials, encrypt every
   initial coefficient. End at the precompute synchronization.
2. **Online d=0:** `rr22.initial_intersection` obtains real O0, then the
   prepared encrypted cache is exchanged in public batches. Only R gets O0.
3. **d>=1:** prepare this round's changes locally; publish R's deletion
   version and S's combined version; run sender-deletion, sender-insertion
   and receiver-insertion matches; R updates the intersection and completes
   its insertion refresh. A future local snapshot is installed only at its
   prescribed point. R can refresh one bucket twice in a round.

In `match`, a candidate holder evaluates the peer's encrypted polynomial,
adds an encrypted random mask and sends the ciphertext for owner decryption.
The private equality/share and OT steps deliver matches only to R. The test
harness's plain set intersection is not used to answer these protocol calls.

## Harness and experiment entry points

| File | Responsibility |
|---|---|
| `pupsi/experiment.py` | Generate fixtures or accept histories, launch roles, check all outputs after exit, record timing/config/source provenance |
| `scripts/single_partition_demo.py` | Tiny readable inputs and four updates; raw records and exact output checks |
| `scripts/single_partition_model.py` | One local arithmetic process per owner; full-cache LAN/WAN suites and inverse rounds |
| `scripts/update_scale_benchmark.py` | Complete-cache u=16/32/64 experiments with separate preparation/online timing |
| `scripts/active_cache_benchmark.py` | Full-input RR22 and controlled updates; prepare only queried caches |
| `scripts/compare_rr22_mixed.py` | Separate fixed-bucket comparison against full RR22 reruns |
| `scripts/rr22_rerun_baseline.py` | Actually rerun native PSI on each exact post-update input pair |
| `scripts/check_repository.py` | Validate the published data catalog, supported compact consistency checks and documentation links |

`scripts/evidence_helpers.py` contains dependency-free data readers, stable
fixture IDs and independent routing checks, extracted from retired runners.

## Analysis and output

| File | Responsibility |
|---|---|
| `scripts/analyze_single_partition.py` | Audit a complete local suite, average target rounds and create explicitly ideal global projections |
| `scripts/analyze_network_profiles.py` | Merge verified LAN/WAN suites while retaining measured/projected sections |
| `scripts/analyze_offline_d0.py` / `analyze_rr22_reruns.py` | Analyze the separate full-RR22 comparison |
| `scripts/compare_single_evaluation.py` / `bench_evaluation_chunks.py` | Earlier optimization comparison and exact arithmetic microbenchmark |
| `scripts/audit_parameters.py` | Independently inspect exact parameter-budget inequalities |
| `scripts/analyze_update_scale.py` | Audit original complete-cache prepared-update raw intersections and timing splits |
| `scripts/inspect_prepared_example.py` | Inspect saved synthetic polynomial/ciphertext examples without executing PSI |
| `pupsi/evidence.py` | Fingerprint complete outputs outside timers for large-input runs |
| `scripts/audit_active_cache.py` | Independently re-read raw full inputs, reconstruct all intersections and export curated active-cache evidence |
| `tests/test_active_cache.py` | Full/reduced-cache result equivalence, missing-cache guards, cross-size workload control and cached-oracle regression |

The global sixteen-partition numbers are produced in analysis. The one-partition
runner does not secretly clone or execute sixteen live instances.

## Repository directories

- `pupsi/`: protocol and harness modules.
- `native/`: native bridge, pinned third-party archives and provenance/licenses.
- `scripts/`: named runnable experiments, analyzers and repository checks.
- `tests/`: polynomial, encryption, worker, OT, cache and update regressions.
- `examples/`: selected published data, logs and screenshot evidence.
- `results/`: ignored local outputs from new runs; not bundled into the image.
- `docs/`: setup, configuration, methods and data interpretation.

`Dockerfile.rr22` is the current native-RR22 image. `Dockerfile` retains the
original cloud reference image. See [configuration](CONFIGURATION.md) before
changing a runner and [the data guide](RESULTS.md) before combining results.
