"""cetic api-key — clés API CETIC Cloud (machine-to-machine auth)."""

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud API keys (ccp_live_)"))


def _error(e: client.APIError) -> None:
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")


@app.command(name="list", help=tr("List the API keys of the current tenant."))
def list_keys() -> None:
    try:
        items = client.get("/v1/api-keys")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rows = [
        {"id": k["id"], "name": k["name"], "prefix": k.get("prefix", "-"),
         "scopes": ",".join(k.get("scopes", [])),
         "expires_at": (k.get("expires_at") or "-")[:10],
         "last_used_at": (k.get("last_used_at") or "-")[:10]}
        for k in items
    ]
    render_list(rows, title=tr("API keys ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("prefix", tr("Prefix")),
                         ("scopes", tr("Scopes")), ("expires_at", tr("Expires")),
                         ("last_used_at", tr("Last used"))])


@app.command(help=tr("Create an API key. The token is shown ONLY ONCE: copy it right away."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    scopes: list[str] = typer.Option(["read"], "--scope", "-s",
                                     help=tr("read | write | billing | admin (repeatable)")),
    expires_in_days: int | None = typer.Option(None, "--expires", help="1-3650"),
) -> None:
    body = {"name": name, "scopes": scopes}
    if expires_in_days:
        body["expires_in_days"] = expires_in_days
    try:
        k = client.post("/v1/api-keys", json=body)
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("API key created: [bold]{id}[/bold]").format(id=k["id"]))
    if "token" in k:
        rprint("\n[bold yellow]"
               + tr("Token (copy it now, it will never be shown again):")
               + "[/bold yellow]")
        rprint(f"[bold]{k['token']}[/bold]")


@app.command(help=tr("Details of an API key."))
def get(key_id: str = typer.Argument(...)) -> None:
    # Pas de route `GET /v1/api-keys/{id}` : la clé est lue dans la liste.
    try:
        items = client.get("/v1/api-keys")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    k = next((i for i in items if str(i.get("id", "")).lower() == key_id.strip().lower()), None)
    if k is None:
        rprint("[red]" + tr("Error: API key not found: {id}").format(id=key_id) + "[/red]")
        raise typer.Exit(1)
    render_one(k, title=tr("API key {name}").format(name=k.get("name", key_id)))


@app.command(help=tr("Revoke (delete) an API key."))
def revoke(
    key_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Revoke key {id}?").format(id=key_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/api-keys/{key_id}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Key revoked."))
