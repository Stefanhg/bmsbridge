import asyncio
from pathlib import Path

import pytest

from .session import BLE_ADAPTERS, acquire, load_target


@pytest.fixture(scope="session")
def hardware_target(pytestconfig):
    if not pytestconfig.getoption("--hardware"):
        pytest.skip("Live tests require --hardware")
    override = pytestconfig.getoption("--hardware-config")
    path = Path(override) if override else Path(__file__).with_name("config.toml")
    if not path.is_file():
        pytest.fail(f"Missing {path}. Copy config.example.toml and configure your device.")
    target = load_target(path)
    if target.protocol != "BLE":
        pytest.skip(f"No hardware adapter for {target.protocol}")
    if target.bms.device.protocol not in BLE_ADAPTERS:
        pytest.skip(f"No BLE adapter for {target.bms.device.model}")
    return target


@pytest.fixture(scope="session")
def live_readings(hardware_target):
    try:
        from bleak import BleakClient
    except ImportError:
        pytest.fail("Install hardware dependencies with uv run --group hardware pytest --hardware")
    return asyncio.run(acquire(hardware_target, BleakClient))


@pytest.fixture
def device(request, hardware_target):
    for marker in request.node.iter_markers("requires"):
        feature, = marker.args
        if not hardware_target.bms.supports(feature):
            pytest.skip(f"{hardware_target.bms.device.model} lacks {feature.name}")
    # Resolve lazily so an incompatible test never initiates a connection.
    return request.getfixturevalue("live_readings")
