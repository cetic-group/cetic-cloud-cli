"""cetic service-account — Service Accounts CETIC Cloud (identités machine).

Token format : `ccp_sa_<43 urlsafe chars>`, distinct des API keys
(`ccp_live_*`). Le token complet est révélé UNE SEULE FOIS — à la
création et à la rotation. Stockage optionnel dans le trousseau système
via `--save-keyring`.

Sous-commandes :
    cetic service-account list
    cetic service-account get ID|NAME
    cetic service-account create --name NAME [--expires-at AAAA-MM-JJ | --expires-in-days N] [--save-keyring]
    cetic service-account rotate ID|NAME [--save-keyring]
    cetic service-account revoke ID|NAME [--yes]

"""
from __future__ import annotations

from typing import Any

import typer
from rich import print as rprint
from rich.console import Console

from cetic import client
from cetic._resolve import resolve_id
from cetic._secrets import (
    delete_sa_token,
    offer_save_sa_token,
    save_sa_token,
)
from cetic.commands._render import render_list, render_one
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr

_err = Console(stderr=True)


SA_PATH = "/v1/service-accounts"

app = typer.Typer(help=tr("CETIC Cloud service accounts (ccp_sa_ tokens)"))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_api_error(e: client.APIError) -> str:
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient rights (admin required).")
    if e.status_code == 404:
        return tr("Service account not found.")
    if e.status_code == 409:
        return tr("Conflict: {detail}").format(detail=e.detail)
    if e.status_code == 422:
        return tr("Invalid data: {detail}").format(detail=e.detail)
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return e.detail or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {detail}").format(detail=_format_api_error(e)) + "[/red]")
    return typer.Exit(1)


def _resolve_sa(id_or_name: str) -> str:
    return resolve_id(SA_PATH, id_or_name)


def _reveal_token(sa: dict[str, Any], save_keyring: bool) -> None:
    """Affiche le token UNE SEULE FOIS + propose stockage trousseau.

    Le token n'est jamais loggé hors de cette fonction.
    """
    token = sa.get("token")
    if not token:
        return
    rprint(
        "\n[bold yellow]" + tr("Token (copy it now, it will never be shown again):")
        + "[/bold yellow]"
    )
    rprint(f"[bold]{token}[/bold]")
    rprint(
        "[dim]" + tr("Visible prefix: {prefix}").format(prefix=sa.get("token_prefix", "-"))
        + "[/dim]"
    )
    if save_keyring:
        if save_sa_token(sa["id"], token):
            rprint("[green]✓[/green] " + tr("Token saved in the keyring."))
    else:
        offer_save_sa_token(sa["id"], token)


# ---------------------------------------------------------------------------
# Commandes
# ---------------------------------------------------------------------------


@app.command(name="list", help=tr("List the service accounts of the current organization."))
def list_sas() -> None:
    try:
        items = client.get(SA_PATH)
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": s["id"],
            "name": s["name"],
            "prefix": s.get("token_prefix", "-"),
            "created": (s.get("created_at") or "-")[:10],
            "last_used": (s.get("last_used_at") or "-")[:10],
            "expires": (s.get("expires_at") or "-")[:10],
            "rotated": (s.get("rotated_at") or "-")[:10],
        }
        for s in items
    ]
    render_list(
        rows,
        title=tr("Service accounts ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("prefix", tr("Prefix")),
            ("created", tr("Created")),
            ("last_used", tr("Last used")),
            ("expires", tr("Expires")),
            ("rotated", tr("Rotated")),
        ],
    )


@app.command(help=tr("Details of a service account (never the token: only the prefix is shown)."))
def get(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    sid = _resolve_sa(id_or_name)
    try:
        sa = client.get(f"{SA_PATH}/{sid}")
    except client.APIError as e:
        raise _bail(e) from e
    render_one(sa, title=tr("Service account {name}").format(name=sa.get("name", sid)))


def _jours_jusqua(date_iso: str) -> int:
    """Nombre de jours entre aujourd'hui (UTC) et `date_iso`, une DATE
    AAAA-MM-JJ : l'API ne prend que des jours entiers, une heure serait perdue
    ou ferait refuser une échéance du jour. Refus si la
    date n'est pas entre demain et 3650 jours (bornes de l'API)."""
    from datetime import UTC, date, datetime  # noqa: PLC0415

    try:
        cible = date.fromisoformat(date_iso)
    except ValueError:
        rprint("[red]" + tr("Invalid date: {date} (expected format YYYY-MM-DD, no time).").format(
            date=date_iso) + "[/red]")
        raise typer.Exit(1) from None
    jours = (cible - datetime.now(UTC).date()).days
    if not 1 <= jours <= 3650:
        rprint("[red]" + tr("The expiration date must be between tomorrow and 3650 days.") + "[/red]")
        raise typer.Exit(1)
    return jours


# `--save-keyring` : Keychain macOS, libsecret Linux, Credential Manager Windows.
@app.command(help=tr(
    "Create a service account. The full token is returned ONLY ONCE. Optionally, "
    "`--save-keyring` stores the token in the system keyring (macOS Keychain, Linux "
    "libsecret, Windows Credential Manager)."))
def create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Name of the service account")),
    description: str | None = typer.Option(None, "--description", "-d"),
    expires_in_days: int | None = typer.Option(
        None, "--expires-in-days",
        help=tr("Validity in days (1-3650)"),
    ),
    expires_at: str | None = typer.Option(
        None, "--expires-at",
        help=tr("Expiration date YYYY-MM-DD (UTC day), converted into days for the API; "
                "a time is not accepted (the API counts whole days)."),
    ),
    save_keyring: bool = typer.Option(
        False, "--save-keyring",
        help=tr("Store the token in the system keyring (no prompt)"),
    ),
) -> None:
    if expires_in_days is not None and expires_at:
        # L'une des deux, comme l'annonce l'usage : la date était ignorée sans
        # message, même invalide.
        _err.print("[red]" + tr("--expires-in-days or --expires-at, not both.") + "[/red]")
        raise typer.Exit(2)
    body: dict[str, Any] = {"name": name}
    if description is not None:
        body["description"] = description
    if expires_in_days is not None:
        body["expires_in_days"] = expires_in_days
    elif expires_at:
        # L'API n'accepte que `expires_in_days` : `expires_at` était ignoré et
        # le compte ne s'expirait jamais.
        body["expires_in_days"] = _jours_jusqua(expires_at)
    try:
        sa = client.post(SA_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Service account created: [bold]{name}[/bold] ({id})").format(
        name=sa["name"], id=sa["id"]))
    _reveal_token(sa, save_keyring)


@app.command(help=tr("Regenerate the token (the old one is invalid immediately, no grace period)."))
def rotate(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    save_keyring: bool = typer.Option(
        False, "--save-keyring",
        help=tr("Store the new token in the system keyring"),
    ),
) -> None:
    sid = _resolve_sa(id_or_name)
    try:
        sa = client.post(f"{SA_PATH}/{sid}/rotate")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr(
        "Token rotated for [bold]{name}[/bold]. The old token is now invalid."
    ).format(name=sa.get("name", sid)))
    _reveal_token(sa, save_keyring)


@app.command(help=tr("Delete a service account (irreversible)."))
def revoke(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    sid = _resolve_sa(id_or_name)
    if not yes and not typer.confirm(
        tr("Delete service account {name}? This cannot be undone.").format(name=id_or_name)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{SA_PATH}/{sid}")
    except client.APIError as e:
        raise _bail(e) from e
    delete_sa_token(sid)
    rprint("[green]✓[/green] " + tr("Service account deleted."))
