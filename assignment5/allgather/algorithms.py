"""Point-to-point AllGather implementations using PyTorch Distributed."""

from __future__ import annotations

from functools import lru_cache

import torch
import torch.distributed as dist


def ring_allgather(local_block: torch.Tensor) -> list[torch.Tensor]:
    """Give every rank one block from every rank, in rank order.

    In each of p - 1 rounds, send the most recently received block to the
    next rank in the ring and receive a new block from the previous rank.
    Each block has the same shape and dtype, and lives on the CPU for Gloo.
    """
    rank = dist.get_rank()
    world_size = dist.get_world_size()
    previous_rank = (rank - 1) % world_size
    next_rank = (rank + 1) % world_size

    blocks: list[torch.Tensor | None] = [None] * world_size
    blocks[rank] = local_block.clone()
    outgoing = local_block

    for step in range(world_size - 1):
        incoming = torch.empty_like(local_block)

        # Start both operations before waiting so every rank can make progress.
        receive_request = dist.irecv(incoming, src=previous_rank)
        send_request = dist.isend(outgoing, dst=next_rank)
        send_request.wait()
        receive_request.wait()

        origin = (rank - step - 1) % world_size
        blocks[origin] = incoming
        outgoing = incoming

    # Every slot is filled after p - 1 rounds. Keep the result in rank order.
    return [block for block in blocks if block is not None]


@lru_cache(maxsize=None)
def _exchange_plan(world_size: int, algorithm: str):
    """Work out each rank's partner and block owners before communication.

    Rank ownership depends only on the schedule, not on the data. Planning it
    locally avoids sending block labels alongside every message.
    """
    if world_size < 1 or world_size & (world_size - 1):
        raise ValueError(f"{algorithm} requires a power-of-two rank count")

    rounds = world_size.bit_length() - 1
    if algorithm == "recursive-doubling":
        partners = [
            [rank ^ (1 << step) for rank in range(world_size)]
            for step in range(rounds)
        ]
    elif algorithm == "swing":
        # Swing's reduce-scatter uses 1, -1, 3, -5, ... . AllGather
        # reverses those steps, starting with the most distant partner.
        offsets = [sum((-2) ** index for index in range(step + 1))
                   for step in range(rounds)]
        partners = [
            [(rank + offset if rank % 2 == 0 else rank - offset) % world_size
             for rank in range(world_size)]
            for offset in reversed(offsets)
        ]
    else:
        raise ValueError(f"unknown algorithm: {algorithm}")

    known = [{rank} for rank in range(world_size)]
    plan = [[] for _ in range(world_size)]
    for round_partners in partners:
        for rank, peer in enumerate(round_partners):
            if round_partners[peer] != rank or not known[rank].isdisjoint(known[peer]):
                raise ValueError("invalid exchange schedule")
            plan[rank].append((peer, tuple(sorted(known[rank])),
                               tuple(sorted(known[peer]))))
        known = [known[rank] | known[peer]
                 for rank, peer in enumerate(round_partners)]

    if any(len(owners) != world_size for owners in known):
        raise ValueError("exchange schedule did not reach every rank")
    return tuple(tuple(rank_plan) for rank_plan in plan)


def _exchange_allgather(local_block: torch.Tensor, algorithm: str) -> list[torch.Tensor]:
    rank = dist.get_rank()
    world_size = dist.get_world_size()
    plan = _exchange_plan(world_size, algorithm)[rank]
    blocks = {rank: local_block.clone()}

    for peer, send_owners, receive_owners in plan:
        outgoing = torch.stack([blocks[owner] for owner in send_owners])
        incoming = torch.empty_like(outgoing)
        receive_request = dist.irecv(incoming, src=peer)
        send_request = dist.isend(outgoing, dst=peer)
        send_request.wait()
        receive_request.wait()
        for index, owner in enumerate(receive_owners):
            blocks[owner] = incoming[index]

    return [blocks[owner] for owner in range(world_size)]


def recursive_doubling_allgather(local_block: torch.Tensor) -> list[torch.Tensor]:
    """Exchange accumulated blocks with XOR partners 1, 2, 4, ... away."""
    return _exchange_allgather(local_block, "recursive-doubling")


def swing_allgather(local_block: torch.Tensor) -> list[torch.Tensor]:
    """Exchange accumulated blocks using Swing's alternating ring partners."""
    return _exchange_allgather(local_block, "swing")
