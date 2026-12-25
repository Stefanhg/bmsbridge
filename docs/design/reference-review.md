# Choosing BMS references

Based on a static review of the four local snapshots in `temp/` against
[API.md](../API.md) and [README.md](../../README.md). No drivers were run
or verified on hardware. Paths below are relative to each upstream project.

**Keep two everyday references, BatMON and aiobmsble.** Consult BSC for specific
wired protocols. Retire the ESP32 monitor from routine comparison after taking
the handle pattern. None needs to become a runtime dependency.

| Project | Strongest contribution | What to leave out |
| --- | --- | --- |
| batmon-ha | Best example of sharing a decoder across transports. Compare `bmslib/models/jbd.py` with `jbd_uart.py`. The latter subclasses the BLE driver and changes port handling. `bmslib/test/test_jbd_decode.py` exercises captured responses. Native drivers also illustrate optional controls. | It already wraps aiobmsble for additional read-only devices. Count those once. Keep MQTT, Home Assistant, grouping, automation and storage outside the library. Use a transport-independent decoder so UART needs no BLE base class. |
| aiobmsble | Best example for BLE matching, consistent samples and parser tests. See `aiobmsble/bms/jbd_bms.py` for manufacturer/model metadata and advertisement matchers, `aiobmsble/plugin.py` for field and fault definitions, and `tests/test_fuzzing.py` for malformed inputs. | A match identifies a candidate protocol. Its generic “smart BMS” label cannot certify an exact model or firmware. Keep BLE discovery separate from listing available drivers. |
| bsc_fw | Useful embedded C++ cross-check for UART/RS485. `src/BscSerial.cpp` selects readers, including separate JK variants. `src/devices/` adds references such as Gobel and Seplos V3. | `JbdBms.cpp` stores the port, device number and counters in file-static variables. Copying that pattern risks state leaking between instances. Leave controller logic and MQTT behind. The README describes CAN on the inverter side, so this alone establishes no BMS-side CAN support. |
| esp32-bms-monitor | Closest small C interface. `include/bms_interface.h` pairs an opaque handle with function pointers, a useful fit for one device per instance. | Both Daly and JBD already have other references. The fixed enum, vendor factories and individual getters provide no enumerable capability or verification catalog. The README says “MIT-style” and the snapshot lacks a root license file. Confirm terms before copying source. |

## Smallest useful implementation

1. Start with **standard JBD basic information (0x03) and cell voltages (0x04)** over UART. BatMON documents identical framing for its corresponding BLE variant. Check the requests against BSC's `src/devices/JbdBms.cpp`. Treat high-voltage JBD as a separate candidate until verified.
2. Implement framing and decoding once in portable C. Let Python bind to that code and let the host supply I/O. Feed the same captured replies through both public interfaces. Check signed current, units, cell counts, bad checksums, truncated replies and two interleaved handles. Add a second transport to prove reuse before adding more vendors.
3. Put driver ID, protocol variant, manufacturer, model aliases, category, transports and supported operations in one registry. Build both list functions from the enabled entries. Keep aliases searchable without duplicating implementations. Pass incoming bytes to `process(payload)` and use cached getters that distinguish missing data from zero. Advertise controls separately from readable switch state.
4. Store hardware results separately by model, firmware, protocol, transport, tested library version, tester and operations exercised. Apply the tested-only filter to matching records. BatMON's `jbd_uart.py` explicitly reports no hardware test despite decoder tests. A passing fixture or BLE test must never mark UART as verified.

If the Arduino test sketch's wired interfaces are the immediate priority, start
with **BatMON and BSC** and defer aiobmsble until BLE work begins. For CAN,
first identify a specific BMS-side protocol and obtain matching frames.

See the [integration review archive](integration-review.md) for the original
Daly adapter comparison, current direction and addressing research.
