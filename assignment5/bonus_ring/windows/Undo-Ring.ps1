# Run in Administrator PowerShell after Setup-Ring.ps1 -Apply.
param(
    [Parameter(Mandatory)][ValidateRange(1,5)][int]$NodeIndex,
    [Parameter(Mandatory)][ValidateSet(3,4,5)][int]$NodeCount
)
$ErrorActionPreference = 'Stop'
$statePath = Join-Path $PSScriptRoot "..\.state\windows-n$NodeIndex-of-$NodeCount.json"
if (-not (Test-Path $statePath)) { throw "Missing state file: $statePath" }
$state = Get-Content $statePath -Raw | ConvertFrom-Json
$principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run in Administrator PowerShell.'
}
$next = ($NodeIndex % $NodeCount) + 1
$nextIp = "10.77.0.$next"
$iface = $state.InterfaceAlias

foreach ($dest in 1..$NodeCount) {
    if ($dest -ne $NodeIndex -and $dest -ne $next) {
        Get-NetRoute -AddressFamily IPv4 -DestinationPrefix "10.77.0.$dest/32" -ErrorAction SilentlyContinue |
            Where-Object { $_.InterfaceAlias -eq $iface -and $_.NextHop -eq $nextIp } |
            Remove-NetRoute -Confirm:$false
    }
}
Get-NetNeighbor -InterfaceAlias $iface -IPAddress $nextIp -ErrorAction SilentlyContinue |
    Where-Object { $_.State -eq 'Permanent' } | Remove-NetNeighbor -Confirm:$false
Get-NetIPAddress -InterfaceAlias $iface -IPAddress "10.77.0.$NodeIndex" -ErrorAction SilentlyContinue |
    Remove-NetIPAddress -Confirm:$false
Set-NetIPInterface -InterfaceAlias $iface -AddressFamily IPv4 -Forwarding $state.OldForwarding
if ($state.OldDhcp -eq 'Enabled') {
    Set-NetIPInterface -InterfaceAlias $iface -AddressFamily IPv4 -Dhcp Enabled
}
foreach ($name in @("CS422BonusRing-ICMP-n$NodeIndex", "CS422BonusRing-TCP-n$NodeIndex")) {
    Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
}
if ($state.OldIpv6Binding -eq $true -and
    -not (Get-NetAdapterBinding -Name $iface -ComponentID ms_tcpip6).Enabled) {
    Enable-NetAdapterBinding -Name $iface -ComponentID ms_tcpip6 -Confirm:$false
}
Remove-Item $statePath
Write-Host "Removed ring settings for n$NodeIndex."
