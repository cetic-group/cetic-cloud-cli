"""cetic volume : block volumes CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud block storage volumes"))


@app.command(name="list", help=tr("List volumes."))
def list_volumes(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    try:
        items = client.get("/v1/volumes", params={"region": region} if region else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": v["id"], "name": v["name"], "region": v["region"],
         "size_gb": v["size_gb"], "status": v["status"],
         "attached_to": (v.get("attached_to_name") or v.get("attached_to_id") or "-")}
        for v in items
    ]
    render_list(rows, title=f"Volumes ({len(rows)})",
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         ("size_gb", tr("Size (GB)")), ("status", tr("Status")),
                         ("attached_to", tr("Attached to"))])


@app.command(help=tr("Show a volume."))
def get(volume_id: str = typer.Argument(...)) -> None:
    try:
        v = client.get(f"/v1/volumes/{volume_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(v, title=f"Volume {v.get('name', volume_id)}")


@app.command(help=tr("Create a volume."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
    size_gb: int = typer.Option(..., "--size", "-s", help=tr("Size in GB")),
) -> None:
    try:
        v = client.post("/v1/volumes", json={"name": name, "region": region, "size_gb": size_gb})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Volume created: {id}").format(id=f"[bold]{v['id']}[/bold]"))


@app.command(help=tr("Delete a volume."))
def delete(
    volume_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete volume {id}?").format(id=volume_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/volumes/{volume_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Volume deleted."))


@app.command(help=tr("Attach a volume to a container or a VM."))
def attach(
    volume_id: str = typer.Argument(...),
    container: str | None = typer.Option(None, "--container", "-c",
                                         help=tr("Target container UUID")),
    vm: str | None = typer.Option(None, "--vm", help=tr("Target VM UUID")),
) -> None:
    if bool(container) == bool(vm):
        rprint("[red]" + tr("Error: specify --container or --vm (only one)") + "[/red]")
        raise typer.Exit(1)
    # Contrat de l'API : `resource_type` + `resource_id`.
    body = ({"resource_type": "container", "resource_id": container} if container
            else {"resource_type": "vm", "resource_id": vm})
    try:
        client.post(f"/v1/volumes/{volume_id}/attach", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Attachment requested."))


@app.command(help=tr("Detach a volume."))
def detach(volume_id: str = typer.Argument(...)) -> None:
    try:
        client.post(f"/v1/volumes/{volume_id}/detach")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Detachment requested."))


@app.command(help=tr("Resize a volume (grow only)."))
def resize(
    volume_id: str = typer.Argument(...),
    size_gb: int = typer.Option(..., "--size", "-s",
                                help=tr("New size in GB (must be larger than the current one)")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
            tr("Resize volume {id} to {size} GB?").format(id=volume_id, size=size_gb)):
        raise typer.Abort()
    try:
        v = client.post(f"/v1/volumes/{volume_id}/resize", json={"size_gb": size_gb})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Resize requested. New status: {status}").format(
        status=v.get("status", "-")))
