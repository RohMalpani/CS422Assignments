# Assignment 5: collective communication

This folder implements ring, recursive-doubling, and Swing AllGather, plus
binary-tree and binomial-tree Broadcast, using PyTorch Distributed with the
Gloo backend. In AllGather, each rank contributes `--message-bytes` bytes and
receives every rank's block in rank order. In Broadcast, rank 0 provides the
message and all ranks receive it.

From this directory, activate a Python 3.11+ environment and install the
requirements:

```sh
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Run an individual case:

```sh
python run_local.py --algorithm ring --ranks 4 --message-bytes 1024
python run_local.py --algorithm recursive-doubling --ranks 8 --message-bytes 1024
python run_local.py --algorithm swing --ranks 8 --message-bytes 1024
python run_local.py --algorithm binary-tree --ranks 8 --message-bytes 1024
python run_local.py --algorithm binomial-tree --ranks 8 --message-bytes 1024
```

`run_local.py` starts one copy of `worker.py` per rank using the same rank and
world-size environment variables that `torchrun` would supply. The worker
checks the result, runs two warmups, then reports the median of five measured
runs. For each run, the reported time is the slowest rank's time. Gloo uses CPU
tensors here.
Recursive doubling and Swing currently require a power-of-two rank count
(for example 2, 4, 8, or 16). Ring and both Broadcast algorithms work with any
positive rank count.

Run all experiments and generate four PDF plots:

```sh
python run_all.py
```

`run_all.py` tests 1 KiB, 16 KiB, 64 KiB, and 1 MiB messages at eight ranks,
then tests 2, 4, and 8 ranks with a fixed 64 KiB message. It uses one warmup
and the median of three measured runs per case. It writes the 30 results to
`results/all_results.csv` and plots to `figures/`. Run `python plot_results.py`
to remake the plots from the CSV without repeating the measurements. These are
single-machine measurements, so they do not demonstrate Swing's advantage on
a physical ring network.

The submission report is `report.pdf`; its source is `report.tex`. Rebuild it
from this directory with `tectonic report.tex` after changing the text or plots.

On the tested Mac, `torchrun --standalone` stalled while resolving an IPv6
rendezvous address before starting any worker processes. Use `run_local.py`
for single-machine tests; it starts the same worker directly on each rank.

Structure:

- `allgather/algorithms.py`: ring, recursive doubling, and Swing.
- `broadcast/algorithms.py`: binary-tree and binomial-tree Broadcast.
- `worker.py`: correctness and timing for one run configuration.
- `run_local.py`: start local ranks for one configuration.
- `run_all.py`: benchmark all configurations.
- `plot_results.py`: generate the four PDF plots.
- `results/`: recorded experiment data.
- `figures/`: plots for the report.
- `bonus_ring/`: reversible Mac/Windows setup, verification, capture, and
  per-host launch scripts for the isolated Ethernet bonus rehearsal.

Swing follows the peer selection in [De Sensi et al., *Swing: Short-cutting
Rings for Higher Bandwidth Allreduce*](https://www.usenix.org/system/files/nsdi24-de-sensi.pdf).
Its AllGather phase uses the reduce-scatter peer schedule in reverse order.
