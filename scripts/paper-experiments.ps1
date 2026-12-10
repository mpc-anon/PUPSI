param(
    [ValidatePattern('^[A-Za-z0-9_.-]+$')]
    [string]$OutputName = ('paper-local-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
)
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ResultRoot = Join-Path $RepoRoot 'results'
New-Item -ItemType Directory -Force -Path $ResultRoot | Out-Null
if (Test-Path -LiteralPath (Join-Path $ResultRoot $OutputName)) {
    throw 'Output directory already exists. Choose a new OutputName; existing evidence is never overwritten.'
}
function Invoke-DockerChecked {
    param([string[]]$DockerArguments)
    & docker @DockerArguments
    if ($LASTEXITCODE -ne 0) { throw "Docker failed with exit code $LASTEXITCODE" }
}
$BaseImage = 'registry-1.docker.io/library/python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c'
Invoke-DockerChecked -DockerArguments @('build', '--build-arg', "PYTHON_IMAGE=$BaseImage", '-t', 'pupsi:paper', $RepoRoot)
Invoke-DockerChecked -DockerArguments @('run', '--rm', '--entrypoint', 'python', 'pupsi:paper', '-m', 'unittest', 'discover', '-s', 'tests', '-v')
Invoke-DockerChecked -DockerArguments @('run', '--rm', '--cap-add', 'NET_ADMIN', '--mount', "type=bind,source=$ResultRoot,target=/app/results", '--entrypoint', 'python', 'pupsi:paper', '-m', 'pupsi.paperbench', '--output', "results/$OutputName", '--repetitions', '3')
Write-Host "Completed protocol evidence: $(Join-Path $ResultRoot $OutputName)"
