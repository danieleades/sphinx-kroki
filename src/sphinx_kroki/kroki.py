"""Kroki directive and rendering helpers."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import StrEnum
from hashlib import sha1
from pathlib import Path
from tempfile import NamedTemporaryFile
from textwrap import shorten
from typing import TYPE_CHECKING, ClassVar, TypeVar

import requests
import yaml
from docutils import nodes
from docutils.nodes import Element, General, Inline, Node
from docutils.parsers.rst import directives
from sphinx.errors import SphinxError
from sphinx.ext.graphviz import align_spec
from sphinx.locale import __
from sphinx.util.docutils import SphinxDirective
from sphinx.util.i18n import search_image_for_language
from sphinx.util.nodes import set_source_info

if TYPE_CHECKING:
    from collections.abc import Callable

T = TypeVar("T")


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
    "uxf": "umlet",
    "vg": "vega",
    "vgl": "vegalite",
    "vl": "vegalite",
    "wsd": "plantuml",
}


def resolve_type(name: str) -> str:
    """Return Kroki's name for a diagram type, alias or file extension."""
    name = name.lower()
    return type_aliases.get(name, name)


def type_spec(argument: str) -> str:
    """Convert a diagram type. Only the Kroki server knows which types exist."""
    name = directives.unchanged_required(argument).strip()
    if not re.fullmatch(r"[\w-]+", name, re.ASCII):
        message = f"{name!r} is not a diagram type name"
        raise ValueError(message)
    return resolve_type(name)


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


class KrokiNode(General, Inline, Element):
    """Docutils placeholder for a diagram that is yet to be rendered."""

    def __init__(
        self,
        rawsource: str = "",
        *children: Node,
        diagram: Diagram,
        **attributes: object,
    ) -> None:
        """Store the diagram as an attribute, so that docutils copies it."""
        super().__init__(rawsource, *children, diagram=diagram, **attributes)

    @property
    def diagram(self) -> Diagram:
        """The diagram to render."""
        diagram: Diagram = self["diagram"]
        return diagram


class Kroki(SphinxDirective):
    """Directive to insert arbitrary kroki markup.

    The arguments are a filename and a format or, if the diagram is given as
    content or by the filename option, a type and a format.
    """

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
        """Parse directive input into a placeholder Kroki node."""
        content = "\n".join(self.content)
        first, second, *_ = [*self.arguments, None, None]
        if content or "filename" in self.options:
            filename, type_argument = self.options.get("filename"), first
        else:
            filename, type_argument = first, None

        diagram_type = self._resolve_option("type", type_argument, type_spec)
        output_format = self._resolve_option("format", second, format_spec)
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

        classes = ["kroki", f"kroki-{diagram.type}"]
        return self._wrap_node(self._create_node(diagram, classes), classes)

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
        if diagram_type is not None:
            return diagram_type
        if filename is not None:
            suffix = Path(filename).suffix.lstrip(".")
            if suffix:
                return resolve_type(suffix)
        raise self.warning(__("Kroki directive has to define diagram type."))

    def _default_output_format(self) -> OutputFormat:
        try:
            return OutputFormat(self.config.kroki_output_format)
        except ValueError as exc:
            raise self.warning(__("Invalid kroki_output_format: %s") % exc) from exc

    def _load_diagram_options(self) -> dict[str, object]:
        if "options" not in self.options:
            return {}

        try:
            loaded = yaml.safe_load(self.options["options"])
        except yaml.YAMLError as exc:
            raise self.warning(
                __("Kroki directive options are not valid YAML: %s") % exc
            ) from exc
        if loaded is None:
            return {}
        if not isinstance(loaded, dict):
            raise self.warning(__("Kroki directive options must be a YAML mapping"))
        return loaded

    def _create_node(self, diagram: Diagram, classes: list[str]) -> KrokiNode:
        node = KrokiNode(diagram=diagram)
        set_source_info(self, node)
        node["classes"] = classes + self.options.get("class", [])
        if "align" in self.options:
            node["align"] = self.options["align"]

        return node

    def _wrap_node(self, node: KrokiNode, classes: list[str]) -> list[Node]:
        if "caption" not in self.options:
            self.add_name(node)
            return [node]

        caption: str = self.options["caption"]
        figure = nodes.figure("", node)
        if "align" in node:
            figure["align"] = node.attributes.pop("align")
        inodes, messages = self.parse_inline(caption)
        caption_node = nodes.caption(caption, "", *inodes)
        caption_node.extend(messages)
        set_source_info(self, caption_node)
        figure += caption_node
        figure["classes"] = list(classes)
        self.add_name(figure)
        return [figure]


def render_kroki(diagram: Diagram, kroki_url: str, directory: Path) -> Path:
    """Render a Kroki diagram into a directory, unless it is already there."""
    outfn = directory / diagram.filename(kroki_url)

    if outfn.is_file():
        return outfn

    try:
        outfn.parent.mkdir(parents=True, exist_ok=True)

        response = requests.post(
            kroki_url, json=diagram.payload(), stream=True, timeout=30
        )
        _raise_for_status(response)
        _write_rendered_diagram(outfn, response)
    except requests.exceptions.RequestException as e:
        raise KrokiError(__("kroki did not produce a diagram: %s") % e) from e
    except OSError as e:
        raise KrokiError(__("Unable to write diagram to file %r") % outfn) from e
    else:
        return outfn


def _raise_for_status(response: requests.Response) -> None:
    """Raise a KrokiError carrying Kroki's own explanation of an HTTP error."""
    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError as e:
        body = response.content.decode(errors="replace")
        raise KrokiError(
            __("kroki did not produce a diagram: HTTP %d: %s")
            % (response.status_code, shorten(body, 1000) or response.reason)
        ) from e


def _write_rendered_diagram(outfn: Path, response: requests.Response) -> None:
    temp_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="wb",
            dir=outfn.parent,
            prefix=f".{outfn.stem}-",
            suffix=outfn.suffix,
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            for chunk in response.iter_content(chunk_size=8192):
                temp_file.write(chunk)

        temp_path.replace(outfn)
    except (OSError, requests.exceptions.RequestException):
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise
