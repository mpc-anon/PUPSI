# PUPSI: local polynomial refreshes

Research reference implementation for **Updatable Private Set Intersection via
Local Polynomial Refreshes**, based on the user-supplied
`PUPSI_Masked_Reviewed_Final/main.tex` manuscript. This implements the version
with **both initial cloud coefficient masks and update matching masks**.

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
