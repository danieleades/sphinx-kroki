extensions = ["sphinx_kroki"]
exclude_patterns = ["_build"]
kroki_directives = {"uml", "Dot", "d2", "sequence"}
kroki_type_aliases = {"Sequence": "mermaid", "mmd": "mermaid", "er": "custom-er"}
