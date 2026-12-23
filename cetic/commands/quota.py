"""cetic quota — quotas et demandes d'augmentation CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_one, render_list
from cetic.i18n import tr

app = typer.Typer(help=tr("Quotas and quota increase requests"))


@app.command(help=tr("Show the quotas and the current usage."))
def show() -> None:
    try:
        q = client.get("/v1/quotas")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(q, title="Quotas")


@app.command(name="requests", help=tr("List my quota increase requests."))
def list_requests(
    status: str | None = typer.Option(None, "--status", "-s",
                                      help="pending | approved | rejected"),
) -> None:
    try:
        items = client.get("/v1/quotas/requests",
                           params={"status": status} if status else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    if status:
        # L'API ignore `?status=` : filtre côté CLI,
        # sans tenir compte de la casse.
        items = [r for r in items if (r.get("status") or "").lower() == status.lower()]
    rows = [
        {"id": r["id"], "field": r["field"], "requested": r["requested_value"],
         "current": r.get("current_value", "-"), "status": r["status"],
         "created": r.get("created_at", "")[:10]}
        for r in items
    ]
    render_list(rows, title=tr("Quota requests ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("field", tr("Field")), ("requested", tr("Requested")),
                         ("current", tr("Current")), ("status", tr("Status")),
                         ("created", tr("Created on"))])


@app.command(name="request", help=tr("Submit a quota increase request."))
def create_request(
    field: str = typer.Option(..., "--field", "-f",
                              help="max_containers | max_cores | max_memory_mb | ..."),
    value: int = typer.Option(..., "--value", "-v", help=tr("Requested value")),
    reason: str = typer.Option(..., "--reason", "-r", help=tr("Reason for the request")),
) -> None:
    try:
        r = client.post("/v1/quotas/requests", json={
            "field": field,
            "requested_value": value,
            "reason": reason,
        })
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Request created: [bold]{id}[/bold] (status: {status})").format(
        id=r["id"], status=r.get("status", "-")))
