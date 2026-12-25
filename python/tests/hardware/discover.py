"""Find a BLE device and inspect its GATT properties without writing commands."""
import argparse
import asyncio
import json

FFE0 = "0000ffe0-0000-1000-8000-00805f9b34fb"
FFE1 = "0000ffe1-0000-1000-8000-00805f9b34fb"


def bt_uuid(short):
    return f"0000{short}-0000-1000-8000-00805f9b34fb"


def suggest(address, services):
    """Match a unique JK or Daly pair. UUIDs alone do not identify a protocol."""
    all_chars = [c for service in services for c in service.characteristics]
    layouts = {
        FFE0: (FFE1, FFE1),
        bt_uuid("fff0"): (bt_uuid("fff1"), bt_uuid("fff2")),
        bt_uuid("ff00"): (bt_uuid("ff01"), bt_uuid("ff02")),
    }
    pairs = []
    for service in services:
        layout = layouts.get(service.uuid.lower())
        if not layout:
            continue
        rx, tx = layout
        notify = [c for c in service.characteristics if c.uuid.lower() == rx
                  and {"notify", "indicate"}.intersection(c.properties)]
        write = [c for c in service.characteristics if c.uuid.lower() == tx
                 and {"write", "write-without-response"}.intersection(c.properties)]
        pairs.extend((n, w) for n in notify for w in write)
    if len(pairs) != 1:
        return None
    notify, write = pairs[0]

    def endpoint(char):
        if sum(c.uuid.lower() == char.uuid.lower() for c in all_chars) > 1:
            return char.handle
        return char.uuid

    return {"address": address, "notify": endpoint(notify), "write": endpoint(write),
            "write_response": "write-without-response" not in write.properties}


async def discover(scanner, client, seconds):
    print(f"Scanning for BLE advertisements for {seconds:g} seconds...", flush=True)
    found = await scanner.discover(timeout=seconds, return_adv=True)
    devices = sorted(found.values(), key=lambda pair: pair[1].rssi, reverse=True)
    if not devices:
        raise SystemExit("No devices found. Wake the BMS and disconnect other BLE apps.")
    for i, (device, adv) in enumerate(devices, 1):
        name = adv.local_name or device.name or "(unnamed)"
        print(f"{i:3}. {device.address}  {adv.rssi:4} dBm  {name!r}")

    selection = input("Number of your BMS to inspect (Enter to quit): ").strip()
    if not selection:
        return
    if not selection.isdecimal() or not 1 <= int(selection) <= len(devices):
        raise SystemExit("Choose a device number from the list.")
    device = devices[int(selection) - 1][0]
    async with client(device, timeout=20) as connection:
        services = list(connection.services)
        for service in services:
            print(f"Service {service.uuid}")
            for char in service.characteristics:
                print(f"  {char.handle:4}  {char.uuid}  {', '.join(char.properties)}")
        config = suggest(device.address, services)

    if not config:
        raise SystemExit("No unique JK or Daly notify and write pair. Check the device "
                         "and protocol documentation before configuring the test.")
    print("\nIf this is your BMS, replace the [ble] section in "
          "python/tests/hardware/config.toml with:\n\n[ble]")
    for key, value in config.items():
        print(f"{key} = {json.dumps(value)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=8, help="BLE scan duration")
    args = parser.parse_args()
    if not 0 < args.seconds <= 300:
        parser.error("--seconds must be between 0 (exclusive) and 300")

    from bleak import BleakClient, BleakScanner
    from bleak.exc import BleakError

    try:
        asyncio.run(discover(BleakScanner, BleakClient, args.seconds))
    except (BleakError, OSError) as exc:
        raise SystemExit(f"BLE discovery failed ({exc}). Check Bluetooth access and "
                         "disconnect other apps using the BMS.") from exc
