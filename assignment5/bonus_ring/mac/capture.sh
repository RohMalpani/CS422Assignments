#!/usr/bin/env bash
# Run on an intermediate Mac while another host pings across it.
set -euo pipefail
if (( $# != 1 && $# != 3 )); then
  echo "Usage: sudo $0 ETHERNET_IFACE [SOURCE_NODE DESTINATION_NODE]" >&2
  exit 2
fi
(( EUID == 0 )) || { echo "Run with sudo" >&2; exit 1; }
iface=$1
source_node=${2:-1}
destination_node=${3:-3}
[[ "$source_node" =~ ^[1-5]$ && "$destination_node" =~ ^[1-5]$ && "$source_node" != "$destination_node" ]] || {
  echo "Source and destination must be different node numbers from 1 to 5" >&2
  exit 2
}
echo "Capturing Ethernet source/destination MACs and IPv4 TTL for n${source_node} -> n${destination_node}. Stop with Ctrl-C."
tcpdump -enni "$iface" -vv "icmp and src host 10.77.0.$source_node and dst host 10.77.0.$destination_node"
