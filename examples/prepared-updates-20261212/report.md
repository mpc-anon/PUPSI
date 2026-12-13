# Real update-scale measurements: 16, 32 and 64 changes

**COMPLETE actual one-partition suite.**

327 complete intersection states rechecked element by element against independent set intersection.

Each owner runs one arithmetic process; initial RR22 uses one thread per owner. Owners execute concurrently. All updates follow actual RR22 O0 and complete cache exchange. Precomputation and d=0 are excluded from update timers. No cloud or preset intersection.

**Bootstrap bookkeeping:** Legacy resident runner retained the previous final WAN profile during later initializations, despite a LAN config label. Effective bootstrap profiles are inferred and explicitly recorded; update profiles are independently reset/probed and their measurements are unchanged. Published runner now resets/probes before every initialization.

| Network | Actual initial N per party | Workload | Changes u per party | Local prep (s) | Online (s) | Full round (s) | Online bidirectional MB |
|---|---:|---|---:|---:|---:|---:|---:|
| LAN | 16384 | insert | 16 | 1.084679 | 0.756298 | 1.841278 | 4.621510 |
| LAN | 16384 | insert | 32 | 2.268303 | 1.584650 | 3.853073 | 9.239275 |
| LAN | 16384 | insert | 64 | 4.568322 | 3.278275 | 7.846733 | 18.474835 |
| LAN | 16384 | delete | 16 | 1.153584 | 0.410229 | 1.564425 | 2.889043 |
| LAN | 16384 | delete | 32 | 2.227656 | 0.758769 | 2.987083 | 5.776104 |
| LAN | 16384 | delete | 64 | 4.741482 | 1.673256 | 6.415417 | 11.550247 |
| LAN | 16384 | mixed | 16 | 1.106843 | 0.578289 | 1.685521 | 3.758073 |
| LAN | 16384 | mixed | 32 | 2.276628 | 1.151463 | 3.428493 | 7.510477 |
| LAN | 16384 | mixed | 64 | 4.623503 | 2.316026 | 6.940238 | 15.015323 |
| WAN200 | 16384 | insert | 16 | 1.058110 | 1.401378 | 2.528259 | 4.621502 |
| WAN200 | 16384 | insert | 32 | 2.160936 | 2.428990 | 4.664157 | 9.239290 |
| WAN200 | 16384 | insert | 64 | 4.270706 | 4.511038 | 8.850522 | 18.474866 |
| WAN200 | 16384 | delete | 16 | 1.071019 | 0.822093 | 1.972321 | 2.889051 |
| WAN200 | 16384 | delete | 32 | 2.088317 | 1.364527 | 3.533759 | 5.776114 |
| WAN200 | 16384 | delete | 64 | 4.296943 | 2.438789 | 6.816833 | 11.550295 |
| WAN200 | 16384 | mixed | 16 | 1.046657 | 1.347204 | 2.471064 | 3.758053 |
| WAN200 | 16384 | mixed | 32 | 2.106446 | 2.025639 | 4.205991 | 7.510451 |
| WAN200 | 16384 | mixed | 64 | 4.255539 | 3.540051 | 7.876316 | 15.015338 |
| LAN | 65536 | insert | 16 | 1.074175 | 0.788810 | 1.863417 | 4.621557 |
| LAN | 65536 | insert | 32 | 2.215450 | 1.598748 | 3.814292 | 9.239421 |
| LAN | 65536 | insert | 64 | 4.460357 | 3.239158 | 7.700219 | 18.475062 |
| LAN | 65536 | delete | 16 | 1.074312 | 0.412923 | 1.487936 | 2.889114 |
| LAN | 65536 | delete | 32 | 2.142921 | 0.779330 | 2.922740 | 5.776239 |
| LAN | 65536 | delete | 64 | 4.518465 | 1.637217 | 6.156394 | 11.550498 |
| LAN | 65536 | mixed | 16 | 1.057457 | 0.598903 | 1.656820 | 3.758109 |
| LAN | 65536 | mixed | 32 | 2.182835 | 1.179865 | 3.363377 | 7.510567 |
| LAN | 65536 | mixed | 64 | 4.522268 | 2.448397 | 6.971411 | 15.015517 |
| WAN200 | 65536 | insert | 16 | 1.059071 | 1.421849 | 2.556284 | 4.621554 |
| WAN200 | 65536 | insert | 32 | 2.087633 | 2.502558 | 4.665200 | 9.239412 |
| WAN200 | 65536 | insert | 64 | 4.243661 | 4.585587 | 8.891128 | 18.475074 |
| WAN200 | 65536 | delete | 16 | 1.039549 | 0.837315 | 1.957699 | 2.889110 |
| WAN200 | 65536 | delete | 32 | 2.097660 | 1.363895 | 3.542645 | 5.776228 |
| WAN200 | 65536 | delete | 64 | 4.243205 | 2.474503 | 6.798876 | 11.550526 |
| WAN200 | 65536 | mixed | 16 | 1.053422 | 1.346258 | 2.480583 | 3.758136 |
| WAN200 | 65536 | mixed | 32 | 2.097998 | 2.033731 | 4.212644 | 7.510597 |
| WAN200 | 65536 | mixed | 64 | 4.312021 | 3.608002 | 8.000787 | 15.015571 |
| LAN | 262144 | insert | 16 | 1.069185 | 0.904717 | 1.974003 | 4.621539 |
| LAN | 262144 | insert | 32 | 2.227591 | 1.782175 | 4.010119 | 9.239301 |
| LAN | 262144 | insert | 64 | 4.415944 | 3.733361 | 8.149960 | 18.474880 |
| LAN | 262144 | delete | 16 | 1.059639 | 0.544863 | 1.605187 | 2.889068 |
| LAN | 262144 | delete | 32 | 2.207507 | 0.877424 | 3.085567 | 5.776155 |
| LAN | 262144 | delete | 64 | 4.486154 | 1.860702 | 6.347391 | 11.550309 |
| LAN | 262144 | mixed | 16 | 1.071094 | 0.666685 | 1.738457 | 3.758093 |
| LAN | 262144 | mixed | 32 | 2.170669 | 1.287385 | 3.458729 | 7.510500 |
| LAN | 262144 | mixed | 64 | 4.384004 | 2.734615 | 7.119091 | 15.015413 |
| WAN200 | 262144 | insert | 16 | 1.051150 | 1.416241 | 2.544311 | 4.621540 |
| WAN200 | 262144 | insert | 32 | 2.109134 | 2.823773 | 5.011937 | 9.239311 |
| WAN200 | 262144 | insert | 64 | 4.269258 | 5.039879 | 9.361154 | 18.474892 |
| WAN200 | 262144 | delete | 16 | 1.052658 | 0.823484 | 1.957007 | 2.889048 |
| WAN200 | 262144 | delete | 32 | 2.086864 | 1.515914 | 3.683764 | 5.776167 |
| WAN200 | 262144 | delete | 64 | 4.287831 | 2.876535 | 7.245116 | 11.550290 |
| WAN200 | 262144 | mixed | 16 | 1.102800 | 1.483781 | 2.667415 | 3.758060 |
| WAN200 | 262144 | mixed | 32 | 2.193796 | 2.175989 | 4.423871 | 7.510506 |
| WAN200 | 262144 | mixed | 64 | 4.294968 | 4.198356 | 8.574175 | 15.015359 |

u is deletions plus insertions PER PARTY. Insertion/deletion workloads change u elements; mixed workloads delete u/2 and insert u/2. Each component is half shared and half owner-private. The three kinds are distinct curves.

Each mean uses three target rounds within a session, each followed by a real inverse returning to the logical baseline. Keys/randomness/OT state advance normally. Error ranges describe those samples, not independent-key confidence intervals.

Full-round elapsed includes current-batch polynomial reconstruction, fresh encryption, evaluation, decryption, matching/OT, transfers, waiting, synchronization and incremental output maintenance. In the explicitly prepared profile, the separately measured online interval excludes locally completed preparation as defined below. Full sorted output serialization and the independent harness oracle are outside timers. CPU-only computation is not separately measured. MB=10^6 serialized application bytes, excluding TCP/IP headers, ACKs and retransmissions.

## Workload control and bounds

Initial sets and finite candidate pools are committed before a single public hash seed. A deterministic greedy selection then chooses distinct affected buckets at every initial size; seed failures are preserved, not retried. This is an explicitly seed-adaptive controlled workload, not an unbiased random-update distribution. The same histories/public routing seed are used across network profiles, while session keys and cryptographic coins are fresh.

nmax=N+64 supports actual pure insertion of 64 elements; delta=100 and m=floor(8*nmax/100). These bucket counts differ slightly from the earlier small-update suite using nmax=N+1. Touched bucket count per owner equals u; the two owners' affected bucket sets overlap by u/2. All selected changed elements occupy distinct relevant buckets. Raw capacity/state checks and exact output comparisons are retained.

## Explicit update preparation boundary and cache reuse

When offline_update_preparation is true, both owners finish current-update padded polynomials, fresh coefficient encryption, candidate hashes/bucket indices, masks and mask encryption, and coefficient-message serialization BEFORE a readiness barrier. This includes the receiver's later insertion snapshot. Online clocks start only after this barrier. New online message-dependent evaluation, decryption, matching/OT, cache publication/installation and incremental result maintenance remain online.

Each owner's full round equals its local preparation + readiness synchronization + online elapsed. These are separately measured, not estimated by subtracting independently maximized components. Readiness traffic is separately retained; online communication excludes it, while full communication retains it. Independently maximizing each phase across owners need not make the three reported phase maxima sum exactly to the full-round maximum.

With reuse_network_session enabled, each size initializes ONCE under the first network, then performs the public LAN/WAN update phases in the same resident session. Logical inputs return to baseline through real inverses. Cache state, keys and evolving OT state persist; there is no snapshot rollback or reuse of one-time masks. Environment shaping/probes and their control barriers are outside update clocks and recorded as benchmark control, not protocol work. No second-network d=0 measurement is claimed for this new suite.

Prepared coefficient bundles bind to the owner, key and expected bucket snapshot and are consumed once. Synthetic example JSONs show one prepared polynomial/encrypted vector per owner for illustration; repeated viewing is allowed, but the live measurements do not replay the same random materials. Secret keys, mask values and OT tapes are not exported. Inputs, public routing and untouched initial caches can be reused across targets. Cross-restart secret-state/cache persistence is not implemented.

The original summary notes are generic descriptions of default/legacy branches, not an execution trace. For this prepared profile, offline_update_preparation, the explicit per-role boundary fields and the corresponding summary columns define the actual timing scope.

Paillier1024 is an explicit legacy performance profile, not 128-bit computational-security evidence. RR22 SSP44 and one native thread. Container-local tc netem: LAN target RTT 0.2 ms/1000 Mbit/s, WAN200 target RTT 80 ms/200 Mbit/s. No sixteen-partition projection or global performance claim is made.

## Figures and reusable synthetic examples

![Prepared online update times](figures/fig_prepared_online_updates.png)

![Separately measured local preparation](figures/fig_update_local_preparation.png)

![Online application communication](figures/fig_update_online_communication.png)

The time figures separate the three workload types, retain all three initial
sizes, and show observed three-sample ranges. Communication deliberately uses one
recorded configuration (N=2^16, LAN); all configurations are in
[analysis.json](analysis.json) and [updates.csv](updates.csv).
The [figure captions](figures/CAPTIONS.md) define exactly what is plotted.

Prepared examples: [sender at N=2^16](examples/N65536-S-prepared-example.json),
[receiver at N=2^16](examples/N65536-R-prepared-example.json). These synthetic
files show actual own-bucket contents, 101 padded polynomial coefficients,
101 pre-encrypted coefficients and the public modulus. The raw analyzer verifies
the advertised real roots and ciphertext ranges. Repeatedly viewing the examples
does not replay them as fresh measurements. No private key, matching mask values
or OT tapes are included.

The [saved example inspection](examples/inspection.json) shows degree 100,
101 encrypted coefficients, plaintext/ciphertext previews and zero evaluations
for all listed real roots. Use `scripts/inspect_prepared_example.py` with the
example/config paths to read and check this saved fixture repeatedly. It is
not a fresh protocol execution or an online performance measurement.

Reproduce using the [prepared-update guide](../../docs/PREPARED_UPDATES.md).
[Validation](validation.json), [runtime](measurement-runtime.json),
[image identity](runtime-image.json), [source/runner plan](plan.json) and
[analysis provenance](analysis-provenance.json) are retained. The protocol
source snapshot used during measurement is preserved in the local export;
protocol modules matched the December 12 export candidate at that time.
The current source also includes the December 13 opt-in reduced-cache profile
and shared-helper cleanup; these earlier timings were not rerun or relabeled.
The runner additionally fixes per-size bootstrap-network reset; the
original measured runner hash is retained. The first bootstrap was LAN; later
bootstraps retained WAN despite the original LAN configuration label. Effective
bootstrap environments are annotated from the recorded public qdisc schedule,
not presented as new per-size probes. All update phases were independently reset
and probed. No update timing/traffic cell was changed by this metadata correction;
these initializer values are not a new LAN initialization table.
Git/OS line-ending normalization may change file hashes after a fresh checkout.

The [exact measured Python source archive](measured-source.zip) and its
[SHA256 manifest](source-archive.json) preserve the pre-cleanup modules, runners
and tests. Follow the [recorded-source rebuild guide](../../docs/RECORDED_SOURCE.md)
to create a minimal separate Docker context, avoiding leftover current modules.
The pinned native sources/dependency manifests remain in the repository.

The measured source passed [39 prelaunch unit tests](unit-tests.log). The
published bootstrap reset fix passed [40 tests including its regression](bootstrap-fix-tests.log).

Compact summary flags are not replacements for the large raw intersections.
Those arrays and input histories remain in ignored local results/export packages.
The repository checker rechecks compact statistics and the public synthetic
example roots; it does not reconstruct omitted 327 raw intersection arrays.
