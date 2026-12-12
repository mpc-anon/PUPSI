# PUPSI: Private Set Intersection with Local Polynomial Refreshes

PUPSI maintains the intersection of two different private sets as both parties
insert/delete elements. Only the designated receiver R obtains the intersection.
The current implementation uses native RR22 for the initial O0, exchanges
complete encrypted bucket caches, then updates only affected representations.

## Visual overview

```mermaid
mindmap
  root((PUPSI))
    Understand
      Input and output example
      Code and data guides
    Reproduce
      Docker and WSL setup
      One real partition
    Protocol
      Precomputation
      Initial PSI and cache
      Later update rounds
    Evidence
      Exact correctness checks
      LAN and WAN measurements
      Measured versus projected
```

Follow the [visual reading and reproduction guide](docs/VISUAL_GUIDE.md) for
linked steps, protocol dependencies and the measured/projected distinction.

## Start here

| I want to... | Read |
|---|---|
| See the relationships as diagrams | [Visual guide](docs/VISUAL_GUIDE.md) |
| Install/configure and run my first example | [Setup walkthrough](docs/SETUP.md) |
| See actual inputs, operations, outputs and screenshots | [Readable single-partition example](examples/single-partition-demo/README.md) |
| Understand what every code block does | [Code walkthrough](docs/CODE_GUIDE.md) |
| Change a supported parameter | [Configuration reference](docs/CONFIGURATION.md) |
| Run LAN/WAN measurements | [Experiment commands](docs/EXPERIMENT_GUIDE.md) |
| Find data files and interpret the numbers | [Data guide](docs/RESULTS.md) and [catalog](examples/catalog.json) |
| Understand accounting and the ideal sixteen-partition model | [Experiment plan](docs/EXPERIMENT_PLAN.md) |

## Quickstart: one real partition

With Git, Docker Desktop's WSL 2 Linux backend and PowerShell ready:

```powershell
git clone https://github.com/mpc-anon/PUPSI.git
Set-Location PUPSI
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_demo.py --output /results/demo-001
```

Already cloned? Run from that repository root and rebuild after pulling updates.
Use a new output name each run. The [setup guide](docs/SETUP.md) explains every
command, the image/container distinction, path mounts and common errors.

Initial S={a,b,c,d}; initial R={c,d,e,f}. The actual demo sequence is:

| d | S operation | R operation | Actual R intersection |
|---|---|---|---|
| 0 | Initial input | Initial input | {c,d} |
| 1 | Delete c; insert g | Delete c,d; insert g | {g} |
| 2 | Delete a; insert e | Delete f; insert b | {b,e,g} |
| 3 | Delete g; reinsert c | Delete g; reinsert c | {b,c,e} |
| 4 | No change | No change | {b,c,e} |

This executes real RR22, real cache exchange and updates in one partition;
letters are readable harness labels for the 128-bit protocol IDs. The
independent oracle checks every complete intersection after the roles exit.

## Check the implementation and published records

```powershell
docker run --rm -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 pupsi:rr22 -m unittest discover -s tests -v
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/repo,readonly" pupsi:rr22 scripts/check_repository.py --root /repo
```

The unit suite exercises real cryptographic/OT and update behavior. The
artifact checker rechecks demo raw outputs, compact-summary/projection
consistency, fingerprints and local links; it does not rerun large experiments.

## Three separately reported costs

| Stage | Included work |
|---|---|
| Precomputation | Own initial buckets, padded polynomials, fresh coefficient encryption, keys/base OT |
| Online d=0 | Native RR22 O0 and complete initial encrypted cache exchange |
| Updates d>=1 | Current-batch refresh/encryption, masked evaluation, decryption, private matching/OT and incremental intersection maintenance |

Both parties execute concurrently. Current update preparation is charged to
that update. State is reused within-session. The ideal sixteen-partition
model uses the maximum relevant local case mean and sums assumed traffic;
it is not a measured sixteen-instance execution. Times include communication.

## Data and source layout

- [Latest LAN/WAN report](examples/latest-network-20261212/report.md): actual
  local N=16,384/65,536; measured and ideal projected sections are separate.
- [Additional local 2^18 LAN/WAN report](examples/local18-network-20261212/report.md):
  actual local N=262,144; completes the local reference for ideal global 2^22.
- [Example index](examples/README.md): the current demo, latest network data
  and two useful historical comparisons, with original configurations intact.
- `pupsi/`: protocol and independent harness; `native/`: pinned RR22 bridge/source;
  `scripts/`: runners/analyzers/checker; `tests/`: regression checks;
  `examples/`: curated evidence; `results/`: ignored new local runs.

The [code guide](docs/CODE_GUIDE.md) maps files/functions to every protocol stage.
Earlier studies and duplicate development material remain in [history](docs/HISTORY.md).

## Research scope

RR22 plus cache exchange replaces the manuscript's original cloud d=0;
the cloud reference remains available through `Dockerfile`. The
[protocol review](PROTOCOL_REVIEW.md) describes update order, metadata leakage,
receiver-only output and remaining security/composition boundaries.

The measured Paillier1024 setting is a legacy performance profile, not
128-bit computational-security evidence. The custom research backend assumes
semi-honest parties/authenticated channels; local TCP is not authenticated
remote deployment. Passing tests is not a privacy proof. No actual global
sixteen-partition or 2^22 performance run is claimed.

Python/native dependency pins are in `requirements.txt` and
[native/rr22/manifest.json](native/rr22/manifest.json). Third-party licenses
remain with the vendored archives. Original manuscript files/credentials are
not distributed; no project license is selected on the author's behalf.
