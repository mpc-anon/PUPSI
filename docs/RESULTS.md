# Recorded results and scope

Reports are immutable observations of their recorded source version. A code
optimization does not retroactively improve an earlier timing. Refer to each
report's plan, configuration, source hashes and logs before combining rows.

| Selected evidence | Status | Use |
|---|---|---|
| [Latest LAN/WAN partitions](../examples/latest-network-20261212/report.md) | Latest code; real LAN/WAN200 local N=16,384/65,536; one arithmetic process per owner | Separate preparation, online d=0 and updates; clearly labeled sixteen-partition projections |
| [Single-process algorithm optimization](../examples/single-eval-optimization-20261212/report.md) | Real local N=4,096 before/after; three samples per case; 62 correct states | Approximately 8–10% lower observed changed-round time in this small sample; not a large-scale measurement |
| [Full RR22 reruns](../examples/small-updates-vs-rr22-20261211/rr22-comparison.md) | Real cached updates versus native reruns on exact post-update sets | Actual implementation comparison; no elapsed-time win in the recorded cells |
| [Sixteen-worker initialization](../examples/initial-parallel16-20261211/report.md) | Real worker pools; N=4,096/65,536 | Distinct from one-process partition extrapolation |
| [Sixteen-worker verification](../examples/release16-20261211/report.md) | Actual worker PID and cache/output checks | Functional verification, not shaped-LAN/global performance |

The selected reports retain their supporting summaries, configuration,
parameter checks and logs as originally published. Full new raw results live
under ignored results directories or external export packages; this curated
repository does not claim those large exports are committed.

## How to label a paper table

Keep three columns/stages distinct: precomputation, online d=0, and each d>=1
update. State N and u per party, delta, bucket count, workers, native RR22
threads/SSP, modulus, repetitions, timing boundary and whether a row is
measured or projected. Bidirectional communication counts each send once.

In the partition model, measured local elapsed already includes local
communication and waits. The ideal global reference is not pure CPU time or
an observed global latency. Communication multiplied by sixteen is an estimate
unless all sixteen transmissions were actually performed. Balanced prescribed
updates are not evidence of random-update load balance.

Only actual N=65,536, u=4/8 cells in the recorded RR22 comparison show lower
PUPSI traffic; recorded PUPSI elapsed time is higher in every tested cell.
Do not use ideal partition projections to reverse that measured conclusion.

All measured Paillier1024 performance rows use the explicit legacy profile.
No complete-system 128-bit security, full sixteen-instance composition,
2^22 global execution, cross-restart private-state cache persistence or
fastest-possible backend has been established.

Earlier experiments and duplicated development snapshots remain accessible
through the [history index](HISTORY.md).

The earlier LAN-only partition report is superseded by the latest LAN/WAN
profile, which uses the full-polynomial evaluation and larger initial
cache-transfer batches. Its original report remains accessible at
[commit 50efeda](https://github.com/mpc-anon/PUPSI/tree/50efeda68136e0dd62fe63cc540628e40a078ac4/examples/single-partition-20261212).
The RR22 full-rerun comparison and algorithm before/after report above are
separate, older recorded comparisons; they are not relabeled as latest WAN
measurements or mixed into the new primary timing tables.
