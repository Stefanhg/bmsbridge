# Adding a BMS driver

For an end-to-end example, start with [Integrating a BMS](../DEVELOPMENT.md).
The [architecture](ARCHITECTURE.md) describes the decoder interface.
The registry and host-side capture test runner exist today. A real capture
test needs a driver, `process()` and the getters it exercises.

1. Identify the model and protocol variant. Check whether an existing decoder can handle it.
2. Register a stable model ID, manufacturer, category and capabilities in the C registry.
3. Validate framing, lengths and checksums before decoding a complete message.
4. Convert fields into [public units](API.md) and report the message type and fields present to the common core.
5. Build request bytes if needed. Increase `BMS_MAX_REQUEST_SIZE` in
   [bms.h](../c_library/include/bms.h) if the longest request exceeds it.
   Leave all communication to the caller.
6. Document the protocol, firmware and capture provenance. Remove identifying or private data before sharing captures.
7. Add payloads and reference readings as described below.

## Capture tests

Put a JSON file in `python/tests/captures/` for each model and layout.
Run `pio run -t test`. The host runner creates a separate test with a fresh BMS
instance for each case. Embedded builds never load JSON.

This example uses a fictional format with two big-endian cell voltages in
millivolts followed by signed current in milliamps. It is not a JK frame.

```json
{
  "device": "example-x100",
  "scale": {"cell_voltage": 0.001, "current": 0.001},
  "cases": [
    {
      "name": "discharging",
      "hex": "0C B2 0C E4 FB 1E",
      "raw": {"cell_voltage": [3250, 3300], "current": -1250}
    },
    {
      "name": "idle",
      "hex": "0C E4 0C E4 00 00",
      "raw": {"cell_voltage": [3300, 3300], "current": 0}
    }
  ]
}
```

- Supply one complete valid frame per case. Add another case for each capture,
  even when the message type or values repeat.
- Use numeric getter names without `get_`. Each expected value is the supplied
  reference multiplied by its field's scale. Use 1 for values already in API units.
  Use an independent reference such as a verified manual decode or a matching
  device display. Never generate the expected result with the driver under test.
- Arrays exercise zero-based indexed getters. For `cell_voltage` supply all
  active cells in order. The runner checks the count and each voltage by default.
  Leave `statistics` unset until derived getters are implemented. Setting
  it to true also checks the minimum, maximum, average and delta for that capture.
- The runner expects `UPDATED` and uses relative and absolute tolerances of
  1e-6 for numeric comparisons. Multi-frame state, error handling and event
  transitions need separate tests.

## Integration checks

Each complete-frame case runs as a single chunk, 20-byte chunks and individual
bytes. Keep multipart sequences in dedicated tests. Record any upstream fixture
source, revision and modifications in [THIRD_PARTY.md](../THIRD_PARTY.md).
Add profile-specific operations through [product extensions](API.md#product-specific-apis).

## Adding a model that uses an existing protocol

Add one line to [profiles.def](../c_library/src/profiles.def). This fictional
example shares JK02 decoding, capabilities and BLE acquisition with existing models.

```c
BMS_PROFILE(EXAMPLE_8S, "example-8s", "Example", "8S", "bms", JK02_32S, 8, JK02_FEATURES, "Synthetic status")
```

The first field names the build switch suffix. The second is the stable ID
saved by applications. Supply the manufacturer, displayed model, category,
protocol identifier, maximum cell count, capability mask and a short description
of actual test coverage. Keep each entry on one line. The final field appears
only in the generated support table.

Add independent [capture tests](#capture-tests) using the same device ID.
From the repository root run

```sh
python scripts/registry.py
pio run -t test
python scripts/check_profiles.py
```

Commit the generated [registry_config.h](../c_library/src/registry_config.h)
and README table with the registry change. CI uses `python scripts/registry.py --check`
to catch stale files. Hardware verification remains a separate manual record.

## Adding a protocol or driver

1. Add a row to [bms_protocols.def](../c_library/include/bms_protocols.def).
   Use a unique C identifier, stable positive numeric value, lowercase public
   key and driver symbol stem. Preserve existing values and keys. Several
   protocol variants can share one driver.
2. For a new driver, create a C file under [drivers](../c_library/src/drivers/).
   Include `../driver.h`, guard the implementation with `#if BMS_HAS_<DRIVER>`
   and export `const bms_driver_t <driver>_driver`. Provide `process` and
   optional `init` and `request` callbacks. CMake and PlatformIO discover
   driver sources automatically.
3. Put additional per-instance fields in the appropriate state or configuration
   union. Follow the [ABI policy](ARCHITECTURE.md#versioning-and-extensions).
4. Register the model and run the commands above. For BLE testing, map the
   public protocol key to a sequence in [session.py](../python/tests/hardware/session.py).
   Protocols without adapters skip live acquisition before connecting.
