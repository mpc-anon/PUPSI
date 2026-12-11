# Experiment guide

## Protocol stages

```mermaid
flowchart LR
    A[Precompute local padded polynomials and encrypted coefficients] --> B[d=0: native RR22 computes O0 for R]
    B --> C[Exchange all prepared encrypted bucket vectors]
    C --> D[d>=1: refresh affected buckets and maintain O]
    D --> D
```

Precomputation includes keys and offline base-OT setup; some setup messages
are exchanged, so the full phase is not entirely local. Local polynomial
construction and encryption use 16 processes per party. Both parties share
the same test host, giving 32 arithmetic processes in total.

At d=0, RR22 and the complete cache exchange are measured after preparation.
The receiver obtains O0 from the real native PSI implementation. No oracle
intersection is passed into a role, and no cloud participates. Current
code runs RR22 before cache exchange; it does not claim these steps overlap.

Updates use the current intersection and cached peer bucket vectors. Only
affected buckets are freshly reconstructed/encrypted and replaced. The
arithmetic pool is reused, but Python garbling, OT and protocol messages
are not all parallelized. The whole round must not be divided by sixteen.
Initial polynomial construction is distributed to workers; update-polynomial
construction currently remains in the owner parent process.

## Meaning of the update budget

All totals are **per party**, not a combined total for both parties.

| Total u | Deletions | Insertions |
|---:|---:|---:|
| 16 | 8 | 8 |
| 64 | 32 | 32 |
| 256 | 128 | 128 |
| 512 | 256 | 256 |
| 1,024 | 512 | 512 |

Totals must be distinct positive multiples of four. The smaller initial
set must contain at least u/2 elements for deletion. Invalid workloads are
rejected before any protocol process is launched.

## Controlled comparison

Initial sizes are 4,096 and 65,536 elements per party. Both cases use
delta=100, m=5,242 and Nmax=65,536. The larger sets contain the smaller sets
plus owner-disjoint elements, keeping O0 identical (2,048 elements).

The two sizes receive exactly the same update elements and public hash.
Deletion and insertion bucket ID sets match separately, not merely their
counts or union. Input histories are committed before sampling that hash.
Overflow causes an abort, never a hidden retry or hash reselection.

R refreshes deletion buckets and insertion buckets in separate phases, so
one bucket may be refreshed twice. S refreshes their union. The analyzer
checks both phase sets, actual refresh counts and every intersection output.

Every target is a single update round starting from the original logical
sets. An actual inverse update restores the baseline after each target;
its cost is recorded separately. Keys, OT counters and randomness are not
rolled back. Three repetitions share one key/session per initial size;
these are not three independent-key trials.

## Reproduce the added cases

From the repository root in PowerShell:

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/compare_rr22_mixed.py --offline-initialization --sizes 4096 65536 --update-sizes 512 1024 --repetitions 3 --timeout 1800 --output /results/updates5121024-NEW
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_offline_d0.py --suite /results/updates5121024-NEW --output /results/updates5121024-NEW-analysis
```

Use a fresh output directory. To run all five totals in one session, pass
`--update-sizes 16 64 256 512 1024` and allow a longer timeout. Each session
builds its own full cache once. Reuse is within-session; restoring protocol
state across process restarts is not implemented.

## Read the results

- [Previous totals 16, 64 and 256](../examples/offline-4096-65536-20261211/report.md)
- [Added totals 512 and 1,024](../examples/offline-updates5121024-20261211/report.md)

Separate runs use fresh keys and public hashes. Their rows must retain
their run identity when combined in a paper table. Precomputation, online
d=0 and target update timings are separate; complete-output export and
oracle checking are outside update timing. Raw logs preserve measured
values even when report prose is translated.

Paillier-1024 is a legacy performance profile, RR22 uses SSP40, and the
internal PUPSI masking budget is 128. The combined system is not a 128-bit
computational/statistical security claim. These are reference-backend
experiments, not a security audit, a constant-time proof, a large-N
extrapolation or a claim to outperform Liu2026.
