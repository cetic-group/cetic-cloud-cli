"""cetic member — membres d'une organisation CETIC Cloud (RBAC)."""

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud organization members"))


def _error(e: client.APIError) -> None:
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")


@app.command(name="list", help=tr("List the members invited to the current tenant."))
def list_members() -> None:
    try:
        items = client.get("/v1/members")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rows = [
        {"id": m["id"], "email": m["email"], "role": m["role"],
         "accepted": "✓" if m.get("accepted_at") else "-",
         "added_at": (m.get("created_at") or "")[:10]}
        for m in items
    ]
    render_list(rows, title=tr("Members ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("email", "Email"), ("role", tr("Role")),
                         ("accepted", tr("Accepted")), ("added_at", tr("Added"))])


@app.command(help=tr("Invite a member by email."))
def invite(
    email: str = typer.Option(..., "--email", "-e"),
    role: str = typer.Option("member", "--role", "-r", help="admin | member | viewer"),
) -> None:
    try:
        m = client.post("/v1/members", json={"email": email, "role": role})
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Invitation sent to {email} (role: {role}).").format(
        email=email, role=role))
    # Réponse `{email, memberships: [...]}` (OrgMemberBatchResponse) : un
    # membership par organisation (`m['id']` levait
    # un KeyError APRÈS l'envoi de l'invitation).
    for ms in m.get("memberships", []):
        rprint(f"[dim]ID: {ms.get('id')}[/dim]")


@app.command(name="set-role", help=tr("Change the role of a member."))
def set_role(
    member_id: str = typer.Argument(...),
    role: str = typer.Option(..., "--role", "-r", help="admin | member | viewer"),
) -> None:
    # L'API expose `PATCH /v1/members/{id}` seulement (le POST répondait 405,
    # et l'erreur du POST masquait celle du repli).
    try:
        client.patch(f"/v1/members/{member_id}", json={"role": role})
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Role updated: {role}.").format(role=role))


@app.command(help=tr("Remove a member."))
def remove(
    member_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Remove member {id}?").format(id=member_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/members/{member_id}")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Member removed."))


# L'API renvoie des **comptes** (`tenant_id`, `email`, `company_name`,
# `role`), pas des organisations : lire `id`/`name` plantait (#59).
@app.command(name="orgs", help=tr(
    "List the accounts you can access: yours and those you are a member of. "
    "For the organizations themselves, use `cetic org list`."))
def accessible_orgs() -> None:
    try:
        comptes = client.get("/v1/members/accessible-orgs")
    except client.APIError as e:
        _error(e)
        raise typer.Exit(1)
    rows = [
        {"tenant_id": c.get("tenant_id") or "-",
         "name": c.get("company_name") or c.get("email") or "-",
         "role": c.get("role") or "-"}
        for c in comptes or []
    ]
    render_list(rows, title=tr("Accessible accounts ({count})").format(count=len(rows)),
                columns=[("tenant_id", tr("Account")), ("name", tr("Name")),
                         ("role", tr("Role"))])
