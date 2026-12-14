# Paper and artifact map

**PUPSI: Small-Batch Updates for Private Set Intersection over Large Sets**

The manuscript presents the construction, model, analysis and selected results.
This repository provides configuration, executable reproduction steps, readable
inputs/outputs, full counters and attributed source data. The manuscript source
is maintained separately; it is not distributed by this repository.

## Reading route

1. Follow [setup](SETUP.md) and the [reader guide](READER_GUIDE.md) to run the tiny example.
2. Read the [large-input controlled experiment](../examples/active-cache-20261213/comparison.md)
   for real full-set RR22 and localized update measurements.
3. Open the [comparison results](../examples/published-comparison-20261213/README.md)
   for the four current paper figures, source attribution and favorable/unfavorable points.
4. Use the [data guide](RESULTS.md) and [catalog](../examples/catalog.json)
   to locate raw archives, checksums and earlier experiments.

## Figure and table responsibilities

| Presentation | Data | Interpretation |
|---|---|---|
| Single-column initialization table | [initial-RR22.json](../examples/active-cache-20261213/initial-RR22.json) | RR22 invocation time/bytes only; full d=0 cache-transfer counters remain in the raw source |
| Single-column insertion time, LAN/WAN stacked | [pupsi-cells.json](../examples/published-comparison-20261213/pupsi-cells.json) | 18 PUPSI self-measurements; no same-batch insertion baseline in LMR26 |
| Single-column mixed time, LAN/WAN stacked | Same measured cells | 18 PUPSI points, half insertion/half deletion per batch; no matching baseline |
| Double-column deletion time, 2 by 3 | Same measured cells and [paper-baselines.json](../examples/published-comparison-20261213/paper-baselines.json) | 18 timing points; LAN/WAN and all three initial sizes |
| Single-column deletion communication | Exact sent-byte counters and attributed deletion rows | Markers show N=2^22, LAN; envelopes cover the three sizes and both PUPSI links, not confidence intervals |

Plotted deletion baselines come from LMR26 Table 4, including its BMSTZ24
measurements: 27 rows and 54 configuration ratios. Since LMR26 insertion batches
begin at 256, [matched original BMSTZ24 values](../examples/published-comparison-20261213/paper-insertion-analysis.json)
support a separate text-only insertion analysis (four rows, eight ratios).
The [selection record](../examples/published-comparison-20261213/paper-selection.json)
keeps these roles explicit. Original 35-row/62-pair archives are unchanged.
Published deletion curves are dashed/hollow; PUPSI curves are solid/filled.

Shared legends sit below each figure, with one row except the two-row
communication legend. The two-panel insertion/mixed figures use 3.35 by 3.35 inches;
the single-panel communication figure uses 3.35 by 2.65 inches;
the six-panel deletion figure uses 7.05 by 3.65 inches. Legend text is seven
points throughout and generation checks clearance from all axes and labels.
Feature and numeric tables use the available column width and centered cells;
Table 2 left-aligns its symbols and notation meanings; the seven-row
feature table fits one column with the R-only/Local-work headers defined below it.
The [joint editorial review](EDITORIAL_REVIEW.md) records findings and remedies.

Every one of the 54 measured PUPSI update timing points occurs once in these
primary figures. All current paper communication axes use decimal MB (10^6 bytes).
Earlier retained detailed communication figures use MiB (2^20 bytes) and are
explicitly historical. Raw byte counts and original reported units are retained.

The related-work feature table uses the seven constructions in the
[manifest](../examples/published-comparison-20261213/paper-layout.json),
with one BMSTZ24 row and no repetition column. Its arithmetic-locality column
is conditional on fixed capacity/primitive parameters and is not a ranking of
elapsed time. BMSTZ24 is the same source called BMS24 in frozen dataset IDs;
the IDs and original values are unchanged.

## Configuration and timing boundary

Initial sizes per party are 2^18, 2^20 and 2^22; updates per party are 16, 32
and 64. Each party uses one arithmetic worker; parties execute concurrently.
The profile uses degree bound delta=100, bucket expansion 8, legacy Paillier1024,
and RR22 with one thread and statistical parameter 44. See the
[layout/configuration manifest](../examples/published-comparison-20261213/paper-layout.json).

Update clocks start after local current-batch preparation and mutual readiness.
They include interaction, dependent evaluation/decryption/private matching,
state maintenance and the final barrier. Preparation and complete-update
counters remain available in the raw records. This is not a 16-process result.

RR22 computes the genuine full-size initial intersection. Only 192 queried
encrypted bucket caches per owner are materialized. Unchanged caches outside
the controlled update region are not constructed; full-cache provisioning,
large-cache residency effects and arbitrary bucket access are not measured.
One target sample per cell supports descriptive observations, not statistical
claims of equality or universal speedups.

The best observed shared deletion point gives time ratios 26.66 and 129.48
against LMR26 cuckoo and the BMS24 deletion measurements in LMR26 respectively.
This is a scoped cross-report comparison, not a matched-host/security experiment.
Insertion and communication tradeoffs are also retained and discussed.

## Rebuild and verify

From the repository root, with Python and matplotlib installed:

```powershell
python scripts/select_eurocrypt_baselines.py
python scripts/plot_compact_paper.py
python scripts/audit_published_comparison.py
python scripts/check_paper_consistency.py
python scripts/check_repository.py
```

These commands redraw included records and check data/figure/configuration
consistency; they do not execute a new protocol benchmark or prove security.
For an available local LaTeX source folder, an additional check is supported:

```powershell
python scripts/check_paper_consistency.py --paper path/to/manuscript
```

The [current figure coverage check](../examples/published-comparison-20261213/compact-figure-check.json)
records unique timing points and input hashes. Source measurements and archives
are preserved; editorial updates do not replace earlier measured values.

The paper summarizes d=0 and d>=1 in a stepwise complexity table and moves
parameter conditions to an appendix. Communication notation is Comm, reserving
B for bucket sets. The d=0 result table reports only the RR22 invocation;
it does not report or stand in for complete cache exchange. Full adapter,
preparation, cache and security parameters remain in these records.

Earlier full-cache and later large-input queried-cache experiments remain
separate. In the earlier reports, 2^14/16/18 denotes N per party, not m.
The main paper describes the update preparation method in one sentence;
exact coverage and original records stay in the datasets linked above.
