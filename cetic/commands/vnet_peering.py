"""cetic vnet-peering — peerings VNet↔VNet CETIC Cloud (relie 2 sous-réseaux de VPC différents)."""

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud VNet-to-VNet peerings"))

_COLUMNS = [
    ("id", "ID"),
    ("name", tr("Name")),
    ("vnet_a", "VNet A"),
    ("vnet_b", "VNet B"),
    ("status", tr("Status")),
    ("created_at", tr("Created")),
]


def _structured() -> bool:
    """Sortie json/yaml : valeurs figées d'avant la traduction (scripts)."""
    return config.get_output() != "table"


def _missing() -> str:
    return "-"


def _error(e: client.APIError) -> None:
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")


def _endpoint(p: dict, side: str) -> str:
    vpc = p.get(f"vpc_{side}_name")
    vnet = p.get(f"vnet_{side}_name") or _missing()
    cidr = p.get(f"vnet_{side}_cidr")
    label = f"{vpc} · {vnet}" if vpc else vnet
    return f"{label} ({cidr})" if cidr else label


@app.command(name="list", help=tr("List the tenant's VNet-to-VNet peerings."))
def list_peerings() -> None:
    try:
        items = client.get("/v1/vnet-peerings")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rows = [
        {
            "id": p["id"],
            "name": p.get("name", _missing()),
            "vnet_a": _endpoint(p, "a"),
            "vnet_b": _endpoint(p, "b"),
            "status": p.get("status", _missing()),
            "created_at": (p.get("created_at") or "")[:10] or _missing(),
        }
        for p in items
    ]
    render_list(rows, title=tr("VNet-to-VNet peerings ({count})").format(count=len(rows)),
                columns=_COLUMNS)


@app.command(help=tr("Details of a VNet-to-VNet peering."))
def get(peering_id: str = typer.Argument(..., help=tr("UUID of the VNet peering"))) -> None:
    try:
        p = client.get(f"/v1/vnet-peerings/{peering_id}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    render_one(p, title=tr("VNet peering {name}").format(name=p.get("name", peering_id)))


@app.command(help=tr("Create a peering between two VNets of different VPCs (same region)."))
def create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Peering name")),
    vnet_a: str = typer.Option(..., "--vnet-a", help=tr("UUID of the first VNet")),
    vnet_b: str = typer.Option(..., "--vnet-b", help=tr("UUID of the second VNet")),
) -> None:
    body: dict = {"name": name, "vnet_a_id": vnet_a, "vnet_b_id": vnet_b}
    try:
        p = client.post("/v1/vnet-peerings", json=body)
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr(
        "VNet peering created: [bold]{id}[/bold] (status: {status})"
    ).format(id=p["id"], status=p.get("status", "-")))


@app.command(help=tr("Delete a VNet-to-VNet peering."))
def delete(
    peering_id: str = typer.Argument(..., help=tr("UUID of the VNet peering")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete peering {id}?").format(id=peering_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vnet-peerings/{peering_id}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VNet peering deleted."))
