# Joint paper and artifact review

This internal author-side review checks evidence, presentation and reproducibility.
It is not independent peer review, a new benchmark or a cryptographic code audit.
The manuscript remains separate from this public artifact.

| Finding | Resolution and evidence |
|---|---|
| A single-source claim conflicted with the requested small insertion comparison | Deletion plots use LMR26 Table 4; four original BMSTZ24 insertion rows provide eight matched text-only comparisons in paper-insertion-analysis.json. Source roles and hashes are explicit. |
| Small PUPSI batches could be compared unfairly with 256-element LMR26 insertion batches | No such comparison is made. The 1.11–2.18 ratio uses equal N and u at the original BMSTZ24 16/64 points; no missing u=32 point is inferred. |
| Elapsed measurements could be mistaken for pure arithmetic CPU time | Update time includes communication and waiting after the documented preparation/readiness boundary. It is not renamed computation-only time. |
| Extra legends and inconsistent sizes reduced readability | Two-panel single-column figures share dimensions; the one-panel communication chart is shorter; a shared legend is below each figure, with seven-point type and explicit clearance checks. Reference curves remain dashed/hollow and PUPSI solid/filled. |
| A wide feature table could be read as a universal performance ranking | The centered single-column table defines Local work at fixed parameters and separates arithmetic locality from elapsed performance. No repetition column or duplicated BMSTZ24 row is introduced. |
| Plotting insertion benchmarks would crowd the self-evaluation | Figure 8 contains PUPSI only. Matched published insertion costs are discussed in text as a tradeoff, not hidden or plotted at unmatched batch sizes. |
| New paper selections could overwrite source evidence | Original 35-row/62-pair archives and measured PUPSI cells are retained. Current plotted and text-only selections have separate JSON and hashes. |
| A successful run could be confused with a general correctness/privacy proof | The documented scope remains 111 recorded state checks, one target observation per cell, real full-size RR22 and 192 active caches per owner; full-cache residency and independent-session statistics remain unmeasured. |

## Verification route

```powershell
python scripts/select_eurocrypt_baselines.py
python scripts/plot_compact_paper.py
python scripts/audit_published_comparison.py
python scripts/check_paper_consistency.py
python scripts/check_repository.py
```

The first command rebuilds source selections and checks matched ratio arithmetic.
Plot generation checks all 54 PUPSI timing points occur once and legends clear
the panels and labels. The independent audit reconciles the retained records
against raw per-role clocks/byte counts and source hashes. The paper consistency
check verifies configuration, selected records, sizes and optional local LaTeX
sources. Repository checks cover dataset fingerprints and local document links.

The [paper/artifact map](PAPER_ARTIFACT_MAP.md) links the current figures and
the [data guide](RESULTS.md) explains record meanings and limitations. Full
preparation/round counters stay in the artifact even when omitted from paper plots.

## Narrative refinement

The main paper now uses a stepwise complexity table and d=0/d>=1 result sections.
Parameter derivations move to an appendix, et al. is italicized in prose, and
Comm replaces overloaded communication B symbols. The d=0 result table shows
only RR22 time and traffic. Experimental timing, sparse cache coverage, single
observations and baseline attribution remain summarized once; detailed versions,
source tables and counters remain here. This presentation does not relabel
quoted baseline values as new local measurements. Future-work discussion
focuses on symmetric-key updates and malicious security.

## Prose and experiment-record reconciliation

The separate experimental-scope paragraph is removed from the manuscript.
One sentence in the setup states that RR22 processes full inputs and update
measurements prepare queried buckets. Exact cache coverage, one-sample records,
source attribution and full settings remain in the artifact; no measurements
are relabeled or replaced.

The earlier prepared-updates suite uses full cache exchange at actual input
sizes N=2^14/16/18. These are input-set cardinalities, not counts of cached
buckets: m is configured separately. The later large-input suite uses real
N=2^18/20/22 RR22 inputs and its recorded queried-cache coverage. They remain
separate datasets. Earlier full-cache measurements are not substituted for
later measurements or described as complete-cache residency at N=2^20/22.

The insertion discussion uses matched N/u observations to explain the cost of
encrypted-vector maintenance. No 256/512-element PUPSI run is added in this
editorial revision, and no cross-batch speedup is claimed. Repeated output-mode
and defensive comparison statements are removed from the performance section;
their formal definitions remain in the model and related-work table.

## Reviewer-2 pass: notation, exposition and performance reasoning

The manuscript identifies RR22 as CCS 2022, BMSTZ24 as ASIACRYPT 2024 and
LMR26 as EUROCRYPT 2026 when introducing them. Full references remain in its
bibliography. Table 2 now left-aligns symbols and explanations. Eighteen
unreferenced equations are displayed without numbers; referenced equations keep
their numbers.

Definitions of N, u, N_d, m, delta and the two initial sets precede their use in
the introduction and contributions. The unused kappa notation is removed.
Total variation distance and appendix occupancy parameters are explained.
Protocol version order, one-time prepared messages and theorem conditions remain.

The performance discussion connects the operation-count table to the fixed
affected workload. Under the tested balanced workloads, insertion, mixed updates
and deletion test 2u, 3u/2 and u candidates, respectively, while each publishes
2u vectors. Receiver deletions update the retained intersection locally.
This explains the lower matching cost of deletion. The comparison also retains
the small-set latency crossover, slower insertion points and higher traffic
than LMR26 cuckoo. Encrypted-vector transmission and dependent matching are the
cost of the chosen representation; advance local preparation does not remove
these costs from interaction.

The review includes a draft, prose self-audit and final revision. It is an
internal editorial/technical review, not independent peer review. There are no
new performance samples, changed source measurements or new security claims.
