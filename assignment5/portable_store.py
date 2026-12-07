"""Let macOS and Windows Gloo ranks exchange addresses (bonus ring only).

Gloo's full-mesh connect publishes each rank's listening address in the
rendezvous store as raw bytes: per peer, one 136-byte record holding a
128-byte ``sockaddr_storage`` followed by a sequence number. Those bytes are
copied straight out of memory, so they use the writer's own ``sockaddr``
layout, and the first two bytes differ by OS:

    macOS (BSD):    [sa_len=16][sa_family=2]   port   IPv4 address ...
    Windows/Linux:  [sa_family=2 as uint16 LE]  port   IPv4 address ...

Port and address sit at the same offsets on both, so a Windows rank reading
a Mac's record (or the reverse) sees a garbage address family and cannot
connect. ``PortableStore`` wraps the store Gloo uses and rewrites those two
bytes: records are stored in the Windows/Linux layout, and a macOS rank
converts on the way in and out. It also zeroes bytes 132-135, the padding
after the 4-byte sequence number, which Windows leaves uninitialized.

Found by logging the store traffic of a local Windows run: see DECISIONS.md.
"""

import re
import sys

import torch.distributed as dist

RECORD_SIZE = 136          # sizeof(sockaddr_storage) + sequence number + padding
AF_INET = 2                # same value on macOS and Windows
BSD_SOCKADDR_IN_LEN = 16   # sa_len of a macOS sockaddr_in
# Gloo address keys look like "0/2" (device index / rank); "0/rank_2" holds
# a hostname and is left alone.
ADDRESS_KEY = re.compile(r"(^|/)\d+$")


def _convert(value: bytes, to_store: bool, bsd_layout: bool) -> bytes:
    """Rewrite each IPv4 record between local layout and store layout."""
    if not value or len(value) % RECORD_SIZE:
        return value
    data = bytearray(value)
    for start in range(0, len(data), RECORD_SIZE):
        if bsd_layout and to_store and data[start + 1] == AF_INET:
            data[start:start + 2] = bytes([AF_INET, 0])
        elif bsd_layout and not to_store and data[start:start + 2] == bytes([AF_INET, 0]):
            data[start:start + 2] = bytes([BSD_SOCKADDR_IN_LEN, AF_INET])
        data[start + 132:start + 136] = bytes(4)
    return bytes(data)


def to_store(value: bytes, bsd_layout: bool = sys.platform == "darwin") -> bytes:
    """Local Gloo address bytes -> the shared Windows/Linux layout."""
    return _convert(value, True, bsd_layout)


def from_store(value: bytes, bsd_layout: bool = sys.platform == "darwin") -> bytes:
    """Shared Windows/Linux layout -> this machine's Gloo address bytes."""
    return _convert(value, False, bsd_layout)


class PortableStore(dist.Store):
    """Pass-through store that translates Gloo address records."""

    def __init__(self, inner: dist.Store):
        super().__init__()
        self.inner = inner

    def set(self, key, value):
        if ADDRESS_KEY.search(key):
            value = to_store(bytes(value))
        return self.inner.set(key, value)

    def get(self, key):
        value = self.inner.get(key)
        if ADDRESS_KEY.search(key):
            value = from_store(bytes(value))
        return value

    # Everything else goes straight to the real store.
    def add(self, key, amount):
        return self.inner.add(key, amount)

    def wait(self, keys, timeout=None):
        return self.inner.wait(keys) if timeout is None else self.inner.wait(keys, timeout)

    def check(self, keys):
        return self.inner.check(keys)

    def compare_set(self, key, expected, desired):
        return self.inner.compare_set(key, expected, desired)

    def delete_key(self, key):
        return self.inner.delete_key(key)

    def num_keys(self):
        return self.inner.num_keys()

    def set_timeout(self, timeout):
        return self.inner.set_timeout(timeout)
