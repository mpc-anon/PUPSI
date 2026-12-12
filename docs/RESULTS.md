# Data guide and recorded results

The machine-readable index is [examples/catalog.json](../examples/catalog.json).
It identifies each selected dataset, its purpose, primary JSON and report.
Its canonical-JSON SHA256 fingerprints ignore formatting differences, not
changes in data values. The index points to original results rather than
creating another copy of every timing table.

## Which dataset should I use?

| Dataset | Status | Readable report | Primary data |
|---|---|---|---|
| Single-partition demo | Primary correctness example | [Inputs/outputs and screenshots](../examples/single-partition-demo/README.md) | [result.json](../examples/single-partition-demo/result.json) |
| Latest LAN/WAN partitions | Primary performance evidence | [Full stage and update report](../examples/latest-network-20261212/report.md) | [network-comparison.json](../examples/latest-network-20261212/network-comparison.json) |
| Additional local 2^18 LAN/WAN partitions | Primary performance supplement | [Large-partition report](../examples/local18-network-20261212/report.md) | [network-comparison.json](../examples/local18-network-20261212/network-comparison.json) |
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
The current five-dataset index keeps current evidence and useful comparisons
without committing temporary scripts, duplicate source trees or container files.
