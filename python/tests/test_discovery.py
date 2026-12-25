import asyncio
import tomllib
from types import SimpleNamespace

import pytest

from hardware.discover import FFE0, FFE1, discover, suggest
from hardware.session import check_ble


def characteristic(handle, *properties):
    return SimpleNamespace(uuid=FFE1, handle=handle, properties=properties)


def service(*chars):
    return SimpleNamespace(uuid=FFE0, characteristics=chars)


def test_discovery_output(monkeypatch, capsys):
    class Scanner:
        @staticmethod
        async def discover(timeout, return_adv):
            device = SimpleNamespace(address="AA:BB:CC:DD:EE:FF")
            adv = SimpleNamespace(local_name="JK", rssi=-50)
            return {device.address: (device, adv)}

    class Client:
        def __init__(self, device, timeout):
            self.services = [service(characteristic(3, "notify", "write-without-response"))]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            pass

    monkeypatch.setattr("builtins.input", lambda _: "1")
    asyncio.run(discover(Scanner, Client, 1))
    output = capsys.readouterr().out
    config = tomllib.loads(output[output.rindex("[ble]"):])["ble"]
    check_ble(config)
    assert config == {"address": "AA:BB:CC:DD:EE:FF", "notify": FFE1,
                      "write": FFE1, "write_response": False}


def test_duplicate_uuids():
    services = [service(characteristic(3, "write"), characteristic(5, "notify"))]
    assert suggest("address", services) == {
        "address": "address", "notify": 5, "write": 3, "write_response": True,
    }


@pytest.mark.parametrize("chars", [
    [], [characteristic(3, "write")],
    [characteristic(3, "notify", "write"), characteristic(5, "notify")],
])
def test_no_guess_for_missing_or_ambiguous_endpoints(chars):
    assert suggest("address", [service(*chars)]) is None


@pytest.mark.parametrize("base", ["fff", "ff0"])
def test_daly_characteristics(base):
    from hardware.discover import bt_uuid

    notify = bt_uuid(base + "1")
    write = bt_uuid(base + "2")
    service = SimpleNamespace(uuid=bt_uuid(base + "0"), characteristics=[
        SimpleNamespace(uuid=notify, properties=["notify"]),
        SimpleNamespace(uuid=write, properties=["write-without-response"]),
    ])
    assert suggest("address", [service]) == {
        "address": "address", "notify": notify, "write": write, "write_response": False,
    }
