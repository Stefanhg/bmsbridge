"""Hardware-only acquisition. All protocol request and response bytes belong to C."""
import asyncio
import math
import tomllib
from dataclasses import dataclass

from bmsbridge import BMS, Event, MessageType, Request, list_bms


@dataclass(frozen=True)
class Target:
    bms: BMS
    protocol: str
    timeout: float
    ble: dict


def load_target(path):
    with path.open("rb") as stream:
        config = tomllib.load(stream)
    for name in ("bms", "model", "protocol"):
        if not isinstance(config.get(name), str) or not config[name].strip():
            raise ValueError(f"Missing or invalid {name} in {path}")
    devices = list_bms(manufacturer=config["bms"], model=config["model"])
    if len(devices) != 1:
        raise ValueError(f"Expected one enabled profile for {config['bms']} {config['model']}")
    timeout = config.get("timeout_seconds", 20)
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout_seconds must be a positive number")
    return Target(BMS(devices[0]), config["protocol"].upper(), timeout, config.get("ble", {}))


def check_ble(config):
    if not isinstance(config, dict) or not isinstance(config.get("address"), str) or not config["address"].strip():
        raise ValueError("Set [ble].address in the local hardware configuration")
    for key in ("notify", "write"):
        value = config.get(key)
        if isinstance(value, str) and value.strip():
            continue
        if type(value) is int and 0 < value <= 65535:
            continue
        raise ValueError(f"Set [ble].{key} to a characteristic UUID or integer handle")
    if type(config.get("write_response", False)) is not bool:
        raise ValueError("write_response must be true or false")


async def acquire(target, client_factory):
    """Use one event loop for the whole BLE session, including disconnection."""
    bms, config = target.bms, target.ble
    check_ble(config)
    bms.reset_recv_data()
    packets = asyncio.Queue()

    def received(_sender, data):
        packets.put_nowait(bytes(data))

    async def request(client, kind, needed):
        await client.write_gatt_char(config["write"], bms.get_request(kind),
                                     response=config.get("write_response", False))
        while needed:
            bms.process(await packets.get())
            if isinstance(needed, MessageType):
                if bms.received_message(needed):
                    return
            else:
                needed &= ~bms.get_events()

    stage = "connecting"
    try:
        async with asyncio.timeout(target.timeout):
            async with client_factory(config["address"], timeout=target.timeout) as client:
                stage = "subscribing to notifications"
                await client.start_notify(config["notify"], received)
                try:
                    if bms.device.manufacturer == "Daly":
                        sequence = [(Request.STATUS, MessageType.STATUS)]
                        if bms.device.id != "daly-d2":
                            sequence.append((Request.CAPACITY_REMAINING, MessageType.CAPACITY))
                        if bms.device.id == "daly-a5":
                            sequence.extend([
                                (Request.COUNTS, MessageType.COUNTS),
                                (Request.CELL_VOLTAGES, MessageType.CELL_VOLTAGES),
                                (Request.TEMPERATURES, MessageType.TEMPERATURES),
                            ])
                        for kind, expected in sequence:
                            if kind == Request.TEMPERATURES and bms.get_cell_temperature_count() == 0:
                                continue
                            stage = f"waiting for Daly {kind.name}"
                            await request(client, kind, expected)
                    else:
                        stage = "waiting for device information"
                        await request(client, Request.DEVICE_INFO, Event.DEVICE_INFO_UPDATED)
                        reported = (bms.get_model() or "").rstrip().replace("_", "-")
                        if reported.casefold() != bms.device.model.casefold():
                            raise ValueError(f"Expected {bms.device.model}, device reported {reported!r}")
                        stage = "waiting for settings and status"
                        await request(client, Request.START_STREAM,
                                      Event.SETTINGS_UPDATED | Event.MEASUREMENTS_UPDATED)
                finally:
                    await client.stop_notify(config["notify"])
    except TimeoutError as exc:
        raise TimeoutError(f"BLE timeout while {stage}. Decoded {bms.get_message_count()} "
                           f"frames, last error {bms.get_last_error().name}") from exc
    return bms
