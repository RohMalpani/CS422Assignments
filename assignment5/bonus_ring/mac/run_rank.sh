#!/usr/bin/env bash
# Usage: ./run_rank.sh NODE_INDEX NODE_COUNT ETHERNET_IFACE ALGORITHM [MESSAGE_BYTES]
set -euo pipefail
if (( $# < 4 || $# > 5 )); then
  echo "Usage: $0 NODE_INDEX NODE_COUNT ETHERNET_IFACE ALGORITHM [MESSAGE_BYTES]" >&2
  exit 2
fi
node=$1
count=$2
iface=$3
algorithm=$4
bytes=${5:-1024}
[[ "$count" =~ ^[2-5]$ ]] && [[ "$node" =~ ^[1-5]$ ]] && (( node <= count )) || exit 2
[[ "$bytes" =~ ^[0-9]+$ ]] && (( bytes > 0 )) || exit 2
if [[ "$algorithm" == recursive-doubling || "$algorithm" == swing ]] && (( count != 2 && count != 4 )); then
  echo "$algorithm currently needs a power-of-two rank count (2 or 4)" >&2
  exit 2
fi
root_dir=$(cd "$(dirname "$0")/../.." && pwd)
python="$root_dir/.venv/bin/python"
[[ -x "$python" ]] || { echo "Missing $python; create the venv on this Mac" >&2; exit 1; }
export RANK=$((node - 1)) WORLD_SIZE=$count MASTER_ADDR=10.77.0.1 MASTER_PORT=29500
export GLOO_SOCKET_IFNAME=$iface
export BONUS_RING_RUN=1
export BONUS_RING_IP="10.77.0.$node"
exec "$python" "$root_dir/worker.py" --algorithm "$algorithm" --message-bytes "$bytes"
