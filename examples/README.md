# Examples and evidence

| Start here | Purpose |
|---|---|
| [Readable single-partition demo](single-partition-demo/README.md) | Actual inputs, operations and outputs; five exact correct states; Docker commands and genuine screenshots |
| [Latest LAN/WAN measurements](latest-network-20261212/report.md) | Precomputation, d=0 and updates measured separately; projected global values clearly labeled |
| [Additional local 2^18 LAN/WAN measurements](local18-network-20261212/report.md) | Actual local N=262,144, completing the reference for ideal global 2^22; clean rebuilt image, with source/build provenance retained |
| [Algorithm optimization comparison](single-eval-optimization-20261212/report.md) | Earlier real before/after evidence on N=4,096 |
| [Full RR22 rerun comparison](small-updates-vs-rr22-20261211/rr22-comparison.md) | Earlier direct comparison on exact post-update sets; u=4–64 |

The first three are the main entry points. Each report keeps its original
configuration and source hashes. Later code does not rewrite earlier numbers.
Older development studies and sixteen-worker special-purpose reports remain
available through the [history index](../docs/HISTORY.md).

For machine-readable dataset paths/status/fingerprints use [catalog.json](catalog.json).
For file meanings, units, raw-data availability and validation limits use the
[data guide](../docs/RESULTS.md). Start with [setup](../docs/SETUP.md) before running commands.
