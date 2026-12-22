"""Kroki directive and rendering helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import StrEnum
from hashlib import sha1
from pathlib import Path
from tempfile import NamedTemporaryFile
from textwrap import shorten
from typing import TYPE_CHECKING, ClassVar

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
    from sphinx.builders import Builder


class OutputFormat(StrEnum):
    """Image and text formats a diagram can be rendered to."""

    PNG = "png"
    SVG = "svg"
    JPEG = "jpeg"
    BASE64 = "base64"
    TXT = "txt"
    UTXT = "utxt"


formats = tuple(output_format.value for output_format in OutputFormat)

types = {
    "actdiag": "actdiag",
    "blockdiag": "blockdiag",
    "bpmn": "bpmn",
    "bytefield": "bytefield",
    "c4plantuml": "c4plantuml",
    "d2": "d2",
    "dot": "graphviz",
    "ditaa": "ditaa",
    "er": "erd",
    "erd": "erd",
    "excalidraw": "excalidraw",
    "graphviz": "graphviz",
    "mermaid": "mermaid",
    "nomnoml": "nomnoml",
    "nwdiag": "nwdiag",
    "packetdiag": "packetdiag",
    "pikchr": "pikchr",
    "plantuml": "plantuml",
    "rackdiag": "rackdiag",
    "structurizr": "structurizr",
    "seqdiag": "seqdiag",
    "svgbob": "svgbob",
    "umlet": "umlet",
    "vega": "vega",
    "vegalite": "vegalite",
    "wavedrom": "wavedrom",
}

extension_type_map = {
    "bob": "svgbob",
    "c4": "c4plantuml",
    "c4puml": "c4plantuml",
    "dot": "graphviz",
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


def type_spec(argument: str) -> str:
    """Validate a Kroki diagram type option or argument."""
    return directives.choice(argument, tuple(types.keys()))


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
    """Directive to insert arbitrary kroki markup."""

    has_content = True
    required_arguments = 0
    optional_arguments = 3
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
        source = "\n".join(self.content)
        filename, diagram_type, output_format = self._parse_arguments()

        filename = self._resolve_filename(filename)
        source = self._resolve_source(source, filename)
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
            format=self._resolve_output_format(output_format),
            options=self._load_diagram_options(),
        )

        classes = ["kroki", f"kroki-{diagram.type}"]
        return self._wrap_node(self._create_node(diagram, classes), classes)

    def _parse_arguments(self) -> tuple[str | None, str | None, OutputFormat | None]:
        filename: str | None = None
        diagram_type: str | None = None
        output_format: OutputFormat | None = None

        for argument in self.arguments:
            if argument in types:
                diagram_type = types[argument]
            elif argument in formats:
                output_format = OutputFormat(argument)
            else:
                filename = argument

        return filename, diagram_type, output_format

    def _check_option_argument_conflict(
        self, name: str, argument: object | None
    ) -> None:
        if name in self.options and argument is not None:
            raise self.warning(
                __("Kroki directive cannot have both %s option and a %s argument")
                % (name, name)
            )

    def _resolve_filename(self, filename: str | None) -> str | None:
        self._check_option_argument_conflict("filename", filename)
        option: str | None = self.options.get("filename")
        return filename if option is None else option

    def _resolve_source(self, source: str, filename: str | None) -> str:
        if source.strip() and filename is not None:
            raise self.warning(
                __("Kroki directive cannot have both content and a filename argument")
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
        self._check_option_argument_conflict("type", diagram_type)
        if "type" in self.options:
            return types[self.options["type"]]
        if diagram_type is not None:
            return diagram_type
        if filename is not None:
            suffix = Path(filename).suffix.lstrip(".")
            resolved = extension_type_map.get(suffix, types.get(suffix))
            if resolved is not None:
                return resolved
        raise self.warning(__("Kroki directive has to define diagram type."))

    def _resolve_output_format(
        self, output_format: OutputFormat | None
    ) -> OutputFormat:
        self._check_option_argument_conflict("format", output_format)
        option: OutputFormat | None = self.options.get("format")
        if option is not None:
            return option
        if output_format is not None:
            return output_format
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


def render_kroki(builder: Builder, diagram: Diagram) -> Path:
    """Render a Kroki diagram and cache it under the Sphinx output directory."""
    kroki_url: str = builder.config.kroki_url
    outfn = Path(builder.outdir, builder.imagedir, diagram.filename(kroki_url))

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
