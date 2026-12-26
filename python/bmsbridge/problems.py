"""Device reports are independent of receive errors."""
from dataclasses import dataclass
from enum import IntEnum


class ProblemType(IntEnum):
    """Category of one reported condition."""

    UNKNOWN = 0
    CELL_OVERVOLTAGE = 1
    CELL_UNDERVOLTAGE = 2
    PACK_OVERVOLTAGE = 3
    PACK_UNDERVOLTAGE = 4
    CHARGE_OVERCURRENT = 5
    DISCHARGE_OVERCURRENT = 6
    SHORT_CIRCUIT = 7
    CHARGE_OVERTEMPERATURE = 8
    CHARGE_UNDERTEMPERATURE = 9
    DISCHARGE_OVERTEMPERATURE = 10
    DISCHARGE_UNDERTEMPERATURE = 11
    OUTPUT_OVERTEMPERATURE = 12
    SYSTEM_OVERTEMPERATURE = 13
    COMMUNICATION_FAILURE = 14
    OUTPUT_FAILURE = 15
    SENSOR_FAILURE = 16
    WIRE_RESISTANCE = 17
    CELL_COUNT_MISMATCH = 18
    FULLY_CHARGED = 19
    GPS_DISCONNECTED = 20
    PASSWORD_REMINDER = 21
    DISCHARGE_START_FAILURE = 22
    MODULE_ANOMALY = 23
    PROTECTION_RELEASE_FAILURE = 24
    REMOTE_LOCK = 25


class Severity(IntEnum):
    """Ordered severity of device reports. OK represents an empty report."""

    OK = 0
    INFO = 1
    WARNING = 2
    PROTECTION = 3
    FAULT = 4


@dataclass(frozen=True)
class Problem:
    """One reported condition, decoded by the selected C driver."""

    type: ProblemType
    severity: Severity
