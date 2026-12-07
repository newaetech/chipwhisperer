************
Introduction
************

You'll find all the documentation for ChipWhisperer software **and** hardware
on this site.


New to ChipWhisperer?
---------------------
Check out this :ref:`overview <getting_started>` to learn a little
about the project and its recent changes.


Ready to Install?
-----------------
The :ref:`installation <install>` sections have everything you need to know to
install ChipWhisperer.

After setting up your :doc:`hardware <Capture/index>`, run:

.. code:: python

    >>> import chipwhisperer as cw
    >>> scope = cw.scope()
    >>> scope
    cwlite Device
    gain =
        mode = low
        gain = 0
        db   = -6.5
    adc =
        state      = False
        basic_mode = low
        timeout    = 2
        offset     = 0
    ...


You now have access to an object-oriented interface to configure the attached
hardware. To see what is possible with this interface check out the
:ref:`scope section <api-scope>` of the API documentation.


What To Do Next?
----------------
The :ref:`starting <starting>` section will point you in the right direction.


Need help? 
----------
Check out the :doc:`support page <support>`.

Explore the other sections in the left-side index to learn everything you can
do with ChipWhisperer.


