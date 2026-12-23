kroki directives
================

.. uml::

   a -> b

.. uml:: png

   a -> b

.. uml:: diagram.puml

.. uml:: diagram.puml png

.. uml:: png
   :filename: diagram.puml

.. dot::

   digraph { a -> b }

.. d2::

   a -> b

.. sequence::

   A->>B: hello

.. kroki:: diagram.mmd

.. kroki:: er

   [a]

Invalid
-------

The type is fixed:

.. uml::
   :type: d2

   a -> b

.. uml:: plantuml png

   a -> b
