"""Kroki directive and rendering helpers."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import StrEnum
from hashlib import sha1
from os.path import relpath
from pathlib import Path
from textwrap import shorten
from typing import TYPE_CHECKING, ClassVar, TypeVar

import requests
import yaml
from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.errors import ConfigError, SphinxError
from sphinx.ext.graphviz import align_spec
from sphinx.locale import __
from sphinx.util import logging
from sphinx.util.docutils import SphinxDirective
from sphinx.util.i18n import search_image_for_language
from sphinx.util.nodes import set_source_info

if TYPE_CHECKING:
    from collections.abc import Callable

    from docutils.nodes import Element, Node
    from sphinx.application import Sphinx
    from sphinx.config import Config

T = TypeVar("T")

logger = logging.getLogger(__name__)


class OutputFormat(StrEnum):
    """Formats a diagram can be rendered to."""

    PNG = "png"
    SVG = "svg"
    JPEG = "jpeg"
    BASE64 = "base64"
    TXT = "txt"
    UTXT = "utxt"
    PDF = "pdf"


formats = tuple(output_format.value for output_format in OutputFormat)

# Names and file extensions that differ from Kroki's own diagram type names.
type_aliases = {
    "bob": "svgbob",
    "c4": "c4plantuml",
    "c4puml": "c4plantuml",
    "dot": "graphviz",
    "drawio": "diagramsnet",
    "dsl": "structurizr",
    "er": "erd",
    "gv": "graphviz",
    "iuml": "plantuml",
    "pu": "plantuml",
    "puml": "plantuml",
    "uml": "plantuml",
    "uxf": "umlet",
    "vg": "vega",
    "vgl": "vegalite",
    "vl": "vegalite",
    "wsd": "plantuml",
}


def type_spec(argument: str) -> str:
    """Check a type name or alias. Only the Kroki server knows which types exist."""
    name = directives.unchanged_required(argument).strip()
    if not re.fullmatch(r"[\w-]+", name, re.ASCII):
        message = f"{name!r} is not a diagram type name"
        raise ValueError(message)
    return name.lower()


def format_spec(argument: str) -> OutputFormat:
    """Validate a Kroki output format option or argument."""
    return OutputFormat(directives.choice(argument, formats))


class KrokiError(SphinxError):
    """Raised when Kroki fails to render or persist a diagram."""

    category = "Kroki error"


@dataclass(frozen=True)
class Diagram:
    """Everything Kroki needs to know to render a diagram."""

    type: str
    source: str
    format: OutputFormat
    options: dict[str, object] = field(default_factory=dict)

    def payload(self) -> dict[str, object]:
        """Return the JSON body of a Kroki render request."""
        return {
            "diagram_source": self.source,
            "diagram_type": self.type,
            "diagram_options": self.options,
            "output_format": self.format,
        }

    def filename(self, kroki_url: str) -> str:
        """Return a file name unique to this diagram and Kroki server."""
        hashkey = (kroki_url + json.dumps(self.payload(), sort_keys=True)).encode()
        digest = sha1(hashkey, usedforsecurity=False).hexdigest()
        return f"kroki-{digest}.{self.format}"


class Kroki(SphinxDirective):
    """Directive to insert arbitrary kroki markup.

    The arguments are a filename and a format or, if the diagram is given as
    content or by the filename option, a type and a format.

    Subclasses with a fixed type accept neither a type argument nor a type option.
    """

    fixed_type: ClassVar[str | None] = None

    has_content = True
    required_arguments = 0
    optional_arguments = 2
    final_argument_whitespace = False
    option_spec: ClassVar = {
        "align": align_spec,
        "caption": directives.unchanged,
        "class": directives.class_option,
        "filename": directives.unchanged,
        "format": format_spec,
        "name": directives.unchanged,
        "options": directives.unchanged,
        "type": type_spec,
    }

    def run(self) -> list[Node]:
        """Render the diagram and return it as an image or figure."""
        content = "\n".join(self.content)
        first, second, *_ = [*self.arguments, None, None]
        if content or "filename" in self.options:
            filename = self.options.get("filename")
            type_argument, format_argument = self._split_arguments(first, second)
        else:
            filename, type_argument, format_argument = first, None, second

        diagram_type = self.fixed_type or self._resolve_option(
            "type", type_argument, type_spec
        )
        output_format = self._resolve_option("format", format_argument, format_spec)
        source = self._resolve_source(content, filename)
        if not source.strip():
            raise self.warning(
                __(
                    "Ignoring kroki directive without content. It is necessary "
                    "to specify filename argument/option or content"
                )
            )
        diagram = Diagram(
            type=self._resolve_diagram_type(diagram_type, filename),
            source=source,
            format=output_format or self._default_output_format(),
            options=self._load_diagram_options(),
        )

        # Sphinx copies images from here into the output of any builder.
        directory = Path(self.env.doctreedir, "kroki")
        try:
            path = render_kroki(diagram, self.config.kroki_url, directory)
        except KrokiError as exc:
            # Otherwise an incremental build would silently omit the diagram.
            self.env.note_reread()
            message = f"kroki {diagram.type} diagram ({diagram.format}): {exc}"
            raise self.warning(message) from exc
        return [self._create_node(diagram, path)]

    def _split_arguments(
        self, first: str | None, second: str | None
    ) -> tuple[str | None, str | None]:
        """Return the type and format arguments, if there is no filename argument."""
        if self.fixed_type is None:
            return first, second
        if second is not None:
            raise self.warning(
                __("The %s directive only takes a format argument here, not %r")
                % (self.name, " ".join(self.arguments))
            )
        return None, first

    def _resolve_option(
        self, name: str, argument: str | None, convert: Callable[[str], T]
    ) -> T | None:
        """Return the value of an option that can also be given as an argument."""
        if argument is None:
            return self.options.get(name)
        if name in self.options:
            raise self.warning(
                __("Kroki directive cannot have both %s option and a %s argument")
                % (name, name)
            )
        try:
            return convert(argument)
        except ValueError as exc:
            raise self.warning(
                __("Invalid %s argument in kroki directive: %s") % (name, exc)
            ) from exc

    def _resolve_source(self, source: str, filename: str | None) -> str:
        if source.strip() and filename is not None:
            raise self.warning(
                __("Kroki directive cannot have both content and a filename")
            )

        if filename is None:
            return source

        argument = search_image_for_language(filename, self.env)
        rel_filename, resolved_filename = self.env.relfn2path(argument)
        self.env.note_dependency(rel_filename)
        try:
            return Path(resolved_filename).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise self.warning(
                __("External kroki file %r not found or reading it failed")
                % resolved_filename
            ) from exc

    def _resolve_diagram_type(
        self, diagram_type: str | None, filename: str | None
    ) -> str:
        """Return Kroki's name for the given type, or else for the file extension."""
        name = diagram_type
        if name is None and filename is not None:
            name = Path(filename).suffix.lstrip(".").lower()
        if not name:
            raise self.warning(__("Kroki directive has to define diagram type."))
        return {**type_aliases, **self.config.kroki_type_aliases}.get(name, name)

    def _default_output_format(self) -> OutputFormat:
        try:
            return OutputFormat(self.config.kroki_output_format)
        except ValueError as exc:
            raise self.warning(__("Invalid kroki_output_format: %s") % exc) from exc

    def _load_diagram_options(self) -> dict[str, object]:
        try:
            loaded = yaml.safe_load(self.options.get("options", ""))
        except yaml.YAMLError as exc:
            raise self.warning(
                __("Kroki directive options are not valid YAML: %s") % exc
            ) from exc
        if loaded is None:
            return {}
        if not isinstance(loaded, dict):
            raise self.warning(__("Kroki directive options must be a YAML mapping"))
        return loaded

    def _create_node(self, diagram: Diagram, path: Path) -> Node:
        document_dir = Path(self.env.doc2path(self.env.docname)).parent
        classes = ["kroki", f"kroki-{diagram.type}"]
        image = nodes.image(
            uri=relpath(path, document_dir),
            alt=diagram.source,
            classes=classes + self.options.get("class", []),
        )
        set_source_info(self, image)
        node: Element = image
        if "caption" in self.options:
            caption: str = self.options["caption"]
            inodes, messages = self.parse_inline(caption)
            caption_node = nodes.caption(caption, "", *inodes, *messages)
            set_source_info(self, caption_node)
            node = nodes.figure("", image, caption_node, classes=classes)
        if "align" in self.options:
            node["align"] = self.options["align"]
        self.add_name(node)
        return node


def init_config(app: Sphinx, config: Config) -> None:
    """Check the configured aliases and register the configured directives."""
    aliases, names = config.kroki_type_aliases, config.kroki_directives
    if not isinstance(aliases, dict):
        raise ConfigError(__("kroki_type_aliases must be a dictionary"))
    if not isinstance(names, set | frozenset):
        raise ConfigError(__("kroki_directives must be a set of diagram types"))

    config.kroki_type_aliases = {
        _config_type("kroki_type_aliases", alias): _config_type(
            "kroki_type_aliases", diagram_type
        )
        for alias, diagram_type in aliases.items()
    }
    for alias, diagram_type in config.kroki_type_aliases.items():
        if type_aliases.get(alias) == diagram_type:
            logger.warning(
                __("kroki_type_aliases: %r is already an alias for %r by default"),
                alias,
                diagram_type,
                type="kroki",
                subtype="redundant_alias",
            )
    for name in {_config_type("kroki_directives", name) for name in names}:
        app.add_directive(name, _fixed_type_directive(name))


def _config_type(setting: str, value: object) -> str:
    if not isinstance(value, str):
        raise ConfigError(__("Invalid %s: %r is not a string") % (setting, value))
    try:
        return type_spec(value)
    except ValueError as exc:
        raise ConfigError(__("Invalid %s: %s") % (setting, exc)) from exc


def _fixed_type_directive(diagram_type: str) -> type[Kroki]:
    class FixedTypeKroki(Kroki):
        fixed_type = diagram_type
        option_spec: ClassVar = {
            name: convert
            for name, convert in Kroki.option_spec.items()
            if name != "type"
        }

    return FixedTypeKroki


def render_kroki(diagram: Diagram, kroki_url: str, directory: Path) -> Path:
    """Render a Kroki diagram into a directory, unless it is already there."""
    outfn = directory / diagram.filename(kroki_url)

    if outfn.is_file():
        return outfn

    try:
        response = requests.post(kroki_url, json=diagram.payload(), timeout=30)
        if not response.ok:
            reason = (
                shorten(response.content.decode(errors="replace"), 1000)
                or response.reason
            )
            message = f"HTTP {response.status_code}: {reason}"
            raise KrokiError(__("kroki did not produce a diagram: %s") % message)
        directory.mkdir(parents=True, exist_ok=True)
        outfn.write_bytes(response.content)
    except requests.exceptions.RequestException as e:
        raise KrokiError(__("kroki did not produce a diagram: %s") % e) from e
    except OSError as e:
        raise KrokiError(__("Unable to write diagram to file %r") % outfn) from e
    return outfn
