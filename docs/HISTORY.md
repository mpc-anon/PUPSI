# Earlier experiments and removed development material

## December 13 runner cleanup

The additional unused `pupsi/paperbench.py` cloud-oriented batch sweep was
retired during the reader-guide cleanup. No current runner or test imports it.
Its [previous source](https://github.com/mpc-anon/PUPSI/blob/b9aa307cf4e17c6a0f2c9acb097ff7719f647a82/pupsi/paperbench.py)
and measurement-time source archives preserve it. Historical source-hash
manifests remain unchanged. The original cloud protocol in `role.py`, its
`python -m pupsi.experiment` entry point, `Dockerfile` and cloud tests remain.

The obsolete cloud-first `scripts/compare_same_buckets.py` and its dedicated
`analyze_same_buckets.py`, plus the superseded `analyze_rr22_mixed.py`, were
retired. Their unchanged shared reader, fixture-ID and independent routing
functions now live in [evidence_helpers.py](../scripts/evidence_helpers.py).
Current callers use that module instead of importing old executable studies.
The old files remain available in [the previous source revision](https://github.com/mpc-anon/PUPSI/tree/73bc51f2a3e4dba4875e961d0d1a2833c3aa9b4b/scripts),
and were backed up locally with byte hashes before removal. No selected measured
dataset, native source/license, protocol test or original cloud backend was removed.

The main tree is curated around the current RR22 initialization, cached updates and single-partition model. Earlier measured results are historical evidence, not relabeled as invalid or overwritten by new numbers. Development smoke runs retain their original limitations.

The complete pre-cleanup tree is preserved at commit [81045ab](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478). This includes the original long README, older Docker analysis recipe, raw datasets, figures, source snapshots and runners. Cleanup does not rewrite Git history.

| Removed from the current tree | Files | Historical access |
|---|---:|---|
| Dockerfile.analysis | 1 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/Dockerfile.analysis) |
| examples/batch-updates-cloud-20261211 | 12 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/batch-updates-cloud-20261211) |
| examples/fixed-delta-scale-20261211 | 10 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/fixed-delta-scale-20261211) |
| examples/measurements.json | 1 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/measurements.json) |
| examples/o0-small-20261211 | 2 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/o0-small-20261211) |
| examples/offline-4096-65536-20261211 | 5 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/offline-4096-65536-20261211) |
| examples/offline-d0-updates-20261211 | 6 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/offline-d0-updates-20261211) |
| examples/offline-updates5121024-20261211 | 9 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/offline-updates5121024-20261211) |
| examples/optimization-screening-20261211 | 145 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/optimization-screening-20261211) |
| examples/paper-local-20261210 | 556 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/paper-local-20261210) |
| examples/pipeline-screening-20261211 | 140 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/pipeline-screening-20261211) |
| examples/reports | 6 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/reports) |
| examples/rr22-mixed-small-20261211 | 11 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/rr22-mixed-small-20261211) |
| examples/same-buckets-controlled-20261211 | 10 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/same-buckets-controlled-20261211) |
| examples/worker-screening-20261211 | 132 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/examples/worker-screening-20261211) |
| requirements-analysis.txt | 1 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/requirements-analysis.txt) |
| scripts (superseded experiment runners) | 24 | [Browse](https://github.com/mpc-anon/PUPSI/tree/81045ab288450d8ef2780b5f1745fa7b25ca3478/scripts) |

## Reproduce an earlier result

Use a separate clone at commit `81045ab288450d8ef2780b5f1745fa7b25ca3478` or the source commit recorded by the experiment. Keep the archived input/configuration/source hashes together. Do not run old analyzers on new output and assume identical semantics.

The local cleanup also created an external ZIP of the entire tracked pre-cleanup tree and a per-file SHA256 removal manifest. These backup files are outside the main repository; historical access does not depend on checking them into the curated tree.

Current selected reports and logs remain under examples. All pupsi protocol modules, tests, the native RR22 bridge, pinned upstream archives and dependency licenses were retained. No private keys, OT tapes or credentials are part of the archive.

## Superseded LAN-only partition report

The earlier single-partition-20261212 folder was replaced in the main tree by
latest-network-20261212, which measures the latest code under both LAN and
WAN200. The [original LAN-only report and source](https://github.com/mpc-anon/PUPSI/tree/50efeda68136e0dd62fe63cc540628e40a078ac4/examples/single-partition-20261212)
remain in Git history. The refresh also exports a local ZIP of the superseded
report before removal. Its measurements are preserved, not relabeled as new.

## Older worker-pool and cloud convenience runners

The main tree now starts with the readable one-partition demo and latest
LAN/WAN measurements. The following earlier special-purpose evidence remains
in [commit ebbf7aa](https://github.com/mpc-anon/PUPSI/tree/ebbf7aa1b4f3ef8f4e8f6d7ab21b4387fa437dc0):

- [Actual sixteen-worker initialization](https://github.com/mpc-anon/PUPSI/tree/ebbf7aa1b4f3ef8f4e8f6d7ab21b4387fa437dc0/examples/initial-parallel16-20261211)
- [Sixteen-worker functional verification](https://github.com/mpc-anon/PUPSI/tree/ebbf7aa1b4f3ef8f4e8f6d7ab21b4387fa437dc0/examples/release16-20261211)
- [Their experiment runners/analyzers and original cloud convenience launchers](https://github.com/mpc-anon/PUPSI/tree/ebbf7aa1b4f3ef8f4e8f6d7ab21b4387fa437dc0/scripts)

The protocol's worker-pool implementation/tests and original cloud baseline
remain in the current source. Only superseded top-level experiment material
was retired. A local byte-preserving ZIP was saved before removal.
