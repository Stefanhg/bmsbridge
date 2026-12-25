# BMSBridge integration review

Reviewed 25 December 2026 against the four local projects in `temp/`. Git ignores that folder, so links to those projects require the local copies.

**Start with Daly D2 replay tests in Python and an ESP-IDF adapter for Daly A5.** The D2 replay already matches a shared Batmon and aiobmsble fixture. The embedded adapter needs further work on addressing, current direction and alarm coverage before it can replace the existing driver.

## Integration overview

| Project | Platform | Best starting point | Estimated effort |
| --- | --- | --- | --- |
| [aiobmsble](temp/aiobmsble/) | Python, BLE | Daly D2 and 81 plugins | Medium |
| [batmon-ha](temp/batmon-ha/) | Python, BLE and UART | D2 fixture replay and model adapter | Medium |
| [bsc_fw](temp/bsc_fw/) | ESP32, Arduino, C++ | Daly serial decoding | Medium to high |
| [esp32-bms-monitor](temp/esp32-bms-monitor/) | ESP32, ESP-IDF, C/C++ | Existing BMS interface | Low to medium |

Effort estimates cover initial adapters for overlapping protocols. Full driver replacement depends on the missing features described below.

## Library boundary

Keep one decoder per battery. The application opens the connection, selects a compatible profile, sends requests and passes incoming chunks to `process()`. BMSBridge handles framing, checksums, decoding and the latest valid measurements. An adapter converts units and maps available fields into the application's data model.

Keep discovery, retry scheduling, timeouts, MQTT, CAN, display logic and control decisions in the host. Preserve static allocation, independent instances, capability checks and the shared C implementation behind Python. See the [architecture](ARCHITECTURE.md), [public API](API.md) and [limitations](LIMITATIONS.md).

## Project findings

### aiobmsble

The [Daly plugin](temp/aiobmsble/aiobmsble/bms/daly_bms.py) already handles D2 and 81. Feed complete wire frames or BLE notification fragments to the decoder. Keep UUID matching, initialization, request sequencing, optional MOSFET temperature queries and construction of `BMSSample` in the plugin. Signal completion only when the expected message arrives. A voltage update alone cannot confirm a separate capacity response.

The [Jikong plugin](temp/aiobmsble/aiobmsble/bms/jikong_bms.py) handles JK02 24S and 32S layouts and firmware variations. Limit initial use to registered 32S models with matching layouts. Retain the existing path for 24S, unknown firmware and fields the bridge cannot supply.

The main deployment cost is distributing the native library on supported Python platforms.

### batmon-ha

Start in [Daly2Bt.fetch](temp/batmon-ha/bmslib/models/daly2.py#L186). Pass the response to BMSBridge before Batmon removes its three-byte Modbus header. Preserve `BmsSample`, the existing transport and any fields still decoded locally, including switch states, cycle count and alarm bits.

| Batmon value | BMSBridge source | Adapter action |
| --- | --- | --- |
| Voltage | `get_voltage()` | Keep volts |
| Current | `get_current()` | Verify direction for each profile |
| SOC | `get_soc()` | Keep percent |
| Charge | `get_capacity_remaining()` | Keep Ah |
| Cell voltages | `get_cell_voltages()` | Multiply by 1,000 and round to integer mV |

[Batmon's sample contract](temp/batmon-ha/bmslib/bms.py#L81) defines positive current as discharge. [BMSBridge](API.md#L80) defines positive current as charge. The existing D2 calculation nevertheless matches the bridge numerically. Verify charging and discharging against a known load before choosing a sign conversion.

The [legacy Daly fixtures](temp/batmon-ha/bmslib/test/data/daly_fixtures.py) contain stripped payloads. Replay full frames when available and label any reconstructed headers and checksums as synthetic. Keep [JK settings](temp/batmon-ha/bmslib/models/jk_settings.py) and [JK UART](temp/batmon-ha/bmslib/models/jikong_uart.py) on their existing paths until supported.

### bsc_fw

In [DalyBms.cpp](temp/bsc_fw/src/devices/DalyBms.cpp), keep `BscSerial`, device mapping, polling delays, application setters and MQTT publishing. Allocate a separate `bms_t` for each battery. Feed responses into the appropriate instance and update only fields received in the current cycle. Preserve the existing alarm and balancing decoders until equivalent data is available.

The [standard JK serial driver](temp/bsc_fw/src/devices/JkBms.cpp) uses a `4E 57` frame prefix. [JK V13](temp/bsc_fw/src/devices/JkBmsV13.cpp) sends a `55 AA 00 FF` request prefix. Treat these and the [inverter driver](temp/bsc_fw/src/devices/JkInverterBms.cpp) as separate compatibility targets. JK02 BLE support alone does not establish serial compatibility.

### esp32-bms-monitor

The existing [bms_interface_t](temp/esp32-bms-monitor/include/bms_interface.h) provides a natural adapter boundary. Register the C library as an ESP-IDF component and implement the interface in a separate adapter. Keep the existing JBD component and retain the [Daly driver](temp/esp32-bms-monitor/components/daly_bms/daly_bms.c) for comparison.

| Interface responsibility | Implementation |
| --- | --- |
| Pack voltage, current and SOC | Map bridge getters after checking validity and sign |
| Cell count and voltage | Map getters and verify index conventions |
| Temperatures | Map available probes and preserve sensor identity where possible |
| Cell extrema and delta | Derive from a complete, fresh cell set |
| Peak current and power | Maintain history in the application |
| Charge and discharge permissions | Retain existing MOSFET decoding until supported |

Poll for counts before requesting multipart cell and probe data. The [A5 decoder](c_library/src/daly.c#L119) needs counts to assemble pages and resets pending page sequences on a new count response.

## Compatibility issues

### Daly A5 addressing

| Implementation | Request byte 1 |
| --- | --- |
| [BMSBridge](c_library/src/daly.c#L43) | `0x80` |
| [Batmon](temp/batmon-ha/bmslib/models/daly.py#L45) | BLE `0x80`, UART `0x40` and additional board addresses |
| [BSC](temp/bsc_fw/include/devices/DalyBms.h#L16) | `0x40` |
| [ESP32 monitor](temp/esp32-bms-monitor/components/daly_bms/daly_bms.c#L228) | `0x01` |

The [receive filter](c_library/src/daly.c#L213) expects A5 replies from board `0x01`. Make request and expected reply addresses configurable per instance. Preserve the current defaults and test multiple boards, echo rejection and wrong-board responses. Verify the monitor's request byte on hardware before adopting it as a default.

### Current and SOC scaling

| A5 implementation | Current in A | SOC |
| --- | --- | --- |
| [BMSBridge](c_library/src/daly.c#L157) | `(30000 - raw) / 10` | `raw / 10` |
| [Batmon](temp/batmon-ha/bmslib/models/daly.py#L366) | `(raw - 30000) / 10` | `raw / 10` |
| [BSC](temp/bsc_fw/src/devices/DalyBms.cpp#L254) | `(raw - 30000) / 10` | Uses `ROUND(raw, 10)` |
| [ESP32 monitor](temp/esp32-bms-monitor/components/daly_bms/daly_bms.c#L355) | Signed 16-bit `raw / 10` | `raw / 100` |

At raw current 30,000, the monitor computes 3,000 A while the other three compute zero. Capture idle, charge and discharge frames and compare them with independent readings. Check SOC against the device display. Do this before using the adapter for control decisions.

### Daly A5 coverage

| Command | Data | Bridge coverage |
| --- | --- | --- |
| `0x90` | Voltage, current, SOC | Supported |
| `0x91` | Cell voltage extrema | Missing |
| `0x92` | Temperature extrema | Missing |
| `0x93` | MOSFET state and remaining capacity | Remaining capacity only |
| `0x94` | Counts and status | Counts used for page assembly |
| `0x95` | Individual cell voltages | Supported |
| `0x96` | Individual temperatures | Supported |
| `0x97` | Balancing state | Missing |
| `0x98` | Failures and alarms | Missing |

Keep missing fault and switch data explicitly unavailable. Never translate missing data into a healthy state or an enabled switch.

### Freshness and packaging

Cached readings survive communication loss. Track receipt times per message in the host, accumulate update flags across the polling cycle and reset receive state on reconnect. Test a lost page and a timeout after a successful reading. Consider per-message sequence counters if asynchronous clients need to distinguish repeated updates.

The [Python binding](python/bmsbridge/_bindings.py#L20) loads a shared library beside the module. Provide platform-specific wheels and test imports in clean environments. For embedded consumers, add a PlatformIO library manifest, an ESP-IDF component registration and a generic CMake target. Preserve direct compilation of the C sources and the [C++ linkage guards](c_library/include/bms.h).

## Verification performed

The native C tests passed after a fresh build. The Python run reported 43 tests and 69 subtests passed, with 11 hardware tests deselected.

The [Batmon D2 fixture](temp/batmon-ha/bmslib/test/data/daly2_fixtures.py) originates from aiobmsble. It represents one shared reference frame. Replaying all 129 bytes at once, in 20-byte fragments and one byte at a time produced the same results.

| Measurement | Reference and decoded result, rounded |
| --- | --- |
| Pack voltage | 14.0 V |
| Current | +3.0 A |
| SOC | 90% |
| Remaining capacity | 345.6 Ah |
| Cell voltages | 4,127 / 4,137 / 4,147 / 4,157 mV |
| Temperatures | 20 / 21 / 22 / 23 °C |

The replay verifies the listed numerical fields and fragmentation behavior for this frame. Physical current direction, BLE and UART behavior, downstream firmware builds and hardware operation remain unverified.

## Development checklist

### Verification completed during this review

- [x] Compile and run the native C tests.
- [x] Run the Python tests with hardware tests excluded.
- [x] Replay the shared Daly D2 fixture as a complete frame, in 20-byte fragments and one byte at a time.
- [x] Compare voltage, current, SOC, remaining capacity, cell voltages and temperatures with the fixture.

### 1. Establish regression tests

- [ ] Turn the D2 replay into an automated regression test.
- [ ] Check fixture licenses and attribution before redistribution. NOTE: Check againist the other projects too!
- [ ] Replay additional applicable aiobmsble and Batmon fixtures against their reference values.
- [ ] Test fragmented, concatenated and invalid frames.
- [ ] Test missing pages, timeouts, stale data and reconnects.
- [ ] Verify independent decoder state for multiple batteries.

### 2. Complete Daly compatibility

- [ ] Make A5 request and expected reply addresses configurable per instance.
- [ ] Test multiple boards, echo rejection and wrong-board responses.
- [ ] Verify current direction at idle, during charge and during discharge for A5, D2 and 81.
- [ ] Verify SOC scaling against the device display.
- [ ] Expose charge and discharge MOSFET states.
- [ ] Decode cell balancing state.
- [ ] Decode failure and alarm codes.
- [ ] Expose cycle counts where supported.
- [ ] Decode device-reported cell voltage and temperature extrema.

### 3. Package the library

- [ ] Publish a stable public API and versioning policy.
- [ ] Add a generic CMake target.
- [ ] Add a PlatformIO library manifest.
- DECLINED! [ ] Add ESP-IDF component registration.
- Will be publiched on pypi later; [ ] Build platform-specific Python wheels and test imports in clean environments.
- ?????? [ ] Build minimal C and C++ consumers for each supported build system.

### 4. Pilot the adapters

- [ ] Implement the ESP32 BMS Monitor adapter behind `bms_interface_t`.
- [ ] Implement a Batmon Daly D2 model adapter.
- [ ] Integrate an experimental aiobmsble plugin.
- [ ] Implement a BSC serial adapter.
- [ ] Compare each adapter with its existing decoder on identical inputs.
- [ ] Verify required fields, hardware behavior and failure handling before retiring existing drivers.

### 5. Expand protocol coverage

- [ ] JK02 24S
- [ ] JK UART (`4E 57`)
- [ ] JBD/Xiaoxiang
- [ ] JK PB inverter RS485
- [ ] JK04


## AFTER REVIEW COMMENTS:

The following steps has been declined:

The following steps has been added as low priority todo
- [ ] Add ESP-IDF component registration.
