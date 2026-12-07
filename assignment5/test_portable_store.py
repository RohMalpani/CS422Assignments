"""Unit tests for the macOS <-> Windows Gloo address translation.

Run with: python -m unittest test_portable_store
"""

import unittest

from portable_store import RECORD_SIZE, from_store, to_store

PORT_AND_IP = bytes([0xFF, 0x57, 10, 77, 0, 1])   # port 65367, 10.77.0.1


def record(first_two: bytes, seq: int, padding: bytes = bytes(4)) -> bytes:
    """One 136-byte Gloo address record with the given layout prefix."""
    body = first_two + PORT_AND_IP
    return (body + bytes(128 - len(body)) + seq.to_bytes(4, "little") + padding)


MAC = record(bytes([16, 2]), seq=1)
WINDOWS = record(bytes([2, 0]), seq=1)


class TranslationTest(unittest.TestCase):
    def test_mac_writes_windows_layout(self):
        self.assertEqual(to_store(MAC, bsd_layout=True), WINDOWS)

    def test_mac_reads_back_its_own_layout(self):
        self.assertEqual(from_store(WINDOWS, bsd_layout=True), MAC)

    def test_windows_bytes_pass_through(self):
        self.assertEqual(to_store(WINDOWS, bsd_layout=False), WINDOWS)
        self.assertEqual(from_store(WINDOWS, bsd_layout=False), WINDOWS)

    def test_every_record_is_converted(self):
        two_macs = MAC + record(bytes([16, 2]), seq=2)
        stored = to_store(two_macs, bsd_layout=True)
        self.assertEqual(len(stored), 2 * RECORD_SIZE)
        self.assertEqual(stored[0:2], bytes([2, 0]))
        self.assertEqual(stored[RECORD_SIZE:RECORD_SIZE + 2], bytes([2, 0]))

    def test_uninitialized_padding_is_zeroed(self):
        dirty = record(bytes([2, 0]), seq=1, padding=bytes([3, 0x14, 5, 0x19]))
        self.assertEqual(to_store(dirty, bsd_layout=False), WINDOWS)

    def test_non_address_values_untouched(self):
        hostname = b"DESKTOP-70QKJ6B"
        self.assertEqual(to_store(hostname, bsd_layout=True), hostname)


if __name__ == "__main__":
    unittest.main()
