# Limitations

## Verification status for 0.1.0

**No profile has been verified on physical hardware by this project.**
Automated tests cover captured and synthetic frames, fragmented input and
simulated BLE sessions. They cannot establish compatibility with a particular
board, firmware revision or transport. See the [support index](../README.md#supported-bms)
for the evidence behind each profile.

| Target | Verification |
| --- | --- |
| Linux x86-64 | Native C tests, C and C++ consumers, Python 3.11 offline tests and an installed manylinux wheel passed locally. |
| Windows x86-64 | Native and wheel builds are configured in GitHub Actions. Results are pending. |
| Embedded targets | The Cortex-M0 instance size was measured by cross-compilation. Execution on a physical target, stack use and flash use remain unverified. |
| Other platforms and architectures | No published compatibility claim. The wheel workflow targets x86-64 Linux and Windows. |

Python requires 3.11 or newer and a native library matching the wrapper.
This version checks for native ABI 6. Rebuild checkout binaries with `pio run`
after changing C sources. Recompile C consumers against matching headers.
The public API may still change during the 0.x series.

## Choosing a device

Select a profile explicitly. The decoder does not detect the model or firmware
layout from incoming data. A protocol key identifies the selected decoder
variant. It does not identify the physical connection.

- [JK02](protocols/JK.md) supports the 300-byte JK02_32S layout for the listed
  models. JK02_24S, JK04, JK-PB bus framing and the separate JK UART register
  protocol are unsupported.
- [Daly](protocols/Daly.md) requires choosing A5, D2 or 81. A5 needs a counts
  reply before cell and probe pages. Pages must start at one and arrive in
  order. The 81 profile needs a separate request for remaining capacity and
  cycle count. Verify current direction and SOC against independent readings
  on the target firmware.

The registry's `hardware_tested` flag is model-wide and false for every entry.
Consequently, `list_bms(hardware_tested=True)` returns an empty list.
Record each model, firmware, transport and library version separately using
the [hardware approval checklist](testing.md#approval-checklist).

## Transport and control

Applications open connections, send request bytes, subscribe to notifications
and handle polling, timeouts and retries. The live test adapter covers BLE/GATT
only. A successful BLE check would cover that path alone.

`process(payload)` accepts bytes only. If a reader needs a CAN identifier or
GATT characteristic to distinguish streams, it must route them before calling
the decoder. The API has no separate message ID argument.

Only JK02 maps [device problems](API.md#device-problems). The mapping and
severity classifications have no live hardware verification. Unknown bits
remain visible. Daly D2 and 81 expose raw codes for selected replies only.
There is no alarm history, acknowledgement, balancing or output-control API.
The Daly A5 mode code is a raw device value. It does not establish permission
to charge or discharge. A5 address configuration changes local framing only.

## Data and timing

- `supports()` describes profile capabilities. A getter can still return
  `None` in Python or report failure in C until data arrives. Temperature
  indices identify available probes, with no guaranteed mapping to cells.
- Cached measurements do not expire. A partial or rejected frame can leave
  older values readable. Independent messages can update different fields,
  so a group of getters may span multiple samples.
- Read `was_updated()`, events and diagnostics before the next `process()`
  call. A chunk can publish valid data and also report a rejection. Flags
  do not preserve message order or repetitions. The application must record
  timestamps and history if needed.
- Keep one decoder per battery and serialize calls on each instance. Use
  `reset_recv_data()` after reconnecting to discard stale values and partial
  frames. It preserves the selected profile and local A5 addressing.

See the [API reference](API.md#diagnostics-and-freshness) for receive semantics.

## Embedded memory budget

The default [C limits](../c_library/include/bms.h) are a 300-byte receive
buffer, 20-byte maximum request, 48 cell slots and 16 temperature probe slots.
Individual profiles may support fewer cells or probes. The receive buffer
limits frame assembly. A single call can still contain several complete frames.

A caller-owned `bms_t` occupies 688 bytes on the tested x86-64 Linux build
and 680 bytes with the tested Cortex-M0 GCC toolchain. These figures exclude
stack, transport buffers and host allocation overhead. Check `sizeof(bms_t)`
with your own compiler. [Disabling profiles](ARCHITECTURE.md#fixed-product-builds)
can remove drivers from the binary. The instance storage remains fixed.
