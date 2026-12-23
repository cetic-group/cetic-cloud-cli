"""cetic bucket cors : règles CORS d'un bucket (#1806).

Les règles sont gérées par la plateforme : `show` lit, `set` remplace
l'ensemble des règles, `delete` les retire, `test` simule une requête de
navigateur contre les règles enregistrées. Chaque écriture porte la révision lue
juste avant, pour ne jamais écraser une modification faite ailleurs
(console, Terraform, autre poste).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list
from cetic.i18n import tr

cors_app = typer.Typer(help=tr("CORS rules of a bucket"))

METHODES = ("GET", "PUT", "POST", "DELETE", "HEAD")

# Préréglages : de simples modèles de règle (le moins de privilèges d'abord).
PRESETS: dict[str, dict[str, Any]] = {
    "upload": {"allowed_methods": ["PUT", "POST"], "allowed_headers": ["Content-Type"],
               "expose_headers": ["ETag"], "max_age_seconds": 3600},
    "read": {"allowed_methods": ["GET", "HEAD"], "allowed_headers": [],
             "expose_headers": [], "max_age_seconds": 3600},
    "media": {"allowed_methods": ["GET", "HEAD"], "allowed_headers": ["Range"],
              "expose_headers": ["Content-Range", "Accept-Ranges"], "max_age_seconds": 3600},
    "tool": {"allowed_methods": list(METHODES), "allowed_headers": ["*"],
             "expose_headers": ["ETag"], "max_age_seconds": 3600},
}


def _fail(e: client.APIError) -> None:
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
    raise typer.Exit(1)


def _split(values: list[str] | None) -> list[str]:
    """Accepte `--x a --x b` comme `--x a,b`."""
    out: list[str] = []
    for v in values or []:
        out.extend(p.strip() for p in v.split(",") if p.strip())
    return out


def _lire_fichier(path: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        rprint("[red]" + tr("Unreadable file ({path}): {error}").format(path=path, error=e) + "[/red]")
        raise typer.Exit(1)
    rules = data.get("rules") if isinstance(data, dict) else data
    if not isinstance(rules, list) or not all(isinstance(r, dict) for r in rules):
        rprint("[red]" + tr('The file must contain a list of rules (or {"rules": [...]}).') + "[/red]")
        raise typer.Exit(1)
    return rules


def _regle(preset: str | None, origins: list[str], methods: list[str], headers: list[str],
           expose: list[str], max_age: int | None) -> dict[str, Any]:
    if not origins:
        rprint("[red]" + tr("Specify at least one origin (--origin) or a file (--file).") + "[/red]")
        raise typer.Exit(1)
    if preset is not None and preset not in PRESETS:
        rprint("[red]" + tr("Unknown preset '{preset}' (choices: {choices}).").format(
            preset=preset, choices=", ".join(PRESETS)) + "[/red]")
        raise typer.Exit(1)
    base = dict(PRESETS[preset]) if preset else {
        "allowed_methods": ["GET"], "allowed_headers": [], "expose_headers": [], "max_age_seconds": 3600,
    }
    if methods:
        bad = [m for m in (x.upper() for x in methods) if m not in METHODES]
        if bad:
            rprint("[red]" + tr("Unsupported method(s): {methods} (choices: {choices}).").format(
                methods=", ".join(bad), choices=", ".join(METHODES)) + "[/red]")
            raise typer.Exit(1)
        base["allowed_methods"] = [m.upper() for m in methods]
    if headers:
        base["allowed_headers"] = headers
    if expose:
        base["expose_headers"] = expose
    if max_age is not None:
        base["max_age_seconds"] = max_age
    base["allowed_origins"] = origins
    return base


def _afficher(cfg: dict[str, Any]) -> None:
    rows = [
        {
            "n": i,
            "origins": ", ".join(r.get("allowed_origins", [])),
            "methods": ", ".join(r.get("allowed_methods", [])),
            "headers": ", ".join(r.get("allowed_headers", [])) or "-",
            "max_age": r.get("max_age_seconds"),
        }
        for i, r in enumerate(cfg.get("rules", []), start=1)
    ]
    render_list(rows, title=tr("CORS rules ({count}), status: {status}").format(
                    count=len(rows), status=cfg.get("status", "none")),
                columns=[("n", "#"), ("origins", tr("Origins")), ("methods", tr("Methods")),
                         ("headers", tr("Headers")), ("max_age", tr("Max age (s)"))])
    if cfg.get("error_message"):
        rprint(f"[yellow]⚠ {cfg['error_message']}[/yellow]")
    if cfg.get("status") == "unmanaged":
        rprint("[dim]" + tr("Configuration set outside the platform: a first `set` takes it over.")
               + "[/dim]")


@cors_app.command("show", help=tr("Show the CORS rules of the bucket."))
def show(bucket_id: str = typer.Argument(..., help=tr("Bucket UUID"))) -> None:
    try:
        cfg = client.get(f"/v1/buckets/{bucket_id}/cors")
    except client.APIError as e:
        _fail(e)
    _afficher(cfg)


@cors_app.command("set", help=tr("Replace the CORS rules (or add a rule with --add)."))
def set_(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    file: Path | None = typer.Option(None, "--file", "-f",
                                     help=tr("JSON file of rules (replaces everything)")),
    origin: list[str] | None = typer.Option(None, "--origin", "-o",
                                            help=tr("Allowed origin (repeatable)")),
    preset: str | None = typer.Option(None, "--preset", "-p", help="upload | read | media | tool"),
    method: list[str] | None = typer.Option(None, "--method", "-m",
                                            help=tr("Method (repeatable)")),
    header: list[str] | None = typer.Option(None, "--header",
                                            help=tr("Allowed request header (repeatable)")),
    expose_header: list[str] | None = typer.Option(None, "--expose-header",
                                                   help=tr("Exposed header (repeatable)")),
    max_age: int | None = typer.Option(None, "--max-age", help=tr("Cache duration (seconds)")),
    add: bool = typer.Option(False, "--add",
                             help=tr("Add the rule to the existing rules instead of replacing them")),
    force: bool = typer.Option(False, "--force", help=tr("Write without checking the revision")),
) -> None:
    try:
        courant = client.get(f"/v1/buckets/{bucket_id}/cors")
    except client.APIError as e:
        _fail(e)
    if file is not None:
        if origin or preset or method or header or expose_header or max_age is not None:
            rprint("[red]" + tr("--file cannot be combined with the rule options.") + "[/red]")
            raise typer.Exit(1)
        rules = _lire_fichier(file)
    else:
        rule = _regle(preset, _split(origin), _split(method), _split(header),
                      _split(expose_header), max_age)
        rules = (courant.get("rules", []) if add else []) + [rule]
    body: dict[str, Any] = {"rules": rules}
    if not force:
        body["expected_revision"] = courant.get("revision")
    try:
        cfg = client.put(f"/v1/buckets/{bucket_id}/cors", json=body)
    except client.APIError as e:
        if e.status_code == 409:
            rprint(f"[red]{e.detail}[/red]")
            rprint("[dim]" + tr("Run the command again after reading the rules (`cors show`), "
                               "or use --force.") + "[/dim]")
            raise typer.Exit(1)
        _fail(e)
    rprint("[green]✓[/green] " + tr("CORS rules saved."))
    _afficher(cfg)


@cors_app.command("delete", help=tr("Delete all the CORS rules of the bucket."))
def delete(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    yes: bool = typer.Option(False, "--yes", "-y"),
    force: bool = typer.Option(False, "--force", help=tr("Delete without checking the revision")),
) -> None:
    if not yes and not typer.confirm(
            tr("Delete the CORS rules of bucket {id}?").format(id=bucket_id)):
        raise typer.Abort()
    path = f"/v1/buckets/{bucket_id}/cors"
    try:
        if not force:
            rev = client.get(path).get("revision")
            if rev:
                path += f"?expected_revision={rev}"
        client.delete(path)
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("CORS rules deleted."))


@cors_app.command("test", help=tr("Simulate a browser request against the stored rules."))
def test(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    origin: str = typer.Option(..., "--origin", "-o", help=tr("Origin of the page")),
    method: str = typer.Option("GET", "--method", "-m"),
    header: list[str] | None = typer.Option(None, "--header",
                                            help=tr("Request header (repeatable)")),
) -> None:
    try:
        r = client.post(f"/v1/buckets/{bucket_id}/cors/test",
                        json={"origin": origin, "method": method.upper(), "headers": _split(header)})
    except client.APIError as e:
        _fail(e)
    if r.get("allowed"):
        rprint("[green]✓ " + tr("Allowed") + "[/green] " + tr("by rule {n}.").format(
            n=r["rule_index"] + 1))
    else:
        cause = {"origin": tr("origin"), "method": tr("method"),
                 "header": tr("header")}.get(r.get("reason"), "?")
        extra = f" ({r['header']})" if r.get("header") else ""
        rprint("[red]✗ " + tr("Denied") + "[/red] " + tr("(cause: {cause}).").format(
            cause=f"{cause}{extra}"))
    if r.get("ignored_headers"):
        rprint("[dim]" + tr("Headers set by the browser, not judged: {headers}").format(
            headers=", ".join(r["ignored_headers"])) + "[/dim]")
    if not r.get("allowed"):
        raise typer.Exit(1)
