# Architecture

The C core owns protocol state. Python calls it through ctypes. Applications
own all transport, scheduling and event dispatch. The [public API](API.md)
defines observable behavior in both languages.

## Runtime architecture

Applications select a device once and pass each incoming chunk to the same
decoder. Both entry points use the same C registry and driver code. Each
instance keeps its own receive buffer and measurements.

```mermaid
flowchart TD
    subgraph Caller["Application owns the connection"]
        Transport["BLE, UART or another transport"]
        App["Application code"]
        Transport -->|Incoming bytes| App
        App -->|Optional request bytes| Transport
    end
    App -->|Python| Py["BMS object"]
    Py -->|ctypes handle| Core["C API"]
    App -->|C with caller-owned storage| Core
    Core -->|Select by ID| Registry["Compiled device registry"]
    Registry -->|Protocol and driver| Instance["One bms_t per battery"]
    Core -->|Process a chunk or build a request| Instance
    Instance -->|Dispatch| Driver["Selected driver"]
    Driver -->|Validated fields and events| Cache["Instance measurement cache and flags"]
    Cache -->|Getters| Core
    Driver -->|Request bytes| Core
```

For example, both JK models select the JK02 driver. Daly A5, D2 and 81
share the Daly driver and select different wire formats. The caller reads
status and events after each call. See the [C and Python sequence diagrams](API.md#how-the-libraries-work)
for the calls and return values.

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
Python may expose idiomatic types and helpers. Python uses an opaque instance handle and checks ABI version 6. Native
builds define `BMS_HOST` to pair `bms_create` with `bms_destroy` in C. Embedded callers
retain caller-owned storage. See [memory constraints](LIMITATIONS.md).

Applications own connections, polling, retries, threads, logging, storage,
user interfaces, automation and safety decisions. Hardware test helpers
live outside the core and its Python package.

The existing mask supports combinations of individual capabilities. Start
with named combinations for related checks. A group must never imply that
a readable feature also supports writing. Defer changing the representation
until a second protocol shows where grouping helps.

## Registry

[profiles.def](../c_library/src/profiles.def) defines each model once.
[bms_protocols.def](../c_library/include/bms_protocols.def) maps each protocol
to its stable numeric value, public key and driver. The C preprocessor builds the
protocol enum and constant device table. The Python wrapper reads the compiled
descriptors through ctypes. BLE tests select an acquisition sequence by protocol key.

Contributors run [registry.py](../scripts/registry.py) after editing either file.
It derives the checked-in C configuration and the supported-model table between
the README markers. The hardware verification table and credits stay outside
those markers. Building the C library requires no Python generation step.

### From registration to a compiled profile

```mermaid
flowchart TD
    Models["profiles.def<br/>Model IDs, limits and capabilities"]
    Protocols["bms_protocols.def<br/>Protocol keys and drivers"]
    Models --> Generate["Contributor runs scripts/registry.py"]
    Protocols --> Generate
    Generate --> Header["registry_config.h<br/>Build switches and driver mappings"]
    Generate --> Table["README supported models table"]
    Models --> Build["C compiler"]
    Protocols --> Build
    Header --> Build
    Sources["Driver sources"] --> Build
    Build --> Native["Native library with enabled profiles"]
    Native --> C["C device enumeration"]
    Native --> Python["Python list_bms via ctypes"]
    Python -->|Device protocol key| Tests["BLE test adapter selection"]
```

The README lists the full catalog. Enumeration reflects the profiles enabled
in a particular build. Adding another model that uses an existing protocol
reuses the driver and its BLE test sequence. Follow the
[development walkthrough](../DEVELOPMENT.md) to register and test a model.

## Fixed product builds

A product can hard-code an ID with the standard library or
compile out unwanted entries. For example, to keep only JK-BD6A32S15P,
append the following definitions to the native environment's existing
`build_flags` in [platformio.ini](../platformio.ini).

```ini
build_flags =
    -DBMS_HOST -std=c99 -Wall -Wextra -pedantic
    -DBMS_ENABLE_JK_B2A8S30P=0
    -DBMS_ENABLE_DALY_A5=0
    -DBMS_ENABLE_DALY_D2=0
    -DBMS_ENABLE_DALY_81=0
```

Each model defaults to enabled. The remaining switch is
`BMS_ENABLE_JK_BD6A32S15P`. Set a switch to 0 in all C translation units to omit its registry entry.
Disabling all JK02 models excludes the JK02 driver. Disable all Daly profiles
to exclude Daly entirely. A5 and its product extension can be excluded separately
from the shared D2/81 Modbus implementation. D2 and 81 share decoding code.
The public instance size stays fixed across builds.

CMake accepts the same names as options, for example
`cmake -S . -B build -DBMS_ENABLE_DALY_A5=OFF`.
Call A5 extensions only in A5 builds and Modbus extensions only when D2 or 81 is included.
Run `pio run` after changing the flags. Restore the default model set
before running the full registry tests.
Use `python scripts/check_profiles.py` with GCC and nm to verify each single-profile build in isolation.

## Driver selection and storage

Each registry entry points to an immutable [driver](../c_library/src/driver.h).
A driver provides a receive function and optional initialization and request
functions. Profiles without a driver return `UNSUPPORTED_PROTOCOL`.
The core dispatches through the selected entry for the lifetime of the instance.

Each battery has its own configuration union and receive-state union. Only the
selected driver uses those slots. JK02 and Daly Modbus keep a raw problem register
in the receive union. JK02 uses a constant per-driver bit table. The core
decodes one two-byte `bms_problem_t` on demand without allocating strings
or a per-instance list. A5 keeps addressing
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
with matching headers. ABI 6 adds problem getters and changes receive storage.
ABI 5 exposes the protocol key in each device descriptor.
ABI 4 added the required request buffer size query.
ABI 3 introduced driver pointers and shared per-driver storage. ABI 2 added cycle counts, received-message tracking and
A5 configuration. The descriptor pointer remains owned by the registry.

Use an optional product-specific C header and a Python extension in
`products.py` for vendor-specific operations. The C library decides which
extensions apply. Keep frame decoding in the driver and each extension
bound to its parent instance. Return unavailable until validated data exists.
