"""Daly BLE polls. The decoder publishes multipart data after the final page."""
from bmsbridge import MessageType, Request


async def acquire(bms, request):
    await request(Request.STATUS, MessageType.STATUS, "Daly status")
    if bms.device.id == "daly-d2":
        return
    await request(Request.CAPACITY_REMAINING, MessageType.CAPACITY, "Daly capacity")
    if bms.device.id == "daly-a5":
        await request(Request.COUNTS, MessageType.COUNTS, "Daly counts")
        await request(Request.CELL_VOLTAGES, MessageType.CELL_VOLTAGES, "Daly cells")
        if bms.get_cell_temperature_count() != 0:
            await request(Request.TEMPERATURES, MessageType.TEMPERATURES, "Daly temperatures")
