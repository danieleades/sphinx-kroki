"""Configuration of diagram type aliases and of directives for single types."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from sphinx.errors import ConfigError
from sphinx.locale import __
from sphinx.util import logging

from .kroki import Kroki, type_aliases, type_spec

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.config import Config

logger = logging.getLogger(__name__)


def init_config(app: Sphinx, config: Config) -> None:
    """Add the default aliases to the configured ones and register directives."""
    aliases = type_aliases | _load_aliases(config.kroki_type_aliases)
    config.kroki_type_aliases = aliases
    for name in _load_directive_names(config.kroki_directives):
        app.add_directive(name, _fixed_type_directive(aliases.get(name, name)))


def _load_aliases(value: object) -> dict[str, str]:
    setting = "kroki_type_aliases"
    if not isinstance(value, dict):
        raise ConfigError(__("%s must be a dictionary") % setting)

    aliases: dict[str, str] = {}
    for key, target in value.items():
        alias = _load_type(setting, key)
        diagram_type = _load_type(setting, target)
        if alias in aliases:
            message = __("Invalid %s: %r is defined more than once, ignoring case")
            raise ConfigError(message % (setting, alias))
        if type_aliases.get(alias) == diagram_type:
            logger.warning(
                __("%s: %r is already an alias for %r by default"),
                setting,
                alias,
                diagram_type,
                type="kroki",
                subtype="redundant_alias",
            )
        aliases[alias] = diagram_type
    return aliases


def _load_directive_names(value: object) -> set[str]:
    setting = "kroki_directives"
    if not isinstance(value, set | frozenset):
        raise ConfigError(__("%s must be a set of diagram types") % setting)
    return {_load_type(setting, name) for name in value}


def _load_type(setting: str, value: object) -> str:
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
