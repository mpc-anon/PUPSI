# Full initialization with sixteen workers per party

Both owners construct bucket polynomials and freshly encrypt their coefficients concurrently using 16 worker processes each (32 on this host). Real RR22 computes O0 and every initial encrypted bucket is exchanged. No sparse-cache sampling is used. delta=100, m=floor(8*Nmax/100), with Nmax equal to the initial size and no update growth reserved.

| Initial elements per party | Buckets per party | Ciphertexts per party | RR22 core (s) | Cache construction/encryption/exchange (s) | Full initialization (s) | Total communication (MB) |
|---|---:|---:|---:|---:|---:|---:|
| 4096 | 327 | 33027 | 0.017488 | 8.895 | 9.359 | 24.055 |
| 65536 | 5242 | 529442 | 0.064498 | 174.810 | 175.903 | 380.448 |

Each owner-local task builds one padded polynomial and encrypts all 101 coefficients. Up to 32 buckets are submitted per batch. Workers receive only their own owner key and the peer public key. Every ciphertext has fresh randomness. Sixteen actual worker PIDs per owner and all cached buckets were verified.

Full initialization includes keys, base OT for later updates, the RR22 wrapper, all bucket construction/encryption/exchange and synchronization. Independent oracles checked both output intersections element by element. Input generation, final full-output serialization and oracle checks are outside timing. RR22 and cache preparation are sequential in this profile.

Parameters: native RR22/Baxos, four threads, SSP40; legacy Paillier-1024, internal masking budget 128. This is not an overall 128-bit security claim. Both owners share one i5-1340P/16-logical-thread host, rather than owning sixteen exclusive cores each. LAN target RTT 0.2 ms / 1 Gbit/s.

Both rows measure T(N,16). Neither a single-process calibration nor 2^18/2^20 was measured. The ideal T(2^20,16) approximately T(2^16,1) cannot substitute the measured T(2^16,16) on the right. Summed per-worker elapsed times include scheduling waits and are not single-process CPU times. There is one independent instance per size.

Reproduce with Dockerfile.rr22, NET_ADMIN, and scripts/initial_parallel_scale.py --output <fresh-directory>. Analyze with scripts/analyze_initial_parallel.py. Source SHA256 maps are retained in the raw plan, summaries and analysis.
