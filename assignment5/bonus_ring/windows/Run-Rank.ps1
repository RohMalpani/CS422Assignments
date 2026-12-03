# Start at the same time as the other machines' run_rank scripts.
param(
    [Parameter(Mandatory)][ValidateRange(1,5)][int]$NodeIndex,
    [Parameter(Mandatory)][ValidateRange(2,5)][int]$NodeCount,
    [Parameter(Mandatory)][string]$InterfaceAlias,
    [Parameter(Mandatory)][ValidateSet('ring','recursive-doubling','swing','binary-tree','binomial-tree')][string]$Algorithm,
    [int]$MessageBytes = 1024
)
$ErrorActionPreference = 'Stop'
if ($NodeIndex -gt $NodeCount) { throw 'NodeIndex exceeds NodeCount.' }
if ($MessageBytes -le 0) { throw 'MessageBytes must be positive.' }
if ($Algorithm -in @('recursive-doubling','swing') -and $NodeCount -notin @(2,4)) {
    throw "$Algorithm currently requires a power-of-two rank count (2 or 4)."
}
$python = Join-Path $PSScriptRoot '..\..\.venv\Scripts\python.exe'
$worker = Join-Path $PSScriptRoot '..\..\worker.py'
if (-not (Test-Path $python)) { throw "Missing $python; create and install the Windows venv first." }
$env:RANK = [string]($NodeIndex - 1)
$env:WORLD_SIZE = [string]$NodeCount
$env:MASTER_ADDR = '10.77.0.1'
$env:MASTER_PORT = '29500'
$env:GLOO_SOCKET_IFNAME = $InterfaceAlias
$env:BONUS_RING_RUN = '1'
$env:BONUS_RING_IP = "10.77.0.$NodeIndex"
& $python $worker --algorithm $Algorithm --message-bytes $MessageBytes
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
