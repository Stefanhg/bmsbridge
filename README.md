# bmsbridge

Decode battery management system (BMS) data in **C and Python** using the same protocol implementation.

[Overview](#overview) · [Supported BMS](#supported-bms) · [Getting started](#getting-started) · [Quick examples](#quick-examples) · [Hardware testing](#hardware-testing) · [Documentation](#documentation) · [Credits](#credits)

## Overview

I started bmsbridge because the projects I found already understood the BMS protocols
I needed, but integrating them meant bringing along much more of the application
than I wanted. The goal here is a small library you can use in your own application,
from an embedded C program to a Python dashboard.

```mermaid
flowchart LR
    Device["BMS hardware"] <--> Transport["Your application's transport<br/>BLE, UART, RS485, …"]
    Transport -->|Incoming bytes| Decoder
    subgraph Bridge["bmsbridge"]
        Decoder["Protocol decoders<br/>JK02, Daly"] --> API["Common C and Python API<br/>Measurements and events"]
    end
    Decoder -.->|Optional request bytes| Transport
```

Choose a model, pass incoming bytes to `process()`, then read the measurements
you need. Each instance keeps its own partial frames and latest valid readings.
The Python wrapper calls the same C decoder through `ctypes`.

Your application owns the connection, timing and retries. The library can build
request bytes for your application to send. It leaves storage, display and
control decisions to you.

## Supported BMS

Choose a [JK02 model](docs/protocols/JK.md) or a [Daly protocol profile](docs/protocols/Daly.md).
**No profile has been verified on physical hardware by this project yet.**

<!-- SUPPORTED_BMS_START -->

| Manufacturer and model | Device ID | Protocol | Languages | Automated test coverage |
| --- | --- | --- | --- | --- |
| JK-BD6A32S15P | `jk-bd6a32s15p` | `jk02_32s` | C, Python | Captured status and settings from firmware 20.19 |
| JK-B2A8S30P | `jk-b2a8s30p` | `jk02_32s` | C, Python | Captured settings from firmware 15.26 and 17.06, synthetic status |
| Daly A5 | `daly-a5` | `daly_a5` | C, Python | Classic frames, multipart cell and probe readings |
| Daly D2 | `daly-d2` | `daly_d2` | C, Python | Modbus status and remaining capacity |
| Daly 81 | `daly-81` | `daly_81` | C, Python | Modbus status and separate capacity block |

<!-- SUPPORTED_BMS_END -->

The registry lists only profiles with a decoder. JK-B2A16S support is
[planned](TODO.md#integration-follow-up) pending a JK04 decoder.

### Hardware verification

<!-- 
This is a table of who implements it, who tested it, and what language it supports
If supporting multiple languages, make it a comma seperated one e.g. Python, C

Provide the following info:
BMS: Manufacturer and model
Language: Which language the BMS implements
Test status in hardware and who tested it
Which hardware protocol was used for testing e.g. BLE, RS485, CAN, UART, I2C or others
Which version or commit of this library it was tested on. Consider providing a commit if you retest on a version and it was a commit before.
-->

| BMS | Language | Hardware result / @tester | Test protocol | BMS firmware | bmsbridge version or commit | Retest required? |
| --- | --- | --- | --- | --- | --- | --- |
| JK-BD6A32S15P | C, Python | Untested | — | — | — | Initial test needed |
| JK-B2A8S30P | C, Python | Untested | — | — | — | Initial test needed |
| Daly A5 | C, Python | Untested | — | — | — | Initial test needed |
| Daly D2 | C, Python | Untested | — | — | — | Initial test needed |
| Daly 81 | C, Python | Untested | — | — | — | Initial test needed |

Use one row per model, firmware and transport combination. A BLE test covers
only that path, even if a wired interface shares the decoder. Capture replay
counts toward automated coverage only. See the [approval checklist](docs/testing.md#approval-checklist).

## Getting started

Install **PlatformIO Core**, **uv**, **Python 3.11+** and a native GCC toolchain.
On Linux, use GCC and G++. On Windows, use MinGW-w64 matching your Python
architecture. Make sure `pio`, `uv`, `gcc` and `g++` are on your PATH.

Run these commands from the repository root. No BMS or Bluetooth adapter is
needed for the build or offline tests.

```sh
pio run
pio run -t test
```

The build copies `libbmsbridge.so` on Linux or `bmsbridge.dll` on Windows into
`python/bmsbridge/`. The test target runs the native C tests and the offline
Python suite. Rebuild after changing C sources.

| Task | Command |
| --- | --- |
| Run Python tests and show skip reasons | `uv run pytest -rs` |
| Run only the JK02 tests | `uv run pytest python/tests/test_jk02.py` |
| Clean the PlatformIO build directory | `pio run -t clean` |

### Using the C library in another project

With CMake, add this repository as a subdirectory and link the static target.

```cmake
add_subdirectory(bmsbridge)
target_link_libraries(my_app PRIVATE bmsbridge::bmsbridge)
```

PlatformIO consumers can use `lib_deps = symlink://path/to/bmsbridge`
with a local checkout. See the [C and C++ consumer examples](c_library/tests/consumers/).
Verify both build systems from the repository root with:

```sh
cmake -S . -B build -DBMSBRIDGE_BUILD_TESTS=ON
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
pio run -d c_library/tests/consumers -t exec
```

## Quick examples

### Python · Choose a model

After building, start Python from the repository root with `uv run --directory python python`.
Run both Python examples in that session.

```python
from bmsbridge import BMS, Capability, list_bms

for device in list_bms(category="bms"):
    print(device.id, device.model)

bms = BMS("jk-bd6a32s15p")
print(bms.supports(Capability.CELL_VOLTAGES))  # True
print(bms.get_cell_voltage(0))                 # None until data arrives
```

A configuration screen can save the selected `device.id`. A fixed product
can use the ID directly as shown above.

### Python · Decode a real capture without hardware

This example feeds the included [JK status capture](python/tests/captures/jk-bd6a32s15p.json)
to the decoder in 20-byte chunks, as a BLE reader might deliver it.

```python
import json
from pathlib import Path

capture = json.loads(Path("tests/captures/jk-bd6a32s15p.json").read_text())
frame = bytes.fromhex(capture["cases"][0]["hex"])

for offset in range(0, len(frame), 20):
    bms.process(frame[offset:offset + 20])
    if bms.was_updated(Capability.PACK_VOLTAGE):
        print(f"{bms.get_voltage():.3f} V, {bms.get_current():.3f} A")
        print(f"{bms.get_cell_count()} cells, first cell {bms.get_cell_voltage(0):.3f} V")
```

Expected output:

```text
105.915 V, -9.813 A
32 cells, first cell 3.311 V
```

For live data, pass each received chunk to `bms.process(payload)`. Getters
retain the last valid value. Use `was_updated()` to check whether the latest
call supplied a fresh reading. Cell indices start at zero.

### C · Handle incoming bytes

Compile [bms.c](c_library/src/bms.c) and the [driver sources](c_library/src/drivers/)
with `c_library/include` on your include path. Call `start_bms()` once,
then call `received()` for each chunk from your reader.

```c
#include "bms.h"
#include <stdio.h>

static bms_t battery;

bool start_bms(void)
{
    return bms_init(&battery, "jk-bd6a32s15p");
}

void received(const uint8_t *payload, size_t length)
{
    float voltage;
    bms_process(&battery, payload, length);
    if (bms_was_updated(&battery, BMS_CAP_PACK_VOLTAGE) &&
        bms_get_voltage(&battery, &voltage)) {
        printf("%.3f V\n", voltage);
    }
}
```

## Hardware testing

The current live test adapter uses BLE/GATT. Start by identifying your device
and inspecting its notification and write characteristics.

```sh
uv run --group hardware python python/tests/hardware/discover.py
```

Copy [config.example.toml](python/tests/hardware/config.example.toml) to
`python/tests/hardware/config.toml`, set the manufacturer and model, and
replace the `[ble]` section with the discovery result. Follow the
[hardware setup guide](docs/testing.md#live-hardware-tests) before running:

```sh
uv run --group hardware pytest -m hardware --hardware -v -rs
```

The live suite requests the datasets supported by the selected profile. It skips
incompatible checks. Review the skip reasons before recording a result.

## Documentation

| Guide | What it covers |
| --- | --- |
| [Python guide](docs/python/README.rst) | Python quick start and [Sphinx build instructions](DEVELOPMENT.md#python-documentation-and-packages) |
| [Public API](docs/API.md) | Device selection, capabilities, units and [message events](docs/API.md#last-message-and-events) |
| [Device problems](docs/API.md#device-problems) | JK02 reports, severity and change events |
| [Product extensions](docs/API.md#product-specific-apis) | Local A5 addressing, mode codes and Daly Modbus problem registers |
| [Third-party inventory](THIRD_PARTY.md) | Fixture origins, revisions, changes and notices |
| [Architecture](docs/ARCHITECTURE.md) | Shared C core, Python bindings and fixed-product builds |
| [Daly protocols](docs/protocols/Daly.md) | Selecting A5, D2 or 81 and polling each profile |
| [JK02 protocol](docs/protocols/JK.md) | Requests, frame layout and capture sources |
| [Integrating a BMS](DEVELOPMENT.md) | Worked example, driver selection, tests and hardware verification |
| [Adding a driver](docs/DRIVER.md) | Registering a model and supplying capture tests |
| [Testing](docs/testing.md) | Offline tests, BLE discovery and hardware approval |
| [Limitations](docs/LIMITATIONS.md) | Memory use, platform support and verification boundaries |
| [Changelog](CHANGELOG.md) | Release history and native ABI changes |
| [Backlog](TODO.md) | Planned features and open decisions |
| [Reference review](docs/design/reference-review.md) | How the upstream projects informed the design |

## License

Original bmsbridge code and documentation are available under the [MIT License](LICENSE).
Third-party test data retains its upstream terms. See [Third-party notices](THIRD_PARTY.md)
for sources, modifications and licenses.

## Credits

A huge thanks to the developers and contributors who documented protocols,
shared captures and built the implementations that made this project possible.

| Project and developer | What we learned or reused |
| --- | --- |
| [aiobmsble · patman15](https://github.com/patman15/aiobmsble) | We adapted three [Apache-licensed](python/tests/captures/LICENSE.aiobmsble) Daly test responses. We checked JK problem bits, Daly problem registers, JK measurement offsets and scaling, and studied its device matching, common measurement names and malformed-frame tests. |
| [BatMON · fl4p](https://github.com/fl4p/batmon-ha) | We used its Daly protocol notes, A5 test data and JK02 protocol notes and framing examples. Its JBD drivers showed how BLE and UART can share a decoder. Four JK status and settings captures are included in our tests under the [BatMON license](python/tests/captures/LICENSE.batmon). |
| [Battery Safety Controller · shining-man](https://github.com/shining-man/bsc_fw) | We reviewed its embedded serial drivers, especially how it separates JK protocol variants and selects a reader for each device. |
| [ESP32 BMS Monitor · adamrunner](https://github.com/adamrunner/esp32-bms-monitor) | Its common C interface for Daly and JBD informed the use of one device handle per BMS instance. |
