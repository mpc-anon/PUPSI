# Single-process evaluation optimization: real local comparison

Each party has N=4096, delta=100, m=327, one arithmetic process and one native RR22 thread. Both owners run concurrently. Each run includes genuine RR22 O0 and complete encrypted cache exchange. All 62 states across the two runs match the independent oracle. Updates reuse those actual states.

| Local case per party | Before mean (s) | After mean (s) | Observed elapsed reduction | Before MB | After MB |
|---|---:|---:|---:|---:|---:|
| idle | 0.001033 | 0.000814 | 21.17% | 0.000094 | 0.000094 |
| add1 | 0.128179 | 0.114751 | 10.48% | 0.298389 | 0.298395 |
| delete1 | 0.098313 | 0.090554 | 7.89% | 0.185597 | 0.185581 |
| mixed2 | 0.227018 | 0.206408 | 9.08% | 0.483891 | 0.483894 |
| mixed4 | 0.446342 | 0.410291 | 8.08% | 0.945361 | 0.945366 |

The arithmetic microbenchmark evaluates the same 101 ciphertexts with the same exponents and checks exact ciphertext equality against independent modular powers. Nine samples per group give median 17.345 ms for chunks of 16 versus 8.984 ms for one group of 101 (1.93x locally). This is not an end-to-end speedup factor.

Changes: a sole arithmetic process uses one joint windowed multi-exponentiation for the whole polynomial; worker pools retain their task chunking. Each refresh groups inserted elements by bucket once instead of rescanning all insertions for every affected bucket. Fresh padding, fresh coefficient encryption, masking, ssPMT/OT, message order, and intermediate receiver state are retained. Batch shape errors now fail explicitly rather than being truncated by zip.

The two suites use identical input histories but fresh independent keys, public hash seeds and cryptographic randomness. The analyzer checks distinct touched buckets and matching overlap counts in both. Every case has three within-session samples; runs are sequential on one host, not independent-key repetitions or a statistically established speedup. Tiny idle timings are noise dominated and are not optimization evidence. Small traffic differences come from randomized wire values. No structural communication reduction is claimed.

The previous N=16384/65536 measurements and their ideal global projections retain their original source hashes. Do not replace their measured values with these N=4096 samples or multiply their speedup percentages into larger-scale results. No additional large experiment or actual global sixteen-partition execution was run.

The complete test run is recorded separately in unit-tests.log. Functional regression tests are not a proof of privacy or of the RR22 initialization / partition composition. Paillier1024 remains the declared legacy performance profile.
