kroki warnings
==============

.. kroki:: diagram.puml
   :filename: diagram.puml

.. kroki:: plantuml
   :type: plantuml

   foo -> bar

.. kroki:: svg
   :type: plantuml
   :format: svg

   foo -> bar

.. kroki:: diagram.puml

   foo -> bar

.. kroki::

   foo -> bar

.. kroki::
   :type: plantuml

.. kroki::
   :type: plantuml
   :options: [not, a, mapping]

   foo -> bar

.. kroki:: missing.puml

.. kroki::
   :type: plantuml
   :options: {unclosed: [

   foo -> bar

.. kroki:: latin1.puml
