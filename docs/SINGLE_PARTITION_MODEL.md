# One measured partition, sixteen assumed parallel partitions

See [the accounting table and cache-replication boundary](EXPERIMENT_PLAN.md)
for the separate precomputation, online d=0 and update measurements. Copying
a local cache's size sixteen times estimates aggregate communication;
copying cache bytes does not validate a sixteen-partition global execution.

This experiment measures one complete PUPSI instance with **one arithmetic
process per owner and one native RR22 thread**. The two owners run concurrently.
There is no nested sixteen-worker pool. All initial bucket polynomials,
encrypted coefficients, RR22 O0 and cache exchange are actually executed.

The measured initial sizes are 16,384 and 65,536 per party. They map to
assumed global sizes 262,144 and 1,048,576 under sixteen equally sized
partitions. A global size of 4,194,304 needs a further local 262,144
measurement; this suite does not run it by default.

## Latest LAN/WAN measurements

The latest report uses both LAN (0.2 ms target RTT, 1000 Mbit/s) and
WAN200 (80 ms target RTT, 200 Mbit/s), sequentially. Initial prepared-cache
transfer uses batches of 256 buckets; arithmetic remains one process per
owner. This replaces the earlier LAN-only numbers as the primary profile.
See the [latest report](../examples/latest-network-20261212/report.md).

## Reproduce

From the repository directory in PowerShell, build the pinned native image
as described in the README. Use a fresh results directory each run:

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_model.py --network LAN --initial-cache-batch 256 --sizes 16384 65536 --output /results/single-partition-NEW
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_single_partition.py --suite /results/single-partition-NEW --output /results/single-partition-NEW/analysis
```

Repeat the commands with `--network WAN200` and a new output directory.
After analyzing both suites, merge them with `scripts/analyze_network_profiles.py
--suites <LAN-directory> <WAN-directory> --output <report-directory>`.

The container's NET_ADMIN capability is used to shape its own loopback
interface for the LAN profile (0.2 ms target RTT, 1 Gbit/s). Initial local
precomputation can take minutes and is recorded separately from online d=0.
d=0 contains native RR22 and complete encrypted cache exchange. Later rounds
reuse the actual O0 and caches from that session. This is not cross-restart
protocol-state persistence.

Each initial pair has half common and half owner-specific elements.
Updates are committed before the public hash seed is chosen. Each of idle,
one insertion, one deletion, one deletion plus one insertion, and two
deletions plus two insertions is measured three times. Every target round
is followed by a real inverse round. The inverse restores logical inputs,
not keys, fresh encryption randomness or OT counters. Every receiver output
is checked against the independently maintained cleartext intersection;
the sender does not receive that output.

## How the projection works

For global changes per party 4/8/16, respectively 2/4/8 partitions insert
one and the same number delete one; remaining partitions execute idle rounds.
For 32 changes, all sixteen partitions each delete one and insert one.
For 64 changes, all sixteen each delete two and insert two. Thus the
model does not divide an indivisible update into fractional operations.

The ideal elapsed reference is the maximum of the relevant measured local
case means. Communication is the sum of the assumed local instances,
including idle traffic. Multiplication by sixteen is used only when all
sixteen execute the same case. Initial precompute and d=0 references use
their corresponding local elapsed values; initial communication is sixteen
times the local d=0 communication.

These are **idealized projections, not measured global results**. They
assume enough independent cores per owner and prescribed balanced workloads.
Random updates need not balance, particularly when the total is small.
Shared network bandwidth, coordination, cache pressure, core contention,
frequency changes and the maximum of sixteen variable runtimes are not
measured. A shared full-duplex 1 Gbit/s link gives a loose aggregate payload
lower bound of total bidirectional MB / 250 seconds; this is not a runtime
prediction or a substitute for per-direction accounting.

The partitioned variant requires consistent routing, disjoint partition
domains, independent keys and randomness, valid cache states, and correct
intersection recombination. Repeating one input or ciphertext sixteen times
does not implement it. Partition cardinalities must be permitted leakage
or padded; padding costs are not modeled. Its aggregate bucket count is
sixteen times the local bucket count and can differ from a monolithic rule.

Local RR22 SSP44 reserves four union-bound bits for sixteen SSP40 instances.
This is not a general composition proof. Paillier1024 is the explicit
legacy performance profile, not a 128-bit computational-security claim.
The current update backend uses Python garbling and OT; partition projections
do not establish superiority over a measured full-size native RR22 run.

The analyzer verifies committed inputs, source hashes, one-worker settings,
absence of arithmetic worker pools, actual cache counts, every intersection,
and logical baseline restoration before producing separate `measured`,
`initial_projected` and `projected` JSON records.
