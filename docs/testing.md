# Testing from the repository root

Keep the uv project and pytest configuration at the repository root.
Python tests stay under `python/tests` and native C tests under
`c_library/tests`. The root [pyproject.toml](../pyproject.toml) sets
`testpaths` and `pythonpath` so pytest finds the wrapper and tests without
changing directories or setting environment variables.

## Offline tests

Install uv, PlatformIO Core and the host GCC toolchain. Build the native
library after checkout and whenever C sources change.

```sh
pio run
uv run pytest -rs
```

The Python suite uses Python 3.11 or newer. The first uv run prepares
the environment. Hardware cases skip by default even if a local config
exists. Use `uv run pytest -m "not hardware"` to exclude them entirely.
`pio run -t test` rebuilds and runs C plus the offline pytest suite.
Run `uv run pytest python/tests/test_jk02.py` for one test module.

## Finding the BLE address and characteristics

Wake the BMS, enable Bluetooth and disconnect any app already using it.
Run the discovery helper from the repository root on Windows or Linux.
It works before building the native library.

```sh
uv run --group hardware python python/tests/hardware/discover.py
```

Choose your device by number after checking the advertised name and address
against the label or vendor app. Signal strength is only a proximity hint.
Press Enter to exit without connecting. The helper lists GATT services and
characteristics on the selected device. It sends no BMS commands.

For JK02 or Daly, copy the printed `[ble]` block over the example block in your
local config. The address identifies the peripheral. Notifications carry
incoming bytes. The write characteristic accepts outgoing requests.
`write_response` selects whether GATT acknowledges the write. It is
independent of the BMS reply.

For [Daly](protocols/Daly.md), the helper looks for FFF0 with FFF1/FFF2 or
FF00 with FF01/FF02. Choose the protocol separately with `bms = "Daly"`
and `model = "A5"`, `"D2"` or `"81"` in the TOML file.

For JK the helper looks for service FFE0 and characteristic FFE1. Both directions
can use one UUID. When UUIDs repeat, the helper prints numeric handles if
the properties identify a unique pair. Rerun discovery if handles change.
If no unique pair exists, verify the protocol before sending requests.
The advertisement cannot confirm the exact BMS model. Read the model from
the label or vendor app and check it against the supported profiles.

## Live hardware tests

1. Copy [config.example.toml](../python/tests/hardware/config.example.toml)
   to `python/tests/hardware/config.toml`. This local file is ignored by Git.
   In PowerShell use `Copy-Item python/tests/hardware/config.example.toml python/tests/hardware/config.toml`.
   On Linux use `cp python/tests/hardware/config.example.toml python/tests/hardware/config.toml`.
2. Set `bms` to the manufacturer, `model` to the registry model label,
   `protocol` to `BLE` and `ble.address` to the target's BLE address.
   Use separate integer handles for notify and write if their UUIDs repeat.
   Use the [BLE discovery helper](#finding-the-ble-address-and-characteristics) to fill the entire BLE section.
3. Enable Bluetooth and disconnect other apps using the device. Windows
   uses Bleak's WinRT backend and requires a Python-compatible MinGW-w64
   build of the DLL. On Linux use a running BlueZ service and a user
   permitted to access Bluetooth through D-Bus.
4. Run from the repository root on either OS.

```sh
uv run --group hardware pytest -m hardware --hardware -v -rs
```

Use `--hardware-config=path/to/target.toml` to select another file.
Add `-k cells` to run only the cell check. Use `--junitxml=hardware.xml`
to retain a machine-readable report. Run one target per invocation without
parallel workers.

The live tests load Bleak only after checking compatibility. They share
one connection and a fresh set of readings. The JK02 adapter subscribes,
requests device information (0x97), verifies the reported model and
requests the settings and status stream (0x96). It sends no settings or
control writes. Notifications go through the public decoder. The adapter
disconnects after acquiring the datasets. Each selected test checks the
same snapshot. The timeout covers the entire session.

Daly tests poll the selected profile using read requests. They cannot verify
the physical model. Confirm the target address and wire protocol before
running. The identity, SOH, power and configured capacity checks skip.

- Unsupported transports, unavailable decoders and missing capabilities
  skip before connection. The probe check skips when no probes are fitted.
- Invalid configuration, unknown profiles, wrong connected models, timeouts
  and failed assertions cause a nonzero test result. Inspect the skip
  summary before recording any hardware approval.
- The live tests check identity, frame integrity, pack values, cell arrays
  and probes. A passing run establishes basic consistency. Compare against
  independent measurements for accuracy and record results manually.
- The [offline adapter tests](../python/tests/test_hardware_session.py)
  replay fixtures and exercise errors without contacting hardware.

## Passive capture example

The [GATT example](../examples/gatt_capture.py) connects to a specified
device, subscribes to one characteristic and prints its UUID and notification
bytes. Install Bleak in a test environment and substitute the target address
and notification characteristic.

```sh
uv run --group hardware python examples/gatt_capture.py ADDRESS CHARACTERISTIC_UUID --seconds 30
```

This helper sends no protocol requests. A device that waits for a request
may remain silent. A notification can contain a partial frame or several
frames. Preserve notification order and characteristic identity. Review
captures for private data before sharing. For live decoding, run the following from the repository root after
`pio run`. The interpreter must have Bleak installed.

```sh
uv run --group hardware python examples/gatt_capture.py ADDRESS CHARACTERISTIC_UUID --device jk-bd6a32s15p
```

This mode prints decoded readings instead of raw data. It still performs no writes.

## Approval checklist

1. Record model, firmware, protocol variant, transport, library version and tester.
2. Exercise the actual transport. For BLE record the characteristic and any
   startup requests. For UART record serial settings. For RS485 include bus
   addressing and direction handling. For CAN include identifiers and frame format.
3. Compare decoded values, units and current direction against independent
   readings. Record which operations passed, failed or remain untested.
4. Save representative captures for [regression tests](../DRIVER.md#capture-tests).
5. Add a row to the [support index](../README.md#supported-bms) for this
   combination. Keep unit tests and hardware results separate. Link detailed
   results from the row if only part of the interface has been exercised.
