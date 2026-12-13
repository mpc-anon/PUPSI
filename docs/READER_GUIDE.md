# Read, configure and reproduce PUPSI

For current manuscript figures, parameters and evidence boundaries, see the
[paper/artifact map](PAPER_ARTIFACT_MAP.md).

Follow the tiny input/output example first, then choose a performance profile.
Commands here are **Windows PowerShell**, run from the repository root after
building the image in [setup](SETUP.md). The tested route is Linux x86-64 Docker
with WSL 2. Python/C++ dependencies run inside the image.

## 1. Understand an input and its output

Open the [five-state example](../examples/single-partition-demo/inputs-outputs.md).
Initially S={a,b,c,d} and R={c,d,e,f}; only R obtains {c,d}. The first update
changes the intersection to {g}. Later rounds cover cross-party matching,
reinsertion and a no-op. The [example README](../examples/single-partition-demo/README.md)
links complete input/output JSON, actual logs and genuine screenshots.
Screenshot timings belong to the captured small run, not the large-set table.

## 2. Configure and build

Follow [setup steps 1–3](SETUP.md): Git, Docker Desktop's WSL 2 Linux backend,
a reachable Docker Server, then build `Dockerfile.rr22` as `pupsi:rr22`.
No separate Windows cryptographic-library installation is needed. Use the
repository's pinned dependencies and rebuild after code changes.

The recorded host was an i5-1340P with 16 logical CPUs and about 7.62 GiB
available to Docker. These are measured resources, not minimum requirements.
First builds need downloads/native compilation; large experiments retain large
local input files and take longer. Start with the tiny example.

## 3. Run the tiny example and inspect its files

```powershell
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_demo.py --output /results/reader-demo-001
if ($LASTEXITCODE -ne 0) { throw 'Demo failed; inspect its protocol logs' }
Get-Content results/reader-demo-001/inputs-outputs.md
```

Use a fresh output name each time. Expected intersections are `{c,d}`, `{g}`,
`{b,e,g}`, `{b,c,e}`, `{b,c,e}`. Every row must show PASS. The final marker is:

```text
PASS: all 5 element-level intersections match; only R gets output.
```

| File below `results/reader-demo-001/` | Meaning |
|---|---|
| `inputs.json` | Readable initial sets and all minus/plus batches |
| `inputs-outputs.md` | Both current sets and actual R intersection for each round |
| `result.json` | Expected versus actual outputs and correctness flags |
| `label-map.json` | Readable labels mapped to canonical 128-bit protocol IDs |
| `protocol/S.log`, `protocol/R.log` | Actual role execution logs |
| `protocol/*-metrics.json` | Per-role timing, bytes and receiver output |

New demo runs use `protocol/`; the selected published demo preserves its original
role records under `examples/single-partition-demo/raw/`. Mounted results survive
`--rm`. The tiny loopback example needs no NET_ADMIN capability.

## 4. Read code in execution order

| Read next | Question it answers |
|---|---|
| [Visual guide](VISUAL_GUIDE.md) | How do initialization, caches, updates and verification fit together? |
| [single_partition_demo.py](../scripts/single_partition_demo.py) | How are readable inputs supplied and outputs displayed? |
| [experiment.py](../pupsi/experiment.py) | How are roles launched and outputs independently checked? |
| [Owner.run in role.py](../pupsi/role.py) | In which order do the parties prepare, exchange, match and update? |
| [rr22.py](../pupsi/rr22.py) | How is genuine initial O0 computed? |
| [crypto.py](../pupsi/crypto.py) | How do encoding, buckets, padded polynomials and Paillier work? |
| [private.py](../pupsi/private.py), [channel.py](../pupsi/channel.py) | How do matching/OT, messages and byte counters work? |

Use the [full code map](CODE_GUIDE.md) for scheduling, native C++, tests and
analysis tools. The cleartext verification oracle stays in the harness; it
never supplies O0 or private-matching answers to live protocol roles.

## 5. Choose a performance profile

| Goal | Instructions | Scope |
|---|---|---|
| Study online updates versus real initial size | [Active-cache guide](ACTIVE_PARTITION_EXPERIMENT.md) | Full-set RR22; only queried caches prepared; local preparation outside online timing |
| Measure with complete real caches | [Prepared-update guide](PREPARED_UPDATES.md) | Complete cache construction/exchange; local/online/full updates separately measured |
| Reproduce earlier full-round/network studies | [Experiment guide](EXPERIMENT_GUIDE.md) | Their original configuration and accounting |
| Read recorded performance without rerunning | [Online pilot](../examples/active-cache-20261213/comparison.md), [catalog](../examples/catalog.json) | Saved measurements, not a fresh execution |

For the active method, first try smaller inputs rather than its large defaults:

```powershell
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" --mount "type=bind,source=$($PWD.Path)/examples,target=/examples,readonly" pupsi:rr22 scripts/active_cache_benchmark.py --seed-file /examples/prepared-updates-20261212/selection.json --sizes 4096 8192 --networks LAN --repetitions 1 --output /results/reader-active-001
if ($LASTEXITCODE -ne 0) { throw 'Active-cache run failed; inspect its role logs' }
Get-Content results/reader-active-001/report.md
Get-Content results/reader-active-001/complete.json
```

Completion requires `complete.json` with `passed: true`. This is real RR22 and
updates at the smaller stated sizes, not a recreation of the large table or a
timing projection. The [active-cache guide](ACTIVE_PARTITION_EXPERIMENT.md)
provides the raw audit and recorded N=2^18/20/22 LAN/WAN commands.

## 6. Interpret configuration and evidence

- N and u are per party. u counts deletions plus insertions; mixed u=16 means
  eight deletions and eight insertions per party. Parties run concurrently.
- The active profile fixes delta=100, one arithmetic process per owner, native
  RR22 threads=1/SSP44 and legacy Paillier1024. See [configuration](CONFIGURATION.md)
  before changing CLI or fixed parameters; historical profiles differ.
- Separate initial preparation, d=0 RR22/cache transfer, current-update local
  preparation, readiness and online interaction. Sending precomputed
  coefficients still costs online bytes. See [stage boundaries](PREPARED_UPDATES.md).
- Tiny input/output records are published in full. Large active-cache outputs
  retain complete-intersection size/SHA256 instead of huge element lists.
  Full raw initial inputs stay local; GitHub keeps the generator, seed,
  selection and file hashes. See [data availability](RESULTS.md).
- The large online pilot has one sample per cell. It establishes neither exact
  N-independence nor full-cache memory/sixteen-process performance. Functional
  checks are not a privacy proof.

## 7. Verify your run and the published artifacts

```powershell
docker run --rm --cap-add NET_ADMIN -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 -e PUPSI_BENCHMARK_NETWORK_TEST=1 pupsi:rr22 -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Regression tests failed' }
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/repo,readonly" pupsi:rr22 scripts/check_repository.py --root /repo
if ($LASTEXITCODE -ne 0) { throw 'Published evidence check failed' }
```

Tests exercise protocol behavior, including native RR22 and network phase
changes. The artifact checker checks selected data, source archives and links;
it does not execute large experiments or reread omitted raw inputs. For an exact
recorded Python source version use [source-archive rebuilding](RECORDED_SOURCE.md).

For errors, start with [setup troubleshooting](SETUP.md#troubleshooting).
Keep source commit, CLI, configuration, logs and actual environment with new
results. Preserve old/failed runs separately; do not fill missing rows with estimates.
