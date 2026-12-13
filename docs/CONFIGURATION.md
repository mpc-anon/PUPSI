# Configuration reference

Start with the [reader guide](READER_GUIDE.md) to choose an experiment.
Entry points expose different options; flags from one runner do not configure
another. Get exact help from the built image:

```powershell
docker run --rm pupsi:rr22 scripts/single_partition_demo.py --help
docker run --rm pupsi:rr22 scripts/single_partition_model.py --help
docker run --rm pupsi:rr22 scripts/active_cache_benchmark.py --help
docker run --rm pupsi:rr22 scripts/update_scale_benchmark.py --help
docker run --rm pupsi:rr22 scripts/compare_rr22_mixed.py --help
```

## Full-input RR22 with queried caches only

`scripts/active_cache_benchmark.py` exposes:

| Option | Default | Meaning |
|---|---|---|
| `--output` | Required | New result directory; existing evidence is not overwritten |
| `--sizes` | `262144 1048576 4194304` | Real initial elements per party; start smaller as in the reader guide |
| `--networks` | `LAN WAN200` | Public network phases in one live session per size |
| `--repetitions` | `1` | Within-session target/inverse repetitions; one is a pilot |
| `--seed-file` | `examples/prepared-updates-20261212/selection.json` | Saved public seed; mount examples and pass its container path |
| `--rr22-binary` | `/opt/rr22-visa-build/pupsi_rr22` | Native backend supplied by Dockerfile.rr22 |

Fixed by this profile: u=16/32/64, insertion/deletion/mixed, delta=100,
Nmax=N+64, m=floor(8*Nmax/100), workers=1 per owner, native RR22 threads=1/SSP44,
legacy Paillier1024, local initial/current-update preparation before the
respective online boundaries. Update type, touched counts and cross-party
overlap are controlled across N. See [active-cache accounting](ACTIVE_PARTITION_EXPERIMENT.md).

`benchmark_active_buckets` publicly declares future query coverage, an additional
benchmark disclosure. `benchmark_compact_outputs` records complete-intersection
size/SHA256 outside timers. Other runners retain their own complete-cache/output
defaults. The active runner reports actual bytes without inventing traffic for
unexecuted background work.

## Readable correctness demo

`scripts/single_partition_demo.py` accepts only `--output <new-directory>`.
It intentionally fixes one partition, one arithmetic process per party,
m=1, delta=100, native RR22 and the published four-round input history.
Its loopback network is unshaped. It is not a configurable performance grid.
The input fixture is `scenarios('mixed')` in `pupsi/experiment.py`; the demo
maps its letters to canonical hashed IDs and writes the readable input file.
Changing that fixture creates a different case and requires a fresh run.

## Single-partition LAN/WAN measurements

`scripts/single_partition_model.py` exposes:

| Option | Default | Meaning |
|---|---|---|
| `--output` | Required | Fresh suite directory inside the mounted results path |
| `--sizes` | `16384 65536` | Initial elements per party in the actually measured local partition |
| `--network` | `LAN` | One of LAN, WAN200, WAN50, WAN5 |
| `--initial-cache-batch` | `256` | Prepared cache buckets per transfer batch; integer 1–1024 |

Use even sizes such as 4096 or the recorded larger values for this controlled
performance suite. Its four-element case needs at least four buckets under
m=floor(8*(N+1)/100), and its analyzer requires each changed element to occupy
a distinct touched bucket. Very small sizes cannot support that comparison;
other sizes can still experience collisions. Use the dedicated m=1 demo for intentionally
colliding-bucket correctness checks. A collision is not silently repaired by
searching for another seed; preserve the recorded workload/result.

The following are fixed by this runner's `config` dictionary, not CLI flags:

| Parameter | Current value | Role |
|---|---|---|
| `workers` | 1 per party | Arithmetic processes; the two owners execute concurrently |
| `rr22_threads` / `rr22_ssp` | 1 / 44 | Native initial PSI threads and statistical parameter |
| `delta` | 100 | Degree of every padded bucket polynomial: 101 coefficients |
| `bucket_expansion` | 8 | m=floor(8*Nmax/100) in these measured sizes |
| `nmax` | local initial N+1 | Allows the one-insertion local case without changing m |
| `paillier_bits` | 1024, explicit legacy opt-in | Measured performance profile, not 128-bit computational security |
| `security_bits` | 128 | Internal statistical masking target; not the modulus strength |
| `initial_cache_offline` | true | Local initial cache preparation before online d=0 |
| `precompute_updates` | true | Prepare the current update locally; its time is still charged to that update |
| `pipeline_updates` | true | Overlap allowed preparation while preserving message dependencies |
| `randomizer_cache_buckets` | 0 | Optional one-use randomizer cache is disabled in these measurements |

Changing a fixed value means editing the runner and rebuilding the image,
then measuring again. Do not present an old report as a result of the new
configuration. The current analyzer also enforces workers=1, RR22 threads=1
and SSP44; changing these requires a deliberately revised analysis/scope,
not bypassing a failed check. For cryptographic/size changes, all parameter
and capacity checks must still pass. The generic `python -m pupsi.experiment` CLI has other
options and selects the original cloud path by default; those options are
not automatically available to the RR22 runners above.

## Network profiles

| Profile | Target RTT | Configured rate |
|---|---:|---:|
| LAN | 0.2 ms | 1000 Mbit/s |
| WAN200 | 80 ms | 200 Mbit/s |
| WAN50 | 80 ms | 50 Mbit/s |
| WAN5 | 80 ms | 5 Mbit/s |

These are the `PROFILES` constants in `pupsi/network.py`. The runner applies
tc netem to its container-local loopback queue and records actual probes.
Configured link rate and the short probe's effective payload rate are
different quantities. The published latest dataset contains LAN and WAN200;
WAN50/WAN5 are supported settings, not extra measured rows in that dataset.
Shaped runs require `--cap-add NET_ADMIN`; use isolated container networking.

## Update units and ideal sixteen-partition estimates

N and u are per party. u counts deletions plus insertions. For the published
mixed global workload, the two halves are equal. Both-party changes total 2u.
Local cases are fixed: idle, add1, delete1, mixed2, mixed4. Each has three
within-session repetitions and an actual inverse round restoring logical
inputs, without restoring randomness or OT counters.

For global u=16, eight assumed partitions each insert one and eight each
delete one; u=32 uses mixed2 in all sixteen; u=64 uses mixed4. u=4/8 leaves
other partitions executing idle rounds. These global values are constructed
by `ALLOCATIONS` in `analyze_single_partition.py`; they are not extra updates
actually executed by the local measurement runner. Time is the maximum
relevant local case mean; bytes are summed. No further division by 16 or 2.

## Separate direct comparison with full RR22

`compare_rr22_mixed.py` accepts `--sizes <small> <large>`, `--update-sizes`,
`--repetitions`, `--timeout`, `--offline-initialization`,
`--rr22-update-baseline`, and required `--output`.
Use update totals 4,8,16,32,64 for the current study. They must be distinct
positive multiples of four and u/2 must not exceed the smaller initial size.
The smaller size must be even and at least 128, and less than the larger.

`--offline-initialization` selects the separate sixteen-arithmetic-worker
profile with delta=100, fixed m across the two sizes, RR22 threads=4 and SSP40.
It is not the one-process partition model. Without this flag, the runner
also schedules a cloud initialization comparison. The [experiment guide](EXPERIMENT_GUIDE.md)
uses explicit commands so readers do not accidentally select that mode.
