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
- `:type:` The type of the diagram, e.g. plantuml, mermaid or d2. Any type is passed on to the
  Kroki server; see [the types Kroki supports](https://kroki.io/#support). Self-hosted servers
  may support a different set.

### Arguments

The most common options can be given as arguments, in this order:

- `.. kroki:: <filename> <format>` to load the diagram from a file;
- `.. kroki:: <type> <format>` if the diagram is given as content, or by `:filename:`.

Both arguments are optional.

### Diagram types

If no type is given, it is the file extension, so `schema.dbml` has the type dbml.
These extensions and type names are aliases:

Alias      | Type
---------- | ----
bob        | svgbob
c4         | c4plantuml
c4puml     | c4plantuml
dot        | graphviz
drawio     | diagramsnet
dsl        | structurizr
er         | erd
gv         | graphviz
iuml       | plantuml
pu         | plantuml
puml       | plantuml
uxf        | umlet
vg         | vega
vgl        | vegalite
vl         | vegalite
wsd        | plantuml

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
