"""Offline checks for the test adapter. These never import Bleak or open a radio."""
import asyncio
import json
from pathlib import Path

import pytest

from hardware.session import acquire, load_target


class ReplayClient:
    def __init__(self, address, timeout):
        self.commands = []
        self.closed = self.stopped = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def start_notify(self, characteristic, callback):
        self.notify = callback

    async def stop_notify(self, characteristic):
        self.stopped = True

    async def write_gatt_char(self, characteristic, data, response):
        self.commands.append(data[4])
        if data[4] == 0x97:
            info = bytearray(300)
            info[:5] = bytes.fromhex("55 aa eb 90 03")
            info[6:19] = b"JK-BD6A32S15P"
            info[30:35] = b"20.19"
            info[-1] = sum(info[:-1]) & 255
            self.notify(None, info)
        else:
            assert data[4] == 0x96
            path = Path(__file__).parent / "captures" / "jk-bd6a32s15p.json"
            cases = json.loads(path.read_text())["cases"]
            frames = b"".join(bytes.fromhex(case["hex"]) for case in reversed(cases))
            for i in range(0, len(frames), 23):
                self.notify(None, frames[i:i + 23])


@pytest.fixture
def config(tmp_path):
    template = Path(__file__).parent / "hardware" / "config.example.toml"
    path = tmp_path / "config.toml"
    path.write_text(template.read_text().replace('address = ""', 'address = "test"'))
    return path


def test_replay(config):
    client = ReplayClient("test", 1)
    result = asyncio.run(acquire(load_target(config), lambda *a, **kw: client))
    assert result.get_voltage() == pytest.approx(105.915)
    assert result.get_capacity() == 350
    assert result.get_message_count() == 3
    assert client.commands == [0x97, 0x96]
    assert client.closed and client.stopped


def test_wrong_device(config):
    config.write_text(config.read_text().replace("JK-BD6A32S15P", "JK-B2A8S30P"))
    client = ReplayClient("test", 1)
    with pytest.raises(ValueError, match="device reported"):
        asyncio.run(acquire(load_target(config), lambda *a, **kw: client))
    assert client.commands == [0x97]
    assert client.closed and client.stopped


def test_timeout(config):
    class SilentClient(ReplayClient):
        async def write_gatt_char(self, *args, **kwargs):
            pass

    config.write_text(config.read_text().replace("timeout_seconds = 20", "timeout_seconds = 0.02"))
    client = SilentClient("test", 1)
    with pytest.raises(TimeoutError, match="device information"):
        asyncio.run(acquire(load_target(config), lambda *a, **kw: client))
    assert client.closed and client.stopped


def test_timeout_after_successful_session(config):
    class SilentClient(ReplayClient):
        async def write_gatt_char(self, *args, **kwargs):
            pass

    config.write_text(config.read_text().replace("timeout_seconds = 20", "timeout_seconds = 0.1"))
    target = load_target(config)
    asyncio.run(acquire(target, ReplayClient))
    assert target.bms.has_data()
    with pytest.raises(TimeoutError):
        asyncio.run(acquire(target, SilentClient))
    assert not target.bms.has_data()
    assert target.bms.get_voltage() is None
    assert target.bms.get_message_count() == 0


def test_unregistered_profile_never_connects(config, monkeypatch):
    from hardware.session import BLE_ADAPTERS

    target = load_target(config)
    monkeypatch.delitem(BLE_ADAPTERS, target.bms.device.protocol)
    with pytest.raises(ValueError, match="No BLE adapter"):
        asyncio.run(acquire(target, lambda *a, **kw: pytest.fail("unexpected connection")))
