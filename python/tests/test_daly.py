import json
from pathlib import Path

import pytest

from bmsbridge import BMS, Capability, Error, Event, MessageType, Request, Status, list_bms


def frames(profile):
    path = Path(__file__).parent / "captures" / (profile + ".json")
    return [bytes.fromhex(case["hex"]) for case in json.loads(path.read_text())["cases"]]


def a5(cmd, data):
    raw = bytes([0xa5, 1, cmd, 8]) + bytes.fromhex(data).ljust(8, b"\x00")
    assert len(raw) == 12
    return raw + bytes([sum(raw) % 256])


COUNTS = bytes.fromhex("a5 01 94 08 04 02 00 00 aa 00 01 40 33")
PAGE1 = a5(0x95, "01 0c80 0c81 0c82")
PAGE2 = a5(0x95, "02 0c83")
A5_STATUS = a5(0x90, "0108 0000 7562 0311")
A5_CAPACITY = a5(0x93, "01 01 01 ca 00 03 dd 38")
TEMPS = a5(0x96, "01 1e 3c")


def test_registry():
    known = {"daly-a5", "daly-d2", "daly-81"}
    assert known <= {d.id for d in list_bms(manufacturer="daly")}
    for device in known:
        b = BMS(device)
        assert b.supports(Capability.CURRENT | Capability.CELL_VOLTAGES)
        assert not b.supports(Capability.POWER)
        with pytest.raises(ValueError, match="UNSUPPORTED_REQUEST"):
            b.get_request(Request.START_STREAM)


@pytest.mark.parametrize("profile,kind,command", [
    ("daly-d2", Request.STATUS, "d2 03 0000 003e d7b9"),
    ("daly-81", Request.STATUS, "81 03 0000 0040 5bfa"),
    ("daly-81", Request.CAPACITY_REMAINING, "81 03 0041 003e 8bce"),
    ("daly-a5", Request.STATUS, "a5 80 90 08 0000000000000000 bd"),
])
def test_requests(profile, kind, command):
    assert BMS(profile).get_request(kind) == bytes.fromhex(command)


@pytest.mark.parametrize("profile,packet", [
    ("daly-a5", A5_STATUS), ("daly-d2", frames("daly-d2")[0]),
    ("daly-81", frames("daly-81")[0]),
])
def test_stream(profile, packet):
    b = BMS(profile)
    for split in range(1, len(packet)):
        b.reset_recv_data()
        assert b.process(packet[:split]) == Status.INCOMPLETE
        assert b.process(packet[split:]) == Status.UPDATED
        assert b.get_last_message_type() == MessageType.STATUS
    old = b.get_voltage()
    bad = bytearray(packet)
    bad[-1] ^= 1
    assert b.process(bad) == Status.INVALID
    assert b.get_last_error() == Error.INVALID_CHECKSUM
    assert b.get_checksum_error_count() == 1
    assert not b.get_events()
    assert b.get_voltage() == old
    assert b.process(b"junk" + packet[:7] + packet + packet) == Status.UPDATED
    assert b.get_message_count() == 3


@pytest.mark.parametrize("counts", [COUNTS, a5(0x94, "04 00")])
def test_counts_alone_are_not_measurements(counts):
    b = BMS("daly-a5")
    b.process(counts)
    assert b.get_cell_count() == 4
    assert not b.has_data()
    b.process(PAGE1)
    assert not b.has_data()
    b.process(PAGE2)
    assert b.has_data()
    b.process(a5(0x94, "03 00"))
    assert not b.has_data()  # Changed cell count invalidates the only reading.


def test_probe_availability():
    b = BMS("daly-a5")
    b.process(COUNTS)
    b.process(a5(0x96, "01 ff ff"))
    assert b.get_cell_temperature_count() == 0
    assert not b.has_data()
    b.process(TEMPS)
    assert b.has_data()


def test_a5_partial_updates():
    b = BMS("daly-a5")
    assert b.process(A5_STATUS + A5_CAPACITY) == Status.UPDATED
    assert b.get_soc() == 78.5 and b.get_current() == -5
    assert b.get_voltage() == pytest.approx(26.4)
    assert b.get_capacity_remaining() == pytest.approx(253.24)
    assert b.was_updated(Capability.SOC | Capability.CAPACITY_REMAINING)
    assert b.process(COUNTS) == Status.UPDATED
    assert b.get_events() == Event.SETTINGS_UPDATED
    assert b.get_cell_count() == 4
    assert b.process(PAGE1) == Status.INCOMPLETE
    assert b.get_cell_voltages() is None
    assert b.process(PAGE2) == Status.UPDATED
    old = b.get_cell_voltages()
    assert old == pytest.approx([3.2, 3.201, 3.202, 3.203])
    assert b.process(TEMPS) == Status.UPDATED
    assert b.get_cell_temperature_probe(0) == -10
    assert b.get_cell_temperature_probe(1) == 20
    assert b.process(a5(0x95, "01 0d00 0d00 0d00")) == Status.INCOMPLETE
    assert b.process(a5(0x95, "03")) == Status.INVALID
    assert b.get_cell_voltages() == old
    assert b.process(PAGE2) == Status.INVALID
    b.reset_recv_data()
    assert b.process(PAGE1) == Status.INVALID
    assert b.process(a5(0x94, "31 02")) == Status.INVALID
    assert b.process(a5(0x94, "04 00")) == Status.UPDATED
    assert b.get_cell_temperature_count() == 0


def test_81_second_block_preserves_voltage():
    b = BMS("daly-81")
    first, second = frames("daly-81")
    b.process(first)
    assert b.get_capacity_remaining() is None
    assert b.get_cell_temperature_count() == 0
    assert b.process(second) == Status.UPDATED
    assert b.get_voltage() == 13
    assert not b.was_updated(Capability.PACK_VOLTAGE)
    assert b.was_updated(Capability.CAPACITY_REMAINING)
    assert BMS("daly-d2").process(second) == Status.INVALID


def test_a5_maximum_pack():
    b = BMS("daly-a5")
    b.process(a5(0x94, "30 10"))
    for number in range(1, 17):
        b.process(a5(0x95, f"{number:02x} 0ce4 0ce4 0ce4"))
    assert b.get_cell_voltages() == pytest.approx([3.3] * 48)
    for number in range(1, 4):
        b.process(a5(0x96, f"{number:02x}" + " 3c" * 7))
    assert b.get_cell_temperature_count() == 16
    assert b.get_cell_temperature_probe(15) == 20
    b.process(COUNTS)
    assert b.get_cell_voltages() is None
    assert b.get_cell_temperature_count() is None


@pytest.mark.parametrize("model,commands", [
    ("A5", [0x90, 0x93, 0x94, 0x95, 0x96]),
    ("D2", [0]),
    ("81", [0, 0x41]),
])
def test_ble_polling(model, commands, tmp_path):
    import asyncio
    from hardware.session import acquire, load_target

    config = tmp_path / "device.toml"
    config.write_text(f'bms="Daly"\nmodel="{model}"\nprotocol="BLE"\ntimeout_seconds=1\n'
                      '[ble]\naddress="mock"\nnotify=1\nwrite=2\n')
    target = load_target(config)
    if model == "A5":
        replies = [A5_STATUS, A5_CAPACITY, COUNTS, PAGE1 + PAGE2, TEMPS]
    else:
        replies = frames(target.bms.device.id)
    seen = []

    class Client:
        def __init__(self, address, timeout):
            assert address == "mock"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            pass

        async def start_notify(self, char, callback):
            self.notify = callback

        async def stop_notify(self, char):
            pass

        async def write_gatt_char(self, char, data, response):
            seen.append(data[2] if model == "A5" else data[3])
            frame = replies.pop(0)
            for i in range(0, len(frame), 10):
                self.notify(None, frame[i:i + 10])

    b = asyncio.run(acquire(target, Client))
    assert seen == commands
    assert b.get_cell_count() == 4
    assert b.get_capacity_remaining() is not None
    assert not b.get_invalid_message_count()


def board_frame(frame, address):
    data = bytes([frame[0], address]) + frame[2:-1]
    return data + bytes([sum(data) & 255])


def test_a5_product_settings_and_isolation():
    first = BMS("daly-a5")
    second = BMS("daly-a5")
    assert BMS("jk-bd6a32s15p").product is None
    assert first.product.get_mode_code() is None
    first.product.configure(request_address=0x40, response_address=1, request_fill=0xaa)
    second.product.configure(request_address=0x41, response_address=2, request_fill=0xaa)
    assert first.get_request(Request.STATUS) == bytes.fromhex("a5409008" + "aa"*8 + "cd")
    assert second.get_request(Request.STATUS) == bytes.fromhex("a5419008" + "aa"*8 + "ce")
    for board, address in [(first, 1), (second, 2)]:
        echo = board.get_request(Request.STATUS)
        assert board.process(echo) == Status.INVALID
        assert not board.has_data()
        assert board.process(board_frame(COUNTS, address)) == Status.UPDATED
        assert board.process(board_frame(PAGE1, address)) == Status.INCOMPLETE
    assert first.process(board_frame(PAGE2, 2)) == Status.INVALID
    assert first.get_cell_voltages() is None
    assert second.process(board_frame(PAGE2, 2)) == Status.UPDATED
    assert first.process(PAGE2) == Status.UPDATED
    assert second.process(board_frame(A5_CAPACITY, 2)) == Status.UPDATED
    assert second.product.get_mode_code() == 1
    assert first.product.get_mode_code() is None
    second.reset_recv_data()
    assert second.product.get_mode_code() is None
    assert second.get_request(Request.STATUS)[1] == 0x41
    assert second.process(A5_CAPACITY) == Status.INVALID
    assert second.process(board_frame(A5_CAPACITY, 2)) == Status.UPDATED
    second.product.configure()
    assert not second.has_data()
    assert second.get_request(Request.STATUS)[1] == 0x80


@pytest.mark.parametrize("config", [
    {"response_address": 0}, {"response_address": 17}, {"request_address": 1},
    {"request_address": 0x180}, {"request_fill": -1}, {"request_fill": True},
])
def test_bad_address_preserves_data(config):
    b = BMS("daly-a5")
    b.process(A5_STATUS)
    with pytest.raises(ValueError):
        b.product.configure(**config)
    assert b.get_current() == -5


def test_received_types_and_cycles():
    b = BMS("daly-81")
    first, second = frames("daly-81")
    assert b.get_cycle_count() is None
    b.process(first)
    assert b.get_cycle_count() is None
    b.process(first + second)
    assert b.get_last_message_type() == MessageType.CAPACITY
    assert b.received_message(MessageType.STATUS)
    assert b.received_message(MessageType.CAPACITY)
    assert b.get_cycle_count() == 0
    assert b.was_updated(Capability.CYCLE_COUNT)
    b.process(first[:1])
    assert not b.received_message(MessageType.STATUS)
    assert not b.received_message(MessageType.CAPACITY)
    assert b.get_cycle_count() == 0
    assert not b.was_updated(Capability.CYCLE_COUNT)
    b.reset_recv_data()
    assert b.get_cycle_count() is None


def test_lost_page_and_reconnect():
    b = BMS("daly-a5")
    b.process(COUNTS + PAGE1 + PAGE2)
    old = b.get_cell_voltages()
    b.process(a5(0x95, "01 0d00 0d00 0d00"))
    assert not b.received_message(MessageType.CELL_VOLTAGES)
    assert b.get_cell_voltages() == old
    assert not b.was_updated(Capability.CELL_VOLTAGES)
    b.reset_recv_data()
    assert b.process(PAGE2) == Status.INVALID
    assert b.get_cell_voltages() is None


def with_crc(data):
    crc = 0xffff
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = (crc >> 1) ^ (0xa001 if crc & 1 else 0)
    return data + crc.to_bytes(2, "little")


@pytest.mark.parametrize("profile,offset,width", [("daly-d2", 119, 8), ("daly-81", 91, 4)])
def test_modbus_problem_register(profile, offset, width):
    b = BMS(profile)
    assert not b.supports(Capability.PROBLEMS)
    assert b.product.get_problem_code() is None
    *other, report = frames(profile)
    for frame in other:
        b.process(frame)
        assert b.product.get_problem_code() is None
    b.process(report)
    assert b.product.get_problem_code() == 0
    data = bytearray(report[:-2])
    raw = bytes.fromhex("ff123456789abcde")[:width]
    data[offset:offset + width] = raw
    assert b.process(with_crc(data)) == Status.UPDATED
    assert b.get_problems() is b.get_problem_code() is None
    assert not b.get_events() & Event.PROBLEMS_UPDATED
    assert b.process(data + report[-2:]) == Status.INVALID
    assert b.product.get_problem_code() == int.from_bytes(raw, "big")
    if profile == "daly-d2":
        data[2] = 130
        assert b.process(with_crc(data + bytes(6))) == Status.UPDATED
        assert b.product.get_problem_code() is None
    b.reset_recv_data()
    assert b.product.get_problem_code() is None
