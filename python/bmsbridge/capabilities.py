from enum import IntFlag


class Capability(IntFlag):
    """Supported data groups. Combine flags with the bitwise OR operator."""

    PACK_VOLTAGE = 1 << 0
    CURRENT = 1 << 1
    SOC = 1 << 2
    CELL_VOLTAGES = 1 << 3
    TEMPERATURES = 1 << 4
    POWER = 1 << 5
    SOH = 1 << 6
    CAPACITY = 1 << 7
    CAPACITY_REMAINING = 1 << 8
    DEVICE_INFO = 1 << 9
    CYCLE_COUNT = 1 << 10
    PROBLEMS = 1 << 11


def _mask(flags: Capability) -> int:
    if not isinstance(flags, Capability):
        raise TypeError("expected Capability flags")
    if not 0 <= int(flags) < 1 << 64:
        raise ValueError("capability mask exceeds 64 bits")
    return int(flags)
