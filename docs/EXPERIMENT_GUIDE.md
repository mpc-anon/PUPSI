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
| 4 | 2 | 2 |
| 8 | 4 | 4 |
| 16 | 8 | 8 |
| 64 | 32 | 32 |
| 256 | 128 | 128 |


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

## Reproduce the current small-update comparison

From the repository root in PowerShell:

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/compare_rr22_mixed.py --offline-initialization --sizes 4096 65536 --update-sizes 4 8 16 32 64 --repetitions 3 --rr22-update-baseline --timeout 1800 --output /results/small-updates-NEW
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_offline_d0.py --suite /results/small-updates-NEW --output /results/small-updates-NEW-analysis
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_rr22_reruns.py --suite /results/small-updates-NEW --analysis /results/small-updates-NEW-analysis
```

Use a fresh output directory. Current defaults stop at u=64. Earlier
512/1,024 results are retained only as historical records. Each session
builds its own full cache once. Reuse is within-session; restoring protocol
state across process restarts is not implemented.

## Read the results

- [Current totals 4 through 64 versus full RR22](../examples/small-updates-vs-rr22-20261211/rr22-comparison.md)
- [Previous totals 16, 64 and 256](../examples/offline-4096-65536-20261211/report.md)
- [Historical totals 512 and 1,024](../examples/offline-updates5121024-20261211/report.md)

In the recorded small-update comparison, PUPSI sends fewer bytes than a
full RR22 rerun only for u=4 and u=8 at initial N=65,536. It sends more
bytes at N=4,096 for all tested totals and at N=65,536 for u>=16. Its
elapsed protocol time is higher in every tested cell. These findings apply
to this Python/Paillier/garbling backend and the recorded parameters;
communication savings must not be described as a computation-time win.

Separate runs use fresh keys and public hashes. Their rows must retain
their run identity when combined in a paper table. Precomputation, online
d=0 and target update timings are separate; complete-output export and
oracle checking are outside update timing. Raw logs preserve measured
values even when report prose is translated.

For the direct comparison, RR22 is rerun on each exact post-update set.
Native protocol timing excludes file I/O, connection setup, process startup
and output-file writing; wrapper times are retained separately. Cached
PUPSI timings include its complete target round with resident state.
Both are elapsed protocol times including communication, not CPU-only
measurements. RR22 has four native threads per party; PUPSI has sixteen
arithmetic workers and serial Python stages. The comparison therefore
describes these implementations/configurations, not equal CPU allocation
or a general theoretical superiority result.

Paillier-1024 is a legacy performance profile, RR22 uses SSP40, and the
internal PUPSI masking budget is 128. The combined system is not a 128-bit
computational/statistical security claim. These are reference-backend
experiments, not a security audit, a constant-time proof, a large-N
extrapolation or a claim to outperform Liu2026.
