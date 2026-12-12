# Latest optimized PUPSI: LAN and WAN

Both parties run concurrently. Each measured partition has one arithmetic process per owner and one native RR22 thread. All initial buckets are really constructed and encrypted, native RR22 computes O0, complete caches are exchanged, and updates reuse that actual state. No preset intersection or cloud is used.

## Measured network environment

| Profile | Target RTT (ms) | Target rate (Mbit/s) | Probe median RTT (ms) | Probe effective payload Mbit/s |
|---|---:|---:|---:|---:|
| LAN | 0.2 | 1000 | 0.261 | 741.954 |
| WAN200 | 80 | 200 | 80.537 | 16.413 |

The container-local loopback queue is shaped with tc netem. Probe throughput includes TCP startup and acknowledgment delay, so it is not a saturation-bandwidth estimate. LAN and WAN suites execute sequentially to avoid cross-suite CPU contention. Communication counts serialized application messages including framing and native RR22 stream bytes, not TCP/IP headers, ACK packets or retransmissions.

## Actual precomputation and online initialization

| Profile | Local initial N per party | Buckets | Precompute (s) | Setup MB | RR22 core (s) | Online d=0 (s) | Online d=0 MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| LAN | 262144 | 20971 | 1387.457518 | 0.022873 | 0.252407 | 27.808218 | 1521.180074 |
| WAN200 | 262144 | 20971 | 1397.543352 | 0.022873 | 2.218018 | 105.346024 | 1521.215198 |

Inputs are already loaded and owner TCP connections/role handshake precede these timers. Precomputation ends at the owner synchronization after keys/base OT and complete local cache preparation. It includes public-key/base-OT setup messages. Online d=0 begins there and includes real RR22, cache transfer and completion synchronization. These costs are not charged again to updates. RR22 core is a submeasurement within d=0, not an additional time to add to it.

## Actual local updates

| Profile | Local N per party | Local changes per party | Mean full round (s) | Mean bidirectional MB |
|---|---:|---|---:|---:|
| LAN | 262144 | idle | 0.001424 | 0.000094 |
| LAN | 262144 | add1 | 0.122003 | 0.298402 |
| LAN | 262144 | delete1 | 0.087433 | 0.185591 |
| LAN | 262144 | mixed2 | 0.200732 | 0.483931 |
| LAN | 262144 | mixed4 | 0.373989 | 0.945359 |
| WAN200 | 262144 | idle | 0.161421 | 0.000094 |
| WAN200 | 262144 | add1 | 0.618278 | 0.298399 |
| WAN200 | 262144 | delete1 | 0.411537 | 0.185599 |
| WAN200 | 262144 | mixed2 | 0.865684 | 0.483900 |
| WAN200 | 262144 | mixed4 | 1.055821 | 0.945385 |

idle: no changes; add1: one insertion; delete1: one deletion; mixed2: one deletion and one insertion; mixed4: two deletions and two insertions. Counts are per party; both-party changes are twice these counts. Each mean uses three within-session measurements. A real inverse round follows every target, with fresh randomness and advancing OT state; inverse costs are retained but excluded from target means. Full update time includes current-batch construction/encryption, private matching/OT, transfers, waits, synchronization and incremental intersection maintenance.

## Ideal sixteen-partition initialization estimates, not global measurements

| Profile | Assumed global N per party | Ideal precompute reference (s) | Estimated setup MB | Ideal d=0 reference (s) | Estimated global d=0 MB | Ideal full-duplex profile-rate payload lower bound (s) |
|---|---:|---:|---:|---:|---:|---:|
| LAN | 4194304 | 1387.457518 | 0.365968 | 27.808218 | 24338.881184 | 97.355525 |
| WAN200 | 4194304 | 1397.543352 | 0.365968 | 105.346024 | 24339.443168 | 486.788863 |

The ideal reference assumes independent equivalent partition links and enough cores per owner. A single shared physical link must carry all sixteen caches: the local d=0 time cannot replace its total transfer time. Payload lower bounds are separate accounting bounds, not predicted runtimes. Actual shared queue shaping is documented above.

## Ideal sixteen-partition update estimates, not global measurements

| Profile | Assumed global N per party | Global changes per party | Ideal balanced elapsed reference (s) | Estimated global MB |
|---|---:|---:|---:|---:|
| LAN | 4194304 | 4 | 0.122003 | 0.969114 |
| LAN | 4194304 | 8 | 0.122003 | 1.936724 |
| LAN | 4194304 | 16 | 0.122003 | 3.871944 |
| LAN | 4194304 | 32 | 0.200732 | 7.742896 |
| LAN | 4194304 | 64 | 0.373989 | 15.125749 |
| WAN200 | 4194304 | 4 | 0.618278 | 0.969125 |
| WAN200 | 4194304 | 8 | 0.618278 | 1.936745 |
| WAN200 | 4194304 | 16 | 0.618278 | 3.871987 |
| WAN200 | 4194304 | 32 | 0.865684 | 7.742400 |
| WAN200 | 4194304 | 64 | 1.055821 | 15.126160 |

For u=4/8/16, respectively 2/4/8 partitions insert one and the same number delete one; other partitions perform measured idle rounds. For u=32 all sixteen run mixed2; for u=64 all run mixed4. Elapsed reference is the maximum relevant local case mean; traffic is the sum, not always sixteen times a single mixed case. Do not divide again by sixteen or by two.

## Correctness, optimization and limits

All 62 initial/update states were checked element by element against the independent harness oracle. Committed inputs, source hashes, all cache counts and logical inverse restoration passed the per-suite analyzer. Every measured size uses controlled touched-bucket counts and overlap patterns; numerical bucket identities may differ with m. Input histories are identical across network suites, but keys and public hash randomness are fresh. No favorable seed search or hidden retry is used.

The latest code uses exact full-polynomial joint multi-exponentiation in a sole process and groups insertions by bucket once. Initial prepared-cache transfer uses public batches of 256 buckets, independent of arithmetic worker count, amortizing round trips without dropping ciphertexts. Partial final batches are included and complete cache counts are checked. Fresh padding, fresh encryption and the three matching phases remain active. No randomizer-pool work is hidden: that pool is disabled.

Parameters: delta=100, declared expansion 8, legacy Paillier1024, RR22 SSP44. The internal masking target is not overall computational security. These are not 128-bit security or privacy-composition proofs. Only one partition per instance is executed; copies do not validate sixteen distinct datasets. Global load balance, shared-link contention, routing, state isolation and composition are not tested. Times are elapsed including local communication, not pure CPU times. Three within-session samples are descriptive, not independent-key confidence intervals. No global 2^22 run or superiority over full global RR22 is established.

Reproduce each profile with scripts/single_partition_model.py --network LAN (or WAN200) --initial-cache-batch 256 --sizes 262144 --output <fresh>, then scripts/analyze_single_partition.py and scripts/analyze_network_profiles.py. Use NET_ADMIN inside the RR22 image.

## Dataset provenance and navigation

This supplement really executes local N=262,144 per party in each network profile. Its global N=4,194,304 rows remain ideal sixteen-partition estimates. The [cross-size table](cross-size-comparison.md) links the preserved smaller-size results.

This is a clean rebuilt image: Python sources match the smaller-size suite after normalizing role.py line endings, while the rebuilt native RR22 binary has a different byte hash from the earlier image. These are separate sessions/builds, not a strict same-binary scaling experiment. See [image identity](runtime-image.json), [runtime and native binary hash](measurement-runtime.json), [native source pins](native-source-manifest.json), [native source file hashes](native-source-sha256.json), [runner/analyzer provenance](runner-provenance.json) and [validation](validation.json).

Profile folders retain public plans, configs, probes, complete-state summaries and actual console logs. Full raw input histories and per-role intersections are retained in ignored local results/export packages rather than committed here. The compact repository checker does not reverify omitted raw arrays.
