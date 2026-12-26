"""Native library access for the Python wrapper."""

import ctypes as ct
import sys
import weakref
from functools import lru_cache
from pathlib import Path

from .problems import Problem, ProblemType, Severity


class _Problem(ct.Structure):
    _fields_ = [("type", ct.c_uint8), ("severity", ct.c_uint8)]


class _Device(ct.Structure):
    _fields_ = [
        ("id", ct.c_char_p), ("manufacturer", ct.c_char_p),
        ("model", ct.c_char_p), ("category", ct.c_char_p),
        ("capabilities", ct.c_uint64), ("hardware_tested", ct.c_bool),
        ("protocol_key", ct.c_char_p),
    ]


@lru_cache(maxsize=1)
def _library():
    name = "bmsbridge.dll" if sys.platform == "win32" else "libbmsbridge.so"
    lib = ct.CDLL(str(Path(__file__).with_name(name)))
    handle = ct.c_void_p

    def bind(name, result, *args):
        fn = getattr(lib, "bms_" + name)
        fn.argtypes = list(args)
        fn.restype = result

    if not hasattr(lib, "bms_get_abi_version") or lib.bms_get_abi_version() != 6:
        raise RuntimeError("Incompatible BMS library. Rebuild with pio run.")
    bind("get_max_request_size", ct.c_size_t)
    bind("device_count", ct.c_size_t)
    bind("device_at", ct.POINTER(_Device), ct.c_size_t)
    bind("create", handle, ct.c_char_p)
    bind("destroy", None, handle)
    bind("get_device", ct.POINTER(_Device), handle)
    bind("supports", ct.c_bool, handle, ct.c_uint64)
    bind("was_updated", ct.c_bool, handle, ct.c_uint64)
    bind("received_message", ct.c_bool, handle, ct.c_int)
    bind("get_cycle_count", ct.c_bool, handle, ct.POINTER(ct.c_uint32))
    bind("get_problem_code", ct.c_bool, handle, ct.POINTER(ct.c_uint64))
    bind("get_problem", ct.c_bool, handle, ct.c_size_t, ct.POINTER(_Problem))
    bind("has_problem", ct.c_bool, handle, ct.c_int, ct.POINTER(ct.c_bool))
    bind("get_problem_severity", ct.c_bool, handle, ct.POINTER(ct.c_int))
    if hasattr(lib, "bms_daly_modbus_available"):
        bind("daly_modbus_available", ct.c_bool, handle)
        bind("daly_modbus_get_problem_code", ct.c_bool, handle, ct.POINTER(ct.c_uint64))
    if hasattr(lib, "bms_daly_a5_available"):
        bind("daly_a5_available", ct.c_bool, handle)
        bind("daly_a5_configure", ct.c_bool, handle, ct.c_uint8, ct.c_uint8, ct.c_uint8)
        bind("daly_a5_get_mode_code", ct.c_bool, handle, ct.POINTER(ct.c_uint8))
    bind("process", ct.c_int, handle, ct.c_char_p, ct.c_size_t)
    bind("reset_recv_data", None, handle)
    bind("has_data", ct.c_bool, handle)
    bind("get_request", ct.c_int, handle, ct.c_int, ct.c_void_p, ct.c_size_t,
         ct.POINTER(ct.c_size_t))
    for field in ("last_error", "last_message_type", "events", "message_count",
                  "invalid_message_count", "checksum_error_count"):
        bind("get_" + field, ct.c_uint32, handle)
    for field in ("voltage", "current", "power", "soc", "soh", "capacity", "capacity_remaining"):
        bind("get_" + field, ct.c_bool, handle, ct.POINTER(ct.c_float))
    for field in ("cell_count", "cell_temperature_count", "problem_count"):
        bind("get_" + field, ct.c_bool, handle, ct.POINTER(ct.c_uint8))
    bind("get_cell_voltages", ct.c_size_t, handle, ct.POINTER(ct.c_float), ct.c_size_t)
    for field in ("cell_voltage", "cell_temperature_probe"):
        bind("get_" + field, ct.c_bool, handle, ct.c_size_t, ct.POINTER(ct.c_float))
    for field in ("model", "firmware_version"):
        bind("get_" + field, ct.c_char_p, handle)
    return lib


def devices():
    lib = _library()
    for index in range(lib.bms_device_count()):
        yield lib.bms_device_at(index).contents


class _Instance(ct.c_void_p):
    pass


def create(device_id):
    lib = _library()
    address = None if "\x00" in device_id else lib.bms_create(device_id.encode())
    if not address:
        raise ValueError(f"Unknown or disabled BMS ID: {device_id!r}")
    instance = _Instance(address)
    weakref.finalize(instance, lib.bms_destroy, address)
    return instance


def device_info(instance):
    return _library().bms_get_device(instance).contents


def supports(instance, mask):
    return _library().bms_supports(instance, mask)


def read(instance, field, *indices):
    if any(not isinstance(i, int) or not 0 <= i <= sys.maxsize for i in indices):
        return None
    if field == "cycle_count":
        out = ct.c_uint32()
    else:
        out = ct.c_uint8() if field.endswith("_count") else ct.c_float()
    if getattr(_library(), "bms_get_" + field)(instance, *indices, ct.byref(out)):
        return out.value
    return None


def problem(instance, index):
    if type(index) is not int or not 0 <= index <= sys.maxsize:
        return None
    out = _Problem()
    if _library().bms_get_problem(instance, index, ct.byref(out)):
        return Problem(ProblemType(out.type), Severity(out.severity))
    return None


def has_problem(instance, kind):
    out = ct.c_bool()
    if _library().bms_has_problem(instance, kind, ct.byref(out)):
        return out.value
    return None


def problem_severity(instance):
    out = ct.c_int()
    if _library().bms_get_problem_severity(instance, ct.byref(out)):
        return Severity(out.value)
    return None


def problem_code(instance, *, daly=False):
    lib = _library()
    getter = lib.bms_daly_modbus_get_problem_code if daly else lib.bms_get_problem_code
    out = ct.c_uint64()
    return out.value if getter(instance, ct.byref(out)) else None


def request(instance, kind):
    lib = _library()
    buffer = ct.create_string_buffer(lib.bms_get_max_request_size())
    length = ct.c_size_t()
    error = lib.bms_get_request(instance, kind, buffer, len(buffer), ct.byref(length))
    if error:
        from .status import Error
        raise ValueError(Error(error).name)
    return buffer.raw[:length.value]


def cell_voltages(instance):
    count = read(instance, "cell_count")
    if count is None:
        return None
    values = (ct.c_float * count)()
    copied = _library().bms_get_cell_voltages(instance, values, count)
    return values[:copied] if copied else None


def daly_a5_mode(instance):
    code = ct.c_uint8()
    if _library().bms_daly_a5_get_mode_code(instance, ct.byref(code)):
        return code.value
    return None
