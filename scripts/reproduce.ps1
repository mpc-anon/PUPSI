param(
    [ValidateSet('loopback', 'LAN', 'WAN200')]
    [string]$Network = 'loopback'
)
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ResultRoot = Join-Path $RepoRoot 'results'
New-Item -ItemType Directory -Force -Path $ResultRoot | Out-Null
$RunName = 'check-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
function Invoke-DockerChecked {
    param([string[]]$DockerArguments)
    & docker @DockerArguments
    if ($LASTEXITCODE -ne 0) { throw "Docker failed with exit code $LASTEXITCODE" }
}
$BaseImage = 'registry-1.docker.io/library/python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c'
Invoke-DockerChecked -DockerArguments @('build', '--build-arg', "PYTHON_IMAGE=$BaseImage", '-t', 'pupsi:reference', $RepoRoot)
Invoke-DockerChecked -DockerArguments @('run', '--rm', '--entrypoint', 'python', 'pupsi:reference', '-m', 'unittest', 'discover', '-s', 'tests', '-v')
$RunArguments = @('run', '--rm')
if ($Network -ne 'loopback') { $RunArguments += @('--cap-add', 'NET_ADMIN') }
$RunArguments += @('--mount', "type=bind,source=$ResultRoot,target=/app/results", 'pupsi:reference', '--scenario', 'all', '--network', $Network, '--output', "results/$RunName")
Invoke-DockerChecked -DockerArguments $RunArguments
Write-Host "Verified results: $(Join-Path $ResultRoot $RunName)"
