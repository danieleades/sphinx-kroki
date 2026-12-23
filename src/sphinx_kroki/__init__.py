"""sphinx-kroki — embed diagrams via Kroki in Sphinx docs."""

from importlib.metadata import version
from typing import Any

from sphinx.application import Sphinx
from sphinx.config import ENUM

from .config import init_config
from .kroki import Kroki, formats

__version__ = version("sphinx-kroki")


def setup(app: Sphinx) -> dict[str, Any]:
    """Register the Kroki extension with Sphinx."""
    app.add_directive("kroki", Kroki)
    app.add_config_value("kroki_url", "https://kroki.io", "env")
    app.add_config_value("kroki_output_format", "svg", "env", ENUM(*formats))
    app.add_config_value("kroki_directives", set(), "env", (set, frozenset))
    app.add_config_value("kroki_type_aliases", {}, "env", dict)
    app.connect("config-inited", init_config)

    return {"version": __version__, "parallel_read_safe": True}
