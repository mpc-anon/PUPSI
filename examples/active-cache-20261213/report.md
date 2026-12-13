# Active-cache online measurements

Real full-set RR22 with reduced active caches; no global full-cache or 16-process measurement.

One arithmetic process per party; parties run concurrently. Local preparation and readiness are excluded from online time. MB = 10^6 bytes.

| N per party | Network | Update | u per party | Online (s) | Online bidirectional MB |
|---:|---|---|---:|---:|---:|
| 262144 | LAN | insert | 16 | 2.0437 | 4.621531 |
| 262144 | LAN | insert | 32 | 4.6538 | 9.239387 |
| 262144 | LAN | insert | 64 | 9.8777 | 18.475003 |
| 262144 | LAN | delete | 16 | 1.1292 | 2.889118 |
| 262144 | LAN | delete | 32 | 2.3551 | 5.776125 |
| 262144 | LAN | delete | 64 | 4.8466 | 11.550472 |
| 262144 | LAN | mixed | 16 | 1.5416 | 3.758068 |
| 262144 | LAN | mixed | 32 | 3.2735 | 7.510522 |
| 262144 | LAN | mixed | 64 | 6.6101 | 15.015498 |
| 262144 | WAN200 | insert | 16 | 2.9593 | 4.621524 |
| 262144 | WAN200 | insert | 32 | 5.7399 | 9.239370 |
| 262144 | WAN200 | insert | 64 | 10.9194 | 18.475003 |
| 262144 | WAN200 | delete | 16 | 1.6732 | 2.889128 |
| 262144 | WAN200 | delete | 32 | 3.2086 | 5.776194 |
| 262144 | WAN200 | delete | 64 | 5.6207 | 11.550388 |
| 262144 | WAN200 | mixed | 16 | 2.6103 | 3.758152 |
| 262144 | WAN200 | mixed | 32 | 4.7543 | 7.510571 |
| 262144 | WAN200 | mixed | 64 | 8.4273 | 15.015423 |
| 1048576 | LAN | insert | 16 | 2.5726 | 4.621569 |
| 1048576 | LAN | insert | 32 | 4.7224 | 9.239432 |
| 1048576 | LAN | insert | 64 | 9.9042 | 18.475150 |
| 1048576 | LAN | delete | 16 | 1.2754 | 2.889132 |
| 1048576 | LAN | delete | 32 | 2.2651 | 5.776298 |
| 1048576 | LAN | delete | 64 | 4.4860 | 11.550638 |
| 1048576 | LAN | mixed | 16 | 1.4943 | 3.758140 |
| 1048576 | LAN | mixed | 32 | 3.4047 | 7.510656 |
| 1048576 | LAN | mixed | 64 | 6.5386 | 15.015703 |
| 1048576 | WAN200 | insert | 16 | 3.4776 | 4.621589 |
| 1048576 | WAN200 | insert | 32 | 5.8196 | 9.239438 |
| 1048576 | WAN200 | insert | 64 | 11.4178 | 18.475175 |
| 1048576 | WAN200 | delete | 16 | 1.4974 | 2.889107 |
| 1048576 | WAN200 | delete | 32 | 2.8483 | 5.776327 |
| 1048576 | WAN200 | delete | 64 | 5.9760 | 11.550569 |
| 1048576 | WAN200 | mixed | 16 | 2.8267 | 3.758166 |
| 1048576 | WAN200 | mixed | 32 | 4.6115 | 7.510616 |
| 1048576 | WAN200 | mixed | 64 | 9.2109 | 15.015683 |
| 4194304 | LAN | insert | 16 | 3.0555 | 4.621573 |
| 4194304 | LAN | insert | 32 | 5.6505 | 9.239444 |
| 4194304 | LAN | insert | 64 | 7.1620 | 18.475195 |
| 4194304 | LAN | delete | 16 | 2.6457 | 2.889154 |
| 4194304 | LAN | delete | 32 | 3.2673 | 5.776310 |
| 4194304 | LAN | delete | 64 | 4.9620 | 11.550572 |
| 4194304 | LAN | mixed | 16 | 1.5600 | 3.758144 |
| 4194304 | LAN | mixed | 32 | 2.8950 | 7.510652 |
| 4194304 | LAN | mixed | 64 | 7.9987 | 15.015685 |
| 4194304 | WAN200 | insert | 16 | 2.1374 | 4.621579 |
| 4194304 | WAN200 | insert | 32 | 7.2652 | 9.239463 |
| 4194304 | WAN200 | insert | 64 | 14.1274 | 18.475214 |
| 4194304 | WAN200 | delete | 16 | 0.9191 | 2.889120 |
| 4194304 | WAN200 | delete | 32 | 3.0796 | 5.776297 |
| 4194304 | WAN200 | delete | 64 | 7.1271 | 11.550586 |
| 4194304 | WAN200 | mixed | 16 | 2.7680 | 3.758095 |
| 4194304 | WAN200 | mixed | 32 | 5.2591 | 7.510697 |
| 4194304 | WAN200 | mixed | 64 | 9.9766 | 15.015765 |

## Genuine initial RR22 (bootstrap LAN)

| Real N per party | O0 size | RR22 wrapper (s) | Native core (s) | RR22 total sent MB |
|---:|---:|---:|---:|---:|
| 262144 | 131072 | 2.0174 | 0.6961 | 8.675682 |
| 1048576 | 524288 | 8.5438 | 2.4284 | 34.744930 |
| 4194304 | 2097152 | 48.4212 | 13.0109 | 138.021474 |

Only 192 actual bucket caches per party were constructed and exchanged. No inactive polynomial construction, coefficient encryption, cache exchange, sixteen-copy allocation or sixteen-process performance is claimed.

The raw audit recomputed all 111 complete intersections and compared size/SHA256 fingerprints. Every raw initial input hash matches the progress manifest. Prepared samples were checked against all real colliders and polynomial roots.

There are 1 within-session sample(s) per cell. One sample is a pilot, with no variance or confidence-interval claim. Different N uses fresh keys; equal work does not guarantee identical elapsed time.

Wire bytes include application framing, base64/JSON, evaluations, OT and synchronization in the stated interval; TCP/IP headers and retransmissions are excluded. The initial and readiness traffic are separate from online update traffic.

Raw summary notes retain generic descriptions of earlier optional profiles. The selected configuration, measurement_scope and online_only counters define this prepared run; readiness and local preparation are excluded from online_only. Later source clarifies those generic notes without changing recorded measurements.

Paillier1024 is the explicitly selected legacy profile. This is functional/performance evidence, not a security proof. The public future-coverage declaration is an extra controlled-benchmark disclosure.

Reproduction and accounting: [active-cache guide](../../docs/ACTIVE_PARTITION_EXPERIMENT.md). Full raw inputs remain local; the deterministic input family, seed, selection and raw input hashes are retained for regeneration.
