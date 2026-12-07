"""Run and measure one AllGather algorithm in each rank."""

import argparse
from datetime import timedelta
import json
import ipaddress
import os
import statistics
import sys
import time

import torch
import torch.distributed as dist

from allgather.algorithms import (recursive_doubling_allgather, ring_allgather,
                                  swing_allgather)
from broadcast.algorithms import binary_tree_broadcast, binomial_tree_broadcast
from portable_store import PortableStore


ALGORITHMS = {
    "ring": ring_allgather,
    "recursive-doubling": recursive_doubling_allgather,
    "swing": swing_allgather,
    "binary-tree": binary_tree_broadcast,
    "binomial-tree": binomial_tree_broadcast,
}

BROADCAST = {"binary-tree", "binomial-tree"}


def init_bonus_group(local_ip: str) -> None:
    """Construct Gloo directly: some PyTorch versions ignore Gloo pg_options."""
    address = str(ipaddress.IPv4Address(local_ip))

    def create_backend(store, rank, world_size, timeout):
        options = dist.ProcessGroupGloo._Options()
        options._timeout = timeout
        options._devices = [dist.ProcessGroupGloo.create_device(hostname=address)]
        # PortableStore lets macOS and Windows ranks read each other's addresses.
        return dist.ProcessGroupGloo(PortableStore(store), rank, world_size, options)

    dist.Backend.register_backend("ring_gloo", create_backend, devices=["cpu"])
    dist.init_process_group(backend="ring_gloo", timeout=timedelta(seconds=90))


def check_result(blocks: list[torch.Tensor], world_size: int) -> None:
    """Each output slot should contain the block from that rank."""
    if len(blocks) != world_size:
        raise AssertionError(f"expected {world_size} blocks, got {len(blocks)}")
    for origin, block in enumerate(blocks):
        expected = torch.full_like(block, origin % 256)
        if not torch.equal(block, expected):
            raise AssertionError(f"incorrect data in block from rank {origin}")


def check_broadcast_result(data: torch.Tensor, message_bytes: int) -> None:
    if data.numel() != message_bytes or not torch.all(data == 173).item():
        raise AssertionError("broadcast did not deliver the root's message")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--algorithm", choices=ALGORITHMS, default="ring")
    parser.add_argument("--message-bytes", type=int, default=1024,
                        help="bytes contributed by each rank")
    parser.add_argument("--warmups", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--json", action="store_true", help="print a machine-readable result")
    args = parser.parse_args()
    if args.message_bytes <= 0 or args.warmups < 0 or args.repeats < 1:
        parser.error("message-bytes and repeats must be positive; warmups cannot be negative")

    # The launcher supplies rank, world size, and rendezvous via env vars.
    bonus_run = os.environ.get("BONUS_RING_RUN") == "1"
    if bonus_run:
        local_ip = os.environ.get("BONUS_RING_IP")
        if not local_ip:
            parser.error("BONUS_RING_IP is required; update and use the bonus rank launcher")
        print(
            f"[rank {os.environ['RANK']}] connecting to "
            f"{os.environ['MASTER_ADDR']}:{os.environ['MASTER_PORT']} "
            f"with Gloo bound to {local_ip} "
            f"on {os.environ['GLOO_SOCKET_IFNAME']} (90s timeout)",
            file=sys.stderr,
            flush=True,
        )
        init_bonus_group(local_ip)
    else:
        dist.init_process_group(backend="gloo")
    if bonus_run:
        print(f"[rank {dist.get_rank()}] Gloo connected", file=sys.stderr, flush=True)
    try:
        rank = dist.get_rank()
        world_size = dist.get_world_size()
        algorithm = ALGORITHMS[args.algorithm]
        is_broadcast = args.algorithm in BROADCAST
        fill = (173 if rank == 0 else 0) if is_broadcast else rank % 256
        local_block = torch.full((args.message_bytes,), fill, dtype=torch.uint8)

        # Check correctness before measuring. A built-in collective is not used
        # to implement either algorithm; only point-to-point operations move data.
        output = algorithm(local_block)
        if is_broadcast:
            check_broadcast_result(output, args.message_bytes)
        else:
            check_result(output, world_size)

        if bonus_run:
            print(f"[rank {rank}] correctness passed; warming up and measuring",
                  file=sys.stderr, flush=True)

        for _ in range(args.warmups):
            algorithm(local_block)

        times_ms = []
        for _ in range(args.repeats):
            dist.barrier()  # Give all ranks the same approximate starting line.
            start = time.perf_counter()
            algorithm(local_block)
            local_seconds = time.perf_counter() - start

            # The collective completes when its slowest rank finishes. Keep
            # this measurement exchange outside the timed interval.
            slowest = torch.tensor(local_seconds, dtype=torch.float64)
            dist.all_reduce(slowest, op=dist.ReduceOp.MAX)
            times_ms.append(slowest.item() * 1000)

        if rank == 0:
            collective = "broadcast" if is_broadcast else "allgather"
            median_ms = statistics.median(times_ms)
            if args.json:
                print(json.dumps({
                    "collective": collective,
                    "algorithm": args.algorithm,
                    "ranks": world_size,
                    "message_bytes": args.message_bytes,
                    "median_ms": median_ms,
                    "warmups": args.warmups,
                    "repeats": args.repeats,
                }), flush=True)
            else:
                print(f"{args.algorithm} {collective}: ranks={world_size}, "
                      f"message bytes={args.message_bytes}, median={median_ms:.3f} ms "
                      f"({args.repeats} measured runs)")
    finally:
        dist.destroy_process_group()


if __name__ == "__main__":
    main()
