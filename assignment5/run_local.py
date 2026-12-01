"""Launch the worker on several local ranks without torchrun."""

import argparse
import os
import socket
import subprocess
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ranks", type=int, default=4)
    parser.add_argument("--algorithm", choices=("ring", "recursive-doubling", "swing",
                                               "binary-tree", "binomial-tree"),
                        default="ring")
    parser.add_argument("--message-bytes", type=int, default=1024)
    parser.add_argument("--warmups", type=int, default=2)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.ranks < 1:
        parser.error("ranks must be positive")

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    worker = Path(__file__).with_name("worker.py")
    children = []
    try:
        for rank in range(args.ranks):
            env = os.environ.copy()
            env.update(RANK=str(rank), WORLD_SIZE=str(args.ranks),
                       MASTER_ADDR="127.0.0.1", MASTER_PORT=str(port))
            if sys.platform == "darwin":
                env.setdefault("GLOO_SOCKET_IFNAME", "lo0")
            command = [
                sys.executable, str(worker),
                "--algorithm", args.algorithm,
                "--message-bytes", str(args.message_bytes),
                "--warmups", str(args.warmups),
                "--repeats", str(args.repeats),
            ]
            if args.json:
                command.append("--json")
            children.append(subprocess.Popen(command, env=env))

        for child in children:
            if child.wait(timeout=60) != 0:
                raise RuntimeError(f"worker process {child.pid} failed")
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            child.wait()


if __name__ == "__main__":
    main()
