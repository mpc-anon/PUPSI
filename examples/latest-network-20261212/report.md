# Latest optimized PUPSI: LAN and WAN

The [additional local 2^18 report](../local18-network-20261212/report.md)
completes the larger partition sample; the [cross-size table](../local18-network-20261212/cross-size-comparison.md)
collects all three sizes. The original measurements below are retained.

Both parties run concurrently. Each measured partition has one arithmetic process per owner and one native RR22 thread. All initial buckets are really constructed and encrypted, native RR22 computes O0, complete caches are exchanged, and updates reuse that actual state. No preset intersection or cloud is used.

## Measured network environment

| Profile | Target RTT (ms) | Target rate (Mbit/s) | Probe median RTT (ms) | Probe effective payload Mbit/s |
|---|---:|---:|---:|---:|
| LAN | 0.2 | 1000 | 0.349 | 796.066 |
| WAN200 | 80 | 200 | 80.515 | 16.458 |

The container-local loopback queue is shaped with tc netem. Probe throughput includes TCP startup and acknowledgment delay, so it is not a saturation-bandwidth estimate. LAN and WAN suites execute sequentially to avoid cross-suite CPU contention. Communication counts serialized application messages including framing and native RR22 stream bytes, not TCP/IP headers, ACK packets or retransmissions.

## Actual precomputation and online initialization

| Profile | Local initial N per party | Buckets | Precompute (s) | Setup MB | RR22 core (s) | Online d=0 (s) | Online d=0 MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| LAN | 16384 | 1310 | 86.768738 | 0.022873 | 0.025445 | 1.781724 | 95.294832 |
| LAN | 65536 | 5242 | 385.338223 | 0.022873 | 0.077259 | 6.928074 | 380.477238 |
| WAN200 | 16384 | 1310 | 97.401682 | 0.022873 | 1.109332 | 8.636130 | 95.296212 |
| WAN200 | 65536 | 5242 | 408.177914 | 0.022873 | 1.565793 | 29.003924 | 380.502394 |

Inputs are already loaded and owner TCP connections/role handshake precede these timers. Precomputation ends at the owner synchronization after keys/base OT and complete local cache preparation. It includes public-key/base-OT setup messages. Online d=0 begins there and includes real RR22, cache transfer and completion synchronization. These costs are not charged again to updates. RR22 core is a submeasurement within d=0, not an additional time to add to it.

## Actual local updates

| Profile | Local N per party | Local changes per party | Mean full round (s) | Mean bidirectional MB |
|---|---:|---|---:|---:|
| LAN | 16384 | idle | 0.000982 | 0.000094 |
| LAN | 16384 | add1 | 0.115675 | 0.298389 |
| LAN | 16384 | delete1 | 0.094728 | 0.185595 |
| LAN | 16384 | mixed2 | 0.212906 | 0.483883 |
| LAN | 16384 | mixed4 | 0.410699 | 0.945343 |
| LAN | 65536 | idle | 0.001209 | 0.000094 |
| LAN | 65536 | add1 | 0.116391 | 0.298386 |
| LAN | 65536 | delete1 | 0.089297 | 0.185601 |
| LAN | 65536 | mixed2 | 0.199889 | 0.483893 |
| LAN | 65536 | mixed4 | 0.419926 | 0.945368 |
| WAN200 | 16384 | idle | 0.161905 | 0.000094 |
| WAN200 | 16384 | add1 | 0.614508 | 0.298389 |
| WAN200 | 16384 | delete1 | 0.429339 | 0.185589 |
| WAN200 | 16384 | mixed2 | 0.883678 | 0.483894 |
| WAN200 | 16384 | mixed4 | 1.082643 | 0.945362 |
| WAN200 | 65536 | idle | 0.162082 | 0.000094 |
| WAN200 | 65536 | add1 | 0.630583 | 0.298401 |
| WAN200 | 65536 | delete1 | 0.419173 | 0.185606 |
| WAN200 | 65536 | mixed2 | 0.872847 | 0.483900 |
| WAN200 | 65536 | mixed4 | 1.115975 | 0.945382 |

idle: no changes; add1: one insertion; delete1: one deletion; mixed2: one deletion and one insertion; mixed4: two deletions and two insertions. Counts are per party; both-party changes are twice these counts. Each mean uses three within-session measurements. A real inverse round follows every target, with fresh randomness and advancing OT state; inverse costs are retained but excluded from target means. Full update time includes current-batch construction/encryption, private matching/OT, transfers, waits, synchronization and incremental intersection maintenance.

## Ideal sixteen-partition initialization estimates, not global measurements

| Profile | Assumed global N per party | Ideal precompute reference (s) | Estimated setup MB | Ideal d=0 reference (s) | Estimated global d=0 MB | Ideal full-duplex profile-rate payload lower bound (s) |
|---|---:|---:|---:|---:|---:|---:|
| LAN | 262144 | 86.768738 | 0.365968 | 1.781724 | 1524.717312 | 6.098869 |
| LAN | 1048576 | 385.338223 | 0.365968 | 6.928074 | 6087.635808 | 24.350543 |
| WAN200 | 262144 | 97.401682 | 0.365968 | 8.636130 | 1524.739392 | 30.494788 |
| WAN200 | 1048576 | 408.177914 | 0.365968 | 29.003924 | 6088.038304 | 121.760766 |

The ideal reference assumes independent equivalent partition links and enough cores per owner. A single shared physical link must carry all sixteen caches: the local d=0 time cannot replace its total transfer time. Payload lower bounds are separate accounting bounds, not predicted runtimes. Actual shared queue shaping is documented above.

## Ideal sixteen-partition update estimates, not global measurements

| Profile | Assumed global N per party | Global changes per party | Ideal balanced elapsed reference (s) | Estimated global MB |
|---|---:|---:|---:|---:|
| LAN | 262144 | 4 | 0.115675 | 0.969095 |
| LAN | 262144 | 8 | 0.115675 | 1.936687 |
| LAN | 262144 | 16 | 0.115675 | 3.871869 |
| LAN | 262144 | 32 | 0.212906 | 7.742123 |
| LAN | 262144 | 64 | 0.410699 | 15.125493 |
| LAN | 1048576 | 4 | 0.116391 | 0.969103 |
| LAN | 1048576 | 8 | 0.116391 | 1.936701 |
| LAN | 1048576 | 16 | 0.116391 | 3.871899 |
| LAN | 1048576 | 32 | 0.199889 | 7.742283 |
| LAN | 1048576 | 64 | 0.419926 | 15.125883 |
| WAN200 | 262144 | 4 | 0.614508 | 0.969083 |
| WAN200 | 262144 | 8 | 0.614508 | 1.936661 |
| WAN200 | 262144 | 16 | 0.614508 | 3.871819 |
| WAN200 | 262144 | 32 | 0.883678 | 7.742299 |
| WAN200 | 262144 | 64 | 1.082643 | 15.125787 |
| WAN200 | 1048576 | 4 | 0.630583 | 0.969141 |
| WAN200 | 1048576 | 8 | 0.630583 | 1.936779 |
| WAN200 | 1048576 | 16 | 0.630583 | 3.872053 |
| WAN200 | 1048576 | 32 | 0.872847 | 7.742405 |
| WAN200 | 1048576 | 64 | 1.115975 | 15.126107 |

For u=4/8/16, respectively 2/4/8 partitions insert one and the same number delete one; other partitions perform measured idle rounds. For u=32 all sixteen run mixed2; for u=64 all run mixed4. Elapsed reference is the maximum relevant local case mean; traffic is the sum, not always sixteen times a single mixed case. Do not divide again by sixteen or by two.

## Correctness, optimization and limits

All 124 initial/update states were checked element by element against the independent harness oracle. Committed inputs, source hashes, all cache counts and logical inverse restoration passed the per-suite analyzer. Both sizes have matching touched-bucket counts and overlap patterns; numerical bucket identities differ with m. Input histories are identical across network suites, but keys and public hash randomness are fresh. No favorable seed search or hidden retry is used.

The latest code uses exact full-polynomial joint multi-exponentiation in a sole process and groups insertions by bucket once. Initial prepared-cache transfer uses public batches of 256 buckets, independent of arithmetic worker count, amortizing round trips without dropping ciphertexts. Partial final batches are included and complete cache counts are checked. Fresh padding, fresh encryption and the three matching phases remain active. No randomizer-pool work is hidden: that pool is disabled.

Parameters: delta=100, declared expansion 8, legacy Paillier1024, RR22 SSP44. The internal masking target is not overall computational security. These are not 128-bit security or privacy-composition proofs. Only one partition per instance is executed; copies do not validate sixteen distinct datasets. Global load balance, shared-link contention, routing, state isolation and composition are not tested. Times are elapsed including local communication, not pure CPU times. Three within-session samples are descriptive, not independent-key confidence intervals. No global 2^22 run or superiority over full global RR22 is established.

Reproduce each profile with scripts/single_partition_model.py --network LAN (or WAN200) --initial-cache-batch 256 --sizes 16384 65536 --output <fresh>, then scripts/analyze_single_partition.py and scripts/analyze_network_profiles.py. Use NET_ADMIN inside the RR22 image.
