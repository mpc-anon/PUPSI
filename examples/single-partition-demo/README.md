# One real partition: readable inputs and outputs

This example actually executes native RR22, exchanges the complete encrypted
cache and applies four update rounds. Both parties run concurrently with one
arithmetic process each. Only receiver R obtains the intersection.

## Inputs and observed outputs

Initial sender: **{a,b,c,d}**. Initial receiver: **{c,d,e,f}**.

| State | Sender operation | Receiver operation | Actual R intersection | Exact oracle check |
|---|---|---|---|---|
| d=0 | Initial input | Initial input | {c,d} | PASS |
| d=1 | Delete c; insert g | Delete c,d; insert g | {g} | PASS |
| d=2 | Delete a; insert e | Delete f; insert b | {b,e,g} | PASS |
| d=3 | Delete g; reinsert c | Delete g; reinsert c | {b,c,e} | PASS |
| d=4 | No change | No change | {b,c,e} | PASS |

See [both complete sets after every update](inputs-outputs.md), the
[readable input histories](inputs.json), [structured results](result.json),
and [actual console output](console.log). Both protocol roles exited 0.

## Reproduce from a fresh clone

Run in PowerShell from the repository root, with Docker running:

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_demo.py --output /results/demo-NEW
```

Use a new output directory each time. This loopback correctness demo does
not require NET_ADMIN. It writes readable inputs/results plus full protocol
records under the chosen output directory. The public sample here was
checked by running this exact script from a newly built Docker image.

## What is checked

- The independent harness checks complete intersections after the protocol
  exits; no oracle-supplied O0 is passed to a role.
- R obtains the real native RR22 initial intersection; no cloud participates.
- Both owners construct fresh padded polynomials and exchange real ciphertexts.
- m=1 and delta=100: all changes hit the same bucket, exercising the receiver's
  separate intermediate and final refreshes.
- The example covers simultaneous deletion/insertion, cross-party matching,
  reinsertion and a no-op round. Only R records intersection output.
- Both full peer caches and the absence of arithmetic worker pools are checked.

Letters are readable labels used by the harness. The protocol uses canonical
128-bit hashed IDs; [label-map.json](label-map.json) links the two. Raw own-input,
per-role metrics, configuration and source fingerprints are under [raw](raw).
No secret keys or OT tapes are exported.

## Genuine screenshots

The screenshot below is from an earlier fresh execution of the **same input
history**, before the portable demo entry point was added. It is an unedited
Docker Desktop capture. Its timings belong to that invocation; the raw data
published above are from the new portable runner.

![Real initial intersection and updates](screenshots/01-live-intersection.jpg)

Additional captures: [34 tests passing](screenshots/02-unit-tests.jpg) and
[re-audit of 124 saved LAN/WAN states](screenshots/03-lan-wan-audit.jpg).
The latter is a saved-output audit, not a new performance run. Original
[screenshot hashes and provenance](screenshots/screenshot-evidence.json) are
retained. These checks use the same unchanged core protocol modules.

This is a small functional correctness demonstration, not a performance or
privacy proof. The explicit legacy Paillier1024 profile is used. It does not
execute sixteen global partitions or establish 128-bit computational security.
For measured performance use the [latest LAN/WAN report](../latest-network-20261212/report.md).
