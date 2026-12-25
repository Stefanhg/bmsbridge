# Limitations

## What works today

JK02_32S is tested with [captured and synthetic data](docs/protocols/JK.md).
[Daly A5, D2 and 81](docs/protocols/Daly.md) use reference frames and simulated BLE sessions.
No physical device has been verified here. The standalone balancer is
metadata only. The current hardware-tested
flag is model-wide and false for every entry. Keep it false until verification
can be scoped to the tested combination.

The native Linux build has been exercised. Windows and physical embedded targets
still need verification. The host test runner handles complete valid frames
with independent numeric references. It cannot verify transport behavior.

## Embedded memory budget

The current instance includes a 300-byte receive buffer, 48 cell slots,
16 temperature probe slots and cached fields. It occupies 688 bytes on
the tested x86-64 Linux build and 680 bytes when cross-compiled for Cortex-M0
with the local ARM GCC toolchain. These numbers exclude stack space,
transport buffers and desktop allocator overhead. No ARM hardware was run.

Embedded callers should be able to allocate instances statically. Reject
incompatible driver configurations at build time where possible. Reject
oversized frames or cell counts before indexing arrays, retain the previous
valid cache and resume at the next valid frame boundary.

## Data and timing

The application owns freshness policy and timing. A cached value can remain
available indefinitely after communication stops. The per-call
update flags carry no timestamps, counts or ordering. Consumers needing a
history must retain it themselves.

A model may have several firmware layouts. A successful BLE/GATT check
does not establish UART, RS485, CAN or I2C behavior. Record each combination
separately in the [support index](README.md#supported-bms).
