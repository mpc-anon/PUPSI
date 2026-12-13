# Configure the environment and run your first example

For the ordered path from example to code and performance experiments, use the
[reader guide](READER_GUIDE.md). This page owns the environment/build instructions.

This walkthrough uses **Windows PowerShell + Docker Desktop + its WSL 2
Linux backend**. Commands run on Windows; Python, C++ and cryptographic
libraries run inside the image. You do not need to install those libraries
separately into Windows. An image is the built environment; a container is
one execution of it. A container can contain several protocol processes.

## 1. Prepare the tools

Install Git if you want to clone the repository. Install Docker Desktop
using [Docker's Windows instructions](https://docs.docker.com/desktop/setup/install/windows-install/).
For WSL setup use [Microsoft's guide](https://learn.microsoft.com/en-us/windows/wsl/install).
If WSL is absent, that guide describes running `wsl --install` from an
administrator PowerShell and restarting when requested. Follow the current
official system requirements rather than an old fixed Windows build number.

Start Docker Desktop and use Linux containers with the WSL 2 backend.
Docker documents the backend under [Docker Desktop with WSL](https://docs.docker.com/desktop/features/wsl/);
the General setting may already be enabled automatically. The Docker route
below works from PowerShell without opening an Ubuntu terminal.

Check readiness in PowerShell:

```powershell
git --version
wsl --version
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

`docker version` must show a reachable Server, not just a Client. The last
command should show Linux and an x86-64 architecture (`x86_64` or `amd64`).
The recorded environment used an i5-1340P, 16 logical CPUs, about 7.62 GiB
available to Docker's Linux VM, and Python 3.12.3 inside the native image.
These describe the measured host, not proven minimum requirements. Other
CPUs or resource limits can change timings; ARM/emulation is not validated.

## 2. Get the source

```powershell
git clone https://github.com/mpc-anon/PUPSI.git
Set-Location PUPSI
```

If you downloaded a ZIP instead, extract it and open PowerShell in the folder
containing `Dockerfile.rr22`, `pupsi`, `scripts` and `examples`.
All remaining commands assume that repository root is the current directory.
Do not paste the PowerShell commands into CMD or a Linux shell unchanged.

## 3. Build the image

```powershell
docker build -f Dockerfile.rr22 -t pupsi:rr22 .
New-Item -ItemType Directory -Force results | Out-Null
```

The final dot is the build context. `pupsi:rr22` is a local image name that
later commands must match; it is not a required public registry account.
The first build downloads base layers/dependencies and compiles native RR22.
It needs network access and can take time. Later builds reuse cached layers.
Rebuild after changing source code; otherwise the image still contains the
previous code. Python dependencies are pinned in `requirements.txt`, and
native source/archive versions are pinned in `native/rr22/manifest.json`.

## 4. Run the real single-partition example

```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path)/results,target=/results" pupsi:rr22 scripts/single_partition_demo.py --output /results/demo-001
```

The image starts `python3` in `/app`, so the script path follows the image name.
The bind mount connects Windows `results` to container `/results`; output
survives container removal. `--rm` removes the finished container, not the
mounted result files. Do not add host networking. This loopback demo needs
no NET_ADMIN capability and imposes no LAN/WAN delay.

Expected readable intersections:

```text
d=0  {c,d}
d=1  {g}
d=2  {b,e,g}
d=3  {b,c,e}
d=4  {b,c,e}
PASS: all 5 element-level intersections match; only R gets output.
```

A `PASS` is printed only after the real RR22, ciphertext-cache exchange and
updates finish and the independent oracle check succeeds. Letters are
harness labels; the roles receive their own 128-bit IDs. Use `demo-002` on a
second run: existing output is deliberately not overwritten.

## 5. Inspect the files and run checks

```powershell
Get-Content results/demo-001/inputs-outputs.md
Get-Content results/demo-001/result.json
docker run --rm -e PUPSI_RR22_BINARY=/opt/rr22-visa-build/pupsi_rr22 pupsi:rr22 -m unittest discover -s tests -v
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/repo,readonly" pupsi:rr22 scripts/check_repository.py --root /repo
```

The first files show every input, change and actual output. The unit suite
includes native RR22 when the environment variable above is set. The repository
checker verifies published example/data consistency and documentation links;
it does not rerun the large performance experiments. See the
[data guide](RESULTS.md) for exactly what is and is not checked.

The quick unit command skips the opt-in network-phase test. To include it,
use NET_ADMIN and `PUPSI_BENCHMARK_NETWORK_TEST=1` as shown in
[reader verification](READER_GUIDE.md#7-verify-your-run-and-the-published-artifacts).

Next: [configuration](CONFIGURATION.md), [code walkthrough](CODE_GUIDE.md),
then [LAN/WAN experiments](EXPERIMENT_GUIDE.md).

## Troubleshooting

| Symptom | What to check |
|---|---|
| Docker Server is unreachable | Start Docker Desktop; wait for its engine; check `docker version` again |
| Image not found | Build the image and use the same local tag in `docker run` |
| Script not found or unknown arguments | Use the repository root and rebuild after pulling newer source |
| Output directory already exists | Pick a new output name; retain the previous evidence |
| Bind mount source does not exist | Create `results` on Windows first; keep the mount argument quoted |
| `tc` operation not permitted | Shaped LAN/WAN runs need `--cap-add NET_ADMIN`; the small demo does not |
| Native RR22 input format error | Its adapter requires lowercase 32-hex-character IDs; the demo performs this mapping |
| First build cannot download a layer | Inspect the actual registry/network error and retry when access is available; keep source/version pins |

This repository assumes authenticated channels in its security model; local
TCP and Docker are research execution tools. The demo's explicit legacy
Paillier1024 setting is not a 128-bit computational-security claim.
