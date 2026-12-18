"""Integration regression: bonus Gloo must use the IP, not interface lookup.

Run with the assignment environment: python -m unittest test_bonus_binding
"""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import unittest


class BonusBindingTest(unittest.TestCase):
    def test_collectives_with_explicit_ip(self):
        for algorithm, count in (("ring", 3), ("ring", 4),
                                 ("recursive-doubling", 2), ("recursive-doubling", 4),
                                 ("swing", 2), ("swing", 4),
                                 ("binary-tree", 3), ("binary-tree", 4),
                                 ("binomial-tree", 3), ("binomial-tree", 4)):
            with self.subTest(algorithm=algorithm, ranks=count):
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                children = []
                try:
                    for rank in range(count):
                        env = dict(os.environ, RANK=str(rank), WORLD_SIZE=str(count),
                                   MASTER_ADDR="127.0.0.1", MASTER_PORT=str(port),
                                   BONUS_RING_RUN="1", BONUS_RING_IP="127.0.0.1",
                                   GLOO_SOCKET_IFNAME="no_such_ring_interface")
                        children.append(subprocess.Popen(
                            [sys.executable, str(Path(__file__).with_name("worker.py")),
                             "--algorithm", algorithm, "--message-bytes", "1024",
                             "--warmups", "0", "--repeats", "1", "--json"],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True))
                    for rank, child in enumerate(children):
                        stdout, stderr = child.communicate(timeout=45)
                        self.assertEqual(child.returncode, 0, stdout + stderr)
                        self.assertIn("correctness passed", stderr)
                        if rank == 0:
                            result = json.loads(stdout.strip().splitlines()[-1])
                            self.assertEqual(result["algorithm"], algorithm)
                            self.assertEqual(result["ranks"], count)
                finally:
                    for child in children:
                        if child.poll() is None:
                            child.kill()
                        child.communicate()


if __name__ == "__main__":
    unittest.main()
