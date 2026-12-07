"""Let macOS and Windows Gloo ranks exchange addresses (bonus ring only).

Gloo's full-mesh connect publishes each rank's listening address in the
rendezvous store as raw bytes. The tested macOS build uses a 136-byte record
(128-byte ``sockaddr_storage``, 4-byte sequence, 4-byte padding); the Windows
build sends a 68-byte record (64-byte address storage, 4-byte sequence).
Those bytes are copied straight out of memory, so both the address-family
layout and record length differ by OS:

    macOS (BSD):    [sa_len=16][sa_family=2]   port   IPv4 address ...
    Windows:        [sa_family=2 as uint16 LE]  port   IPv4 address ...

Port and address sit at the same offsets on both, so a Windows rank reading
a Mac's record (or the reverse) sees a garbage address family and cannot
connect. ``PortableStore`` wraps the store Gloo uses. Records are stored in
the Windows layout (68 bytes); a macOS rank converts the address family and
moves the sequence number between offsets 128 and 64 on the way in and out.

Found by logging the store traffic of a local Windows run: see DECISIONS.md.
"""

import re
import sys

import torch.distributed as dist

MAC_RECORD_SIZE = 136      # 128-byte sockaddr_storage + sequence + padding
WIRE_RECORD_SIZE = 68      # Windows: 64-byte address storage + sequence
WIRE_ADDRESS_SIZE = 64
MAC_SEQUENCE_OFFSET = 128
AF_INET = 2                # same value on macOS and Windows
BSD_SOCKADDR_IN_LEN = 16   # sa_len of a macOS sockaddr_in
# Gloo address keys look like "0/2" (device index / rank); "0/rank_2" holds
# a hostname and is left alone.
ADDRESS_KEY = re.compile(r"(^|/)\d+$")


def to_store(value: bytes, bsd_layout: bool = sys.platform == "darwin") -> bytes:
    """Local Gloo address bytes -> 68-byte Windows-layout wire records."""
    local_size = MAC_RECORD_SIZE if bsd_layout else WIRE_RECORD_SIZE
    family = bytes([BSD_SOCKADDR_IN_LEN, AF_INET]) if bsd_layout else bytes([AF_INET, 0])
    if not value or len(value) % local_size:
        return value
    records = [value[i:i + local_size] for i in range(0, len(value), local_size)]
    if any(record[:2] != family for record in records):
        return value
    if not bsd_layout:
        return value
    return b"".join(
        bytes([AF_INET, 0]) + record[2:WIRE_ADDRESS_SIZE]
        + record[MAC_SEQUENCE_OFFSET:MAC_SEQUENCE_OFFSET + 4]
        for record in records
    )


def from_store(value: bytes, bsd_layout: bool = sys.platform == "darwin") -> bytes:
    """68-byte wire records -> this machine's native Gloo address bytes."""
    if not value or len(value) % WIRE_RECORD_SIZE:
        return value
    records = [value[i:i + WIRE_RECORD_SIZE] for i in range(0, len(value), WIRE_RECORD_SIZE)]
    if any(record[:2] != bytes([AF_INET, 0]) for record in records):
        return value
    if not bsd_layout:
        return value
    return b"".join(
        bytes([BSD_SOCKADDR_IN_LEN, AF_INET]) + record[2:WIRE_ADDRESS_SIZE]
        + bytes(MAC_SEQUENCE_OFFSET - WIRE_ADDRESS_SIZE)
        + record[WIRE_ADDRESS_SIZE:WIRE_RECORD_SIZE] + bytes(4)
        for record in records
    )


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
