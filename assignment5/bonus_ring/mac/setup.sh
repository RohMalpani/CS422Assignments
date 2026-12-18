#!/usr/bin/env bash
# Usage: ./setup.sh NODE_INDEX NODE_COUNT ETHERNET_IFACE NEXT_NEIGHBOR_MAC [--apply]
set -euo pipefail

if (( $# < 4 || $# > 5 )); then
  echo "Usage: $0 NODE_INDEX (3|4|5) ETHERNET_IFACE NEXT_NEIGHBOR_MAC [--apply]" >&2
  exit 2
fi

node=$1
count=$2
iface=$3
next_mac=$4
mode=${5:---dry-run}
[[ "$count" == 3 || "$count" == 4 || "$count" == 5 ]] || { echo "Node count must be 3, 4, or 5" >&2; exit 2; }
[[ "$node" =~ ^[1-5]$ ]] && (( node <= count )) || { echo "Invalid node index" >&2; exit 2; }
[[ "$iface" =~ ^[a-zA-Z0-9_.-]+$ ]] || { echo "Invalid interface name" >&2; exit 2; }
[[ "$next_mac" =~ ^([[:xdigit:]]{2}:){5}[[:xdigit:]]{2}$ ]] || { echo "Use a MAC such as aa:bb:cc:dd:ee:ff" >&2; exit 2; }
[[ "$mode" == --dry-run || "$mode" == --apply ]] || { echo "Expected --apply or --dry-run" >&2; exit 2; }

next=$((node % count + 1))
local_ip="10.77.0.$node"
next_ip="10.77.0.$next"
root_dir=$(cd "$(dirname "$0")/.." && pwd)
state="$root_dir/.state/mac-n${node}-of-${count}.env"

ifconfig "$iface" >/dev/null
service=$(networksetup -listnetworkserviceorder | awk -v device="$iface" '
  /^\([0-9]+\) / { service=substr($0, index($0, ") ") + 2) }
  index($0, "Device: " device ")") { print service; exit }
')
[[ -n "$service" ]] || { echo "No macOS network service found for $iface" >&2; exit 1; }
old_ipv6=$(networksetup -getinfo "$service" | sed -n 's/^IPv6: //p')
[[ "$old_ipv6" == Automatic || "$old_ipv6" == Off ]] || {
  echo "IPv6 mode on $service is '$old_ipv6'; only Automatic/Off can be safely restored" >&2
  exit 1
}
if [[ "$mode" == --dry-run ]]; then
  echo "DRY RUN for n$node on $iface: add $local_ip/24, pin $next_ip to $next_mac"
  echo "Disable IPv6 on Ethernet service '$service'; enable IPv4 forwarding and disable ICMP redirects."
  for (( dest=1; dest<=count; dest++ )); do
    if (( dest != node && dest != next )); then
      echo "route 10.77.0.$dest/32 via $next_ip"
    fi
  done
  echo "No settings changed. Re-run with sudo and --apply to configure this host."
  exit 0
fi

(( EUID == 0 )) || { echo "Apply with sudo" >&2; exit 1; }
[[ ! -e "$state" ]] || { echo "State already exists: $state; run cleanup first" >&2; exit 1; }
if ifconfig "$iface" | grep -Eq "inet[[:space:]]+$local_ip([[:space:]]|$)"; then
  echo "$local_ip is already assigned on $iface" >&2
  exit 1
fi
for (( dest=1; dest<=count; dest++ )); do
  if (( dest != node && dest != next )); then
    if netstat -rn -f inet | awk -v ip="10.77.0.$dest" '$1==ip {found=1} END {exit !found}'; then
      echo "A host route for 10.77.0.$dest already exists; inspect it first" >&2
      exit 1
    fi
  fi
done

mkdir -p "$(dirname "$state")"
{
  printf 'NODE=%s\nCOUNT=%s\nIFACE=%s\n' "$node" "$count" "$iface"
  printf 'OLD_FORWARDING=%s\n' "$(sysctl -n net.inet.ip.forwarding)"
  printf 'OLD_REDIRECT=%s\n' "$(sysctl -n net.inet.ip.redirect)"
  printf 'OLD_DROP_REDIRECT=%s\n' "$(sysctl -n net.inet.icmp.drop_redirect)"
  printf 'IPV6_SERVICE=%q\nOLD_IPV6=%q\n' "$service" "$old_ipv6"
} > "$state"

echo "Saved prior settings to $state"
if [[ "$old_ipv6" == Automatic ]]; then
  networksetup -setv6off "$service"
fi
ifconfig "$iface" inet "$local_ip/24" alias
arp -S "$next_ip" "$next_mac" ifscope "$iface"
for (( dest=1; dest<=count; dest++ )); do
  if (( dest != node && dest != next )); then
    route -n add -host "10.77.0.$dest" "$next_ip"
  fi
done
sysctl net.inet.ip.forwarding=1
sysctl net.inet.ip.redirect=0
sysctl net.inet.icmp.drop_redirect=1
echo "Configured n$node. Run mac/verify.sh; mac/cleanup.sh restores these changes."
