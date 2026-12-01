"""Benchmark all five algorithms and generate four PDF plots."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

from plot_results import ALLGATHER, BROADCAST, make_plots


MESSAGE_SIZES = (1024, 16384, 65536, 1048576)
RANK_COUNTS = (2, 4, 8)
FIXED_RANKS = 8
FIXED_BYTES = 65536
FIELDS = ("collective", "algorithm", "ranks", "message_bytes", "median_ms",
          "warmups", "repeats")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.warmups < 0 or args.repeats < 1:
        parser.error("warmups cannot be negative and repeats must be positive")

    base = Path(__file__).parent
    output = base / "results" / "all_results.csv"
    output.parent.mkdir(parents=True, exist_ok=True)

    configurations = []
    for algorithm in ALLGATHER + BROADCAST:
        for size in MESSAGE_SIZES:
            configurations.append((algorithm, FIXED_RANKS, size))
        for ranks in RANK_COUNTS:
            case = (algorithm, ranks, FIXED_BYTES)
            if case not in configurations:
                configurations.append(case)

    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for index, (algorithm, ranks, size) in enumerate(configurations, 1):
            command = [sys.executable, str(base / "run_local.py"),
                       "--algorithm", algorithm, "--ranks", str(ranks),
                       "--message-bytes", str(size), "--warmups", str(args.warmups),
                       "--repeats", str(args.repeats), "--json"]
            completed = subprocess.run(command, text=True, capture_output=True,
                                       timeout=120, check=False)
            if completed.returncode:
                raise RuntimeError(f"failed: {algorithm}, {ranks} ranks, {size} bytes\n"
                                   f"{completed.stdout}{completed.stderr}")
            result = json.loads(completed.stdout.strip().splitlines()[-1])
            writer.writerow({field: result[field] for field in FIELDS})
            stream.flush()
            print(f"{index}/{len(configurations)}: {algorithm}, {ranks} ranks, "
                  f"{size} bytes: {result['median_ms']:.3f} ms", flush=True)

    for path in make_plots(output, base / "figures", FIXED_RANKS, FIXED_BYTES):
        print(f"wrote {path}")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
