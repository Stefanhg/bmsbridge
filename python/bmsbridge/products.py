"""Profile-specific extensions. No product semantics are inferred by BMS."""

from . import _bindings


class DalyA5:
    """Local Daly A5 framing configuration and raw device status."""

    def __init__(self, instance):
        self._instance = instance

    def configure(self, *, request_address=0x80, response_address=1, request_fill=0):
        """Set local framing options and discard previously received data."""
        values = (request_address, response_address, request_fill)
        if any(type(value) is not int or not 0 <= value <= 255 for value in values):
            raise ValueError("A5 configuration values must be integer bytes")
        if not _bindings._library().bms_daly_a5_configure(self._instance, *values):
            raise ValueError("A5 expects request 0x80 or 0x40–0x4f and response 1–16")

    def get_mode_code(self):
        """Raw first data byte of the last valid A5 0x93 reply, if received."""
        return _bindings.daly_a5_mode(self._instance)


class DalyModbus:
    """Raw register access for Daly D2 and 81."""

    def __init__(self, instance):
        self._instance = instance

    def get_problem_code(self) -> int | None:
        """Return the vendor register from a supported layout, or None."""
        return _bindings.problem_code(self._instance, daly=True)


def product_for(instance):
    available = getattr(_bindings._library(), "bms_daly_a5_available", None)
    if available and available(instance):
        return DalyA5(instance)
    available = getattr(_bindings._library(), "bms_daly_modbus_available", None)
    if available and available(instance):
        return DalyModbus(instance)
    return None
