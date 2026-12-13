# Controlled online updates at real N = 2^18, 2^20 and 2^22

Native RR22 uses the complete real input pair at each N. Each owner prepares only 192 actual queried bucket caches, containing all real colliders. Unqueried caches remain unmaterialized. Both owners prepare current-update material before a mutual-ready boundary; only subsequent interaction is timed below.

**Pilot:** one sample per cell, fresh keys per size, one arithmetic process and one native RR22 thread per owner. Parties execute concurrently. These are elapsed times including communication and waiting, not CPU-only computation or a sixteen-process measurement.

## LAN: online elapsed seconds

| Update | Changes per party | N = 2^18 | N = 2^20 | N = 2^22 |
|---|---:|---:|---:|---:|
| insert | 16 | 2.0437 | 2.5726 | 3.0555 |
| insert | 32 | 4.6538 | 4.7224 | 5.6505 |
| insert | 64 | 9.8777 | 9.9042 | 7.1620 |
| delete | 16 | 1.1292 | 1.2754 | 2.6457 |
| delete | 32 | 2.3551 | 2.2651 | 3.2673 |
| delete | 64 | 4.8466 | 4.4860 | 4.9620 |
| mixed | 16 | 1.5416 | 1.4943 | 1.5600 |
| mixed | 32 | 3.2735 | 3.4047 | 2.8950 |
| mixed | 64 | 6.6101 | 6.5386 | 7.9987 |

## WAN200: online elapsed seconds

| Update | Changes per party | N = 2^18 | N = 2^20 | N = 2^22 |
|---|---:|---:|---:|---:|
| insert | 16 | 2.9593 | 3.4776 | 2.1374 |
| insert | 32 | 5.7399 | 5.8196 | 7.2652 |
| insert | 64 | 10.9194 | 11.4178 | 14.1274 |
| delete | 16 | 1.6732 | 1.4974 | 0.9191 |
| delete | 32 | 3.2086 | 2.8483 | 3.0796 |
| delete | 64 | 5.6207 | 5.9760 | 7.1271 |
| mixed | 16 | 2.6103 | 2.8267 | 2.7680 |
| mixed | 32 | 4.7543 | 4.6115 | 5.2591 |
| mixed | 64 | 8.4273 | 9.2109 | 9.9766 |

## Online communication

The range below spans all three real N values and both network profiles. Values are measured sums of sent application bytes, including coefficient refresh, evaluation, matching/OT and framing. Local precomputation does not remove the later transmission of fresh coefficients.

| Update | Changes per party | Minimum MB | Maximum MB |
|---|---:|---:|---:|
| insert | 16 | 4.621524 | 4.621589 |
| insert | 32 | 9.239370 | 9.239463 |
| insert | 64 | 18.475003 | 18.475214 |
| delete | 16 | 2.889107 | 2.889154 |
| delete | 32 | 5.776125 | 5.776327 |
| delete | 64 | 11.550388 | 11.550638 |
| mixed | 16 | 3.758068 | 3.758166 |
| mixed | 32 | 7.510522 | 7.510697 |
| mixed | 64 | 15.015423 | 15.015765 |

Mixed u means u/2 deletions plus u/2 insertions per party. Every party touches exactly u distinct buckets; the two affected sets overlap by u/2. Delta = 100. Bucket IDs may differ across N. Actual initial sets overlap in N/2 items; complete intersections are maintained.

The experiment tests fixed-work update behavior. Single-session samples do not establish exact N-independence, sixteen-way throughput or full-cache memory behavior. Do not compare these timings directly with another day or configuration as an optimization speedup.

The raw audit independently recomputed all 111 full intersections and checked their size/SHA256 fingerprints, all initial input hashes, global bucket capacity, prepared sample roots, phase clocks and bytes. The public checker rechecks the curated records; raw large initial files are retained locally and are reproducible from the saved generator/seed/selection.

Read the [full table and genuine initial RR22 costs](report.md), [CSV](online-updates.csv), [analysis JSON](analysis.json), [validation](validation.json), [configuration and Docker commands](../../docs/ACTIVE_PARTITION_EXPERIMENT.md), and [exact measured source rebuild instructions](../../docs/RECORDED_SOURCE.md).

Source/runtime: [measured Python archive](measured-source.zip), [checksum](source-archive.json), [measurement runtime](measurement-runtime.json), [publication differences](publication-provenance.json). Paillier1024 remains the explicitly selected legacy performance profile. Public future bucket coverage is an additional controlled-benchmark disclosure, not a privacy proof.
