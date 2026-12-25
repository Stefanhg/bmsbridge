from . import _bindings
from .capabilities import Capability, _mask
from .device import Device, _describe
from .products import product_for
from .status import Error, Event, MessageType, Request, Status


class BMS:
    def __init__(self, device):
        device_id = device.id if isinstance(device, Device) else device
        if not isinstance(device_id, str):
            raise TypeError("expected a registered device or model ID")
        self._instance = _bindings.create(device_id)

    @property
    def device(self) -> Device:
        return _describe(_bindings.device_info(self._instance))

    @property
    def product(self):
        """Return the optional profile-specific API for this decoder."""
        return product_for(self._instance)

    def supports(self, requested: Capability) -> bool:
        """Check all requested features without requiring a measurement."""
        return _bindings.supports(self._instance, _mask(requested))

    def process(self, payload):
        if not isinstance(payload, (bytes, bytearray, memoryview)):
            raise TypeError("expected bytes-like payload")
        data = bytes(payload)
        return Status(_bindings._library().bms_process(self._instance, data, len(data)))

    def get_request(self, kind: Request):
        if not isinstance(kind, Request):
            raise TypeError("expected Request")
        return _bindings.request(self._instance, kind)

    def was_updated(self, fields: Capability):
        return _bindings._library().bms_was_updated(self._instance, _mask(fields))

    def reset_recv_data(self):
        _bindings._library().bms_reset_recv_data(self._instance)

    def has_data(self):
        return _bindings._library().bms_has_data(self._instance)

    def get_events(self):
        return Event(_bindings._library().bms_get_events(self._instance))

    def received_message(self, kind: MessageType) -> bool:
        if not isinstance(kind, MessageType):
            raise TypeError("expected MessageType")
        return _bindings._library().bms_received_message(self._instance, kind)

    def get_last_message_type(self):
        return MessageType(_bindings._library().bms_get_last_message_type(self._instance))

    def get_last_error(self):
        return Error(_bindings._library().bms_get_last_error(self._instance))

    def get_message_count(self):
        return _bindings._library().bms_get_message_count(self._instance)

    def get_invalid_message_count(self):
        return _bindings._library().bms_get_invalid_message_count(self._instance)

    def get_checksum_error_count(self):
        return _bindings._library().bms_get_checksum_error_count(self._instance)

    def get_voltage(self):
        return _bindings.read(self._instance, "voltage")

    def get_current(self):
        return _bindings.read(self._instance, "current")

    def get_power(self):
        return _bindings.read(self._instance, "power")

    def get_soc(self):
        return _bindings.read(self._instance, "soc")

    def get_soh(self):
        return _bindings.read(self._instance, "soh")

    def get_capacity(self):
        return _bindings.read(self._instance, "capacity")

    def get_capacity_remaining(self):
        return _bindings.read(self._instance, "capacity_remaining")

    def get_cycle_count(self):
        return _bindings.read(self._instance, "cycle_count")

    def get_cell_count(self):
        return _bindings.read(self._instance, "cell_count")

    def get_cell_temperature_count(self):
        return _bindings.read(self._instance, "cell_temperature_count")

    def get_cell_voltage(self, cell_idx):
        return _bindings.read(self._instance, "cell_voltage", cell_idx)

    def get_cell_voltages(self):
        return _bindings.cell_voltages(self._instance)

    def get_cell_temperature_probe(self, probe_idx):
        return _bindings.read(self._instance, "cell_temperature_probe", probe_idx)

    def get_model(self):
        value = _bindings._library().bms_get_model(self._instance)
        return value.decode("ascii", "replace") if value else None

    def get_firmware_version(self):
        value = _bindings._library().bms_get_firmware_version(self._instance)
        return value.decode("ascii", "replace") if value else None
