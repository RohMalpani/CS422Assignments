"""Unit tests for the macOS <-> Windows Gloo address translation.

Run with: python -m unittest test_portable_store
"""

import unittest

from portable_store import MAC_RECORD_SIZE, WIRE_RECORD_SIZE, from_store, to_store

PORT_AND_IP = bytes([0xFF, 0x57, 10, 77, 0, 1])   # port 65367, 10.77.0.1


def mac_record(first_two: bytes, seq: int, padding: bytes = bytes(4)) -> bytes:
    """One 136-byte macOS Gloo address record."""
    body = first_two + PORT_AND_IP
    return (body + bytes(128 - len(body)) + seq.to_bytes(4, "little") + padding)


def windows_record(seq: int) -> bytes:
    """One 68-byte Windows Gloo address record."""
    body = bytes([2, 0]) + PORT_AND_IP
    return body + bytes(64 - len(body)) + seq.to_bytes(4, "little")


MAC = mac_record(bytes([16, 2]), seq=1)
WINDOWS = windows_record(seq=1)


class TranslationTest(unittest.TestCase):
    def test_mac_writes_windows_layout(self):
        self.assertEqual(to_store(MAC, bsd_layout=True), WINDOWS)

    def test_mac_reads_back_its_own_layout(self):
        self.assertEqual(from_store(WINDOWS, bsd_layout=True), MAC)

    def test_windows_bytes_pass_through(self):
        self.assertEqual(to_store(WINDOWS, bsd_layout=False), WINDOWS)
        self.assertEqual(from_store(WINDOWS, bsd_layout=False), WINDOWS)

    def test_every_record_is_converted(self):
        two_macs = MAC + mac_record(bytes([16, 2]), seq=2)
        stored = to_store(two_macs, bsd_layout=True)
        self.assertEqual(len(stored), 2 * WIRE_RECORD_SIZE)
        self.assertEqual(stored[0:2], bytes([2, 0]))
        self.assertEqual(stored[WIRE_RECORD_SIZE:WIRE_RECORD_SIZE + 2], bytes([2, 0]))
        self.assertEqual(from_store(stored, bsd_layout=True), two_macs)

    def test_mac_padding_is_not_sent(self):
        dirty = mac_record(bytes([16, 2]), seq=1, padding=bytes([3, 0x14, 5, 0x19]))
        self.assertEqual(to_store(dirty, bsd_layout=True), WINDOWS)

    def test_record_sizes(self):
        self.assertEqual(len(MAC), MAC_RECORD_SIZE)
        self.assertEqual(len(WINDOWS), WIRE_RECORD_SIZE)

    def test_non_address_values_untouched(self):
        hostname = b"DESKTOP-70QKJ6B"
        self.assertEqual(to_store(hostname, bsd_layout=True), hostname)


if __name__ == "__main__":
    unittest.main()
