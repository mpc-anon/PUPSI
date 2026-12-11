param(
    [ValidatePattern('^[A-Za-z0-9_.-]+$')]
    [string]$OutputName = ('parallel-updates-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
)
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ResultRoot = Join-Path $RepoRoot 'results'
$Reference = Join-Path $RepoRoot 'examples/paper-local-20261210/raw'
$Harness = Join-Path $PSScriptRoot 'parallel_updates.py'
New-Item -ItemType Directory -Force -Path $ResultRoot | Out-Null
if (Test-Path -LiteralPath (Join-Path $ResultRoot $OutputName)) { throw 'Choose a new output directory; existing evidence is never overwritten.' }
function Invoke-DockerChecked {
    param([string[]]$DockerArguments)
    & docker @DockerArguments
    if ($LASTEXITCODE -ne 0) { throw "Docker failed with exit code $LASTEXITCODE" }
}
$BaseImage = 'registry-1.docker.io/library/python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c'
Invoke-DockerChecked -DockerArguments @('build', '--build-arg', "PYTHON_IMAGE=$BaseImage", '-t', 'pupsi:parallel', $RepoRoot)
Invoke-DockerChecked -DockerArguments @('run', '--rm', '--entrypoint', 'python', 'pupsi:parallel', '-m', 'unittest', 'discover', '-s', 'tests', '-v')
Invoke-DockerChecked -DockerArguments @('run', '--rm', '--cap-add', 'NET_ADMIN', '--mount', "type=bind,source=$ResultRoot,target=/app/results", '--mount', "type=bind,source=$Reference,target=/reference,readonly", '--mount', "type=bind,source=$Harness,target=/app/parallel_updates.py,readonly", '--entrypoint', 'python', 'pupsi:parallel', '/app/parallel_updates.py', '--reference', '/reference', '--output', "results/$OutputName")
Write-Host "Completed d>=1 evidence: $(Join-Path $ResultRoot $OutputName)"
