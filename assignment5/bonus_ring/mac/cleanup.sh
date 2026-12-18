#!/usr/bin/env bash
# Usage: sudo ./cleanup.sh NODE_INDEX NODE_COUNT
set -euo pipefail

if (( $# != 2 )); then echo "Usage: sudo $0 NODE_INDEX (3|4|5)" >&2; exit 2; fi
(( EUID == 0 )) || { echo "Run with sudo" >&2; exit 1; }
node=$1
count=$2
[[ "$count" == 3 || "$count" == 4 || "$count" == 5 ]] && [[ "$node" =~ ^[1-5]$ ]] && (( node <= count )) || exit 2
root_dir=$(cd "$(dirname "$0")/.." && pwd)
state="$root_dir/.state/mac-n${node}-of-${count}.env"
[[ -f "$state" ]] || { echo "Missing state file: $state" >&2; exit 1; }
# The setup script validates every field before creating this local file.
source "$state"
next=$((NODE % COUNT + 1))
next_ip="10.77.0.$next"

for (( dest=1; dest<=COUNT; dest++ )); do
  if (( dest != NODE && dest != next )); then
    route -n delete -host "10.77.0.$dest" "$next_ip" || true
  fi
done
arp -d "$next_ip" ifscope "$IFACE" || true
ifconfig "$IFACE" inet "10.77.0.$NODE" -alias || true
sysctl "net.inet.ip.forwarding=$OLD_FORWARDING"
sysctl "net.inet.ip.redirect=$OLD_REDIRECT"
sysctl "net.inet.icmp.drop_redirect=$OLD_DROP_REDIRECT"
if [[ "${OLD_IPV6:-}" == Automatic ]]; then
  networksetup -setv6automatic "$IPV6_SERVICE"
fi
rm "$state"
echo "Removed ring settings for n$NODE."
