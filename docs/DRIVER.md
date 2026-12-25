# Adding a BMS driver

The [architecture](ARCHITECTURE.md) describes the decoder interface.
The registry and host-side capture test runner exist today. A real capture
test needs a driver, `process()` and the getters it exercises.

1. Identify the model and protocol variant. Check whether an existing decoder can handle it.
2. Register a stable model ID, manufacturer, category and capabilities in the C registry.
3. Validate framing, lengths and checksums before decoding a complete message.
4. Convert fields into [public units](API.md) and report the message type and fields present to the common core.
5. Build request bytes if needed. Leave all communication to the caller.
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
      "statistics": false,
      "hex": "0C B2 0C E4 FB 1E",
      "raw": {"cell_voltage": [3250, 3300], "current": -1250}
    },
    {
      "name": "idle",
      "statistics": false,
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
  active cells in order. The runner checks count and can also check minimum, maximum,
  average and delta. Set `"statistics": false` on each case until the derived
  getters are implemented. It never averages unrelated captures.
- The runner expects `UPDATED` and uses relative and absolute tolerances of
  1e-6 for numeric comparisons. Multi-frame state, error handling and event
  transitions need separate tests.

## Integration checks

Each complete-frame case runs as a single chunk, 20-byte chunks and individual
bytes. Keep multipart sequences in dedicated tests. Record any upstream fixture
source, revision and modifications in [THIRD_PARTY.md](../THIRD_PARTY.md).
Add profile-specific operations through [product extensions](API.md#product-specific-apis).

## Registering an implementation

1. Put the decoder and its header in [drivers](../c_library/src/drivers/).
   Declare a constant `bms_driver_t` with a required `process` callback. Supply
   `init` and `request` only when needed. Reuse an existing driver for compatible profiles.
2. Add the profile switch and any shared driver condition to [driver.h](../c_library/src/driver.h).
   Guard the implementation and registry entry with the corresponding switches.
   Register the driver pointer in [bms.c](../c_library/src/bms.c).
3. Add a new C source and profile option to [CMakeLists.txt](../CMakeLists.txt).
   PlatformIO discovers sources under `c_library/src` recursively.
4. Put any additional per-instance fields in the appropriate state or configuration
   union. Follow the [ABI policy](ARCHITECTURE.md#versioning-and-extensions).
5. For BLE testing, add a sequence under [adapters](../python/tests/hardware/adapters/)
   and register the supported IDs in [session.py](../python/tests/hardware/session.py).
   Other profiles skip live acquisition before connecting. Keep transport code out of the decoder.
