"""Transform Kroki nodes into standard docutils image nodes."""

from __future__ import annotations

from os.path import relpath
from pathlib import Path
from typing import cast

from docutils.nodes import figure, image
from sphinx.locale import __
from sphinx.transforms import SphinxTransform

from .kroki import KrokiError, KrokiNode, render_kroki
from .util import logger


class KrokiToImageTransform(SphinxTransform):
    """Render Kroki nodes into image nodes during the read phase."""

    default_priority = 10

    def apply(self, **_kwargs: object) -> None:
        """Replace each Kroki node in the document with an image node."""
        source = str(Path(self.document["source"]).parent)
        # Sphinx copies images from here into the output of any builder.
        directory = Path(self.env.doctreedir, "kroki")
        for node in list(self.document.findall(KrokiNode)):
            output_format = cast("str", node["format"])
            try:
                out = render_kroki(
                    node, output_format, self.config.kroki_url, directory
                )
            except KrokiError as exc:
                logger.warning(
                    __("kroki %s diagram (%s): %s"),
                    node["type"],
                    output_format,
                    exc,
                    location=node,
                )
                self._remove(node)
                continue

            img = image()
            img.source, img.line = node.source, node.line
            img["kroki"] = node
            img["alt"] = node["source"]
            img["classes"] = list(node.get("classes", []))
            if "align" in node:
                img["align"] = node["align"]
            img["uri"] = relpath(out, source)

            node.replace_self(img)

    def _remove(self, node: KrokiNode) -> None:
        """Drop a failed diagram, along with the figure captioning it, if any."""
        failed = node.parent if isinstance(node.parent, figure) else node
        failed.parent.remove(failed)
        # Otherwise an incremental build would silently keep the diagram missing.
        self.env.note_reread()
