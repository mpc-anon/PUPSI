# Visual guide: understand, run and inspect PUPSI

Start with the overview, follow the reproduction arrows, then use the linked
files below each diagram. All diagrams describe the current source and
published data; they are not new measurements.
The [reader guide](READER_GUIDE.md) gives the ordered path and a small command
for trying the active-cache method before its large defaults.

## 1. Repository mind map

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

| Branch | Open this next | What you learn |
|---|---|---|
| Understand | [Readable example](../examples/single-partition-demo/README.md) | Initial S/R inputs, each deletion/insertion and actual R output |
| Understand | [Code guide](CODE_GUIDE.md) and [data guide](RESULTS.md) | Which module runs each operation and which result files to inspect |
| Reproduce | [Setup walkthrough](SETUP.md) | WSL/Docker readiness, clone, build and first run |
| Reproduce | [Configuration](CONFIGURATION.md) | Actual CLI options, fixed values and network profiles |
| Protocol | [Stage accounting and experiment plan](EXPERIMENT_PLAN.md) | Separate preparation, online initialization and update costs |
| Protocol | [Active-cache controlled experiment](ACTIVE_PARTITION_EXPERIMENT.md) | Genuine full-set RR22, only queried caches prepared, real online updates |
| Evidence | [Latest LAN/WAN report](../examples/latest-network-20261212/report.md) | Real local measurements and explicitly ideal global projections |
| Evidence | [Full-input active-cache pilot](../examples/active-cache-20261213/comparison.md) | Real N=2^18/20/22 RR22 with only queried caches prepared; separate online updates |
| Evidence | [Catalog](../examples/catalog.json) and [verification scope](RESULTS.md) | Original data, fingerprints and exactly what the checker verifies |

## 2. Reproduction path

```mermaid
flowchart TD
    A["1. Prepare Docker WSL Linux environment"] --> B["2. Clone repository and build Dockerfile.rr22"]
    B --> C["3. Run single_partition_demo.py in a fresh output directory"]
    C --> D["4. Read inputs-outputs.md and result.json"]
    D --> E["5. Confirm five exact intersections and successful exits"]
    E --> F["6. Run unit tests and check_repository.py"]
    F --> G{"Need performance results?"}
    G -->|Read recorded results| H["Open latest LAN/WAN report and catalog"]
    G -->|Controlled online updates| I["Run active_cache_benchmark.py at explicitly stated sizes"]
    I --> J["Audit full inputs and intersections with audit_active_cache.py"]
    J --> K["Read online elapsed, actual bytes and reduced-cache scope"]
    G -->|Earlier complete-cache suite| L["Run single_partition_model.py for each network"]
    L --> M["Analyze and merge full raw suites"]
    M --> N["Keep measured stages and ideal projections separate"]
```

| Step | Instructions or entry point | Expected output |
|---|---|---|
| 1–2 | [Setup steps 1–3](SETUP.md) | A reachable Linux Docker engine and locally built image |
| 3–5 | [Setup steps 4–5](SETUP.md), [demo runner](../scripts/single_partition_demo.py) | Five PASS states; actual intersections {c,d}, {g}, {b,e,g}, {b,c,e}, {b,c,e} |
| 6 | [Unit/artifact commands](../README.md), [checker](../scripts/check_repository.py) | Tests pass; catalog/demo/summary/link checks pass |
| Read results | [Published network report](../examples/latest-network-20261212/report.md) | Four actual local instances: two sizes under two network profiles |
| Measure/analyze | [Complete LAN/WAN commands](EXPERIMENT_GUIDE.md) | Fresh raw suites, per-suite analysis, then merged report |
| Controlled online updates | [Small starting command](READER_GUIDE.md#5-choose-a-performance-profile), [active method](ACTIVE_PARTITION_EXPERIMENT.md) | Genuine full-input RR22 and only queried caches; raw audit and separate online time/bytes |
| Interpret | [Data field definitions](RESULTS.md) | Correct units, accounting and measured/projected distinction |

The tiny demo is a loopback correctness case. LAN/WAN shaping belongs to the
performance runner and requires NET_ADMIN. Do not treat the tiny demo timings
as the large-set performance table. A fresh output directory prevents earlier
evidence from being overwritten.

## 3. How the protocol blocks depend on each other

```mermaid
flowchart TD
    INPUT["Own input at each party"] --> PRE["PRECOMPUTATION: own buckets, padded polynomials, encrypted coefficients, keys and base OT"]
    PRE --> PSI["ONLINE INITIALIZATION: native RR22 gives O0 only to R"]
    PSI --> CACHE["ONLINE INITIALIZATION: exchange all prepared encrypted bucket vectors"]
    CACHE --> STATE["Ready state: current intersection at R; own state and the peer encrypted cache"]
    STATE --> UPDATE["UPDATE: prepare current changes; R deletes; S applies deletions and insertions"]
    UPDATE --> MATCH["Match sender deletions, sender insertions and receiver insertions"]
    MATCH --> MERGE["R maintains the intersection and completes its insertion refresh"]
    MERGE -->|Reuse new intersection and caches| STATE
    MERGE -->|After the execution ends| CHECK["Harness checks every recorded output against independent set intersection"]
```

| Block | Main code | Output/state |
|---|---|---|
| Own input / role launch | [experiment.py](../pupsi/experiment.py) | Separate own inputs and independent S/R processes |
| Precomputation | [role.py](../pupsi/role.py), [crypto.py](../pupsi/crypto.py), [parallel.py](../pupsi/parallel.py) | Own padded polynomials, fresh ciphertexts, keys/primitive setup |
| Real initial PSI | [rr22.py](../pupsi/rr22.py), [native bridge](../native/rr22/bridge.cpp) | O0 at R; no preset oracle output |
| Full cache exchange | [role.py](../pupsi/role.py), [channel.py](../pupsi/channel.py) | Complete peer encrypted coefficient cache |
| Current update and refresh | [Owner.run / refresh](../pupsi/role.py) | Intermediate R deletion version and updated S version |
| Matching / delivery | [Owner.match](../pupsi/role.py), [private.py](../pupsi/private.py) | Masked evaluation, private equality shares and receiver-only matches |
| Intersection merge / final refresh | [Owner.run](../pupsi/role.py) | New R output and valid caches for the next round |
| Independent output check | [experiment.py](../pupsi/experiment.py), [demo](../scripts/single_partition_demo.py) | Exact correctness verdict and public test records |

The loop arrow means a later update reuses the preceding valid state. It
does not repeat initial RR22 or full-cache construction. Current-update
preparation/encryption is still counted in that update. Only R receives
intersection output; the harness can inspect both synthetic inputs for checks.

## 4. Reading the performance model

```mermaid
flowchart LR
    LOCAL["Actual local run: one arithmetic process per owner"] --> TIME["Ideal balanced 16-partition elapsed reference: maximum relevant local case mean"]
    LOCAL --> BYTES["Estimated global traffic: sum assumed partition messages"]
    TIME --> LABEL["Explicitly projected; not an actual global execution"]
    BYTES --> LABEL
```

Both parties already run concurrently. Time is not divided again by two or
sixteen. The local elapsed reference includes local communication and waits;
shared-link contention and global load balance are not measured. Copying
cache bytes does not validate sixteen different datasets. Functional tests
and these diagrams do not establish privacy/composition proofs.

The [cross-size measurement table](../examples/local18-network-20261212/cross-size-comparison.md)
collects real local N=2^14, 2^16 and 2^18 costs. In this diagram's ideal
sixteen-partition model, they correspond to assumed global N=2^18, 2^20
and 2^22 respectively. Follow the report links to the original measured
records and build provenance.

These diagrams use GitHub's [Mermaid support](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams)
and [Mermaid mind-map syntax](https://mermaid.js.org/syntax/mindmap.html).
The tables preserve normal navigation links when a viewer does not render
diagrams. Use the [homepage](../README.md) for the short quickstart.
