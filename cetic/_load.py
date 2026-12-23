"""Helpers de chargement / validation de fichiers (policy JSON, etc.).

Utilisé par `cetic iam roles create/update --policy-file FILE.json`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, NoReturn

import typer
from rich import print as rprint
from rich.markup import escape

from cetic._iam_arn import parse_arn
from cetic.i18n import tr


_SUPPORTED_EFFECTS = {"Allow", "Deny"}


def _fail(message: str, cause: BaseException | None = None) -> NoReturn:
    """Affiche l'erreur (rouge, balisage Rich échappé) et sort en 1."""
    rprint(f"[red]{escape(message)}[/red]")
    raise typer.Exit(1) from cause


def _load_policy_file(path: str) -> dict[str, Any]:
    """Lit un fichier JSON de policy et valide la structure minimale.

    Critères :
      - fichier existe et est lisible
      - JSON valide
      - dict avec `statements` (liste non vide)
      - chaque statement a `effect` (`Allow`/`Deny`), `actions` (liste
        non vide), `resources` (liste non vide)
      - chaque ARN dans `resources` parse (sauf `*` wildcard global)

    Retourne le dict prêt à être envoyé en POST. Lève `typer.Exit(1)`
    avec message UX en cas d'erreur de format.

    Note : `version` n'est pas obligatoire côté CLI — l'API la pose
    par défaut à `"2026-05-10"`. Si l'utilisateur la passe, elle est
    transmise telle quelle.
    """
    file = Path(path)
    if not file.is_file():
        _fail(tr("File not found: {path}").format(path=path))
    try:
        raw = file.read_text(encoding="utf-8")
    except OSError as e:
        _fail(tr("Cannot read {path}: {error}").format(path=path, error=e), e)
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as e:
        _fail(tr("Invalid JSON ({path}, line {line}): {error}").format(
            path=path, line=e.lineno, error=e.msg), e)

    if not isinstance(doc, dict):
        _fail(tr("The policy document must be a JSON object (got {type}).").format(
            type=type(doc).__name__))
    statements = doc.get("statements")
    if not isinstance(statements, list) or not statements:
        _fail(tr("Field `statements` missing or empty. Expected format: "
                 "{{ \"statements\": [ {{effect, actions, resources}}, ... ] }}").format())

    for i, stmt in enumerate(statements):
        if not isinstance(stmt, dict):
            _fail(tr("statements[{index}] must be a JSON object.").format(index=i))
        effect = stmt.get("effect")
        if effect not in _SUPPORTED_EFFECTS:
            _fail(tr("statements[{index}].effect must be `Allow` or `Deny` (got {value}).").format(
                index=i, value=repr(effect)))
        actions = stmt.get("actions")
        if not isinstance(actions, list) or not actions:
            _fail(tr("statements[{index}].actions must be a non-empty list "
                     "(e.g. [\"registry:Pull\", \"bucket:*\"]).").format(index=i))
        for a in actions:
            if not isinstance(a, str) or not a:
                _fail(tr("statements[{index}].actions must hold strings (got {value}).").format(
                    index=i, value=repr(a)))
        resources = stmt.get("resources")
        if not isinstance(resources, list) or not resources:
            _fail(tr("statements[{index}].resources must be a non-empty list "
                     "(e.g. [\"arn:ccp:bucket:*:UUID:*\"] or [\"*\"]).").format(index=i))
        for r in resources:
            if not isinstance(r, str) or not r:
                _fail(tr("statements[{index}].resources must hold strings (got {value}).").format(
                    index=i, value=repr(r)))
            if r == "*":
                continue
            try:
                parse_arn(r)
            except ValueError as e:
                _fail(tr("statements[{index}].resources: invalid ARN `{arn}`: {error}").format(
                    index=i, arn=r, error=e), e)

    return doc
