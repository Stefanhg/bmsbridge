from dataclasses import dataclass

from . import _bindings
from .capabilities import Capability


@dataclass(frozen=True)
class Device:
    """Immutable profile from the compiled registry. The protocol key identifies the wire format."""

    id: str
    manufacturer: str
    model: str
    category: str
    hardware_tested: bool
    capabilities: Capability
    protocol: str = ""


def _describe(raw):
    return Device(raw.id.decode(), raw.manufacturer.decode(), raw.model.decode(),
                  raw.category.decode(), raw.hardware_tested, Capability(raw.capabilities),
                  raw.protocol_key.decode())


def list_bms(*, manufacturer=None, category=None, model=None, hardware_tested=False):
    """Return enabled profiles, optionally restricted to verified hardware."""
    result = []
    for raw in _bindings.devices():
        device = _describe(raw)
        if hardware_tested and not device.hardware_tested:
            continue
        if all(query is None or query.casefold() == value.casefold()
               for query, value in ((manufacturer, device.manufacturer),
                                    (category, device.category), (model, device.model))):
            result.append(device)
    return result


def list_bms_manufacturer(manufacturer):
    """Return enabled profiles for a manufacturer using a case-insensitive match."""
    return list_bms(manufacturer=manufacturer)
