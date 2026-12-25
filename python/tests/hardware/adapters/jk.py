"""JK02 BLE identification and streaming handshake."""
from bmsbridge import Event, Request


async def acquire(bms, request):
    await request(Request.DEVICE_INFO, Event.DEVICE_INFO_UPDATED, "device information")
    reported = (bms.get_model() or "").rstrip().replace("_", "-")
    if reported.casefold() != bms.device.model.casefold():
        raise ValueError(f"Expected {bms.device.model}, device reported {reported!r}")
    await request(Request.START_STREAM, Event.SETTINGS_UPDATED | Event.MEASUREMENTS_UPDATED,
                  "settings and status")
