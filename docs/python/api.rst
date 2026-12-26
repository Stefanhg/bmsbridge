Python API reference
====================

.. currentmodule:: bmsbridge

Profile selection
-----------------

.. autofunction:: list_bms

.. autofunction:: list_bms_manufacturer

.. autoclass:: Device
   :members:
   :undoc-members:

Decoder
-------

Measurements are cached. A missing value is ``None``. Zero is a valid reading.
Cell and temperature probe indices start at zero.

.. autoclass:: BMS
   :members:

Capabilities and requests
-------------------------

.. autoclass:: Capability
   :members:
   :undoc-members:

.. autoclass:: Request
   :members:
   :undoc-members:

Processing results
------------------

.. autoclass:: Status
   :members:
   :undoc-members:

.. autoclass:: MessageType
   :members:
   :undoc-members:

.. autoclass:: Event
   :members:
   :undoc-members:

.. autoclass:: Error
   :members:
   :undoc-members:

Device problems
---------------

JK02 reports one entry per set bit. An empty list means the device reported
zero. A missing report returns ``None``. Check ``Event.PROBLEMS_UPDATED`` for
every report or ``Event.PROBLEMS_CHANGED`` for transitions after the baseline.

.. autoclass:: Problem
   :members:
   :undoc-members:

.. autoclass:: ProblemType
   :members:
   :undoc-members:

.. autoclass:: Severity
   :members:
   :undoc-members:

Product extensions
------------------

Access supported extensions through :attr:`BMS.product`.

.. autoclass:: bmsbridge.products.DalyA5
   :members:

.. autoclass:: bmsbridge.products.DalyModbus
   :members:
