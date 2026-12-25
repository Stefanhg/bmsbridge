"""Register the hardware switch before pytest discovers nested tests."""


def pytest_addoption(parser):
    parser.addoption(
        "--hardware", action="store_true",
        help="Connect to the target in python/tests/hardware/config.toml",
    )
    parser.addoption(
        "--hardware-config", metavar="PATH",
        help="Override the local hardware TOML file (requires --hardware)",
    )
