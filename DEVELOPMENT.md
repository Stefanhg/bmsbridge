# Integrating a BMS into bmsbridge

Start with a known request and response from the target model and firmware.
Compare the frame boundaries, checksum, message IDs, field offsets, units and
current direction with the [existing protocols](docs/protocols/). A shared
manufacturer or BLE characteristic alone does not establish compatibility.

| What matches? | Where to start |
| --- | --- |
| An existing decoder handles the model's frames and requests | [Register a model](#2-register-a-model) |
| The framing matches, but the layout or requests differ | [Add a protocol variant](#adding-a-protocol-or-driver) and reuse the driver if practical |
| The device needs different framing or message assembly | [Implement a driver](#adding-a-protocol-or-driver) |

The walkthrough uses a **fictional Example 8S** that speaks Daly A5. The two
synthetic frames exercise status decoding. Use a scratch checkout to try the
example and keep the fictional model out of the published registry.

## 1. Set up a local build

Run commands from the repository root on Linux or Windows. Install Python
3.11+, uv, PlatformIO Core and GCC with G++ and nm. On Windows use MinGW-w64
matching your Python architecture. Start with the default profile set.

```sh
pio run -t test
```

This builds the native library and runs the C and offline Python tests. No
Bluetooth connection is needed. See [testing](docs/testing.md) for individual
test commands.

## 2. Register a model

Append one line to [c_library/src/profiles.def](c_library/src/profiles.def).

```c
BMS_PROFILE(EXAMPLE_8S, "example-8s", "Example", "8S", "bms", DALY_A5, 8, DALY_FEATURES, "Synthetic status frames")
```

- `EXAMPLE_8S` gives the build switch `BMS_ENABLE_EXAMPLE_8S`. Applications
  save the stable device ID `example-8s`.
- `Example`, `8S` and `bms` are the manufacturer, displayed model and category.
- `DALY_A5` selects an entry in [bms_protocols.def](c_library/include/bms_protocols.def).
  Its public key is `daly_a5`. The application chooses how to transport bytes.
- `8` is the maximum cell count. Check it against the wire format and
  [C storage limits](c_library/include/bms.h).
- `DALY_FEATURES` is a [capability mask](c_library/src/bms.c). This example
  assumes full A5 support. Advertise only features the target and driver support.
  The final string describes what the tests actually exercise.

Regenerate the checked-in header and README table after editing either registry.

```sh
python scripts/registry.py
```

The generator preserves the manual hardware table and credits. An existing
protocol already supplies the driver, Python binding and any BLE test adapter.

## 3. Add replayable evidence

Create `python/tests/captures/example-8s.json`. This example contains two
complete A5 status replies with independently calculated reference values.

```json
{
  "device": "example-8s",
  "scale": {"voltage": 0.1, "current": 0.1, "soc": 0.1},
  "cases": [
    {
      "name": "idle",
      "hex": "a5 01 90 08 00 f0 00 00 75 30 01 f4 c8",
      "raw": {"voltage": 240, "current": 0, "soc": 500}
    },
    {
      "name": "discharging",
      "hex": "a5 01 90 08 00 fa 00 00 75 3a 01 fe e6",
      "raw": {"voltage": 250, "current": -10, "soc": 510}
    }
  ]
}
```

The runner multiplies each reference by its scale. In the second frame the
current field is `0x753a` (30010). A5 uses a 30000 offset, so the reference
is `30000 - 30010 = -10`, giving −1.0 A. The other readings are 25.0 V and
51% SOC. Each case runs independently as a whole frame, in 20-byte chunks
and byte by byte.

For a real integration, record the firmware and source, remove private data,
and check readings against an independent reference. Preserve upstream notices
and document imported data in [THIRD_PARTY.md](THIRD_PARTY.md). Use dedicated
tests for sequences that require earlier messages, such as A5 counts followed
by cell pages. See the [capture format](docs/DRIVER.md#capture-tests).

## 4. Verify the integration

```sh
python scripts/registry.py --check
pio run -t test
python scripts/check_profiles.py
```

The first command detects stale generated files. The second rebuilds the
library used by Python. The third builds each profile in isolation and checks
its driver and protocol selection.

To verify the public interface yourself, run `uv run --directory python python`
from the root and paste this example into that session.

```python
from bmsbridge import BMS, Capability, Status

bms = BMS("example-8s")
assert bms.device.protocol == "daly_a5"
assert bms.supports(Capability.PACK_VOLTAGE)
assert bms.get_voltage() is None
reply = bytes.fromhex("a5 01 90 08 00 fa 00 00 75 3a 01 fe e6")
assert bms.process(reply[:5]) == Status.INCOMPLETE
assert bms.process(reply[5:]) == Status.UPDATED
assert bms.was_updated(Capability.PACK_VOLTAGE)
assert bms.get_voltage() == 25.0
assert bms.get_current() == -1.0
```

## Adding a protocol or driver

For a new wire format, complete these steps before registering the model.

1. Add a line to [bms_protocols.def](c_library/include/bms_protocols.def).
   For example, the existing `BMS_PROTOCOL(DALY_A5, 2, daly_a5, daly)`
   assigns the identifier, stable numeric value, public key and driver stem.
   Give a new variant a unique identifier, number and key. Reuse the stem
   if the same driver handles both variants.
2. For a new stem such as `example`, create `c_library/src/drivers/example.c`.
   Include `../driver.h`, guard the implementation with `#if BMS_HAS_EXAMPLE`
   and export `const bms_driver_t example_driver`. Implement the required
   `process` callback and optional `init` and `request` callbacks using the
   [driver signatures](c_library/src/driver.h). CMake and PlatformIO discover
   driver sources automatically.
3. Keep partial frames and multipart state in the instance. Validate lengths,
   counts, checksums and values before publishing. Update validity, per-call
   field and message flags, last message, counters and events. The core uses
   events to return `UPDATED`. See [JK02](c_library/src/drivers/jk02.c) for
   stream assembly and [Daly](c_library/src/drivers/daly.c) for paged data.
4. Return request bytes and the written length to the caller. Leave all I/O
   to the application. Check the receive and request buffer limits. Follow
   the [ABI policy](docs/ARCHITECTURE.md#versioning-and-extensions) if layouts
   or required binding symbols change.
5. [Register the model](#2-register-a-model), regenerate and test. Include
   malformed and concatenated frames, recovery, reset, valid zero readings
   and independent instances. Verify that a rejected frame preserves the
   previous valid measurements. Document the wire format in `docs/protocols/`.

For a verified problem bitmask up to 64 bits, add `BMS_CAP_PROBLEMS` to
the profile, set the driver's `problem_bits` table and `problem_bit_count`,
and call `bms_publish_problems(b, code)` on each validated report, including
zero. The helper uses the receive union's `problem_code` slot. A driver
with simultaneous multipart state needs separate storage for that state.
Test [events and unknown bits](docs/API.md#device-problems) as well as clear
and active reports. Keep unclassified registers in product extensions.

## Hardware verification and submission

For a BLE test, [discover the characteristics](docs/testing.md#finding-the-ble-address-and-characteristics)
and copy [config.example.toml](python/tests/hardware/config.example.toml) to
`python/tests/hardware/config.toml`. Select the real manufacturer and model.
The config field `protocol = "BLE"` selects the test transport. The registry
key such as `daly_a5` selects the acquisition sequence.

If the key has no adapter, live tests skip before connecting. To support it,
add a sequence in [adapters](python/tests/hardware/adapters/) and map the key
in [session.py](python/tests/hardware/session.py). Use `bms.get_request()`
and test the sequence with a simulated client before connecting hardware.

```sh
uv run --group hardware pytest -m hardware --hardware -v -rs
```

- Include registry changes, [registry_config.h](c_library/src/registry_config.h),
  the generated README table, tests, capture provenance and protocol documentation.
- Keep local addresses and `config.toml` out of Git.
- Record physical results separately in the [hardware table](README.md#hardware-verification)
  using the [approval checklist](docs/testing.md#approval-checklist). Leave
  unverified combinations marked untested.

## Python documentation and packages

[docs/python/README.rst](docs/python/README.rst) is the PyPI description and
the first page of the Sphinx guide. Use standard reStructuredText in this file
so PyPI can render it. Keep Sphinx directives in the other pages. Update
public docstrings alongside API changes. [api.rst](docs/python/api.rst) uses
autodoc to read them from the checkout without opening a native library.

```sh
uv run --locked --only-group docs sphinx-build -W -b html docs/python build/sphinx
```

Open `build/sphinx/index.html` to preview the site. The PyPI workflow also
provides it as a downloadable `python-docs` artifact.

Use `uv build` to create the source distribution and a wheel for the current
platform under `dist/`. The packaging build uses CMake to compile the native
library and install it beside the Python modules. Regular development and
hardware tests still use PlatformIO. To build directly from the checkout
in another environment, use `python -m pip install .`.

### Publishing to PyPI

Run [Build and publish Python packages](.github/workflows/pypi.yml) manually
in GitHub Actions. Leave **publish** unchecked to build and verify the
documentation, source distribution and x86-64 Windows and Linux wheels.
Download the artifacts to inspect them. Pushes and tags do not publish.

Before the first release, configure a PyPI trusted publisher for the
`bmsbridge` project, GitHub owner `Stefanhg`, repository `bmsbridge`,
workflow `pypi.yml` and environment `pypi`. Configure that environment in
GitHub with the desired review rules. The publish job uses OIDC and needs
no stored PyPI token. See the [PyPI setup guide](https://docs.pypi.org/trusted-publishers/adding-a-publisher/).

When ready, check the version in `pyproject.toml`, select `main` and enable
**publish**. Only the package artifacts go to PyPI after both platform builds
and the Sphinx job pass. The HTML artifact remains in GitHub Actions.
