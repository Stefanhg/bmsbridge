"""Daly BLE polls. The decoder publishes multipart data after the final page."""
from bmsbridge import MessageType, Request


async def _status(request):
    await request(Request.STATUS, MessageType.STATUS, "Daly status")


async def _status_and_capacity(request):
    await _status(request)
    await request(Request.CAPACITY_REMAINING, MessageType.CAPACITY, "Daly capacity")


async def acquire_d2(bms, request):
    await _status(request)


async def acquire_81(bms, request):
    await _status_and_capacity(request)


async def acquire_a5(bms, request):
    await _status_and_capacity(request)
    await request(Request.COUNTS, MessageType.COUNTS, "Daly counts")
    await request(Request.CELL_VOLTAGES, MessageType.CELL_VOLTAGES, "Daly cells")
    if bms.get_cell_temperature_count() != 0:
        await request(Request.TEMPERATURES, MessageType.TEMPERATURES, "Daly temperatures")
