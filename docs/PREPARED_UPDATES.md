# Prepared updates: local work, online work and reusable fixtures

This optional profile assumes each owner knows its next update before online
interaction starts, for example while preparing the next daily batch. A simulated
epoch does not wait for a real day. The ordinary full-round measurement remains
available; the new profile separately measures actual local preparation and the
subsequent online interval. No cost is estimated by subtracting independently
maximized timers.

For the proposed variant that keeps a full-set RR22 O0 but materializes only
the active update region, see [active-partition experiment scope](ACTIVE_PARTITION_EXPERIMENT.md).
The measurements on this page still use complete genuine caches.

## What each owner can prepare locally

After a genuine initial RR22 intersection and complete cache exchange:

- Determine its affected buckets and post-update bucket contents.
- Construct freshly padded polynomials and freshly encrypt their coefficients.
- Finish both receiver snapshots: deletion first and its later insertion state.
- Encode candidate items, compute their bucket indices, choose fresh masks and
  encrypt those masks under the known peer public key.
- Precompute mask residues and serialize coefficient messages into their exact
  length-framed wire bytes.

The two owners do this concurrently. They use their own update files and state.
The protocol processes do not receive the harness's peer history or oracle.
Prepared refreshes bind to the owner, public modulus and expected bucket snapshot.
They are consumed once and reject reuse or a stale snapshot.

## The online interval

Both owners finish all the above work, including the receiver insertion snapshot,
then pass a readiness barrier. Online timers start after that barrier. The
following work remains online:

- Publish and install refreshed encrypted buckets in protocol order.
- Evaluate against the peer's newly refreshed cache and send masked evaluations.
- Decrypt received evaluations and perform private matching/OT.
- Maintain the receiver's intersection and finish synchronization.

The update order stays receiver deletion, sender combined refresh, the three
matching phases, receiver merge and final insertion refresh. Locally preparing
future coefficients does not install future state early. No oracle supplies O0.

This backend does not yet pre-garble future circuits or queue all OT PRG/correlation
material. Some fresh input-independent circuit/OT work could be prepared with a
public capacity and strict one-use/session binding; that would require a separate
implementation and measurements. The current results move only the explicitly
listed local work. They do not claim optimal preprocessing or an unmeasured
speedup from those possible extensions.

Per-owner full elapsed = local preparation + readiness synchronization + online
elapsed. The raw records retain all three intervals and all bytes. Online traffic
excludes readiness messages; full traffic includes them. The maximum of each
phase across owners need not sum exactly to the maximum full-round time.

| Per-role field | Meaning |
|---|---|
| `seconds`, `sent_bytes` | Complete current update including local preparation and readiness |
| `local_update_preparation_seconds` | Local work completed before readiness |
| `update_readiness_sync_seconds`, `update_readiness_sent_bytes` | Preparation coordination, separately retained |
| `online_only_seconds`, `online_only_sent_bytes` | Measured interval/messages after both local preparations finish |
| `fully_prepared_update_buckets` | Number of own refreshed buckets prepared before online |
| `prepared_update_example` | First-round synthetic demonstration of one local polynomial/encrypted vector |

Summary rows add `online_update_seconds` (maximum owner online elapsed),
`online_update_communication_MB_decimal` (sum of owner online bytes), and local
preparation/readiness maxima. These are elapsed measurements, not CPU-only timers.
Output sorting and the independent post-run oracle remain outside update timers.

## What can be reused

| Material | Reuse in these experiments |
|---|---|
| Synthetic inputs, candidate pools and routing plan | Saved once; reused for the controlled measurements |
| Resident initialized state and unaffected encrypted caches | Reused throughout the session; affected caches evolve through real updates/inverses |
| Prepared coefficients and wire messages | Prepared once for a particular update and consumed once |
| Exported synthetic polynomial/encryption examples | Can be read repeatedly for explanation; not replayed as fresh benchmark randomness |
| Masks, garbled material and OT state | Fresh/advancing; never rolled back for another measurement |

There is no cross-restart secret-state checkpoint loader. Restarting the roles
does not restore private keys or OT tapes from public examples. Example JSONs
contain public-key data and synthetic polynomial/ciphertext samples, not private
keys, matching masks or OT random tapes. These examples illustrate preparation;
they are not evidence of privacy or a method for reusing one-time material.

The saved example can be inspected repeatedly without reconstructing buckets or
encrypting coefficients. Using the curated example after publication:

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/repo,readonly" pupsi:rr22 /repo/scripts/inspect_prepared_example.py --example /repo/examples/prepared-updates-20261212/examples/N65536-S-prepared-example.json --config /repo/examples/prepared-updates-20261212/N65536/config.json
```

The output shows the bucket, degree, 101 ciphertext coefficients and zero
polynomial evaluations for its real items. This fast fixture inspection reads
saved data; it is not a new PSI execution or a protocol performance measurement.

## Reuse one initialization for LAN and WAN updates

`--reuse-network-session` keeps one live session per initial size. After real
initialization under the first network, it performs the declared LAN update
phase and then the WAN update phase. Every target has a real inverse; logical
inputs return to baseline, while ciphertexts and OT state advance normally.
Network shaping, probes and control barriers occur outside update clocks and
are recorded as benchmark environment setup. This saves rebuilding the complete
initial caches for a second network. It does not claim a second WAN d=0 execution.

The public schedule is an explicit benchmark option, not adaptive routing based
on private input values. Each role records its actual network label per round;
the sender retains the measured phase probes.

## Run the 16/32/64 experiment

From the repository root in PowerShell, after the normal RR22 image build:

```powershell
$PupsiPreparedStamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$PupsiPreparedSuite = 'prepared-updates-' + $PupsiPreparedStamp
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/update_scale_benchmark.py --sizes 16384 65536 262144 --networks LAN WAN200 --offline-updates --reuse-network-session --output "/results/$PupsiPreparedSuite"
if ($LASTEXITCODE -ne 0) { throw 'Prepared update experiment failed' }
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/analyze_update_scale.py --suite "/results/$PupsiPreparedSuite" --output "/results/$PupsiPreparedSuite/analysis"
if ($LASTEXITCODE -ne 0) { throw 'Prepared update audit failed' }
Get-Content "results/$PupsiPreparedSuite/analysis/report.md"
```

Use `--sizes 4096` for a smaller first execution. Each owner changes u=16,32,64
items in insertion-only, deletion-only and mixed cases. Mixed means u/2 deletions
and u/2 insertions. Each component is half common and half owner-private; initial
sets overlap by 50%. There are three target measurements per case/network, each
followed by a real inverse. The full three-size/two-network suite has 162 targets,
162 inverses and three genuine initial states: 327 exact states in total.

`nmax=N+64`, delta=100, m=floor(8*nmax/100). Thus 64 pure insertions fit the size
bound. The bucket count differs slightly from the earlier small-update suite's
`N+1` headroom; keep this configuration distinction in comparisons.

Initial sets and finite candidate pools are committed before one public hash
seed. Deterministic selection then controls touched-bucket counts across sizes:
u distinct affected buckets per owner and u/2 shared affected buckets. This is a
seed-adaptive controlled workload, not unbiased random routing. No seed retries
or silent overflow filtering are performed. The analyzer checks complete outputs,
all cache counts, inverse restoration, measured fields and the public example
polynomial roots, then exports JSON/CSV and an English report.

The legacy Paillier1024 profile and one native RR22 thread/SSP44 remain explicit.
No sixteen-partition estimate is used as an actual measurement.

Optional plotting uses host Python with `requirements-plots.txt`; it is not part
of the protocol runtime image. After a complete raw audit:

```powershell
python -m pip install -r requirements-plots.txt
python scripts/plot_prepared_updates.py --analysis "results/$PupsiPreparedSuite/analysis/analysis.json" --output "results/$PupsiPreparedSuite/figures"
```

The figures separate insertion, deletion and mixed workloads. Online-time curves
show each actual initial size under LAN/WAN. Local-preparation costs are plotted
separately. The communication figure uses one disclosed measured configuration
(`N=2^16`, LAN) to avoid nearly coincident network/size curves; every configuration
is retained in the numeric table. Time whiskers show the observed three-sample
range, not an inferential confidence interval.

## Code map

| Code | Responsibility |
|---|---|
| [Owner preparation and execution](../pupsi/role.py) | Local preparation, one-use/snapshot guards, readiness and online clocks |
| [Channel framing](../pupsi/channel.py) | Identical wire encoding prepared locally before transmission |
| [Experiment harness](../pupsi/experiment.py) | Independent output oracle and separate phase summaries |
| [Benchmark runner](../scripts/update_scale_benchmark.py) | Committed controlled workloads and resident network schedule |
| [Raw analyzer](../scripts/analyze_update_scale.py) | Exact outputs, phase/byte accounting and target-only statistics |
| [Preparation regression tests](../tests/test_update_preparation.py) | Frame equivalence, one-use guards and real LAN/WAN session transition |

To exercise network-transition tests, add NET_ADMIN and set
`PUPSI_BENCHMARK_NETWORK_TEST=1` together with the normal native RR22 binary
environment variable when running the unit suite.
