import json
import struct
import unittest
from pathlib import Path

from bmsbridge import BMS, Capability, Error, Event, MessageType, Request, Status
from bmsbridge import Problem, ProblemType, Severity

PROFILE = "jk-bd6a32s15p"
cases = json.loads((Path(__file__).parent / "captures" / (PROFILE + ".json")).read_text())
STATUS, SETTINGS = [bytes.fromhex(c["hex"]) for c in cases["cases"]]


def checked(frame):
    frame[-1] = sum(frame[:-1]) & 255
    return bytes(frame)


class JK02Tests(unittest.TestCase):
    def setUp(self):
        self.b = BMS(PROFILE)

    def test_fragmentation(self):
        for split in range(1, len(STATUS)):
            self.b.reset_recv_data()
            self.assertIsNone(self.b.get_cell_voltages())
            self.assertEqual(self.b.process(STATUS[:split]), Status.INCOMPLETE)
            self.assertFalse(self.b.has_data())
            self.assertEqual(self.b.process(STATUS[split:]), Status.UPDATED)
            self.assertEqual(len(self.b.get_cell_voltages()), 32)
            self.assertIsNone(self.b.get_capacity())
            self.assertEqual(self.b.get_message_count(), 1)

    def test_events(self):
        b = self.b
        self.assertEqual(b.process(STATUS + SETTINGS + STATUS[:50]), Status.UPDATED)
        self.assertEqual(b.get_events(), Event.PROBLEMS_UPDATED | Event.MEASUREMENTS_UPDATED | Event.SETTINGS_UPDATED)
        self.assertEqual(b.get_last_message_type(), MessageType.SETTINGS)
        self.assertTrue(b.was_updated(Capability.PACK_VOLTAGE | Capability.CAPACITY))
        self.assertEqual(b.process(b""), Status.INCOMPLETE)
        self.assertFalse(b.get_events())
        self.assertFalse(b.was_updated(Capability.CURRENT))
        self.assertEqual(b.process(memoryview(STATUS)[50:]), Status.UPDATED)
        self.assertEqual(b.get_events(), Event.PROBLEMS_UPDATED | Event.MEASUREMENTS_UPDATED)
        self.assertEqual(b.get_message_count(), 3)
        self.assertEqual(b.get_capacity(), 350)
        self.assertFalse(b.was_updated(Capability.CAPACITY))

    def test_recovery(self):
        b = self.b
        self.assertEqual(b.process(b"garbage" + STATUS[:85] + STATUS), Status.UPDATED)
        self.assertEqual(b.get_last_error(), Error.INVALID_CHECKSUM)
        self.assertEqual(b.get_checksum_error_count(), 1)
        self.assertEqual(b.process(STATUS[:-1] + b"\0"), Status.INVALID)
        self.assertEqual(b.get_invalid_message_count(), 2)
        self.assertEqual(b.get_last_message_type(), MessageType.STATUS)
        self.assertFalse(b.get_events())
        self.assertEqual(b.get_soc(), 94)
        self.assertEqual(b.process(b"junk"), Status.INVALID)
        self.assertEqual(b.get_last_error(), Error.INVALID_HEADER)
        self.assertEqual(b.process(STATUS), Status.UPDATED)
        self.assertEqual(b.get_last_error(), Error.NONE)

    def test_atomic_and_independent(self):
        b = self.b
        other = BMS("jk-b2a8s30p")
        b.process(STATUS)
        self.assertEqual(other.process(STATUS), Status.INVALID)
        self.assertEqual(other.get_last_error(), Error.INVALID_VALUE)
        self.assertFalse(other.has_data())
        frame = bytearray(STATUS)
        frame[150] = 0
        frame[173] = 101
        self.assertEqual(b.process(checked(frame)), Status.INVALID)
        self.assertAlmostEqual(b.get_voltage(), 105.915, places=4)
        b.process(STATUS[:100])
        b.reset_recv_data()
        self.assertEqual(b.get_message_count(), 0)
        self.assertEqual(b.get_last_message_type(), MessageType.NONE)
        self.assertIsNone(b.get_voltage())
        self.assertEqual(b.device.id, PROFILE)
        self.assertEqual(b.process(STATUS[100:]), Status.INVALID)

    def test_zero_signed_and_probes(self):
        f = bytearray(STATUS)
        struct.pack_into("<I", f, 70, 0x0f)
        struct.pack_into("<ihh", f, 158, 0, -2000, -75)
        f[294] = 0
        b = BMS("jk-b2a8s30p")
        self.assertEqual(b.process(checked(f)), Status.UPDATED)
        self.assertEqual(b.get_current(), 0)
        self.assertEqual(b.get_cell_temperature_count(), 1)
        self.assertEqual(b.get_cell_temperature_probe(0), -7.5)
        self.assertIsNone(b.get_cell_temperature_probe(1))
        self.assertEqual(b.get_cell_count(), 4)
        for idx in [-1, 4, 1 << 64]:
            self.assertIsNone(b.get_cell_voltage(idx))
        struct.pack_into("<i", f, 158, 1250)
        self.assertEqual(b.process(checked(f)), Status.UPDATED)
        self.assertEqual(b.get_current(), 1.25)

    def test_info_and_requests(self):
        b = self.b
        for kind, cmd in [(Request.START_STREAM, 0x96), (Request.DEVICE_INFO, 0x97)]:
            data = b.get_request(kind)
            self.assertEqual(data[:-1], bytes.fromhex("aa 55 90 eb") + bytes([cmd]) + bytes(14))
            self.assertEqual(data[-1], sum(data[:-1]) % 256)
        f = bytearray(300)
        f[:5] = bytes.fromhex("55 aa eb 90 03")
        f[6:19] = b"JK-BD6A32S15P"
        f[30:35] = b"20.19"
        self.assertEqual(b.process(checked(f)), Status.UPDATED)
        self.assertEqual(b.get_model(), "JK-BD6A32S15P")
        self.assertEqual(b.get_firmware_version(), "20.19")
        self.assertFalse(b.has_data())
        self.assertEqual(b.get_events(), Event.DEVICE_INFO_UPDATED)
        f[4] = 0x42
        self.assertEqual(b.process(checked(f)), Status.INVALID)
        self.assertEqual(b.get_last_error(), Error.UNKNOWN_MESSAGE)

    def test_settings_alone_are_not_measurements(self):
        self.assertEqual(self.b.process(SETTINGS), Status.UPDATED)
        self.assertIsNotNone(self.b.get_capacity())
        self.assertFalse(self.b.has_data())
        self.b.process(STATUS)
        self.b.process(SETTINGS)
        self.assertTrue(self.b.has_data())

    def test_multiple_message_types_and_full_width_cycles(self):
        f = bytearray(STATUS)
        struct.pack_into("<I", f, 182, 70000)
        self.b.process(checked(f) + SETTINGS)
        self.assertTrue(self.b.received_message(MessageType.STATUS))
        self.assertTrue(self.b.received_message(MessageType.SETTINGS))
        self.assertEqual(self.b.get_last_message_type(), MessageType.SETTINGS)
        self.assertEqual(self.b.get_cycle_count(), 70000)
        self.b.process(SETTINGS)
        self.assertFalse(self.b.received_message(MessageType.STATUS))
        self.assertFalse(self.b.was_updated(Capability.CYCLE_COUNT))


def problem_frame(code):
    frame = bytearray(STATUS)
    frame[166:170] = code.to_bytes(4, "little")
    return checked(frame)


def test_problem_reports():
    b = BMS(PROFILE)
    assert b.supports(Capability.PROBLEMS)
    assert b.get_problems() is b.get_problem_count() is b.get_problem_code() is None
    assert b.has_problem(ProblemType.UNKNOWN) is b.get_problem_severity() is None
    assert b.process(STATUS) == Status.UPDATED
    assert b.was_updated(Capability.PROBLEMS)
    assert b.get_problem_code() == 1 << 19
    assert b.get_problems() == [Problem(ProblemType.PASSWORD_REMINDER, Severity.INFO)]
    assert b.get_problem_severity() is Severity.INFO
    assert not b.get_events() & Event.PROBLEMS_CHANGED
    assert b.process(STATUS) == Status.UPDATED
    assert not b.get_events() & Event.PROBLEMS_CHANGED

    code = (1 << 31) | (1 << 17) | (1 << 16) | (1 << 11) | (1 << 3)
    b.process(problem_frame(code))
    assert b.get_events() & Event.PROBLEMS_CHANGED
    assert b.get_problem_count() == 5
    assert b.get_problem(1) == Problem(ProblemType.CELL_UNDERVOLTAGE, Severity.PROTECTION)
    assert b.get_problem(2) == b.get_problem(3) == Problem(ProblemType.OUTPUT_FAILURE, Severity.FAULT)
    assert b.get_problem(0) == b.get_problem(4) == Problem(ProblemType.UNKNOWN, Severity.WARNING)
    assert b.has_problem(ProblemType.UNKNOWN) is True
    assert b.get_problem_severity() is Severity.FAULT
    for index in (-1, 5, True, 2**64):
        assert b.get_problem(index) is None
    assert b.get_last_error() == Error.NONE
    assert b.get_invalid_message_count() == 0

    bad = bytearray(problem_frame(0))
    bad[-1] ^= 1
    assert b.process(bad) == Status.INVALID
    assert not b.get_events()
    b.process(SETTINGS)
    assert not b.was_updated(Capability.PROBLEMS)
    assert b.get_problem_code() == code
    b.process(problem_frame(0))
    assert b.get_events() & Event.PROBLEMS_CHANGED
    assert b.get_problem_severity() is Severity.OK
    assert b.get_problems() == []
    assert b.get_problem_count() == b.get_problem_code() == 0
    assert b.has_problem(ProblemType.UNKNOWN) is False
    b.process(STATUS + problem_frame(0))
    assert b.get_events() & Event.PROBLEMS_CHANGED
    assert b.get_problems() == []
    b.reset_recv_data()
    assert b.get_problems() is None
