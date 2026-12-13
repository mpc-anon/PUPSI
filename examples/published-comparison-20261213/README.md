# Performance comparisons from EUROCRYPT 2026

This artifact combines attributed published implementation measurements with
existing PUPSI measurements. Plotted deletion baselines come from LMR26
(EUROCRYPT 2026), Table 4, including its BMSTZ24 measurements. Where LMR26
has no matching small insertion batch, four original BMSTZ24 Table 4 rows
support eight latency comparisons **in the text only**; these baseline points
are not added to the insertion figure. BMSTZ24 is called BMS24 in frozen
dataset identifiers. Source measurements and earlier archives are unchanged.
This is not a new local execution of the published paper tables.

- **BMS24**: Badrinarayanan, Miao, Shi, Tromanhauser and Zeng,
  *Updatable Private Set Intersection Revisited: Extended Functionalities,
  Deletion, and Worst-Case Complexity*, ASIACRYPT 2024.
  [Paper](https://eprint.iacr.org/2024/1446),
  [implementation](https://github.com/ruidazeng/upsi-revisited).
- **LMR26**: Liu, Miao, Rosulek, Shi and Wang,
  *Updatable Private Set Intersection from Symmetric-Key Techniques*, EUROCRYPT 2026.
  [Paper](https://eprint.iacr.org/2026/438),
  [implementation](https://github.com/qqqqyyy/FastUPSI).

## Current manuscript figures

![Insertion update times](paper-insertion-time.png)

![Mixed update times](paper-mixed-time.png)

![Deletion update times](paper-deletion-time.png)

![Deletion communication](paper-deletion-communication.png)

Insertion and mixed-update figures each fit one column, with LAN/WAN stacked.
Deletion time uses a double-column six-panel layout; communication remains a
separate single-column figure. Each of the 54 PUPSI timing points occurs once.
Insertion and mixed plots are PUPSI self-evaluations, with initial size identified
by color/shape. They are distinct from the deletion comparison: no observations
are repeated across workloads. LMR26 Table 3 begins at 256 insertions per party,
so it supplies no same-size insertion baseline for 16/32/64. No extrapolation is
used. In the deletion time and communication figures, PUPSI is solid with filled
markers and published baselines are dashed with hollow markers. Communication
is decimal MB. Shared legends are below the panels: one row for insertion,
mixed and deletion time, two rows for communication. The three single-column
figures have the same dimensions and all legends use the same font size.
Legend/axes-label clearance is checked during generation.
Communication markers show N=2^22 under LAN; envelopes cover all three initial
sizes and both PUPSI links. They are ranges of observations, not confidence intervals.

See the [paper/artifact map](../../docs/PAPER_ARTIFACT_MAP.md) for parameters,
timing boundaries, initialization-table fields and the reading route. The
[coverage check](compact-figure-check.json) verifies all 54 timing points.

```powershell
python scripts/select_eurocrypt_baselines.py
python scripts/plot_compact_paper.py
python scripts/check_paper_consistency.py
```

## Retained detailed figures

The [earlier combined insertion/mixed chart](compact-insertion-mixed.png),
[earlier six-panel timing chart](deletion-time-comparison.png),
[three-panel MiB communication chart](deletion-communication-comparison.png),
[combined nine-panel MB chart](compact-deletion-comparison.png) and
[insertion table](insertion-comparison.tex) remain available for traceability.
They are not additional primary manuscript results.

Each size is per party. Updates are 16, 32 or 64 deletions per party.
Times use logarithmic axes. PUPSI curves show **prepared online time only**:
current-update polynomial construction and coefficient/mask encryption finish
before the mutual-ready barrier. Full provisioning and output enumeration are
excluded. Only 192 queried caches per owner are resident. Complete per-round
accounting is retained in the raw JSON/CSV rather than overlaid in the figures.

BMS24 deletion points in these figures are the **BMS24 remeasurements reported
in LMR26 Table 4**, not BMS24's original mixed-update table. LMR26 averages eight
deletion epochs; PUPSI has one target observation per configuration. Communication
is shown in **MiB (2^20 bytes)**, following the FastUPSI counter. PUPSI's underlying
byte counts are exact; published values retain the table's rounding.

The original BMS24 addition/deletion setup uses approximately three additions
per deletion. It is not treated as pure deletion or matched to PUPSI's half/half
mixed updates. LMR26's published addition table starts at 256 insertions per party;
no 16/32/64-item insertion result is extrapolated. Original BMS24 insertion points
are retained in the original transcription archive. Four matching rows at
16/64 insertions and N=2^20/22 are used only for the textual analysis below;
larger unmatched batches remain excluded.

## Findings supported by these records

The best observed shared point is N=2^22, u=16, WAN200: PUPSI takes
0.919065 seconds online, versus published cuckoo 24.5 seconds and BMS24 119
seconds, giving ratios **26.66** and **129.48**. The BMS24/PUPSI byte ratio is
**21.34**. These are maxima over the listed configurations, not global optima.
The [machine-readable best-point record](best-observed.json) retains the exact
values, settings and definitions; all favorable and unfavorable points remain.

At N=2^22 under LAN, for 16/32/64 deletions, the ratios of LMR26 cuckoo time to
PUPSI prepared-online time are **6.99–8.96**. Against LMR26 tree the range is
**21.92–34.06**. Full-update accounting remains available in the raw ratio files. At smaller N, cuckoo can be faster, especially
when PUPSI preparation is included. All points are retained in the figures.

Across all common deletion cells, BMS24-as-reported-in-LMR26 sends **19.06–21.34
times** PUPSI's online bytes. Conversely, LMR26 cuckoo sends much less than PUPSI:
PUPSI uses approximately **27.55–55.08 times** its reported bytes. The result is a
latency/communication tradeoff rather than universal dominance.

PUPSI reuses the maintained intersection and confines cryptographic work to
affected fixed-degree buckets. LMR26's reported deletion construction incurs
O(uN) computation, so increasing the initial size changes this tradeoff. PUPSI
still transmits complete refreshed coefficient vectors and uses private matching;
these account for its larger traffic relative to symmetric-key LMR26. Insertion
requires more matching candidates in PUPSI. On the eight matched original
BMSTZ24 size/batch/link observations, PUPSI elapsed update time is 1.11–2.18
times the baseline time. This is a scoped cross-report cost comparison, not a
matched-host result or a conclusion from comparing different batch sizes.
Encrypted-vector refresh and dependent private matching explain the design
tradeoff; no per-optimization causal speedup or matched mixed-update speedup is claimed.

PUPSI and BMS24 release the maintained intersection only to a designated
receiver. LMR26's complete benchmarked UPSI releases it to both parties;
its one-sided on-demand component is not the same complete functionality.

**Configuration note.** Published hosts differ from the local i5-1340P/WSL2 host.
The references report 128-bit computational-security settings, whereas PUPSI uses
the explicitly enabled legacy Paillier1024 profile. Ratios are descriptive across
reports and do not establish matched-condition causal speedups. Detailed model
definitions belong to the respective papers.

For the joint paper/artifact review and resolved issues, see the
[editorial review](../../docs/EDITORIAL_REVIEW.md).

## Data and reproduction

| File | Role |
|---|---|
| [paper-baselines.json](paper-baselines.json) / [CSV](paper-baselines.csv) | Current manuscript: 27 deletion rows selected exclusively from LMR26 Table 4 |
| [paper-ratios.json](paper-ratios.json) / [CSV](paper-ratios.csv) | Current manuscript: 54 matched deletion configuration ratios |
| [paper-insertion-analysis.json](paper-insertion-analysis.json) | Four original BMSTZ24 insertion rows and eight matched time ratios, text only; exact 1.1074–2.1801 cost range |
| [paper-selection.json](paper-selection.json) | 27 plotted + four text-only source rows; 54 plotted + eight text-only ratios, hashes and workload coverage |
| [published-baselines.json](published-baselines.json) / [CSV](published-baselines.csv) | Historical transcription archive: 35 rows, including eight original BMS24 insertion rows, four of which support the text-only matched analysis |
| [pupsi-cells.json](pupsi-cells.json) / [CSV](pupsi-cells.csv) | 54 existing measured configurations, including online and full update |
| [ratios.json](ratios.json) / [CSV](ratios.csv) | Historical ratio archive: 62 pairs; 54 deletion pairs are plotted and eight insertion pairs are discussed only in text |
| [source-manifest.json](source-manifest.json) | Source URLs, PDF hashes, pages, versions, local record hashes and unit evidence |
| [validation.json](validation.json) | Counts, input hashes and arithmetic validation |
| [audit.json](audit.json) | Independent check against raw per-role clocks, bytes and source hashes |
| [insertion-comparison.tex](insertion-comparison.tex) | Shared 16/64-item insertion latency table |

From the repository root, with Python and matplotlib installed:

~~~powershell
python scripts/build_published_comparison.py
python scripts/audit_published_comparison.py
~~~

This rebuilds the retained historical CSV, ratios, detailed figures and insertion
table from the included JSON. Rebuild the current paper selection and figures
with the select/plot commands above. It executes no protocol benchmark. PDF sources are linked and
hashed rather than redistributed; the factual table cells are attributed above.

The communication convention in the original BMS24 addition table is retained
as reported MB without guessing its conversion; no exact normalized-byte ratio
is derived from those original addition values.
