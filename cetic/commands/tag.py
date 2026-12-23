"""cetic tag : gestion des tags libres sur les ressources CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client
from cetic.i18n import tr
from cetic.commands._render import render_one

app = typer.Typer(help=tr("Free-form tags on CETIC Cloud resources"))

# Types acceptés par `PUT /v1/tags` (`ResourceType` de l'API, 13 types).
# La liste n'en comptait que 10, n'était utilisée nulle part et l'aide en
# affichait 6.
RESOURCE_TYPES = ["container", "container_scale_set", "vm_instance", "vm_scale_set",
                  "vpc", "vnet", "volume", "bucket", "load_balancer", "db_instance",
                  "secret", "bastion", "vpn_gateway"]


def _type_valide(value: str) -> str:
    if value not in RESOURCE_TYPES:
        raise typer.BadParameter(tr("unknown type \"{value}\". Types: {types}.").format(
            value=value, types=", ".join(RESOURCE_TYPES)))
    return value


@app.command(help=tr("Replace all the tags of a resource (idempotent)."))
def set(
    resource_type: str = typer.Option(..., "--type", "-t", callback=_type_valide,
                                      help=" | ".join(RESOURCE_TYPES)),
    resource_id: str = typer.Option(..., "--id", "-i", help=tr("Resource UUID")),
    tags: list[str] = typer.Option(..., "--tag", help=tr("Tag (repeat for several tags)")),
) -> None:
    try:
        res = client.put("/v1/tags", json={
            "resource_type": resource_type,
            "resource_id": resource_id,
            "tags": tags,
        })
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Tags updated: {tags}").format(
        tags=", ".join(res.get("tags", []))))


@app.command(help=tr("Delete all the tags of a resource."))
def clear(
    resource_type: str = typer.Option(..., "--type", "-t", callback=_type_valide,
                                      help=" | ".join(RESOURCE_TYPES)),
    resource_id: str = typer.Option(..., "--id", "-i", help=tr("Resource UUID")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Do not ask for confirmation")),
) -> None:
    if not yes and not typer.confirm(tr("Delete all the tags of {resource}?").format(
            resource=f"{resource_type}/{resource_id[:8]}")):
        raise typer.Abort()
    try:
        client.put("/v1/tags", json={
            "resource_type": resource_type,
            "resource_id": resource_id,
            "tags": [],
        })
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Tags deleted."))
