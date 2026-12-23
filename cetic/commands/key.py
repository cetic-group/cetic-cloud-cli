"""cetic key : add, list, delete (avec scoping tenant/org/user)."""

from pathlib import Path

import typer
from rich import print as rprint
from rich.prompt import Confirm
from rich.table import Table

from cetic import client, config
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr

app = typer.Typer(help=tr("SSH keys"))


VALID_SCOPES = ("user", "org", "tenant")

# Rich styling par scope — aligné console / docs.
_SCOPE_STYLE = {
    "user": "cyan",
    "org": "blue",
    "tenant": "magenta",
}


def _format_api_error(e: client.APIError) -> str:
    """Mapping uniforme des erreurs API → messages FR humains."""
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr(
            "Access denied: insufficient rights. A `user` key can only be deleted "
            "by its creator; `org`/`tenant` keys require an admin/owner role."
        )
    if e.status_code == 404:
        return tr("SSH key not found.")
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


@app.command(help=tr("Add a public SSH key to the account."))
def add(
    name: str = typer.Option(..., "--name", "-n", help=tr("Key name")),
    public_key_file: Path = typer.Option(
        ...,
        "--file",
        "-f",
        help=tr("Path to the public key (e.g. ~/.ssh/id_ed25519.pub)"),
        exists=True,
        readable=True,
    ),
    scope: str = typer.Option(
        "user",
        "--scope",
        help=tr(
            "Key visibility (user=personal, org=organization, "
            "tenant=whole account)"
        ),
        case_sensitive=False,
    ),
) -> None:
    scope_norm = scope.lower()
    if scope_norm not in VALID_SCOPES:
        rprint("[red]" + tr("Invalid --scope: '{scope}'. Allowed values: {values}.").format(
            scope=scope, values=", ".join(VALID_SCOPES)) + "[/red]")
        raise typer.Exit(1)

    public_key = public_key_file.read_text(encoding="utf-8").strip()

    body = {"name": name, "public_key": public_key, "scope": scope_norm}
    try:
        key = client.post("/v1/ssh-keys", json=body)
    except client.APIError as e:
        raise _bail(e) from e

    rprint(
        f"[green]{tr('Key added')}[/green]: {key['name']} ({key['fingerprint']}) "
        f"[[{_SCOPE_STYLE.get(key.get('scope', scope_norm), 'white')}]"
        f"{key.get('scope', scope_norm)}[/]]"
    )


@app.command(name="list",
             help=tr("List the visible SSH keys (user + org + tenant depending on your rights)."))
def list_keys() -> None:
    try:
        keys = client.get("/v1/ssh-keys")
    except client.APIError as e:
        raise _bail(e) from e

    fmt = config.get_output()

    if fmt == "json":
        import json
        rprint(json.dumps(keys, ensure_ascii=False, indent=2))
        return

    if not keys:
        rprint("[dim]" + tr("No SSH key registered.") + "[/dim]")
        return

    table = Table(title=tr("SSH keys"))
    table.add_column("ID", style="dim", overflow="fold", no_wrap=False)
    table.add_column(tr("Name"), style="cyan")
    table.add_column("Fingerprint", style="white")
    table.add_column("Scope", no_wrap=True)
    table.add_column(tr("Added on"), style="dim")

    for k in keys:
        scope_val = k.get("scope") or "user"
        style = _SCOPE_STYLE.get(scope_val, "white")
        table.add_row(
            k["id"],
            k["name"],
            k["fingerprint"],
            f"[{style}]{scope_val}[/{style}]",
            k["created_at"][:10],
        )

    rprint(table)


@app.command(help=tr("Delete an SSH key from the account."))
def delete(
    key_id: str = typer.Argument(..., help=tr("SSH key ID")),
    force: bool = typer.Option(False, "--force", "-f", help=tr("Delete without confirmation")),
) -> None:
    if not force:
        confirmed = Confirm.ask(tr("Delete key {id}?").format(id=key_id), default=False)
        if not confirmed:
            raise typer.Abort()

    try:
        client.delete(f"/v1/ssh-keys/{key_id}")
    except client.APIError as e:
        raise _bail(e) from e

    rprint("[green]" + tr("Key deleted.") + "[/green]")
