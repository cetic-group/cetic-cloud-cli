"""cetic vpc-peering — peerings inter-VPC CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud inter-VPC peerings"))

_COLUMNS = [
    ("id", "ID"),
    ("name", tr("Name")),
    ("vpc_a_id", "VPC A"),
    ("vpc_b_id", "VPC B"),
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


@app.command(name="list", help=tr("List the tenant's inter-VPC peerings."))
def list_peerings() -> None:
    try:
        items = client.get("/v1/vpc-peerings")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rows = [
        {
            "id": p["id"],
            "name": p.get("name", _missing()),
            "vpc_a_id": p.get("vpc_a_id", _missing()),
            "vpc_b_id": p.get("vpc_b_id", _missing()),
            "status": p.get("status", _missing()),
            "created_at": (p.get("created_at") or "")[:10] or _missing(),
        }
        for p in items
    ]
    render_list(rows, title=tr("Inter-VPC peerings ({count})").format(count=len(rows)),
                columns=_COLUMNS)


@app.command(help=tr("Details of an inter-VPC peering."))
def get(peering_id: str = typer.Argument(..., help=tr("UUID of the inter-VPC peering"))) -> None:
    try:
        p = client.get(f"/v1/vpc-peerings/{peering_id}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    render_one(p, title=tr("Inter-VPC peering {name}").format(name=p.get("name", peering_id)))


@app.command(help=tr("Create a peering between two VPCs."))
def create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Peering name")),
    vpc_a: str = typer.Option(..., "--vpc-a", help=tr("UUID of the first VPC")),
    vpc_b: str = typer.Option(..., "--vpc-b", help=tr("UUID of the second VPC")),
) -> None:
    body: dict = {"name": name, "vpc_a_id": vpc_a, "vpc_b_id": vpc_b}
    try:
        p = client.post("/v1/vpc-peerings", json=body)
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr(
        "Inter-VPC peering created: [bold]{id}[/bold] (status: {status})"
    ).format(id=p["id"], status=p.get("status", "-")))


@app.command(help=tr("Delete an inter-VPC peering."))
def delete(
    peering_id: str = typer.Argument(..., help=tr("UUID of the inter-VPC peering")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete peering {id}?").format(id=peering_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vpc-peerings/{peering_id}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Inter-VPC peering deleted."))
