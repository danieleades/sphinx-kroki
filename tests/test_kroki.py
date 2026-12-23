"""Test the kroki extension."""

import re
from collections.abc import Callable
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import pytest
import requests
import sphinx
from sphinx.application import Sphinx
from sphinx.cmd.build import build_main
from sphinx.errors import ConfigError
from sphinx.testing.util import SphinxTestApp

from sphinx_kroki import kroki as kroki_module
from sphinx_kroki.kroki import Diagram, OutputFormat


def get_content(app: Sphinx) -> str:
    app.builder.build_all()

    index = app.outdir / "index.html"
    return index.read_text()


@pytest.mark.sphinx("html", testroot="kroki", confoverrides={"master_doc": "index"})
def test_kroki_html(app: SphinxTestApp) -> None:
    content = get_content(app)
    assert app.warning.getvalue() == ""
    html = (
        r'figure[^>]*?(?:kroki kroki-plantuml align-default)?" .*?>\s*'
        r'<img alt="bar -&gt; baz" class="kroki kroki-plantuml" .+?/>.*?'
        r'<span class="caption-text">caption of diagram</span>.*?</p>'
    )
    assert re.search(html, content, re.DOTALL)

    html = (
        r'<p>Hello <img alt="bar -&gt; baz" '
        r'class="kroki kroki-plantuml" .*?/> kroki world</p>'
    )
    assert re.search(html, content, re.DOTALL)

    html = r'<img .+?class="kroki kroki-mermaid graph" .+?/>'
    assert re.search(html, content, re.DOTALL)

    html = r'<img .+?class="kroki kroki-graphviz" .*?/>'
    assert re.search(html, content, re.DOTALL)

    html = (
        r'figure[^>]*?kroki kroki-plantuml align-center" .*?>\s*?'
        r'<img alt="foo -&gt; bar ".*?/>.*?'
        r'<span class="caption-text">on <em>center</em></span>'
    )
    assert re.search(html, content, re.DOTALL)

    if sphinx.version_info >= (9, 0):
        html = r'<img.*?class="align-right kroki kroki-ditaa".*?/>'
    else:
        html = r'<img.*?class="kroki kroki-ditaa align-right".*?/>'
    assert re.search(html, content, re.DOTALL)


# Sphinx does not let gettext share a doctree directory with other builders
@pytest.mark.sphinx("gettext", testroot="kroki", srcdir="kroki-gettext")
def test_gettext(app: SphinxTestApp) -> None:
    app.builder.build_all()

    catalog = (app.outdir / "index.pot").read_text()
    # A captioned diagram, and one in a substitution
    assert re.search(r'index\.rst:4\n.*index\.rst:10\nmsgid "bar -> baz"', catalog)
    assert not list(app.outdir.glob("kroki-*"))


def test_parallel_read(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    (source_dir / "conf.py").write_text('extensions = ["sphinx_kroki"]\n')
    # Sphinx only reads in parallel when there are more than five documents
    names = ["index", *(f"page{number}" for number in range(9))]
    for name in names:
        (source_dir / f"{name}.rst").write_text(
            f":orphan:\n\n{name}\n=========\n\n.. kroki:: plantuml\n\n   a -> {name}\n"
        )

    out_dir = tmp_path / "build"
    assert build_main(["-W", "-j", "2", str(source_dir), str(out_dir)]) == 0

    assert len(list((out_dir / "_images").glob("kroki-*.svg"))) == len(names)
    for name in names:
        assert "<img" in (out_dir / f"{name}.html").read_text()


@pytest.mark.sphinx("html", testroot="kroki-types")
def test_diagram_types_are_passed_to_the_server(app: SphinxTestApp) -> None:
    content = get_content(app)

    assert app.warning.getvalue() == ""
    assert re.findall(r'<img [^>]*class="kroki kroki-([^"]+)"', content) == [
        "brand-new",
        "brand_new2",
        "plantuml",
        "erd",
        "dbml",
        "diagramsnet",
        "d2",
        "mermaid",
    ]


@pytest.mark.sphinx("html", testroot="kroki-directives")
def test_directives_and_aliases(app: SphinxTestApp) -> None:
    content = get_content(app)
    warnings = app.warning.getvalue()

    images = re.findall(
        r'<img [^>]*class="kroki kroki-([^"]+)"[^>]*src="[^"]+\.(\w+)"', content
    )
    assert images == [
        ("plantuml", "svg"),
        ("plantuml", "png"),
        ("plantuml", "svg"),
        ("plantuml", "png"),
        ("plantuml", "png"),
        ("graphviz", "svg"),
        ("d2", "svg"),
        ("mermaid", "svg"),
        ("mermaid", "svg"),
        ("custom-er", "svg"),
    ]

    expected = (
        'index.rst:42: ERROR: Error in "uml" directive:\nunknown option: "type"',
        "The uml directive only takes a format argument here, not 'plantuml png'",
    )
    for message in expected:
        assert message in warnings
    assert len(re.findall("WARNING|ERROR", warnings)) == len(expected)


@pytest.mark.parametrize(
    ("setting", "message"),
    [
        ("kroki_directives = 'uml'", "kroki_directives must be a set"),
        ("kroki_directives = {'a/b'}", "Invalid kroki_directives: 'a/b' is not a"),
        ("kroki_directives = {None}", "Invalid kroki_directives: None is not a string"),
        ("kroki_type_aliases = {'a'}", "kroki_type_aliases must be a dictionary"),
        ("kroki_type_aliases = {'a': 'b/c'}", "Invalid kroki_type_aliases: 'b/c'"),
        ("kroki_type_aliases = {'A': 'b', 'a': 'c'}", "'a' is defined more than once"),
        ("kroki_type_aliases = {'b/c': 'a'}", "Invalid kroki_type_aliases: 'b/c'"),
    ],
)
def test_invalid_config(
    make_app: Callable[..., SphinxTestApp],
    tmp_path: Path,
    setting: str,
    message: str,
) -> None:
    (tmp_path / "conf.py").write_text(f'extensions = ["sphinx_kroki"]\n{setting}\n')
    with pytest.raises(ConfigError, match=message):
        make_app(srcdir=tmp_path)


@pytest.mark.sphinx(
    "html",
    testroot="kroki",
    confoverrides={"kroki_type_aliases": {"PUML": "plantuml", "er": "custom-er"}},
)
def test_redundant_alias_warns(app: SphinxTestApp) -> None:
    warnings = app.warning.getvalue()

    assert "'puml' is already an alias for 'plantuml' by default" in warnings
    # Overriding a default alias is not redundant
    assert warnings.count("WARNING") == 1


@pytest.mark.sphinx(
    "html", testroot="kroki", confoverrides={"kroki_directives": {"kroki"}}
)
def test_directive_name_conflict_warns(app: SphinxTestApp) -> None:
    assert "directive 'kroki' is already registered" in app.warning.getvalue()


@pytest.mark.sphinx(
    "html", testroot="kroki-warnings", confoverrides={"master_doc": "index"}
)
def test_kroki_invalid_directives_warn_and_suppress_output(app: SphinxTestApp) -> None:
    content = get_content(app)
    warnings = app.warning.getvalue()

    expected = (
        "Kroki directive cannot have both content and a filename",
        "Kroki directive cannot have both type option and a type argument",
        "Kroki directive cannot have both format option and a format argument",
        "Invalid type argument in kroki directive: 'diagram.puml' is not a diagram",
        "Kroki directive has to define diagram type.",
        "Ignoring kroki directive without content",
        "Kroki directive options must be a YAML mapping",
        "missing.puml' not found or reading it failed",
        "Kroki directive options are not valid YAML",
        "latin1.puml' not found or reading it failed",
        "maximum 2 argument(s) allowed, 3 supplied",
        "'not/a/type' is not a diagram type name",
        'Invalid format argument in kroki directive: "diagram.puml" unknown',
    )
    for message in expected:
        assert message in warnings
    assert len(re.findall("WARNING|ERROR", warnings)) == len(expected)
    assert "index.rst:4: " in warnings
    assert "<img" not in content


@pytest.mark.sphinx(
    "html", testroot="kroki", confoverrides={"kroki_output_format": "bmp"}
)
def test_invalid_default_output_format_warns(app: SphinxTestApp) -> None:
    content = get_content(app)
    warnings = app.warning.getvalue()

    assert "The config value `kroki_output_format` has to be a one of" in warnings
    assert "index.rst:4: " in warnings
    assert "Invalid kroki_output_format: 'bmp'" in warnings
    # Diagrams with an explicit format do not depend on the default.
    assert re.search(r'<img .+?class="kroki kroki-mermaid graph"', content, re.DOTALL)
    assert "kroki-d2" not in content


@pytest.mark.sphinx(
    "latex", testroot="kroki", confoverrides={"kroki_output_format": "pdf"}
)
def test_pdf_default_output_format(app: SphinxTestApp) -> None:
    app.builder.build_all()

    assert app.warning.getvalue() == ""
    tex = "".join(path.read_text() for path in app.outdir.glob("*.tex"))
    assert re.search(r"\\sphinxincludegraphics.*?\{kroki-\w+\}\.pdf\}", tex)
    assert list(app.outdir.glob("kroki-*.pdf"))


def _connection_refused(*_args: object, **_kwargs: object) -> requests.Response:
    message = "Connection refused"
    raise requests.exceptions.ConnectionError(message)


def _bad_request(*_args: object, **_kwargs: object) -> requests.Response:
    response = requests.Response()
    response.status_code = 400
    response.raw = BytesIO(b"Error 400: syntax error in line 1\n" + b"padding " * 1000)
    return response


@pytest.mark.sphinx("html", testroot="kroki-failures")
@pytest.mark.parametrize(
    ("post", "reason"),
    [
        (_connection_refused, "Connection refused"),
        (_bad_request, "HTTP 400: Error 400: syntax error in line 1 padding"),
    ],
)
def test_kroki_render_failure_warns_and_removes_diagram(
    app: SphinxTestApp,
    monkeypatch: pytest.MonkeyPatch,
    post: Callable[..., requests.Response],
    reason: str,
) -> None:
    max_warning_length = 1500
    monkeypatch.setattr(kroki_module.requests, "post", post)

    content = get_content(app)
    warnings = [line for line in app.warning.getvalue().splitlines() if reason in line]

    # Plain, captioned and inline diagrams, in document order.
    for warning, line in zip(warnings, (6, 10, 16), strict=True):
        assert f"index.rst:{line}: " in warning
        assert len(warning) < max_warning_length

    assert "<img" not in content
    assert "<figure" not in content
    # The next incremental build must retry the failed diagrams.
    assert app.env.reread_always == {"index"}


def test_diagram_filename_depends_on_everything_affecting_the_output() -> None:
    url = "https://kroki.io"
    diagram = Diagram("plantuml", "a -> b", OutputFormat.SVG, {"theme": "dark"})
    filenames = [
        diagram.filename(url),
        diagram.filename("http://localhost:8000"),
        replace(diagram, type="d2").filename(url),
        replace(diagram, source="b -> a").filename(url),
        replace(diagram, format=OutputFormat.PNG).filename(url),
        replace(diagram, options={"theme": "light"}).filename(url),
        replace(diagram, options={}).filename(url),
    ]

    assert len(set(filenames)) == len(filenames)
