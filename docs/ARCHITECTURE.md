# Architecture

The C core owns protocol state. Python calls it through ctypes. Applications
own all transport, scheduling and event dispatch. The [public API](API.md)
defines observable behavior in both languages.

## Current implementation

- [bms.h](../c_library/include/bms.h) defines a device descriptor and a
  caller-owned instance. [bms.c](../c_library/src/bms.c) resolves a stable ID to a static read-only
  registry entry containing a 64-bit capability mask. No heap allocation is required.
- [The Python wrapper](../python/bmsbridge/bms.py) owns the corresponding C
  instance. [Bindings](../python/bmsbridge/_bindings.py) load the library on first use.
  Keep `__init__.py` limited to public imports.
- Keep bit assignments stable. Update ctypes declarations alongside C
  structure changes and rebuild the shared library before using the wrapper.

## Scope and binding boundary

Share the device registry, capabilities and protocol implementation in C.
Python may expose idiomatic types and helpers. Python uses an opaque instance handle and checks ABI version 3. Native
builds define `BMS_HOST` to pair `bms_create` with `bms_destroy` in C. Embedded callers
retain caller-owned storage. See [memory constraints](LIMITATIONS.md).

Applications own connections, polling, retries, threads, logging, storage,
user interfaces, automation and safety decisions. Hardware test helpers
live outside the core and its Python package.

The existing mask supports combinations of individual capabilities. Start
with named combinations for related checks. A group must never imply that
a readable feature also supports writing. Defer changing the representation
until a second protocol shows where grouping helps.

## Fixed product builds

The registry currently describes two JK BMS models, three Daly protocol profiles and one standalone
balancer. Only the BMS models have a decoder. Python reads the C registry
directly. A product can hard-code an ID with the standard library or
compile out unwanted entries. For example, to keep only JK-BD6A32S15P,
append the following definitions to the native environment's existing
`build_flags` in [platformio.ini](../platformio.ini).

```ini
build_flags =
    -DBMS_HOST -std=c99 -Wall -Wextra -pedantic
    -DBMS_ENABLE_JK_B2A8S30P=0
    -DBMS_ENABLE_JK_B2A16S=0
    -DBMS_ENABLE_DALY_A5=0
    -DBMS_ENABLE_DALY_D2=0
    -DBMS_ENABLE_DALY_81=0
```

Each model defaults to enabled. The remaining switch is
`BMS_ENABLE_JK_BD6A32S15P`. Set a switch to 0 in all C translation units to omit its registry entry.
Disabling both JK02 models excludes the JK02 driver. Disable all Daly profiles
to exclude Daly entirely. A5 and its product extension can be excluded separately
from the shared D2/81 Modbus implementation. D2 and 81 share decoding code.
The public instance size stays fixed across builds.

CMake accepts the same names as options, for example
`cmake -S . -B build -DBMS_ENABLE_DALY_A5=OFF`.
Only call A5 extension functions from builds that include A5.
Run `pio run` after changing the flags. Restore the default model set
before running the full registry tests.
Use `python scripts/check_profiles.py` with GCC and nm to verify each single-profile build in isolation.

## Driver selection and storage

Each registry entry points to an immutable [driver](../c_library/src/driver.h).
A driver provides a receive function and optional initialization and request
functions. Profiles without a driver return `UNSUPPORTED_PROTOCOL`.
The core dispatches through the selected entry for the lifetime of the instance.

Each battery has its own configuration union and receive-state union. Only the
selected driver uses those slots. JK02 needs no extra state. A5 keeps addressing
in configuration and multipart counters in receive state. Reset preserves
configuration and clears the receive state, including any announced cell count.

## Decoder pipeline

1. Descriptors identify a protocol variant and its capabilities.
   Keep hardware verification records separate from driver declarations.
2. Each instance holds its driver selection, bounded receive buffer,
   measurement cache, validity flags, last message type and event flags.
   Size buffers for enabled protocols. Avoid global mutable state and
   mandatory dynamic allocation.
3. The driver reassembles frames, validates lengths and checksums, and
   checks the complete frame before committing any fields. Preserve trailing partial frames.
4. Drivers populate the common cache only for fields present. Defer derived values until their validity rules are defined. Keep unavailable
   readings distinct from zero. Request builders return bytes to the caller.
5. Python exposes the same cached state and converts unavailable values
   to `None`. No Python protocol parser or transport callbacks are required.

## Message tracking and event dispatch

The driver identifies the decoded dataset and fields present. Clear events,
the per-call diagnostic and update mask at the start of each call.
For each valid frame, commit only the fields present, combine update flags
and replace the last successful message type. Keep validity across calls.
A 64-bit update mask for up to 64 measurement groups costs eight bytes
per instance. Store no per-field clocks. Rejected frames update diagnostics
without changing valid measurements.

The application reads events before processing its next payload and can
forward them to its own event loop. There is no internal thread or event queue.
Serialize calls on the same instance. See [event semantics](API.md#last-message-and-events).

## Adding a driver

Document the frame layout and supported variants under
`docs/protocols/`. Register the descriptor, implement framing,
decoding and optional request generation, then supply captured test frames.
Keep vendor offsets and checksum rules in the driver. See the
[reference review](design/reference-review.md) for candidates.

## Verification

Run `pio run -t test` for capability and [capture runner](DRIVER.md#capture-tests) checks. Replay
identical captures through C and Python. Cover split and concatenated frames,
bad checksums, valid zero values, interleaved instances and receive resets.
Test repeated readings, missing fields and multiple message types in one call.

Record hardware tests by model, firmware, protocol, transport, library
version, features exercised and tester. Fixture tests alone do not establish
hardware compatibility.

## Versioning and extensions

The initial 0.x releases are pre-stable. Keep existing capability bit numbers
and message IDs stable. Document public API changes in the relevant guide.
When changing the native layout or required binding symbols, bump the ABI
version in C and the corresponding Python check together. Recompile C consumers
with matching headers. ABI 3 introduces driver pointers and shared per-driver storage. ABI 2 added cycle counts, received-message tracking and
A5 configuration. The descriptor pointer remains owned by the registry.

Use an optional product-specific C header and a Python extension in
`products.py` for vendor-specific operations. The C library decides which
extensions apply. Keep frame decoding in the driver and each extension
bound to its parent instance. Return unavailable until validated data exists.
