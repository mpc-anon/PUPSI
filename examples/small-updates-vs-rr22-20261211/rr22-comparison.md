# Small updates versus a full RR22 rerun

Each baseline uses the exact sets after the corresponding cached update. Both protocols must produce the same element-level intersection. u is total deletions plus insertions per party, split equally. Rows are means of three runs/rounds.

| Initial N per party | u per party | PUPSI update (s) | RR22 full PSI core (s) | PUPSI (MB) | RR22 (MB) | Less communication? | Less protocol time? |
|---|---:|---:|---:|---:|---:|---|---|
| 4096 | 4 | 0.253440 | 0.015915 | 0.945360 | 0.447570 | No | No |
| 4096 | 8 | 0.490121 | 0.018159 | 1.882925 | 0.447570 | No | No |
| 4096 | 16 | 0.967707 | 0.015741 | 3.758090 | 0.447570 | No | No |
| 4096 | 32 | 2.066554 | 0.015131 | 7.510434 | 0.447570 | No | No |
| 4096 | 64 | 4.189940 | 0.015672 | 15.015260 | 0.447570 | No | No |
| 65536 | 4 | 0.242824 | 0.067778 | 0.945403 | 2.347106 | Yes | No |
| 65536 | 8 | 0.461635 | 0.059943 | 1.882973 | 2.347106 | Yes | No |
| 65536 | 16 | 1.021272 | 0.059848 | 3.758143 | 2.347106 | No | No |
| 65536 | 32 | 2.123045 | 0.058892 | 7.510586 | 2.347106 | No | No |
| 65536 | 64 | 4.163847 | 0.059117 | 15.015615 | 2.347106 | No | No |

Timing is elapsed protocol time including communication, not isolated CPU-only work. PUPSI uses resident state and includes the complete target update, excluding original initialization and complete-output serialization. RR22 core includes native protocol init/run/flush, excluding file reads, connection establishment, input-size exchange, process startup and output-file writing; wrapper timings are retained separately. RR22 is freshly rerun per sample, including its native correlation setup. PUPSI retains its existing OT state.

RR22 uses four native threads per party; PUPSI uses sixteen arithmetic worker processes per party and still has serial Python stages. This compares the recorded configurations, not equal CPU allocations or the fastest possible implementations. Both run on the same host and shaped LAN, sequentially to avoid benchmark contention.

Statistics are three within-session PUPSI rounds per cell versus three fresh native RR22 instances per cell. Different keys, runtime drift and implementation language remain confounders. Paillier-1024 is a legacy profile and RR22 SSP40 does not make the full combination 128-bit secure. No general superiority or asymptotic crossover is established by these samples.

All 30 full-RR22 outputs, input hashes, socket counters and corresponding PUPSI intersections were independently verified. Initialization and baseline-restoration costs are separately recorded in report.md. Communication uses library/application byte counters, excluding TCP/IP headers.
