import base64
from collections.abc import Mapping
from io import BytesIO
from pathlib import Path

import docutils
import pytest
import requests
import sphinx
from _pytest.config import Config

from sphinx_kroki import kroki as kroki_module

pytest_plugins = "sphinx.testing.fixtures"

# Exclude 'fixtures' dirs for pytest test collector
collect_ignore = ["fixtures"]

_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9WHZ"
    "xQAAAABJRU5ErkJggg=="
)


def _rendered_diagram(payload: Mapping[str, object]) -> bytes:
    if payload["output_format"] == "png":
        return _PNG_BYTES

    return (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        f"<title>{payload['diagram_type']}</title>"
        "</svg>"
    ).encode()


@pytest.fixture(scope="session")
def rootdir() -> Path:
    return Path(__file__).parent.resolve() / "fixtures"


@pytest.fixture(autouse=True)
def mock_kroki_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_post(
        _url: str, *, json: Mapping[str, object], **_kwargs: object
    ) -> requests.Response:
        response = requests.Response()
        response.status_code = 200
        response.raw = BytesIO(_rendered_diagram(json))
        return response

    monkeypatch.setattr(kroki_module.requests, "post", fake_post)


def pytest_report_header(config: Config) -> str:
    header = (
        f"libraries: Sphinx-{sphinx.__display_version__}, "
        f"docutils-{docutils.__version__}"
    )
    tmp_path_factory = getattr(config, "_tmp_path_factory", None)
    if tmp_path_factory is not None:
        header += f"\nbase tempdir: {tmp_path_factory.getbasetemp()}"

    return header
