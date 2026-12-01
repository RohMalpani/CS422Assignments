"""Create the four assignment plots from run_all.py's CSV results."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ALLGATHER = ("ring", "recursive-doubling", "swing")
BROADCAST = ("binary-tree", "binomial-tree")


def size_label(size: int) -> str:
    return f"{size // 1048576} MiB" if size >= 1048576 else f"{size // 1024} KiB"


def make_plots(csv_path: Path, figures_dir: Path, fixed_ranks: int = 8,
               fixed_bytes: int = 65536) -> list[Path]:
    with csv_path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    figures_dir.mkdir(parents=True, exist_ok=True)
    outputs = []

    for collective, algorithms in (("allgather", ALLGATHER),
                                   ("broadcast", BROADCAST)):
        for sweep in ("message_size", "ranks"):
            fig, ax = plt.subplots(figsize=(7, 4.5))
            for algorithm in algorithms:
                selected = [row for row in rows
                            if row["collective"] == collective
                            and row["algorithm"] == algorithm
                            and (int(row["ranks"]) == fixed_ranks if sweep == "message_size"
                                 else int(row["message_bytes"]) == fixed_bytes)]
                key = "message_bytes" if sweep == "message_size" else "ranks"
                selected.sort(key=lambda row: int(row[key]))
                if not selected:
                    raise ValueError(f"missing {collective} {algorithm} {sweep} results")
                ax.plot([int(row[key]) for row in selected],
                        [float(row["median_ms"]) for row in selected],
                        marker="o", linewidth=2, label=algorithm.replace("-", " ").title())

            if sweep == "message_size":
                sizes = sorted({int(row["message_bytes"]) for row in rows
                                if row["collective"] == collective
                                and int(row["ranks"]) == fixed_ranks})
                ax.set_xscale("log", base=2)
                ax.set_xticks(sizes, [size_label(size) for size in sizes])
                ax.set_xlabel("Message size per rank" if collective == "allgather"
                              else "Broadcast message size")
                title_suffix = f"{fixed_ranks} ranks"
            else:
                counts = sorted({int(row["ranks"]) for row in rows
                                 if row["collective"] == collective
                                 and int(row["message_bytes"]) == fixed_bytes})
                ax.set_xticks(counts)
                ax.set_xlabel("Number of ranks")
                title_suffix = f"{size_label(fixed_bytes)} message"

            ax.set_ylabel("Completion time (ms)")
            ax.set_ylim(bottom=0)
            display_name = "AllGather" if collective == "allgather" else "Broadcast"
            ax.set_title(f"{display_name} completion time - {title_suffix}")
            ax.grid(alpha=0.25)
            ax.legend()
            fig.tight_layout()
            output = figures_dir / f"{collective}_vs_{sweep}.pdf"
            fig.savefig(output)
            plt.close(fig)
            outputs.append(output)
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    base = Path(__file__).parent
    parser.add_argument("--input", type=Path, default=base / "results" / "all_results.csv")
    parser.add_argument("--figures", type=Path, default=base / "figures")
    args = parser.parse_args()
    for output in make_plots(args.input, args.figures):
        print(output)
