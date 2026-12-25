# Integration review archive

Historical snapshot. The [architecture](../ARCHITECTURE.md) and [backlog](../../TODO.md) describe current behavior and remaining work. A5 addressing, cycle counts, CMake and PlatformIO consumers have since been implemented.

Reviewed 25 December 2026 against the four local projects in `temp/`. Links below point to the reviewed upstream revisions.

**Start with Daly D2 replay tests in Python and an ESP-IDF adapter for Daly A5.** The D2 replay already matches a shared Batmon and aiobmsble fixture. The embedded adapter needs further work on addressing, current direction and alarm coverage before it can replace the existing driver.

## Integration overview

| Project | Platform | Best starting point | Estimated effort |
| --- | --- | --- | --- |
| [aiobmsble](https://github.com/patman15/aiobmsble/tree/4810c260021fe582ce07bf35c7751e7034ad279f) | Python, BLE | Daly D2 and 81 plugins | Medium |
| [batmon-ha](https://github.com/fl4p/batmon-ha/tree/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0) | Python, BLE and UART | D2 fixture replay and model adapter | Medium |
| [bsc_fw](https://github.com/shining-man/bsc_fw/tree/366782cffe2e6f4ecffa4fd070efc524471571db) | ESP32, Arduino, C++ | Daly serial decoding | Medium to high |
| [esp32-bms-monitor](https://github.com/adamrunner/esp32-bms-monitor/tree/cfedae470626155f17ac1443a985b6732df17bd8) | ESP32, ESP-IDF, C/C++ | Existing BMS interface | Low to medium |

Effort estimates cover initial adapters for overlapping protocols. Full driver replacement depends on the missing features described below.

## Library boundary

Keep one decoder per battery. The application opens the connection, selects a compatible profile, sends requests and passes incoming chunks to `process()`. BMSBridge handles framing, checksums, decoding and the latest valid measurements. An adapter converts units and maps available fields into the application's data model.

Keep discovery, retry scheduling, timeouts, MQTT, CAN, display logic and control decisions in the host. Preserve static allocation, independent instances, capability checks and the shared C implementation behind Python. See the [architecture](../ARCHITECTURE.md), [public API](../API.md) and [limitations](../LIMITATIONS.md).

## Project findings

### aiobmsble

The [Daly plugin](https://github.com/patman15/aiobmsble/blob/4810c260021fe582ce07bf35c7751e7034ad279f/aiobmsble/bms/daly_bms.py) already handles D2 and 81. Feed complete wire frames or BLE notification fragments to the decoder. Keep UUID matching, initialization, request sequencing, optional MOSFET temperature queries and construction of `BMSSample` in the plugin. Signal completion only when the expected message arrives. A voltage update alone cannot confirm a separate capacity response.

The [Jikong plugin](https://github.com/patman15/aiobmsble/blob/4810c260021fe582ce07bf35c7751e7034ad279f/aiobmsble/bms/jikong_bms.py) handles JK02 24S and 32S layouts and firmware variations. Limit initial use to registered 32S models with matching layouts. Retain the existing path for 24S, unknown firmware and fields the bridge cannot supply.

The main deployment cost is distributing the native library on supported Python platforms.

### batmon-ha

Start in [Daly2Bt.fetch](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/models/daly2.py#L186). Pass the response to BMSBridge before Batmon removes its three-byte Modbus header. Preserve `BmsSample`, the existing transport and any fields still decoded locally, including switch states, cycle count and alarm bits.

| Batmon value | BMSBridge source | Adapter action |
| --- | --- | --- |
| Voltage | `get_voltage()` | Keep volts |
| Current | `get_current()` | Verify direction for each profile |
| SOC | `get_soc()` | Keep percent |
| Charge | `get_capacity_remaining()` | Keep Ah |
| Cell voltages | `get_cell_voltages()` | Multiply by 1,000 and round to integer mV |

[Batmon's sample contract](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/bms.py#L81) defines positive current as discharge. [BMSBridge](../API.md) defines positive current as charge. The existing D2 calculation nevertheless matches the bridge numerically. Verify charging and discharging against a known load before choosing a sign conversion.

The [legacy Daly fixtures](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/test/data/daly_fixtures.py) contain stripped payloads. Replay full frames when available and label any reconstructed headers and checksums as synthetic. Keep [JK settings](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/models/jk_settings.py) and [JK UART](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/models/jikong_uart.py) on their existing paths until supported.

### bsc_fw

In [DalyBms.cpp](https://github.com/shining-man/bsc_fw/blob/366782cffe2e6f4ecffa4fd070efc524471571db/src/devices/DalyBms.cpp), keep `BscSerial`, device mapping, polling delays, application setters and MQTT publishing. Allocate a separate `bms_t` for each battery. Feed responses into the appropriate instance and update only fields received in the current cycle. Preserve the existing alarm and balancing decoders until equivalent data is available.

The [standard JK serial driver](https://github.com/shining-man/bsc_fw/blob/366782cffe2e6f4ecffa4fd070efc524471571db/src/devices/JkBms.cpp) uses a `4E 57` frame prefix. [JK V13](https://github.com/shining-man/bsc_fw/blob/366782cffe2e6f4ecffa4fd070efc524471571db/src/devices/JkBmsV13.cpp) sends a `55 AA 00 FF` request prefix. Treat these and the [inverter driver](https://github.com/shining-man/bsc_fw/blob/366782cffe2e6f4ecffa4fd070efc524471571db/src/devices/JkInverterBms.cpp) as separate compatibility targets. JK02 BLE support alone does not establish serial compatibility.

### esp32-bms-monitor

The existing [bms_interface_t](https://github.com/adamrunner/esp32-bms-monitor/blob/cfedae470626155f17ac1443a985b6732df17bd8/include/bms_interface.h) provides a natural adapter boundary. Register the C library as an ESP-IDF component and implement the interface in a separate adapter. Keep the existing JBD component and retain the [Daly driver](https://github.com/adamrunner/esp32-bms-monitor/blob/cfedae470626155f17ac1443a985b6732df17bd8/components/daly_bms/daly_bms.c) for comparison.

| Interface responsibility | Implementation |
| --- | --- |
| Pack voltage, current and SOC | Map bridge getters after checking validity and sign |
| Cell count and voltage | Map getters and verify index conventions |
| Temperatures | Map available probes and preserve sensor identity where possible |
| Cell extrema and delta | Derive from a complete, fresh cell set |
| Peak current and power | Maintain history in the application |
| Charge and discharge permissions | Retain existing MOSFET decoding until supported |

Poll for counts before requesting multipart cell and probe data. The [A5 decoder](../../c_library/src/drivers/daly.c) needs counts to assemble pages and resets pending page sequences on a new count response.

## Compatibility issues

### Daly A5 addressing

| Implementation | Request byte 1 |
| --- | --- |
| [BMSBridge](../../c_library/src/drivers/daly.c) | `0x80` |
| [Batmon](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/models/daly.py#L45) | BLE `0x80`, UART `0x40` and additional board addresses |
| [BSC](https://github.com/shining-man/bsc_fw/blob/366782cffe2e6f4ecffa4fd070efc524471571db/include/devices/DalyBms.h#L16) | `0x40` |
| [ESP32 monitor](https://github.com/adamrunner/esp32-bms-monitor/blob/cfedae470626155f17ac1443a985b6732df17bd8/components/daly_bms/daly_bms.c#L228) | `0x01` |

The [receive filter](../../c_library/src/drivers/daly.c) expects A5 replies from board `0x01`. Make request and expected reply addresses configurable per instance. Preserve the current defaults and test multiple boards, echo rejection and wrong-board responses. Verify the monitor's request byte on hardware before adopting it as a default.

### Current and SOC scaling

| A5 implementation | Current in A | SOC |
| --- | --- | --- |
| [BMSBridge](../../c_library/src/drivers/daly.c) | `(30000 - raw) / 10` | `raw / 10` |
| [Batmon](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/models/daly.py#L366) | `(raw - 30000) / 10` | `raw / 10` |
| [BSC](https://github.com/shining-man/bsc_fw/blob/366782cffe2e6f4ecffa4fd070efc524471571db/src/devices/DalyBms.cpp#L254) | `(raw - 30000) / 10` | Uses `ROUND(raw, 10)` |
| [ESP32 monitor](https://github.com/adamrunner/esp32-bms-monitor/blob/cfedae470626155f17ac1443a985b6732df17bd8/components/daly_bms/daly_bms.c#L355) | Signed 16-bit `raw / 10` | `raw / 100` |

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

The [Python binding](../../python/bmsbridge/_bindings.py) loads a shared library beside the module. Provide platform-specific wheels and test imports in clean environments. For embedded consumers, add a PlatformIO library manifest, an ESP-IDF component registration and a generic CMake target. Preserve direct compilation of the C sources and the [C++ linkage guards](../../c_library/include/bms.h).

## Verification performed

The native C tests passed after a fresh build. The Python run reported 43 tests and 69 subtests passed, with 11 hardware tests deselected.

The [Batmon D2 fixture](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/test/data/daly2_fixtures.py) originates from aiobmsble. It represents one shared reference frame. Replaying all 129 bytes at once, in 20-byte fragments and one byte at a time produced the same results.

| Measurement | Reference and decoded result, rounded |
| --- | --- |
| Pack voltage | 14.0 V |
| Current | +3.0 A |
| SOC | 90% |
| Remaining capacity | 345.6 Ah |
| Cell voltages | 4,127 / 4,137 / 4,147 / 4,157 mV |
| Temperatures | 20 / 21 / 22 / 23 °C |

The replay verifies the listed numerical fields and fragmentation behavior for this frame. Physical current direction, BLE and UART behavior, downstream firmware builds and hardware operation remain unverified.
