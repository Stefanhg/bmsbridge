"""Independent assertions on one live device session."""
import math

import pytest

from bmsbridge import Capability

pytestmark = pytest.mark.hardware


@pytest.mark.requires(Capability.DEVICE_INFO)
def test_identity(device):
    assert device.get_model()
    assert device.get_firmware_version()


@pytest.mark.parametrize("getter,minimum,maximum", [
    pytest.param("get_voltage", 0, math.inf, marks=pytest.mark.requires(Capability.PACK_VOLTAGE)),
    pytest.param("get_current", -math.inf, math.inf, marks=pytest.mark.requires(Capability.CURRENT)),
    pytest.param("get_power", 0, math.inf, marks=pytest.mark.requires(Capability.POWER)),
    pytest.param("get_soc", 0, 100, marks=pytest.mark.requires(Capability.SOC)),
    pytest.param("get_soh", 0, 100, marks=pytest.mark.requires(Capability.SOH)),
    pytest.param("get_capacity", 0, math.inf, marks=pytest.mark.requires(Capability.CAPACITY)),
    pytest.param("get_capacity_remaining", 0, math.inf,
                 marks=pytest.mark.requires(Capability.CAPACITY_REMAINING)),
])
def test_measurement(device, getter, minimum, maximum):
    value = getattr(device, getter)()
    assert value is not None, f"{getter} did not receive data"
    assert math.isfinite(value) and minimum <= value <= maximum
    if getter in ("get_voltage", "get_capacity"):
        assert value > 0


@pytest.mark.requires(Capability.CELL_VOLTAGES)
def test_cells(device):
    cells = device.get_cell_voltages()
    assert cells and len(cells) == device.get_cell_count()
    for index, value in enumerate(cells):
        assert math.isfinite(value) and value > 0
        assert device.get_cell_voltage(index) == value
    assert device.get_cell_voltage(len(cells)) is None


@pytest.mark.requires(Capability.TEMPERATURES)
def test_probes(device):
    count = device.get_cell_temperature_count()
    assert count is not None
    if count == 0:
        pytest.skip("No temperature probes fitted")
    for index in range(count):
        assert math.isfinite(device.get_cell_temperature_probe(index))


def test_frame_integrity(device):
    assert device.has_data()
    assert device.get_invalid_message_count() == 0
    assert device.get_checksum_error_count() == 0


@pytest.mark.requires(Capability.CYCLE_COUNT)
def test_cycles(device):
    cycles = device.get_cycle_count()
    assert isinstance(cycles, int) and cycles >= 0
