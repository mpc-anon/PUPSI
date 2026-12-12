# Single-partition measurements and ideal parallel projections

Only ONE partition is actually executed, with one arithmetic process per party and one native RR22 thread. Two parties run concurrently. All local cache buckets are really constructed, encrypted and exchanged. No sixteen-way global execution is measured.

| Measured local N per party | Buckets | Precompute (s) | Online d=0 (s) | d=0 bytes (MB) |
|---|---:|---:|---:|---:|
| 16384 | 1310 | 87.863303 | 1.962894 | 95.312502 |
| 65536 | 5242 | 369.459420 | 8.263149 | 380.527286 |

## Idealized initial-stage projections — not experimental results

| Assumed global N per party | Ideal precompute reference (s) | Ideal online d=0 reference (s) | Estimated d=0 MB |
|---|---:|---:|---:|
| 262144 | 87.863303 | 1.962894 | 1525.000032 |
| 1048576 | 369.459420 | 8.263149 | 6088.436576 |

Precomputation and online d=0 are separate stages. The precompute reference is the slower local owner, not the sum of the two owners. The online reference assumes independent partition links; it does not model all caches sharing one physical link. RR22 here is run within partitions, not as one monolithic global RR22 instance.

## Measured local updates

| Local N | Case | Mean elapsed (s) | Mean local communication (MB) |
|---|---|---:|---:|
| 16384 | idle | 0.001429 | 0.000094 |
| 16384 | add1 | 0.128504 | 0.298396 |
| 16384 | delete1 | 0.119971 | 0.185599 |
| 16384 | mixed2 | 0.227868 | 0.483916 |
| 16384 | mixed4 | 0.453230 | 0.945368 |
| 65536 | idle | 0.000960 | 0.000094 |
| 65536 | add1 | 0.132044 | 0.298394 |
| 65536 | delete1 | 0.099659 | 0.185593 |
| 65536 | mixed2 | 0.240521 | 0.483894 |
| 65536 | mixed4 | 0.475853 | 0.945351 |

Case definitions: idle=0 changes; add1=one insertion; delete1=one deletion; mixed2=one deletion plus one insertion; mixed4=two deletions plus two insertions. Counts are per party. Each case has three within-session measurements and a real inverse update restoring the logical baseline. Keys and OT state are not rolled back.

## Idealized global update projections — not experimental results

| Assumed global N per party | Assumed global changes per party | Ideal balanced elapsed reference (s) | Estimated global communication (MB) | Full-duplex 1 Gbit/s aggregate payload lower bound (s) |
|---|---:|---:|---:|---:|
| 262144 | 4 | 0.128504 | 0.969119 | 0.003876 |
| 262144 | 8 | 0.128504 | 1.936733 | 0.007747 |
| 262144 | 16 | 0.128504 | 3.871963 | 0.015488 |
| 262144 | 32 | 0.227868 | 7.742651 | 0.030971 |
| 262144 | 64 | 0.453230 | 15.125883 | 0.060504 |
| 1048576 | 4 | 0.132044 | 0.969101 | 0.003876 |
| 1048576 | 8 | 0.132044 | 1.936699 | 0.007747 |
| 1048576 | 16 | 0.132044 | 3.871893 | 0.015488 |
| 1048576 | 32 | 0.240521 | 7.742299 | 0.030969 |
| 1048576 | 64 | 0.475853 | 15.125616 | 0.060502 |

The reference takes the maximum measured local case time under the prescribed balanced allocation. For global u=16, eight partitions insert one and eight delete one per party. For u=32 all sixteen perform mixed2; for u=64 all perform mixed4. For u=4/8 the remaining partitions execute measured idle rounds. Allocations are assumptions, not evidence that random updates balance this way.

Communication is the sum of assumed local instances, not measured global traffic. Shared bandwidth, simultaneous socket contention, coordination, CPU frequency changes and slowest-partition imbalance are not simulated. The local elapsed reference already includes local communication and is neither a CPU-only time nor a guaranteed global bound. The payload serialization column is a separate loose lower bound, not a runtime prediction: total bidirectional bytes divided by 250 MB/s for a link allowing 1 Gbit/s in each direction. A shared aggregate 1 Gbit/s budget instead gives MB/125 seconds; directional imbalance and framing can increase either bound.

The model assumes disjoint consistently routed data partitions with independent keys, fresh randomness and protocol states. It does not copy the same data/ciphertexts/OT tapes sixteen times. Global intersections must be recombined correctly. Aggregate bucket count is 16*m_local and can differ from a monolithic bucket-count rule. Partition cardinalities must either be permitted leakage or appropriately padded; padding costs are not simulated. This is a partitioned protocol variant requiring its own composition argument, not a measurement of monolithic RR22 or PUPSI.

Independent partition processes could also overlap garbling/OT work that remains serial within each local instance. This differs from the earlier implementation using sixteen arithmetic workers inside one owner session. Such end-to-end partition parallelism is assumed here, not actually executed or validated at global scale.

Local RR22 SSP44 reserves four union-bound bits for sixteen instances targeting SSP40. PUPSI internal parameter inequalities and actual overflow checks remain active; Paillier1024 is a legacy performance profile. These samples do not establish 128-bit security, random-update load balance or superiority over full global RR22. Global initial sizes 2^18/2^20 map to local 2^14/2^16; 2^22 would require an additional unmeasured local 2^18 experiment.

The analyzer checks that every local changed element occupies a distinct affected bucket in both sizes. Bucket counts and overlap patterns match; numerical bucket IDs differ because m differs. This does not assert matching bucket identities across sizes.

Reproduce with scripts/single_partition_model.py --sizes 16384 65536 --output <fresh> inside the RR22 image with NET_ADMIN. Analyze with scripts/analyze_single_partition.py. Initial cache preparation can be slow because it too uses only one arithmetic process per party.
