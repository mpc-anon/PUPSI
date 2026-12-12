# Reproduce current experiments

Read [the experiment plan](EXPERIMENT_PLAN.md) for stage definitions,
per-party update budgets, correctness scope and statistical limitations.
The repository offers two different configurations; do not mix their timings.

## Build once and run tests

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
docker run --rm -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 pupsi:rr22 -m unittest discover -s tests -v
New-Item -ItemType Directory -Force results | Out-Null
```

Commands run from the repository root in PowerShell. Output directories must
be new. The default image entrypoint is python3 and its source is at /app.
NET_ADMIN configures only the isolated container's loopback LAN profile:
0.2 ms target RTT and 1 Gbit/s. Shaping failure aborts the run.

## Start with readable inputs and outputs

After building the image, run the small loopback correctness example:

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_demo.py --output /results/demo-NEW
```

It needs no NET_ADMIN and executes real RR22, complete encrypted caches and
four updates in one partition. Read `inputs.json`, `result.json` and
`inputs-outputs.md` in the chosen output directory. The [published example](../examples/single-partition-demo/README.md)
includes raw records and genuine screenshots. Use a new directory each run.

## Latest measured LAN/WAN profile: one arithmetic process per owner

Start with `--sizes 4096` for a small functional/performance sample. To repeat
the recorded local sizes used in the sixteen-way projection:

```powershell
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_model.py --network LAN --initial-cache-batch 256 --sizes 16384 65536 --output /results/partition-NEW
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_single_partition.py --suite /results/partition-NEW --output /results/partition-NEW/analysis
```

Repeat with `--network WAN200` and fresh output/analysis directories. WAN200
uses 80 ms target RTT and 200 Mbit/s. Once both suites pass their analyzers:

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_network_profiles.py --suites /results/partition-LAN /results/partition-WAN200 --output /results/network-report
```

Replace the example paths with the actual completed suite directories.
Initial cached ciphertexts are transferred in public batches of 256 buckets,
independent of arithmetic worker count, to amortize network round trips.
Every ciphertext and final partial batch is retained.

This is a real local RR22/caches/update run, with no cloud and no preset O0.
The two owners execute concurrently, each with one arithmetic process and
one native RR22 thread. The full initial cache is encrypted once and reused
within the session. Preparation, online d=0 and updates are separate.
Single-process preparation at N=65,536 takes minutes on the recorded host.

Each local case is measured three times: idle, one insertion, one deletion,
one deletion plus one insertion, and two deletions plus two insertions.
Every target is followed by a real inverse. These are within-session samples,
not independent-key runs. All outputs are checked against a harness oracle.

The analyzer writes separate measured and idealized projected JSON records.
A global N=2^18/2^20 maps to local N=2^14/2^16. It does not physically execute
sixteen partitions, transmit sixteen cache copies or establish composition.
Local N=2^18, needed for a 2^22 global projection, is not yet measured.
RR22 uses SSP44; Paillier1024 is the declared legacy profile.

## Actual cached updates versus full RR22 reruns

This separate comparison uses sixteen arithmetic workers per owner, a fixed
m=5,242 across N=4,096/65,536 and exactly matching update bucket identities.
It is not the single-process partition model above. Default update totals
stop at 64 per party, split equally into deletion and insertion halves.

```powershell
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/compare_rr22_mixed.py --offline-initialization --sizes 4096 65536 --update-sizes 4 8 16 32 64 --repetitions 3 --rr22-update-baseline --timeout 1800 --output /results/rr22-NEW
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_offline_d0.py --suite /results/rr22-NEW --output /results/rr22-NEW/analysis
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_rr22_reruns.py --suite /results/rr22-NEW --analysis /results/rr22-NEW/analysis
```

Every RR22 rerun receives the exact post-update sets. Its native core timing
excludes file I/O, startup and connection setup; wrapper timings are retained.
PUPSI times its complete update using resident state. Both include protocol
communication. RR22 has four threads per owner and SSP40 in this comparison,
so this is not equal CPU allocation or a pure-computation comparison.

Recorded PUPSI traffic is lower only at N=65,536 for u=4/8. Recorded PUPSI
elapsed time is higher in every cell. The [comparison report](../examples/small-updates-vs-rr22-20261211/rr22-comparison.md)
retains these findings; partition estimates do not replace that evidence.

## Historical worker-pool checks

The current main example uses one partition and one arithmetic process per
owner. Actual sixteen-worker initialization/verification studies and their
runners remain available through the [history index](HISTORY.md). They are
separate from the current ideal sixteen-partition performance model.
