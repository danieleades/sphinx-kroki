kroki warnings
==============

.. kroki::
   :filename: diagram.puml

   foo -> bar

.. kroki:: plantuml
   :type: plantuml

   foo -> bar

.. kroki:: plantuml svg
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

.. kroki:: plantuml diagram.puml png

.. kroki::
   :type: not/a/type

   foo -> bar

.. kroki:: png diagram.puml
