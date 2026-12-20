"""Translations. Message ids are the English texts; ``core/locale/<lang>.py`` maps them to other languages.

``_()`` translates at call time, so widgets built after ``set_language()`` come out in that language.
Module-level tables use ``N_()`` (marks the text, returns it unchanged) and translate where they are shown.
The language is chosen at start-up (setting "system", "pl" or "en"); changing it applies after a restart."""
from __future__ import annotations

import importlib
import logging
import os
from collections.abc import Mapping

log = logging.getLogger(__name__)

LANGUAGES = ("system", "pl", "en")
_catalog: dict[str, str] = {}
_lang = "en"


def _(text: str) -> str:
    return _catalog.get(text, text)


def N_(text: str) -> str:
    return text


def current_language() -> str:
    return _lang


def system_language(env: Mapping[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = env.get(var, "")
        if value and value not in ("C", "POSIX"):
            first = value.split(":")[0].lower()
            return "pl" if first.startswith("pl") else "en"
    return "en"


def set_language(setting: str, env: Mapping[str, str] | None = None) -> str:
    """Activate 'pl' or 'en' ('system' follows the locale). Returns the language in use."""
    global _catalog, _lang
    lang = system_language(env) if setting not in ("pl", "en") else setting
    _lang = lang
    if lang == "en":
        _catalog = {}
        return lang
    try:
        _catalog = dict(importlib.import_module(f"core.locale.{lang}").CATALOG)
    except (ImportError, AttributeError):
        log.warning("No translation for %s, using English", lang)
        _catalog, _lang = {}, "en"
    return _lang
