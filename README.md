# PUPSI: Private Set Intersection with Local Polynomial Refreshes

Research reference implementation of **Updatable Private Set Intersection via
Local Polynomial Refreshes**. The current experiment profile precomputes
bucket representations, computes the initial intersection with native RR22,
exchanges full encrypted caches, and maintains the intersection with local
updates. Only the designated receiver obtains the intersection.

## Read first

- [Start with a real single-partition example: inputs, outputs and screenshots](examples/single-partition-demo/README.md)
- [Experiment plan and exact stage accounting](docs/EXPERIMENT_PLAN.md)
- [Docker reproduction guide](docs/EXPERIMENT_GUIDE.md)
- [Single-process measurements and the ideal sixteen-partition model](docs/SINGLE_PARTITION_MODEL.md)
- [Recorded results and their measurement scope](docs/RESULTS.md)
- [Protocol implementation and verification boundaries](PROTOCOL_REVIEW.md)

## Three separate costs

| Stage | Included work | Reported separately |
|---|---|---|
| Precomputation | Initial bucket polynomials and fresh coefficient encryption; keys and base OT | Preparation time and setup traffic |
| Online d=0 | Native RR22 computes O0; both parties exchange complete encrypted caches | Initial online time and communication |
| Updates d>=1 | Refresh affected buckets; masked evaluation, decryption, private matching/OT and incremental intersection maintenance | Full round time and update communication |

Both parties execute concurrently. An update uses the real O0 and caches
established in that session. Current-batch polynomial construction and
reencryption are included in update cost. State reuse is within-session;
restoring secret protocol state across process restarts is not implemented.

The selected performance model measures one arithmetic process per party
on N/16 elements and uses that local elapsed value as the **ideal balanced
sixteen-partition reference**. Communication is the sum of assumed partition
traffic. Neither time is divided by sixteen or by two. These are projected
global costs, not a measured global execution. Local elapsed time includes
communication and waits. Copying cache bytes does not validate sixteen
different inputs, independent sessions or global composition.

## Build and check

From the repository root in PowerShell, with Docker running:

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
docker run --rm -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 pupsi:rr22 -m unittest discover -s tests -v
New-Item -ItemType Directory -Force results | Out-Null
```

The native image uses pinned upstream archives and compatibility adaptations
recorded in [native/rr22/manifest.json](native/rr22/manifest.json). Upstream
source/licenses remain in the vendored archives. Network access is required
for a first Docker build. NET_ADMIN is needed only for container-local
network shaping; do not use host networking for shaped experiments.

## Run the readable single-partition example

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_demo.py --output /results/demo-NEW
```

Use a fresh output directory. This loopback demo requires no NET_ADMIN.
It starts from S={a,b,c,d} and R={c,d,e,f}, then executes real RR22, complete
cache exchange and four update rounds. R's outputs are {c,d}, {g}, {b,e,g},
{b,c,e}, {b,c,e}; every element is checked independently after execution.
The protocol uses hashed IDs while the harness displays readable labels.
See [the full example](examples/single-partition-demo/README.md) for input
histories, actual outputs, raw records and genuine screenshots.

For performance experiments, the [guide](docs/EXPERIMENT_GUIDE.md) covers
LAN/WAN200 partitions of 16,384/65,536 elements and the separate 4–64 update
comparison with full native RR22 reruns.

## Recorded evidence

| Evidence | What actually ran |
|---|---|
| [Readable correctness example](examples/single-partition-demo/README.md) | One partition, actual native RR22/caches, four updates; five exact correct states |
| [Latest LAN/WAN measurements](examples/latest-network-20261212/report.md) | Latest optimized code, one process per owner, local N=16,384/65,536; global values explicitly projected |
| [Earlier algorithm optimization comparison](examples/single-eval-optimization-20261212/report.md) | Local N=4,096 before/after, exact arithmetic checks, 34 unit tests |
| [PUPSI versus full RR22](examples/small-updates-vs-rr22-20261211/rr22-comparison.md) | Real cached updates and full reruns on the exact resulting sets; u=4–64 |

Results retain their original source hashes and configurations. Historical
measurements are not silently updated after code changes. Passing tests
establishes tested functional behavior, not a privacy proof or globally
optimal performance. No full sixteen-partition execution or 2^22 global
performance experiment has been measured.

## Implementation boundary

The original cloud d=0 initialization remains available through `Dockerfile`
and `python -m pupsi.experiment`; RR22 plus cache exchange is an explicit
initialization variant. Updates retain the manuscript's receiver-deletion,
sender-refresh, three-match and receiver-insertion order.

The backend uses real Paillier, P-256 base OT, IKNP extension and garbled
singleton equality. It assumes semi-honest parties and authenticated channels;
local TCP is not authenticated remote deployment. Affected bucket indices
and the stated batch metadata are disclosed. The measured Paillier1024
profile is legacy and does not establish 128-bit computational security.
See the protocol review for details.

`pupsi/` contains the protocol; `native/` the RR22 bridge and pinned archives;
`scripts/` the current experiment runners/analyzers; `tests/` regression checks;
`examples/` selected recorded evidence. Original manuscript files and credentials
are not distributed. No project license has been selected on the author's behalf.

Earlier cloud studies, temporary source snapshots, obsolete screening scripts
and superseded reports are removed from the main tree. Their original data
and source remain accessible through the [history index](docs/HISTORY.md).
