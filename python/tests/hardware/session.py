"""Hardware-only acquisition. All protocol request and response bytes belong to C."""
import asyncio
import math
import tomllib
from dataclasses import dataclass

from bmsbridge import BMS, MessageType, list_bms

from .adapters import daly, jk


BLE_ADAPTERS = {
    "jk-bd6a32s15p": jk.acquire,
    "jk-b2a8s30p": jk.acquire,
    "daly-a5": daly.acquire,
    "daly-d2": daly.acquire,
    "daly-81": daly.acquire,
}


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
    adapter = BLE_ADAPTERS.get(bms.device.id)
    if target.protocol != "BLE" or adapter is None:
        raise ValueError(f"No {target.protocol} adapter for {bms.device.id}")
    check_ble(config)
    bms.reset_recv_data()
    packets = asyncio.Queue()

    def received(_sender, data):
        packets.put_nowait(bytes(data))

    async def request(kind, needed, description):
        nonlocal stage
        stage = f"waiting for {description}"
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
                    await adapter(bms, request)
                finally:
                    await client.stop_notify(config["notify"])
    except TimeoutError as exc:
        raise TimeoutError(f"BLE timeout while {stage}. Decoded {bms.get_message_count()} "
                           f"frames, last error {bms.get_last_error().name}") from exc
    return bms
