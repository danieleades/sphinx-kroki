sphinx-kroki
============

Embed PlantUML, DOT, etc. diagrams in your Sphinx-based documentation using
[kroki](https://kroki.io/).

Installation
------------

Install this package via pip:

```shell script
pip install sphinx-kroki
```

and enable it in your project configuration (`conf.py`):

```python
extensions = [
    "sphinx_kroki",
]
```

Usage
-----

Embed an inline diagram, rendered as SVG (the default):

```rest
.. kroki::
   :type: plantuml
   :caption: Diagram

    @startuml
    Alice -> Bob: Authentication Request
    Bob --> Alice: Authentication Response

    Alice -> Bob: Another authentication Request
    Alice <-- Bob: Another authentication Response
    @enduml
```

Load a diagram from a file and render it as PNG:

```rest
.. kroki:: ./path/to/graph.puml png
```

### Options

- `:align:` The horizontal alignment of the diagram (left, center or right);
- `:caption:` The caption of the diagram;
- `:class:` The class names (a list of class names separated by spaces);
- `:filename:` The path to the file with the diagram;
- `:format:` The output format of the diagram: png, svg, jpeg, base64, txt, utxt or
  pdf (defaults to `kroki_output_format`). Not every diagram type supports every format,
  and pdf is only suitable for LaTeX output;
- `:name:` The reference name of the element, for use as a hyperlink target;
- `:options:` The [diagram options](https://docs.kroki.io/kroki/setup/diagram-options/) in YAML format;
- `:type:` The type of the diagram (actdiag, blockdiag, bpmn, bytefield,
  c4plantuml, d2, ditaa, dot, er, erd, excalidraw, graphviz, mermaid, nomnoml,
  nwdiag, packetdiag, pikchr, plantuml, rackdiag, structurizr, seqdiag,
  svgbob, umlet, vega, vegalite, wavedrom).
  Other types are rejected, even if they appear in
  [Kroki's list of supported diagram types](https://kroki.io/#support).

If no type is given, it is derived from the file extension. Any type name listed above
works as an extension, as do the following:

Extension  | Type
---------- | ----
*.bob      | svgbob
*.c4       | c4plantuml
*.c4puml   | c4plantuml
*.dot      | graphviz
*.dsl      | structurizr
*.er       | erd
*.gv       | graphviz
*.iuml     | plantuml
*.pu       | plantuml
*.puml     | plantuml
*.uxf      | umlet
*.vg       | vega
*.vgl      | vegalite
*.vl       | vegalite
*.wsd      | plantuml

Configuration
-------------

Set these in `conf.py`:

- `kroki_url` The URL of the Kroki server (default https://kroki.io).
- `kroki_output_format` The output format used when a diagram does not specify one (default svg).

Alternatives
------------

- https://github.com/sphinx-contrib/plantuml
- https://github.com/sphinx-contrib/gravizo
- https://github.com/j-martin/sphinx-diagrams

Acknowledgements
----------------

This project is a fork of [sphinxcontrib-kroki](https://github.com/sphinx-contrib/kroki),
originally written by Martin Hasoň.
