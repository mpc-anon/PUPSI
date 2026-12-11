# Native RR22 adapter

This wraps the author's standard semi-honest RR22/Baxos PSI. It is not an
ideal PSI, plaintext intersection, circuit-PSI, or a claim to the current
fastest configuration. `manifest.json` records the upstream source archive,
commit, hashes, existing libOTe dependency and mechanical API adaptation.
`compat.py` renames dependency fields and adjusts the optional reduced-round
configure call. That optional branch is not used by this experiment.
No PSI algorithm, security check or encoder default is patched out.

The source archives under `../vendor/` preserve upstream copyright and
license files. They are included to avoid unreliable Git fetches during
reproduction. The pinned public FastUPSI image supplies the existing C++
toolchain/dependencies; this does not use FastUPSI for the PUPSI update step.

The native role reads only its own input. Only the receiver writes the
intersection. Core timing covers protocol initialization, run and flush;
connection, file I/O, process startup and output writing are excluded from
that core counter and included in the Python wrapper counter. Socket byte
counters are reported independently for cross-checking. Inputs to this
adapter are canonical 128-bit hex identifiers, identical to the elements
encoded into PUPSI's polynomial buckets.

The native library uses its default LPN encoder (numeric value 11 in this
build), four threads and statistical parameter 40. The full combination is
not 128-bit statistical security; Paillier-1024 is also an explicit legacy
performance profile. The inherited prototype assumes authenticated
channels, static semi-honest corruption and consistent owner inputs. Passing
experiments is not a composition security proof or malicious security.

Build from the repository root:

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22-rebuilt .
docker run --rm --cap-add NET_ADMIN --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22-rebuilt scripts/compare_rr22_mixed.py --output /results/rr22-NEW
docker run --rm -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 pupsi:rr22-rebuilt -m unittest discover -s tests -v
```

Create `results` beforehand and use a fresh result directory. The mixed
budget is per party: deletions plus insertions total 16, 64 or 256, split
equally. Both initial sizes use identical parameters and full phase bucket
ID sets. Every target round starts from the original sets; actual inverse
updates restore them afterward and have separately recorded costs.
