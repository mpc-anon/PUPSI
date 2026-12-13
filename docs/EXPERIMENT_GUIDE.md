# Run and analyze experiments

For next-batch-known local precomputation and separate online-update timing,
see the [prepared-update experiment](PREPARED_UPDATES.md). The older suites below
retain their original full-round accounting.

For full-input RR22 with only queried bucket caches materialized, use the
[active-cache experiment](ACTIVE_PARTITION_EXPERIMENT.md). It avoids inactive
polynomial/encryption work and reports the reduced-cache scope explicitly.

First complete [setup](SETUP.md), including the image build and creation of
`results`. Run these **PowerShell** blocks from the repository root. The
[configuration reference](CONFIGURATION.md) explains supported flags and fixed
settings; the [data guide](RESULTS.md) explains output files and units.

## 1. Readable correctness example

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_demo.py --output /results/demo-002
Get-Content results/demo-002/inputs-outputs.md
```

This is loopback, one real partition and one arithmetic process per owner.
It runs real RR22, complete cache exchange and four updates. No NET_ADMIN
is needed. Every result is compared element by element after execution.
Use a fresh output name. The [published example](../examples/single-partition-demo/README.md)
contains input histories, actual outputs, raw records and screenshot provenance.

## 2. Optional smaller LAN sample

Before the full recorded-size suite, a local N=4,096 sample is:

```powershell
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_model.py --network LAN --initial-cache-batch 256 --sizes 4096 --output /results/quick-LAN-001
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_single_partition.py --suite /results/quick-LAN-001 --output /results/quick-LAN-001/analysis
```

The analyzer expects distinct touched buckets for the controlled workload.
A detected collision is not a reason to silently retry random seeds; see
[configuration constraints](CONFIGURATION.md). Use the tiny demo above for
deliberately overlapping-bucket functional checks.

## 3. Full LAN/WAN200 suite, then merged report

The complete block below uses consistent directory names automatically.
LAN is 0.2 ms target RTT / 1000 Mbit/s; WAN200 is 80 ms / 200 Mbit/s.
They execute sequentially to avoid cross-suite CPU contention.

```powershell
$PupsiRunStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
foreach ($PupsiProfile in @('LAN','WAN200')) {
    $PupsiSuite = 'partition-' + $PupsiProfile + '-' + $PupsiRunStamp
    docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_model.py --network $PupsiProfile --initial-cache-batch 256 --sizes 16384 65536 --output "/results/$PupsiSuite"
    if ($LASTEXITCODE -ne 0) { throw "Protocol failed: $PupsiSuite" }
    docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_single_partition.py --suite "/results/$PupsiSuite" --output "/results/$PupsiSuite/analysis"
    if ($LASTEXITCODE -ne 0) { throw "Analysis failed: $PupsiSuite" }
}
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_network_profiles.py --suites "/results/partition-LAN-$PupsiRunStamp" "/results/partition-WAN200-$PupsiRunStamp" --output "/results/network-report-$PupsiRunStamp"
if ($LASTEXITCODE -ne 0) { throw 'Merged report failed' }
Get-Content "results/network-report-$PupsiRunStamp/report.md"
```

Initial single-process encryption at N=65,536 takes minutes on the recorded
host; the script must finish it before running the updates. A quiet initial
console does not mean RR22/updates were skipped. Preserve the complete output
and inspect role logs if a run fails; do not treat a partial suite as complete.

Every profile independently performs full precomputation, real RR22 O0,
complete encrypted cache exchange and updates. Initial prepared ciphertexts
are transferred in public batches of 256 buckets, independent of arithmetic
worker count. Final partial batches are included. Per owner, RR22 has one
thread/SSP44; arithmetic uses one process. Delta=100, legacy Paillier1024.

Each local case is measured three times: idle, add1, delete1, mixed2, mixed4.
A real inverse follows each target. The analyzer checks input commitments,
source hashes, actual outputs, caches and logical restoration before writing
separate measured and idealized projection arrays. Repetitions are within a
session; cryptographic state is never rolled back. Cross-restart cache-state
persistence is not implemented.

## 4. Additional local 2^18 sample

The [additional large-partition report](../examples/local18-network-20261212/report.md)
measures local N=262,144 per party. This supplies the local reference for an
**ideal** global N=2^22, rather than executing a global 2^22 dataset.
The following complete block keeps this separate from earlier suites: each
profile in a merged report must use the same size list. Initial encryption
is substantially slower and complete-cache exchange transfers about four
times as much data as local N=65,536. Do not substitute a projection for
this actual local run.

```powershell
$PupsiLargeStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
foreach ($PupsiProfile in @('LAN','WAN200')) {
    $PupsiSuite = 'local18-' + $PupsiProfile + '-' + $PupsiLargeStamp
    docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_model.py --network $PupsiProfile --initial-cache-batch 256 --sizes 262144 --output "/results/$PupsiSuite"
    if ($LASTEXITCODE -ne 0) { throw "Protocol failed: $PupsiSuite" }
    docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_single_partition.py --suite "/results/$PupsiSuite" --output "/results/$PupsiSuite/analysis"
    if ($LASTEXITCODE -ne 0) { throw "Analysis failed: $PupsiSuite" }
}
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_network_profiles.py --suites "/results/local18-LAN-$PupsiLargeStamp" "/results/local18-WAN200-$PupsiLargeStamp" --output "/results/local18-report-$PupsiLargeStamp"
if ($LASTEXITCODE -ne 0) { throw 'Merged analysis failed' }
Get-Content "results/local18-report-$PupsiLargeStamp/report.md"
```

## 5. Understand what was measured

Precomputation ends at the post-preparation synchronization. Online d=0
contains RR22 and full-cache exchange. d>=1 includes its current-batch
preparation, fresh encryption, evaluation, decryption, private matching/OT,
communication, synchronization and incremental O maintenance. These stages
stay separate; `precompute_updates=true` does not make current-batch work free.

Only one partition is actually executed in each local run. The assumed
global N=2^18/2^20/2^22 maps to local N=2^14/2^16/2^18. Global update totals 4–64 are
constructed from prescribed allocations of local cases; they are not new
large rounds. The elapsed reference is the maximum local mean; traffic is
summed. Shared-link transfer time and random-update imbalance are not modeled.
This complete-cache suite makes no global 2^22 or real sixteen-instance claim.
The separate [active-cache profile](ACTIVE_PARTITION_EXPERIMENT.md) uses real
full-size RR22 inputs and explicitly omits unqueried caches; it has a different scope.

## 6. Separate cached-update versus full-RR22 comparison

This is an optional **different configuration**, retained for comparison:
fixed m=5,242 at N=4,096/65,536, sixteen arithmetic workers per owner, native
RR22 threads=4 and SSP40. Its scripted network is LAN. It is not the one-process
LAN/WAN profile above. Defaults stop at u=64 per party, split equally into
deletion/insertion halves. This larger comparison can take substantial time.

```powershell
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/compare_rr22_mixed.py --offline-initialization --sizes 4096 65536 --update-sizes 4 8 16 32 64 --repetitions 3 --rr22-update-baseline --timeout 1800 --output /results/rr22-001
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_offline_d0.py --suite /results/rr22-001 --output /results/rr22-001/analysis
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_rr22_reruns.py --suite /results/rr22-001 --analysis /results/rr22-001/analysis
```

Every full RR22 rerun receives the exact post-update sets. Its native core
time excludes process/file/connection setup; wrapper time is retained.
PUPSI times its complete round from resident state. Both include protocol
communication, and CPU allocations differ. The [recorded comparison](../examples/small-updates-vs-rr22-20261211/rr22-comparison.md)
shows lower PUPSI traffic only at N=65,536,u=4/8 and higher PUPSI elapsed time
in every recorded cell. Projected partition references do not reverse that
actual result.

Older worker-pool studies and source versions are in [history](HISTORY.md).
The current demo, primary data and useful comparisons are listed in the
[example index](../examples/README.md). Keep original configurations together.
