param(
    [Parameter(Mandatory)][ValidateRange(1,5)][int]$NodeIndex,
    [Parameter(Mandatory)][ValidateSet(3,4,5)][int]$NodeCount,
    [Parameter(Mandatory)][string]$InterfaceAlias
)
$ErrorActionPreference = 'Stop'
if ($NodeIndex -gt $NodeCount) { throw 'NodeIndex exceeds NodeCount.' }
$next = ($NodeIndex % $NodeCount) + 1

Write-Host '--- Ethernet adapter ---'
Get-NetAdapter -Name $InterfaceAlias | Format-Table Name,MacAddress,Status
Get-NetIPAddress -InterfaceAlias $InterfaceAlias -AddressFamily IPv4 | Format-Table IPAddress,PrefixLength
Write-Host '--- forwarding and next-neighbor ARP ---'
Get-NetIPInterface -InterfaceAlias $InterfaceAlias -AddressFamily IPv4 | Format-Table InterfaceAlias,Forwarding,Dhcp
Get-NetAdapterBinding -Name $InterfaceAlias -ComponentID ms_tcpip6 | Format-Table Name,ComponentID,Enabled
Get-NetNeighbor -InterfaceAlias $InterfaceAlias -IPAddress "10.77.0.$next" | Format-Table IPAddress,LinkLayerAddress,State
Write-Host '--- host routes ---'
foreach ($dest in 1..$NodeCount) {
    if ($dest -ne $NodeIndex -and $dest -ne $next) {
        Get-NetRoute -AddressFamily IPv4 -DestinationPrefix "10.77.0.$dest/32" |
            Format-Table DestinationPrefix,NextHop,InterfaceAlias
    }
}
Write-Host '--- ping other nodes ---'
foreach ($dest in 1..$NodeCount) {
    if ($dest -ne $NodeIndex) {
        Test-Connection -ComputerName "10.77.0.$dest" -Count 1 -ErrorAction Continue
    }
}
