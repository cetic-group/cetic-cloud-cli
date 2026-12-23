"""cetic org — organisations CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud organizations (orgs)"))


@app.command(name="list", help=tr("List the organizations of the current tenant."))
def list_orgs() -> None:
    try:
        items = client.get("/v1/orgs")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": o["id"], "name": o["name"],
         "default": "✓" if o.get("is_default") else "-",
         "has_payment": "✓" if o.get("has_payment_method") else "-",
         "has_subscription": "✓" if o.get("has_subscription") else "-"}
        for o in items
    ]
    render_list(rows, title=tr("Orgs ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("default", tr("Default")),
                         ("has_payment", tr("Card")),
                         ("has_subscription", tr("Subscr."))])


@app.command(help=tr("Details of an org."))
def get(org_id: str = typer.Argument(...)) -> None:
    try:
        o = client.get(f"/v1/orgs/{org_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(o, title=o.get("name", org_id))


@app.command(help=tr("Create an org. A payment card must be attached to the account."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    description: str | None = typer.Option(None, "--description", "-d"),
) -> None:
    body = {"name": name}
    if description:
        body["description"] = description
    try:
        o = client.post("/v1/orgs", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Org created: [bold]{id}[/bold]").format(id=o["id"]))


@app.command(help=tr("Delete an org (not possible if is_default)."))
def delete(
    org_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete org {id}?").format(id=org_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/orgs/{org_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Org deleted."))


@app.command(help=tr("Update the name or the description of an org."))
def update(
    org_id: str = typer.Argument(...),
    name: str | None = typer.Option(None, "--name", "-n"),
    description: str | None = typer.Option(None, "--description", "-d"),
) -> None:
    body: dict = {}
    if name:
        body["name"] = name
    if description is not None:
        body["description"] = description
    if not body:
        rprint("[yellow]" + tr("No change requested.") + "[/yellow]")
        raise typer.Exit(0)
    try:
        o = client.patch(f"/v1/orgs/{org_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Org updated: [bold]{name}[/bold]").format(
        name=o.get("name", org_id)))


@app.command(help=tr("Activate an org (renews the JWT with the new active_org_id)."))
def switch(org_id: str = typer.Argument(...)) -> None:
    try:
        # Le backend attend `target_org_id` (cf. SwitchOrgRequest) ; un champ
        # inconnu est ignoré par Pydantic → retour silencieux sur l'org par défaut.
        res = client.post("/v1/auth/switch-org", json={"target_org_id": org_id})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    # Persiste le nouveau token côté config locale
    if "access_token" in res:
        from cetic import config
        config.set_value("api_key", res["access_token"])
    # Garde-fou : si le backend n'a pas activé l'org demandée, ne pas mentir.
    active = res.get("active_org_id")
    if active and active != org_id:
        rprint("[yellow]⚠[/yellow] " + tr(
            "Active org = [bold]{active}[/bold] (requested: {requested})."
        ).format(active=active, requested=org_id))
        return
    rprint("[green]✓[/green] " + tr("Active org updated."))
