"""Message translation for the CLI.

English is the source language: every message shown to the user is written
in English in the code and wrapped in ``tr()``. The French catalog lives in
``cetic/locale/fr/`` (one module per source module, each exposing a
``MESSAGES`` dict mapping the English text to its French translation).

Language selection, first match wins:
  1. ``CCP_LANG`` environment variable (``en`` or ``fr``)
  2. ``lang`` key of ``~/.ccp/config`` (``cetic config set lang fr``)
  3. English

Help texts are evaluated when the command modules are imported, so the
language is resolved once per process. Messages coming from the API are
relayed as they are, and ``--output json`` / ``yaml`` are never translated.
"""
from __future__ import annotations

import functools
import os

SOURCE_LANG = "en"  # langue des msgids
DEFAULT_LANG = "en"
SUPPORTED_LANGS = ("en", "fr")


def _normalize(value: str | None) -> str | None:
    if not value:
        return None
    code = value.strip().lower().replace("-", "_").split("_", 1)[0].split(".", 1)[0]
    return code if code in SUPPORTED_LANGS else None


@functools.cache
def language() -> str:
    """Active language code (``en`` or ``fr``)."""
    env = _normalize(os.environ.get("CCP_LANG"))
    if env:
        return env
    try:
        from cetic import config

        stored = _normalize(config._load_file().get("lang"))
    except Exception:
        stored = None
    return stored or DEFAULT_LANG


@functools.cache
def _catalog(lang: str) -> dict[str, str]:
    if lang == "fr":
        try:
            from cetic.locale.fr import MESSAGES
        except Exception:
            # Catalogue absent ou cassé (paquet incomplet) : l'anglais, sans planter.
            return {}
        return MESSAGES
    return {}


def tr(message: str) -> str:
    """Translate an English message into the active language.

    The argument must be a plain string literal (no f-string): placeholders
    use ``str.format`` names, e.g. ``tr("Cluster {name} deleted.").format(name=n)``.
    A message missing from the catalog is shown in English."""
    lang = language()
    if lang == SOURCE_LANG:
        return message
    return _catalog(lang).get(message, message)


def reset() -> None:
    """Forget the resolved language (tests, `cetic config set lang`)."""
    language.cache_clear()
