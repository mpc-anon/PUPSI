# Precomputation, online initialization and controlled updates

Initial set sizes are 4,096 and 65,536 per party. Both use m=5,242, delta=100 and 16 worker processes per party. Real RR22 computes O0; no oracle output or cloud is supplied to the protocol. The two groups have identical update elements, per-phase affected bucket ID sets and intersection histories.

| Initial size per party | Precomputation (s) | Online d=0 (s) | RR22 core (s) | Cache exchange (s) |
|---|---:|---:|---:|---:|
| 4096 | 171.325876 | 6.483546 | 0.020465 | 6.434237 |
| 65536 | 180.091532 | 6.760087 | 0.070612 | 6.559472 |

Precomputation includes key generation, offline public-key/base-OT exchanges, local bucket polynomials and fresh coefficient encryption. Online timing restarts after both parties finish preparation and covers RR22, complete prepared-cache exchange and synchronization. Precomputation is retained as a separate cost.

| Total changes per party | Deletions + insertions | N=4096 mean (s) | N=65536 mean (s) |
|---|---|---:|---:|---:|
| 4 | 2 + 2 | 0.253440 | 0.242824 |
| 8 | 4 + 4 | 0.490121 | 0.461635 |
| 16 | 8 + 8 | 0.967707 | 1.021272 |
| 32 | 16 + 16 | 2.066554 | 2.123045 |
| 64 | 32 + 32 | 4.189940 | 4.163847 |

Each cell contains 3 within-session measurements, one independent key/session instance per initial size. Each target is one update round starting from the original logical sets; real inverse updates restore the baseline afterward. Restoration costs are retained separately, not included in the target means. Keys, ciphertext randomness and OT counters are never rolled back.

The receiver refreshes deletion and insertion buckets in separate phases; a bucket touched in both phases is counted twice. The sender refreshes their union. Both full phase bucket ID sets and actual refresh counts are verified, not only their cardinalities. Updates use the real d=0 intersection and peer cache, preserving unaffected entries.

Update timing includes bucket refresh, fresh encryption, encrypted evaluation, decryption, private matching, OT, communication, synchronization and incremental intersection maintenance. It excludes initialization, complete-output export, JSON writing and the independent oracle. The encryption/evaluation/decryption pool has 16 processes per party; update-polynomial construction remains in the parent, and Python garbling, OT and communication are not all parallelized. Both parties share one host.

All 62 actual state outputs and baseline restorations passed independent element-level oracle checks. Differences must not be interpreted as a proof of constant time or statistical significance. The result is conditional on the fixed bucket configuration, affected bucket sets, cryptographic parameters, hardware and network.

Parameters: Paillier-1024 is an explicit legacy performance profile; RR22 SSP=40, four native threads; PUPSI internal masking budget=128; LAN target RTT 0.2 ms / 1 Gbit/s; randomizer pools disabled. This combination is not a 128-bit computational/statistical security claim. Current cache reuse is within-session, not persistence across process restarts.

Reproduce with Dockerfile.rr22 and scripts/compare_rr22_mixed.py --offline-initialization --sizes <small> <large> --update-sizes <totals> --repetitions <count> --output <fresh-directory>, using NET_ADMIN. Analyze with scripts/analyze_offline_d0.py.
