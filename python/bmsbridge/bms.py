from . import _bindings
from .capabilities import Capability, _mask
from .device import Device, _describe
from .problems import Problem, ProblemType, Severity
from .products import product_for
from .status import Error, Event, MessageType, Request, Status


class BMS:
    """Decode data from one battery using a registered profile.

    :param device: A stable model ID or a :class:`bmsbridge.Device` from the registry.
    :raises ValueError: If the ID is unknown or disabled.
    """

    def __init__(self, device):
        device_id = device.id if isinstance(device, Device) else device
        if not isinstance(device_id, str):
            raise TypeError("expected a registered device or model ID")
        self._instance = _bindings.create(device_id)

    @property
    def device(self) -> Device:
        """Return the selected profile, including its protocol key and capabilities."""
        return _describe(_bindings.device_info(self._instance))

    @property
    def product(self):
        """Return the optional profile-specific API for this decoder."""
        return product_for(self._instance)

    def supports(self, requested: Capability) -> bool:
        """Check all requested features without requiring a measurement."""
        return _bindings.supports(self._instance, _mask(requested))

    def process(self, payload):
        """Feed a bytes-like chunk and return a :class:`bmsbridge.Status`.

        Partial frames carry over to the next call. A call may publish multiple
        messages. Read the update flags and error before feeding another chunk."""
        if not isinstance(payload, (bytes, bytearray, memoryview)):
            raise TypeError("expected bytes-like payload")
        data = bytes(payload)
        return Status(_bindings._library().bms_process(self._instance, data, len(data)))

    def get_problem_count(self) -> int | None:
        """Return the number of active conditions, or None without a report."""
        return _bindings.read(self._instance, "problem_count")

    def get_problem(self, index: int) -> Problem | None:
        """Read one condition by zero-based index, or None if unavailable."""
        return _bindings.problem(self._instance, index)

    def get_problems(self) -> list[Problem] | None:
        """Return active conditions, an empty list for clear, or None without a report."""
        count = self.get_problem_count()
        return None if count is None else [self.get_problem(i) for i in range(count)]

    def has_problem(self, kind: ProblemType) -> bool | None:
        """Check one category, returning None until a report is available."""
        if not isinstance(kind, ProblemType):
            raise TypeError("expected ProblemType")
        return _bindings.has_problem(self._instance, kind)

    def get_problem_severity(self) -> Severity | None:
        """Return the highest severity, OK for clear, or None without a report."""
        return _bindings.problem_severity(self._instance)

    def get_problem_code(self) -> int | None:
        """Return the raw bitmask behind the common report, if available."""
        return _bindings.problem_code(self._instance)

    def get_request(self, kind: Request):
        """Build request bytes for the application to transmit.

        :param kind: A :class:`bmsbridge.Request` supported by this protocol.
        :raises ValueError: If the native request builder rejects the request."""
        if not isinstance(kind, Request):
            raise TypeError("expected Request")
        return _bindings.request(self._instance, kind)

    def was_updated(self, fields: Capability):
        """Return whether the latest call supplied every requested field, even if unchanged."""
        return _bindings._library().bms_was_updated(self._instance, _mask(fields))

    def reset_recv_data(self):
        """Discard readings, counters and partial frames while keeping the profile and configuration."""
        _bindings._library().bms_reset_recv_data(self._instance)

    def has_data(self):
        """Return whether the cache contains at least one measurement."""
        return _bindings._library().bms_has_data(self._instance)

    def get_events(self):
        """Return the combined event flags from the latest processing call."""
        return Event(_bindings._library().bms_get_events(self._instance))

    def received_message(self, kind: MessageType) -> bool:
        """Return whether the latest call decoded a message of the given type."""
        if not isinstance(kind, MessageType):
            raise TypeError("expected MessageType")
        return _bindings._library().bms_received_message(self._instance, kind)

    def get_last_message_type(self):
        """Return the last successful message type across calls, or MessageType.NONE."""
        return MessageType(_bindings._library().bms_get_last_message_type(self._instance))

    def get_last_error(self):
        """Return the latest rejection in this call, or Error.NONE."""
        return Error(_bindings._library().bms_get_last_error(self._instance))

    def get_message_count(self):
        """Return the number of successfully decoded frames since reset."""
        return _bindings._library().bms_get_message_count(self._instance)

    def get_invalid_message_count(self):
        """Return the number of rejected frames since reset."""
        return _bindings._library().bms_get_invalid_message_count(self._instance)

    def get_checksum_error_count(self):
        """Return the number of checksum failures since reset."""
        return _bindings._library().bms_get_checksum_error_count(self._instance)

    def get_voltage(self):
        """Return pack voltage in volts."""
        return _bindings.read(self._instance, "voltage")

    def get_current(self):
        """Return pack current in amperes, positive for charging and negative for discharge."""
        return _bindings.read(self._instance, "current")

    def get_power(self):
        """Return the reported power magnitude in watts."""
        return _bindings.read(self._instance, "power")

    def get_soc(self):
        """Return the state of charge as a percentage from 0 to 100."""
        return _bindings.read(self._instance, "soc")

    def get_soh(self):
        """Return the state of health as a percentage from 0 to 100."""
        return _bindings.read(self._instance, "soh")

    def get_capacity(self):
        """Return configured full capacity in ampere-hours."""
        return _bindings.read(self._instance, "capacity")

    def get_capacity_remaining(self):
        """Return remaining charge in ampere-hours."""
        return _bindings.read(self._instance, "capacity_remaining")

    def get_cycle_count(self):
        """Return the reported cycle count."""
        return _bindings.read(self._instance, "cycle_count")

    def get_cell_count(self):
        """Return the cell count. A5 can report this before voltages arrive."""
        return _bindings.read(self._instance, "cell_count")

    def get_cell_temperature_count(self):
        """Return the number of available cell temperature probes, excluding controller sensors."""
        return _bindings.read(self._instance, "cell_temperature_count")

    def get_cell_voltage(self, cell_idx):
        """Return the voltage in volts for a zero-based cell index, or None if unavailable."""
        return _bindings.read(self._instance, "cell_voltage", cell_idx)

    def get_cell_voltages(self):
        """Return a list of cell voltages in volts once the complete array is available."""
        return _bindings.cell_voltages(self._instance)

    def get_cell_temperature_probe(self, probe_idx):
        """Return degrees Celsius for a zero-based probe index. Probe order may differ from cell order."""
        return _bindings.read(self._instance, "cell_temperature_probe", probe_idx)

    def get_model(self):
        """Return the device-reported model string, when available."""
        value = _bindings._library().bms_get_model(self._instance)
        return value.decode("ascii", "replace") if value else None

    def get_firmware_version(self):
        """Return the device-reported firmware version, when available."""
        value = _bindings._library().bms_get_firmware_version(self._instance)
        return value.decode("ascii", "replace") if value else None
