bmsbridge for Python
====================

Decode battery management system (BMS) data from JK02 and Daly A5, D2 and
81 devices. The Python package uses the same C decoders as the embedded
library. Your application handles the connection, timing and retries.

Installation
------------

Use Python 3.11 or newer. After publication, install the package with pip.

.. code-block:: console

   $ python -m pip install bmsbridge

Windows and Linux x86-64 wheels include the native library. Building from
source requires a C compiler and CMake. For an unreleased checkout, follow
the `development guide <https://github.com/Stefanhg/bmsbridge/blob/main/DEVELOPMENT.md>`_.

Decode a sample
---------------

This example uses a synthetic Daly A5 reply. It runs without a connected battery.

.. code-block:: python

   from bmsbridge import BMS, Capability, Status, list_bms

   print([device.id for device in list_bms()])
   battery = BMS("daly-a5")
   assert battery.supports(Capability.PACK_VOLTAGE)
   assert battery.get_voltage() is None

   frame = bytes.fromhex("a5 01 90 08 00 fa 00 00 75 3a 01 fe e6")
   assert battery.process(frame[:5]) == Status.INCOMPLETE
   assert battery.process(frame[5:]) == Status.UPDATED
   if battery.was_updated(Capability.PACK_VOLTAGE):
       print(battery.get_voltage())  # 25.0 volts

Keep one decoder per battery. Pass each new chunk to ``process()``. Getters
retain the latest valid readings across calls. Check ``was_updated()`` before
using a value as a fresh sample. Cell and probe indices start at zero.

See the `supported devices and hardware results <https://github.com/Stefanhg/bmsbridge#supported-bms>`_
and the `shared API specification <https://github.com/Stefanhg/bmsbridge/blob/main/docs/API.md>`_.
