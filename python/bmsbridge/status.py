from enum import IntEnum, IntFlag


class Status(IntEnum):
    INCOMPLETE = 0
    UPDATED = 1
    INVALID = 2


class MessageType(IntEnum):
    NONE = 0
    SETTINGS = 1
    STATUS = 2
    DEVICE_INFO = 3
    CELL_VOLTAGES = 4
    TEMPERATURES = 5
    CAPACITY = 6
    COUNTS = 7


class Event(IntFlag):
    MEASUREMENTS_UPDATED = 1
    SETTINGS_UPDATED = 2
    DEVICE_INFO_UPDATED = 4


class Error(IntEnum):
    NONE = 0
    INVALID_CHECKSUM = 1
    INVALID_LENGTH = 2
    INVALID_HEADER = 3
    UNKNOWN_MESSAGE = 4
    BUFFER_OVERFLOW = 5
    INVALID_VALUE = 6
    UNSUPPORTED_PROTOCOL = 7
    UNSUPPORTED_REQUEST = 8


class Request(IntEnum):
    DEVICE_INFO = 0
    START_STREAM = 1
    STATUS = 2
    CAPACITY_REMAINING = 3
    COUNTS = 4
    CELL_VOLTAGES = 5
    TEMPERATURES = 6
