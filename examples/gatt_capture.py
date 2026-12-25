"""Print raw BLE notifications for manual testing. Requires Bleak."""
import argparse
import asyncio


async def capture(client, characteristic, seconds, decoder=None):
    if decoder is not None:
        from bmsbridge import Event


    def received(sender, data):
        if decoder is None:
            print(sender.uuid, bytes(data).hex(" "), flush=True)
            return
        status = decoder.process(data)
        if decoder.get_events() & Event.MEASUREMENTS_UPDATED:
            print(decoder.get_voltage(), "V", decoder.get_current(), "A",
                  decoder.get_soc(), "%", flush=True)
        elif decoder.get_last_error():
            print(status.name, decoder.get_last_error().name, flush=True)

    async with client:
        await client.start_notify(characteristic, received)
        try:
            await asyncio.sleep(seconds)
        finally:
            await client.stop_notify(characteristic)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address", help="BLE device address")
    parser.add_argument("characteristic", help="Notification characteristic UUID")
    parser.add_argument("--device", help="Decode notifications using this registry ID")
    parser.add_argument("--seconds", type=float, default=30)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("--seconds must be positive")

    from bleak import BleakClient

    decoder = None
    if args.device:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
        from bmsbridge import BMS
        decoder = BMS(args.device)
    asyncio.run(capture(BleakClient(args.address), args.characteristic, args.seconds, decoder))
