"""cetic support — tickets de support CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one, shown
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud support tickets"))


def _error(e: client.APIError) -> None:
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")


@app.command(name="list", help=tr("List my support tickets."))
def list_tickets(
    status: str | None = typer.Option(None, "--status", "-s",
                                       help="open | pending_customer | pending_admin | resolved | closed"),
) -> None:
    try:
        items = client.get(
            "/v1/support/tickets",
            params={"status": status} if status else None,
        )
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rows = [
        {"id": t["id"], "subject": t["subject"][:60],
         "category": t.get("category", "-"), "priority": t.get("priority", "-"),
         "status": t["status"], "updated": (t.get("updated_at") or "")[:10]}
        for t in items
    ]
    render_list(rows, title=tr("Tickets ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("subject", tr("Subject")), ("category", tr("Category")),
                         ("priority", tr("Priority")), ("status", tr("Status")),
                         ("updated", tr("Updated"))])


def _auteurs() -> dict[str, str]:
    return {
        "customer": "[bold cyan]" + tr("You") + "[/bold cyan]",
        "admin": "[bold yellow]" + tr("CETIC Support") + "[/bold yellow]",
        "system": "[dim]" + tr("System") + "[/dim]",
    }


@app.command(help=tr("Details of a ticket with its messages."))
def get(ticket_id: str = typer.Argument(...)) -> None:
    try:
        t = client.get(f"/v1/support/tickets/{ticket_id}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint(f"[bold]{t['subject']}[/bold] · {t['status']} · {t.get('priority', 'normal')}")
    rprint("[dim]" + tr("Category: {category} · Created on {date}").format(
        category=t.get("category"), date=t.get("created_at", "")[:10]) + "[/dim]\n")
    auteurs = _auteurs()
    for msg in t.get("messages", []):
        # L'API distingue `customer`, `admin` et `system`
        # (la comparaison à `tenant` étiquetait
        # tous les messages « Support CETIC »).
        author = auteurs.get(msg.get("author_type"), auteurs["admin"])
        rprint(f"{author} · {msg.get('created_at', '')[:16]}")
        rprint(f"  {msg.get('body', '')}\n")


@app.command(help=tr("Create a ticket."))
def create(
    subject: str = typer.Option(..., "--subject", "-s"),
    body: str = typer.Option(..., "--body", "-b"),
    category: str = typer.Option("other", "--category", "-c",
                                  help="technical | billing | abuse | feature_request | other"),
    priority: str = typer.Option("normal", "--priority", "-p",
                                  help="low | normal | high | urgent"),
) -> None:
    try:
        t = client.post("/v1/support/tickets", json={
            "subject": subject, "body": body,
            "category": category, "priority": priority,
        })
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    # Réponse `{ticket: …, upgrade_message?}` (TicketGatedResponse).
    ticket = t.get("ticket", t)
    rprint("[green]✓[/green] " + tr("Ticket created: [bold]{id}[/bold]").format(id=ticket["id"]))
    if t.get("upgrade_message"):
        rprint(f"[yellow]{t['upgrade_message']}[/yellow]")


@app.command(help=tr("Add a message to a ticket."))
def reply(
    ticket_id: str = typer.Argument(...),
    body: str = typer.Option(..., "--body", "-b"),
) -> None:
    try:
        client.post(f"/v1/support/tickets/{ticket_id}/messages", json={"body": body})
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Reply sent."))


@app.command(help=tr("Close a ticket."))
def close(
    ticket_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Close ticket {id}?").format(id=ticket_id)):
        raise typer.Abort()
    try:
        client.post(f"/v1/support/tickets/{ticket_id}/close")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Ticket closed."))


# ─── cetic support plan {list,show,current,subscribe,unsubscribe} ────────────

plan_app = typer.Typer(help=tr("CETIC Cloud support plans"))
app.add_typer(plan_app, name="plan")


def _format_eur(cents: int) -> str:
    return f"{cents / 100:.2f} €"


@plan_app.command(name="list", help=tr("List the available support plans."))
def list_plans() -> None:
    try:
        items = client.get("/v1/support/plans")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rows = [
        {
            "key": p["key"],
            "name": p["display_name"],
            "price": _format_eur(p["price_eur_month_cents"]) + shown(tr("/month"), "/mois"),
            "1st_reply": f"{p['sla_first_response_hours']}h",
            "resolution": (
                f"{p['sla_resolution_hours']}h"
                if p.get("sla_resolution_hours") else "best-effort"
            ),
            "priority": p["max_priority"],
            "channels": ",".join(p.get("channels", [])),
        }
        for p in items
    ]
    render_list(
        rows, title=tr("Support plans ({count})").format(count=len(rows)),
        columns=[
            ("key", tr("Key")), ("name", tr("Name")), ("price", tr("Price")),
            ("1st_reply", tr("First reply")), ("resolution", tr("Resolution")),
            ("priority", tr("Max priority")), ("channels", tr("Channels")),
        ],
    )


@plan_app.command(help=tr("Details of a plan."))
def show(key: str = typer.Argument(...)) -> None:
    try:
        p = client.get(f"/v1/support/plans/{key}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    render_one(p, title=tr("Plan {name}").format(name=p["display_name"]))


@plan_app.command(help=tr("Show the plan your tenant is subscribed to."))
def current() -> None:
    try:
        c = client.get("/v1/support/subscription")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    plan = c.get("plan")
    sub = c.get("subscription")
    if not plan or not sub:
        rprint("[dim]" + tr("No support plan subscribed. Use `cetic support plan subscribe <key>`.")
               + "[/dim]")
        return
    rprint(f"[bold]{plan['display_name']}[/bold] · "
           f"{_format_eur(plan['price_eur_month_cents'])}" + tr("/month"))
    rprint("[dim]" + tr("Active since {date}").format(date=(sub.get("started_at") or "")[:10])
           + "[/dim]")
    rprint(tr("SLA first reply: {hours}h").format(hours=plan["sla_first_response_hours"]))
    if plan.get("sla_resolution_hours"):
        rprint(tr("SLA resolution:  {hours}h").format(hours=plan["sla_resolution_hours"]))
    rprint(tr("Channels:        {channels}").format(channels=", ".join(plan.get("channels", []))))


@plan_app.command(help=tr("Subscribe to a support plan."))
def subscribe(
    key: str = typer.Argument(..., help=tr("Plan key (base/standard/premium)")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(tr("Subscribe to plan \"{key}\"?").format(key=key)):
        raise typer.Abort()
    try:
        sub = client.post("/v1/support/subscribe", json={"plan_key": key})
    except client.APIError as e:
        # `APIError` porte `status_code` (pas `status`) : la branche ne se
        # déclenchait jamais, et `cetic billing add-card` n'existe pas.
        # La carte s'ajoute dans la console.
        if e.status_code == 402:
            rprint(f"[yellow]{e.detail}[/yellow]")
            rprint("[yellow]" + tr("Add a payment method in the console (Billing), "
                                   "then run the command again.") + "[/yellow]")
            raise typer.Exit(2)
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Subscribed to plan [bold]{key}[/bold].").format(
        key=sub["plan_key"]))


@plan_app.command(help=tr("Alias of `subscribe`: switch to another plan."))
def change(
    key: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    subscribe(key, yes=yes)


@plan_app.command(help=tr("Go back to the base (free) plan."))
def unsubscribe(
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Go back to the base plan?")):
        raise typer.Abort()
    try:
        sub = client.post("/v1/support/unsubscribe")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("You are on plan [bold]{key}[/bold].").format(
        key=sub["plan_key"]))
