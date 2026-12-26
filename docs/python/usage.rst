Reading from a device
=====================

Choose a profile
----------------

Use the model and firmware to select a supported decoder. Save the stable
device ID in your configuration. Several models may share the same protocol.

.. code-block:: python

   from bmsbridge import BMS, Capability, Event, Request, list_bms

   for device in list_bms(manufacturer="Daly"):
       print(device.id, device.model, device.protocol)

   battery = BMS("daly-d2")
   request = battery.get_request(Request.STATUS)

Send the returned bytes through your own connection. Polling sequences vary
between profiles. See the `Daly request table <https://github.com/Stefanhg/bmsbridge/blob/main/docs/protocols/Daly.md>`_
and `JK02 startup sequence <https://github.com/Stefanhg/bmsbridge/blob/main/docs/protocols/JK.md>`_.

Handle incoming data
--------------------

Call this handler for each incoming chunk, including fragmented notifications.
Serialize calls for a given battery. Check flags before processing the next chunk.

.. code-block:: python

   def on_bytes(payload):
       status = battery.process(payload)
       if battery.get_events() & Event.MEASUREMENTS_UPDATED:
           if battery.was_updated(Capability.CELL_VOLTAGES):
               print(battery.get_cell_voltages())
       return status, battery.get_last_error()

A call can decode a good frame and reject another. In that case the status is
``UPDATED`` and the error describes the rejection. A partial reply does not
invalidate the previous readings. Record timestamps in your application if
readings need an expiry time.

After a reconnect
-----------------

Call ``battery.reset_recv_data()`` to discard measurements, counters and
partial frames. This preserves the selected profile and local addressing.
The call sends nothing to the battery.
