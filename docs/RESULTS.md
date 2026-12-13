# Data guide and recorded results

For current manuscript figures, parameters and evidence boundaries, see the
[paper/artifact map](PAPER_ARTIFACT_MAP.md).

The machine-readable index is [examples/catalog.json](../examples/catalog.json).
It identifies each selected dataset, its purpose, primary JSON and report.
Its canonical-JSON SHA256 fingerprints ignore formatting differences, not
changes in data values. The index points to original results rather than
creating another copy of every timing table.

## Which dataset should I use?

| Dataset | Status | Readable report | Primary data |
|---|---|---|---|
| Single-partition demo | Primary correctness example | [Inputs/outputs and screenshots](../examples/single-partition-demo/README.md) | [result.json](../examples/single-partition-demo/result.json) |
| Full-input active-cache updates | Controlled online pilot; one sample/cell | [Cross-size online comparison](../examples/active-cache-20261213/comparison.md) | [analysis.json](../examples/active-cache-20261213/analysis.json) |
| Attributed published comparison | Deletion: LMR26 Table 4; insertion fallback: original BMSTZ24, text only | [Figures and scope](../examples/published-comparison-20261213/README.md) | [Selected values](../examples/published-comparison-20261213/paper-baselines.json), [ratios](../examples/published-comparison-20261213/paper-ratios.json) and [insertion text analysis](../examples/published-comparison-20261213/paper-insertion-analysis.json) and [selection/archive policy](../examples/published-comparison-20261213/paper-selection.json) |
| Latest LAN/WAN partitions | Primary performance evidence | [Full stage and update report](../examples/latest-network-20261212/report.md) | [network-comparison.json](../examples/latest-network-20261212/network-comparison.json) |
| Additional local 2^18 LAN/WAN partitions | Primary performance supplement | [Large-partition report](../examples/local18-network-20261212/report.md) | [network-comparison.json](../examples/local18-network-20261212/network-comparison.json) |
| Prepared 16/32/64-element updates | Prepared-update performance evidence | [Separate local/online/full costs](../examples/prepared-updates-20261212/report.md) | [analysis.json](../examples/prepared-updates-20261212/analysis.json) |
| Single-process algorithm comparison | Historical before/after comparison | [Original report](../examples/single-eval-optimization-20261212/report.md) | [comparison.json](../examples/single-eval-optimization-20261212/comparison.json) |
| Full native RR22 reruns | Historical direct comparison | [Original comparison](../examples/small-updates-vs-rr22-20261211/rr22-comparison.md) | [rr22-comparison.json](../examples/small-updates-vs-rr22-20261211/rr22-comparison.json) |

The primary datasets answer different questions: the tiny demo shows
exact behavior; the LAN/WAN suites measure costs. The historical comparisons
retain their original configurations and source hashes. A code change does
not retroactively improve their numbers. The [history index](HISTORY.md)
keeps older studies/source snapshots accessible without crowding the main tree.

## Demo files

| File | Meaning |
|---|---|
| `inputs.json` | Readable initial set and every minus/plus batch for S and R |
| `label-map.json` | Deterministic mapping from demo letters to canonical 128-bit protocol IDs |
| `result.json` | Every post-update S/R set, expected intersection and actual R output |
| `inputs-outputs.md` | The same result presented as a table |
| `console.log` | Actual portable-runner console output |
| `raw/S-input.json`, `raw/R-input.json` | Separate inputs provided to the roles |
| `raw/S-metrics.json`, `raw/R-metrics.json` | Original per-role records; only R contains intersections |
| `raw/config.json`, `raw/summary.json` | Public configuration, stage rows, exits and protocol-source fingerprints |
| `screenshots/` | Unedited Docker Desktop captures and original image hashes |

Screenshots are explicitly identified as earlier invocations of the same
case or as saved-result audits. Their timings are not substituted into the
portable runner's records. Secret keys and OT random tapes are not exported.

## LAN/WAN JSON fields

| Array in `network-comparison.json` | Interpretation |
|---|---|
| `network_evidence` | Configured profile and observed RTT/payload probes |
| `measured_stages` | Actual local precomputation, setup bytes, online d=0 and its RR22 core submeasurement |
| `measured_updates` | Actual local case means, communication and three elapsed samples |
| `ideal_initial_projections` | Assumed sixteen-partition initial-stage references and summed bytes |
| `ideal_update_projections` | Assumed balanced global workloads and costs derived from measured local cases |

`measured` and `ideal` must stay distinct in paper tables. A time reference
from one local process is not an observed sixteen-instance wall time or pure
CPU time. Multiplying bytes by sixteen estimates traffic unless sixteen
transmissions were actually performed. Extra global coordination, routing,
shared bandwidth and random-update imbalance are not measured.

The profile subfolders contain plans, public configurations, probes, console
logs and compact state summaries. The full large-run input histories and
per-role intersection arrays are in ignored local `results` folders / export
packages, not all committed here. **Do not pass these compact example folders
as full raw suites to `analyze_single_partition.py`.** First create a new full
suite using the [reproduction guide](EXPERIMENT_GUIDE.md), then analyze that
output. The original suite records 124 exact raw-output checks, and the
additional local 2^18 suite records 62. These are run-time claims with
saved validation/logs; the repository checker does not recreate omitted data.

## Prepared-update profile

The [prepared-update report](../examples/prepared-updates-20261212/report.md)
uses the explicitly different [known-update preparation model](PREPARED_UPDATES.md).
It records real local preparation, readiness coordination, online work and full
rounds. It does not relabel the earlier full-round numbers as online-only results.
Its `measured_updates` array has 54 cells: two networks, three initial sizes,
three update types and three update budgets, each with three target samples.
Every target is followed by a real inverse. Three real initial states plus
162 target states and 162 inverse states give 327 exact raw-output checks.

The initial caches are built once per size and remain resident across both
network phases; OT state continues normally. There is no second-network initial
PSI measurement in this suite. Each per-round preparation bundle is fresh and
consumed once. Synthetic example JSONs show actual polynomial coefficients,
encrypted coefficients and public moduli; their roots are checked independently.
The examples contain no private key, matching masks or OT tapes. They can be
viewed repeatedly but are not replayed to manufacture fresh performance samples.

Compact summaries, public examples and figures are committed; the complete large
intersection arrays and per-role histories remain in ignored raw results/export
packages. The repository checker rechecks all 327 compact states/statistics and
the public example roots, not those omitted full intersection arrays.

## Units and timing boundaries

- N and u are per party; u is deletions plus insertions. Both-party changes
  total 2u. Local add1/delete1/mixed2/mixed4 mean 1/1/2/4 changes per party.
- Times are seconds of elapsed protocol execution, including local messages,
  waits and synchronization. Use the slower owner. Full output sorting and
  the independent oracle are outside update time.
- Precomputation includes own initial representation/encryption and primitive
  setup. Online d=0 includes real RR22 and full cache exchange. Later updates
  include their own fresh construction/encryption, matching/OT and O maintenance.
- MB means 10^6 application bytes, including serialization/framing and native
  RR22 stream bytes. TCP/IP headers, ACK packets and retransmissions are excluded.
- RR22 core is part of d=0, not another value to add to d=0. Independently
  maximized preparation/online columns need not sum to the maximum full round.
- Update means have three within-session samples; inverse rounds are actual
  state-restoring operations with advancing cryptographic state. They are not
  three independent-key trials or an inferential confidence interval.

The Paillier1024 performance profile is explicit legacy opt-in, not overall
128-bit computational security. Tests and screenshots establish tested
functional behavior, not privacy, composition or optimality.

## Verify the published artifacts

From the repository root after building the current image:

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/repo,readonly" pupsi:rr22 scripts/check_repository.py --root /repo
```

The repository is mounted because examples/docs are intentionally excluded
from the runtime image. No host Python installation is needed. The checker:

1. Checks catalog fingerprints and local documentation file links.
2. Reconstructs all five demo intersections from readable histories, checks
   the actual raw R IDs/outputs, source/input provenance, caches and screenshots.
3. Checks all 186 compact network summary states, case means, profile/source
   consistency and the arithmetic of the ideal projection tables.
4. Checks 327 prepared-update compact states, target statistics, timing/traffic
   scope, network schedule and synthetic polynomial roots.

Its output deliberately reports `large_run_raw_intersections_rechecked=false`.
That means omitted large raw arrays were not revalidated by this command; it
does not contradict the earlier complete run-time checks. To repeat those
checks, run the full protocol suite and its analyzer on the resulting raw data.
An artifact check is not a replacement for a protocol execution or unit tests.

For an optional report file, add a results mount and `--output`:

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/repo,readonly" --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/check_repository.py --root /repo --output /results/repository-check.json
```

## Keep future data tidy

Use a fresh ignored results directory for every run. Preserve raw inputs,
role metrics, configurations, source hashes and restoration rounds together.
After validation, select one report/primary JSON and the necessary supporting
records for a published example. Add its scope/status/fingerprint to the
catalog and update links. Preserve an old result's original version when
replacing its main entry; do not mix different configurations in one table.

Keep failed/partial runs separately and label them. Do not hide failures,
reselect a convenient hash seed or fill unmeasured rows with projected values.
Full large raw exports can remain outside the main tree; disclose their absence.
The catalog keeps current evidence and useful comparisons
without committing temporary scripts, duplicate source trees or container files.

## Full-input active-cache pilot

[The cross-size table](../examples/active-cache-20261213/comparison.md) uses
genuine RR22 inputs of N=2^18/20/22 per party. Only the 192 actually queried
bucket caches are constructed/encrypted. This is not a complete-cache memory or
initialization measurement. Updates use u=16/32/64, delta=100 and equal affected
bucket/overlap counts across N, with local preparation and readiness outside
online timing. Communication is actual bidirectional sent bytes, including
precomputed coefficients when transmitted online.

| File | Meaning |
|---|---|
| `comparison.md` | Side-by-side online time across N; one communication range table |
| `report.md`, `initial-RR22.json` | Full per-cell table and actual initial RR22 wrapper/core time and bytes |
| `online-updates.csv`, `analysis.json` | Per-party/combined online elapsed, measured bytes and separate local preparation |
| `N*/config.json`, `N*/summary.json`, `N*/*-metrics.json` | Coverage, real RR22 input sizes, receiver full-output fingerprints, clocks/bytes and source hashes |
| `N*-coverage.json`, `N*-bootstrap-network.json` | Controlled affected buckets and actual initial network probes |
| `progress.json` | Hashes of all six original full input files; those large raw files remain local |
| `validation.json` | Separate raw audit: 111 full-intersection fingerprints, six input hashes, global capacity and 81 sample roots |
| `measured-source.zip`, `source-archive.json` | Exact measurement-time Python source and its checksum |
| `publication-provenance.json` | Subsequent harness-only memoization/note clarification and current-source test scope |

Every cell has one within-session sample. No confidence interval or exact
N-independence is established. The independent raw audit reconstructs every
complete intersection; the routine repository checker verifies the curated
records and does not re-read the omitted large inputs. Use the
[Docker experiment guide](ACTIVE_PARTITION_EXPERIMENT.md) and
[recorded-source rebuild guide](RECORDED_SOURCE.md) for reproduction.
