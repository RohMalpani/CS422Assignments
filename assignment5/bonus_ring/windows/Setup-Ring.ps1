# Run in Administrator PowerShell. Omit -Apply to print the plan first.
param(
    [Parameter(Mandatory)][ValidateRange(1,5)][int]$NodeIndex,
    [Parameter(Mandatory)][ValidateSet(3,4,5)][int]$NodeCount,
    [Parameter(Mandatory)][string]$InterfaceAlias,
    [Parameter(Mandatory)][string]$NextMac,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
if ($NodeIndex -gt $NodeCount) { throw 'NodeIndex exceeds NodeCount.' }
if ($NextMac -notmatch '^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$') {
    throw 'NextMac must look like AA-BB-CC-DD-EE-FF.'
}

$next = ($NodeIndex % $NodeCount) + 1
$localIp = "10.77.0.$NodeIndex"
$nextIp = "10.77.0.$next"
$stateDir = Join-Path $PSScriptRoot '..\.state'
$statePath = Join-Path $stateDir "windows-n$NodeIndex-of-$NodeCount.json"
$destinations = @(1..$NodeCount | Where-Object { $_ -ne $NodeIndex -and $_ -ne $next })

Write-Host "n$NodeIndex on '$InterfaceAlias': add $localIp/24, pin $nextIp to $NextMac"
Write-Host "Disable IPv6 on this Ethernet adapter, enable IPv4 forwarding, and allow LAN ICMP/TCP."
foreach ($dest in $destinations) { Write-Host "route 10.77.0.$dest/32 via $nextIp" }
if (-not $Apply) {
    Write-Host 'DRY RUN: no settings changed. Re-run in Administrator PowerShell with -Apply.'
    return
}

$principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run -Apply in Administrator PowerShell.'
}
Get-NetAdapter -Name $InterfaceAlias -ErrorAction Stop | Out-Null
if (Test-Path $statePath) { throw "State already exists: $statePath; run Undo-Ring.ps1 first." }
if (Get-NetIPAddress -InterfaceAlias $InterfaceAlias -IPAddress $localIp -ErrorAction SilentlyContinue) {
    throw "$localIp is already assigned."
}
foreach ($dest in $destinations) {
    if (Get-NetRoute -AddressFamily IPv4 -DestinationPrefix "10.77.0.$dest/32" -ErrorAction SilentlyContinue) {
        throw "A host route for 10.77.0.$dest already exists; inspect it first."
    }
}
$priorNeighbor = Get-NetNeighbor -InterfaceAlias $InterfaceAlias -IPAddress $nextIp -ErrorAction SilentlyContinue
if ($priorNeighbor | Where-Object { $_.State -eq 'Permanent' }) {
    throw "A permanent neighbor entry for $nextIp already exists; inspect it first."
}

$old = Get-NetIPInterface -InterfaceAlias $InterfaceAlias -AddressFamily IPv4
$oldIpv6Binding = (Get-NetAdapterBinding -Name $InterfaceAlias -ComponentID ms_tcpip6).Enabled
New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
[pscustomobject]@{
    NodeIndex = $NodeIndex
    NodeCount = $NodeCount
    InterfaceAlias = $InterfaceAlias
    OldForwarding = [string]$old.Forwarding
    OldDhcp = [string]$old.Dhcp
    OldIpv6Binding = [bool]$oldIpv6Binding
} | ConvertTo-Json | Set-Content -Path $statePath -Encoding UTF8
Write-Host "Saved prior interface settings to $statePath"

if ($oldIpv6Binding) {
    # Changing this binding restarts the adapter, so do it before adding IP/routes.
    Disable-NetAdapterBinding -Name $InterfaceAlias -ComponentID ms_tcpip6 -Confirm:$false
    for ($attempt = 0; $attempt -lt 15; $attempt++) {
        if ((Get-NetAdapter -Name $InterfaceAlias).Status -eq 'Up') { break }
        Start-Sleep -Seconds 1
    }
    if ((Get-NetAdapter -Name $InterfaceAlias).Status -ne 'Up') {
        throw "Adapter $InterfaceAlias did not come back up; run Undo-Ring.ps1."
    }
}
New-NetIPAddress -InterfaceAlias $InterfaceAlias -IPAddress $localIp -PrefixLength 24 -PolicyStore ActiveStore | Out-Null
Set-NetIPInterface -InterfaceAlias $InterfaceAlias -AddressFamily IPv4 -Forwarding Enabled
$existing = Get-NetNeighbor -InterfaceAlias $InterfaceAlias -IPAddress $nextIp -ErrorAction SilentlyContinue
if ($existing) { $existing | Remove-NetNeighbor -Confirm:$false }
New-NetNeighbor -InterfaceAlias $InterfaceAlias -IPAddress $nextIp -LinkLayerAddress ($NextMac -replace ':','-') -State Permanent -PolicyStore ActiveStore | Out-Null
foreach ($dest in $destinations) {
    New-NetRoute -DestinationPrefix "10.77.0.$dest/32" -InterfaceAlias $InterfaceAlias -NextHop $nextIp -PolicyStore ActiveStore | Out-Null
}

$icmpName = "CS422BonusRing-ICMP-n$NodeIndex"
$tcpName = "CS422BonusRing-TCP-n$NodeIndex"
New-NetFirewallRule -Name $icmpName -DisplayName $icmpName -Direction Inbound -Action Allow -Protocol ICMPv4 -IcmpType 8 -RemoteAddress '10.77.0.0/24' -InterfaceAlias $InterfaceAlias -Profile Any | Out-Null
New-NetFirewallRule -Name $tcpName -DisplayName $tcpName -Direction Inbound -Action Allow -Protocol TCP -LocalAddress $localIp -RemoteAddress '10.77.0.0/24' -InterfaceAlias $InterfaceAlias -Profile Any | Out-Null
Write-Host "Configured n$NodeIndex. Run Verify-Ring.ps1; Undo-Ring.ps1 restores these changes."
