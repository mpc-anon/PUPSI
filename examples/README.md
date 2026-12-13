# Examples and evidence

| Start here | Purpose |
|---|---|
| [Paper figures and attributed comparisons](published-comparison-20261213/README.md) | Current figure set, original counters, published source attribution and scoped ratios |
| [Readable single-partition demo](single-partition-demo/README.md) | Actual inputs, operations and outputs; five exact correct states; Docker commands and genuine screenshots |
| [Large-input controlled online pilot](active-cache-20261213/comparison.md) | Real full-set RR22 at N=2^18/20/22; only 192 queried caches per party; 111 complete fingerprints independently rechecked; one sample per cell |
| [Latest LAN/WAN measurements](latest-network-20261212/report.md) | Precomputation, d=0 and updates measured separately; projected global values clearly labeled |
| [Additional local 2^18 LAN/WAN measurements](local18-network-20261212/report.md) | Actual local N=262,144, completing the reference for ideal global 2^22; clean rebuilt image, with source/build provenance retained |
| [Prepared 16/32/64-element updates](prepared-updates-20261212/report.md) | Actual local preparation and online latency measured separately; three initial sizes, three workload types, LAN/WAN; synthetic polynomial/encryption examples |
| [Algorithm optimization comparison](single-eval-optimization-20261212/report.md) | Earlier real before/after evidence on N=4,096 |
| [Full RR22 rerun comparison](small-updates-vs-rr22-20261211/rr22-comparison.md) | Earlier direct comparison on exact post-update sets; u=4–64 |

The demo, online pilot, full-cache network suites and prepared updates are the
main entry points; the last two rows retain useful historical comparisons.
Each report keeps its original
configuration and source hashes. Later code does not rewrite earlier numbers.
Older development studies and sixteen-worker special-purpose reports remain
available through the [history index](../docs/HISTORY.md).

For machine-readable dataset paths/status/fingerprints use [catalog.json](catalog.json).
For file meanings, units, raw-data availability and validation limits use the
[data guide](../docs/RESULTS.md). Start with [setup](../docs/SETUP.md) before running commands.
