kroki failures
==============

See :ref:`captioned`.

.. kroki:: plantuml

   plain -> diagram

.. kroki:: plantuml
   :caption: a caption
   :name: captioned

   captioned -> diagram

.. |inline| kroki:: plantuml

           inline -> diagram

Text before |inline| text after.
