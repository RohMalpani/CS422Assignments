"""Point-to-point Broadcast algorithms with rank 0 as the root."""

import torch
import torch.distributed as dist


def binary_tree_broadcast(message: torch.Tensor) -> torch.Tensor:
    """Send the root's message down a binary heap-shaped tree."""
    rank = dist.get_rank()
    world_size = dist.get_world_size()

    if rank == 0:
        data = message.clone()
    else:
        data = torch.empty_like(message)
        parent = (rank - 1) // 2
        dist.irecv(data, src=parent).wait()

    # A node forwards the message only after it has received the complete copy.
    children = (2 * rank + 1, 2 * rank + 2)
    sends = [dist.isend(data, dst=child)
             for child in children if child < world_size]
    for request in sends:
        request.wait()
    return data


def binomial_tree_broadcast(message: torch.Tensor) -> torch.Tensor:
    """Double the number of ranks holding the message each round."""
    rank = dist.get_rank()
    world_size = dist.get_world_size()
    data = message.clone() if rank == 0 else torch.empty_like(message)

    distance = 1
    while distance < world_size:
        if rank < distance:
            destination = rank + distance
            if destination < world_size:
                dist.isend(data, dst=destination).wait()
        elif rank < 2 * distance:
            dist.irecv(data, src=rank - distance).wait()
        distance *= 2
    return data
