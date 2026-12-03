#!/usr/bin/env bash
# Run on an intermediate Mac while another host pings across it.
set -euo pipefail
if (( $# != 1 )); then echo "Usage: sudo $0 ETHERNET_IFACE" >&2; exit 2; fi
(( EUID == 0 )) || { echo "Run with sudo" >&2; exit 1; }
echo "Capturing Ethernet headers and IP TTL for n1 <-> n3. Stop with Ctrl-C."
tcpdump -enni "$1" -vv 'icmp and (host 10.77.0.1 or host 10.77.0.3)'
