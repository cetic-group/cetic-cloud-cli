"""cetic region: list."""

import typer
from rich import print as rprint
from rich.table import Table

from cetic import client, config
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud regions"))


@app.command(name="list", help=tr("List the available CETIC Cloud regions."))
def list_regions() -> None:
    try:
        regions = client.get("/v1/regions")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)

    fmt = config.get_output()
    active = config.get_region()

    if fmt == "json":
        import json
        rprint(json.dumps(regions, ensure_ascii=False, indent=2))
        return

    table = Table(title=tr("CETIC Cloud regions"))
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column(tr("Name"), style="white")
    table.add_column(tr("Location"), style="dim")
    table.add_column(tr("Available"), justify="center")
    # « Enregistrée » : les commandes ne lisent pas encore cette région.
    table.add_column(tr("Stored"), justify="center")

    for r in regions:
        available = "[green]✓[/green]" if r["available"] else "[red]✗[/red]"
        is_active = "[bold cyan]●[/bold cyan]" if r["id"] == active else ""
        table.add_row(r["id"], r["name"], r["location"], available, is_active)

    rprint(table)
