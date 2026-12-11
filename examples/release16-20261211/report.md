# Sixteen-worker release verification

Each party uses 16 owner-local worker processes. Local polynomial construction and fresh encryption are precomputed; online d=0 performs native RR22 and exchanges all prepared buckets. Updates reuse current caches and replace only affected buckets.

All 28 tests passed in the recorded release. The end-to-end check used 4,096 elements per party and 327 buckets, verified sixteen actual worker PIDs per owner, full peer caches, no cloud and no oracle-supplied O0. Both initial and post-update intersections were checked element by element. The update deleted eight and inserted eight elements per party.

This loopback run is a functional verification, not a replacement for the shaped-LAN performance samples. Reproduction commands are in the main README and scripts/verify_16_workers.py. RR22 SSP40 and legacy Paillier-1024 are experimental profiles. Cross-process-restart cache persistence and 2^18/2^20 measurements are not included.
