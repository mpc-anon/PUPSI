# Cross-size local measurements

The original N=16,384/65,536 suite is preserved. The added N=262,144 suite uses the clean rebuilt image, fresh keys and hash seeds. Python protocol sources match after normalizing role.py line endings (LF in the clean image versus CRLF in earlier mounted sources); original fingerprints are retained. Native RR22 is rebuilt from the same pinned sources but has a different binary SHA256, recorded separately. All three sizes have real RR22 O0, full caches and checked updates. These are separate sessions/builds, not independent repeated-key trials or a strict same-binary scaling experiment.

| Profile | Actual local N per party | Buckets | Precompute s | Online d=0 s | d=0 MB |
|---|---:|---:|---:|---:|---:|
| LAN | 16384 | 1310 | 86.768738 | 1.781724 | 95.294832 |
| LAN | 65536 | 5242 | 385.338223 | 6.928074 | 380.477238 |
| LAN | 262144 | 20971 | 1387.457518 | 27.808218 | 1521.180074 |
| WAN200 | 16384 | 1310 | 97.401682 | 8.636130 | 95.296212 |
| WAN200 | 65536 | 5242 | 408.177914 | 29.003924 | 380.502394 |
| WAN200 | 262144 | 20971 | 1397.543352 | 105.346024 | 1521.215198 |

| Profile | Actual local N per party | Case | Mean full update s | Mean bidirectional MB |
|---|---:|---|---:|---:|
| LAN | 16384 | add1 | 0.115675 | 0.298389 |
| LAN | 16384 | delete1 | 0.094728 | 0.185595 |
| LAN | 16384 | idle | 0.000982 | 0.000094 |
| LAN | 16384 | mixed2 | 0.212906 | 0.483883 |
| LAN | 16384 | mixed4 | 0.410699 | 0.945343 |
| LAN | 65536 | add1 | 0.116391 | 0.298386 |
| LAN | 65536 | delete1 | 0.089297 | 0.185601 |
| LAN | 65536 | idle | 0.001209 | 0.000094 |
| LAN | 65536 | mixed2 | 0.199889 | 0.483893 |
| LAN | 65536 | mixed4 | 0.419926 | 0.945368 |
| LAN | 262144 | add1 | 0.122003 | 0.298402 |
| LAN | 262144 | delete1 | 0.087433 | 0.185591 |
| LAN | 262144 | idle | 0.001424 | 0.000094 |
| LAN | 262144 | mixed2 | 0.200732 | 0.483931 |
| LAN | 262144 | mixed4 | 0.373989 | 0.945359 |
| WAN200 | 16384 | add1 | 0.614508 | 0.298389 |
| WAN200 | 16384 | delete1 | 0.429339 | 0.185589 |
| WAN200 | 16384 | idle | 0.161905 | 0.000094 |
| WAN200 | 16384 | mixed2 | 0.883678 | 0.483894 |
| WAN200 | 16384 | mixed4 | 1.082643 | 0.945362 |
| WAN200 | 65536 | add1 | 0.630583 | 0.298401 |
| WAN200 | 65536 | delete1 | 0.419173 | 0.185606 |
| WAN200 | 65536 | idle | 0.162082 | 0.000094 |
| WAN200 | 65536 | mixed2 | 0.872847 | 0.483900 |
| WAN200 | 65536 | mixed4 | 1.115975 | 0.945382 |
| WAN200 | 262144 | add1 | 0.618278 | 0.298399 |
| WAN200 | 262144 | delete1 | 0.411537 | 0.185599 |
| WAN200 | 262144 | idle | 0.161421 | 0.000094 |
| WAN200 | 262144 | mixed2 | 0.865684 | 0.483900 |
| WAN200 | 262144 | mixed4 | 1.055821 | 0.945385 |

Local N=2^14/2^16/2^18 supplies the ideal sixteen-partition reference for global N=2^18/2^20/2^22. No actual global execution is claimed. Controlled touched-bucket counts and overlap patterns match; numerical IDs need not match. Communication is serialized application bytes; MB=10^6 bytes. Legacy Paillier1024 is not 128-bit computational-security evidence.

Sources: [original report](../latest-network-20261212/report.md), [additional report](report.md). Raw large arrays are retained locally, outside this compact repository publication.
