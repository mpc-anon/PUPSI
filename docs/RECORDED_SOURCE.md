# Rebuild a recorded Python source version

Current code evolves while recorded measurements retain their original source
hashes. Selected datasets include a small `measured-source.zip` and a
`source-archive.json` SHA256 manifest. The archive contains only the exact
measured Python modules, scripts and tests. It contains no private keys, masks,
OT tapes or runtime checkpoint. Native RR22/dependencies use the repository's
pinned bridge, vendor archives and manifests.

Build a new minimal context rather than overlaying historical files onto the
current Python trees: an overlay could leave newer modules behind and change
the source manifest. From the repository root in PowerShell:

```powershell
$PupsiRecordedData = 'examples/prepared-updates-20261212'
$PupsiRecordedContext = Join-Path $PWD.Path 'results/recorded-source-prepared-001'
$PupsiRecordedManifest = Get-Content "$PupsiRecordedData/source-archive.json" -Raw | ConvertFrom-Json
$PupsiRecordedHash = (Get-FileHash "$PupsiRecordedData/measured-source.zip" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($PupsiRecordedHash -ne $PupsiRecordedManifest.sha256) { throw 'Recorded source checksum mismatch' }
New-Item -ItemType Directory -Path $PupsiRecordedContext -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath 'Dockerfile.rr22','requirements.txt' -Destination $PupsiRecordedContext
Copy-Item -LiteralPath 'native' -Destination $PupsiRecordedContext -Recurse
Expand-Archive -LiteralPath "$PupsiRecordedData/measured-source.zip" -DestinationPath $PupsiRecordedContext
docker build -f "$PupsiRecordedContext/Dockerfile.rr22" -t pupsi:recorded-prepared $PupsiRecordedContext
```

Use a new context name, and select the desired dataset directory and image tag.
Then use that dataset's experiment commands with this image. Results and input
fixtures should be mounted as documented for the runner. The complete-cache
December 12 runner creates its own new workload seed; the active-cache runner
accepts the saved `--seed-file`. Fresh cryptographic randomness is required:
reproduction means matching functionality/workload/method, not repeating old
ciphertexts or promising identical elapsed time.

`source-archive.json` describes the bytes in the archive before Git/OS newline
normalization. `plan.json` identifies the measured protocol/runner versions.
Do not substitute current source hashes into an older measured plan.
