#!/usr/bin/env bash
# Usage: ./verify.sh NODE_INDEX NODE_COUNT ETHERNET_IFACE
set -euo pipefail

if (( $# != 3 )); then echo "Usage: $0 NODE_INDEX (3|4|5) ETHERNET_IFACE" >&2; exit 2; fi
node=$1
count=$2
iface=$3
[[ "$count" == 3 || "$count" == 4 || "$count" == 5 ]] && [[ "$node" =~ ^[1-5]$ ]] && (( node <= count )) || exit 2
next=$((node % count + 1))

echo "--- $iface address and MAC ---"
ifconfig "$iface" | grep -E 'ether |inet '
echo "--- IPv6 addresses (should be absent on this Ethernet adapter) ---"
ifconfig "$iface" | grep 'inet6 ' || true
echo "--- next-neighbor ARP entry ---"
arp -n -i "$iface" "10.77.0.$next"
echo "--- IPv4 forwarding and redirects ---"
sysctl net.inet.ip.forwarding net.inet.ip.redirect net.inet.icmp.drop_redirect
for (( dest=1; dest<=count; dest++ )); do
  if (( dest != node )); then
    echo "--- route from n$node to n$dest ---"
    route -n get "10.77.0.$dest" | grep -E 'route to:|destination:|gateway:|interface:'
  fi
done
