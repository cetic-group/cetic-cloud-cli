"""cetic template : gestion des templates customs (snapshot container/VM
réutilisable comme image de base par toute l'organisation).

Endpoints API :
  GET    /v1/custom-templates
  GET    /v1/custom-templates/{id}
  POST   /v1/custom-templates/from-container/{container_id}
  POST   /v1/custom-templates/from-vm/{vm_id}
  PATCH  /v1/custom-templates/{id}
  DELETE /v1/custom-templates/{id}
"""

import typer
from rich import print as rprint
from rich.prompt import Confirm
from rich.table import Table

from cetic import client, config
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("Custom templates (reusable container/VM snapshots)"))


_LIST_COLUMNS = [
    ("id", "ID"),
    ("name", tr("Name")),
    ("template_type", "Type"),
    ("os_family", "OS"),
    ("region", tr("Region")),
    ("status", tr("Status")),
    ("disk_gb", tr("Disk GB")),
    ("source_instance_type", "Source"),
]


@app.command(name="list", help=tr("List the custom templates of the organization."))
def list_templates() -> None:
    try:
        items = client.get("/v1/custom-templates")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_list(items, title=tr("Custom templates"), columns=_LIST_COLUMNS)


@app.command(help=tr("Show a custom template."))
def get(template_id: str = typer.Argument(..., help=tr("Template UUID"))) -> None:
    try:
        tpl = client.get(f"/v1/custom-templates/{template_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(tpl, title=f"Template {tpl.get('name', '')}")


@app.command(name="create-from-container", help=tr(
    "Create a template from a container snapshot.\n\n"
    "No need to stop it: the platform stops it while cloning, then restarts it. "
    "Creation is asynchronous: check the state with `cetic template get <id>`."))
def create_from_container(
    container_id: str = typer.Argument(..., help=tr("Source container UUID")),
    name: str = typer.Option(..., "--name", "-n", help=tr("Template name")),
    description: str | None = typer.Option(None, "--description", "-d"),
) -> None:
    body: dict = {"name": name}
    if description:
        body["description"] = description
    try:
        tpl = client.post(
            f"/v1/custom-templates/from-container/{container_id}", json=body,
        )
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint(
        f"[green]{tr('Template being created')}[/green]: {tpl['name']} "
        f"(id={tpl['id']}, status={tpl['status']})",
    )


@app.command(name="create-from-vm", help=tr(
    "Create a template from a VM snapshot.\n\n"
    "No need to stop it: the platform stops it while cloning, then restarts it. "
    "Creation is asynchronous: check the state with `cetic template get <id>`."))
def create_from_vm(
    vm_id: str = typer.Argument(..., help=tr("Source VM UUID")),
    name: str = typer.Option(..., "--name", "-n", help=tr("Template name")),
    description: str | None = typer.Option(None, "--description", "-d"),
) -> None:
    body: dict = {"name": name}
    if description:
        body["description"] = description
    try:
        tpl = client.post(f"/v1/custom-templates/from-vm/{vm_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint(
        f"[green]{tr('Template being created')}[/green]: {tpl['name']} "
        f"(id={tpl['id']}, status={tpl['status']})",
    )


@app.command(help=tr("Update the name or the description of a template."))
def update(
    template_id: str = typer.Argument(...),
    name: str | None = typer.Option(None, "--name", "-n"),
    description: str | None = typer.Option(None, "--description", "-d"),
) -> None:
    body: dict = {}
    if name:
        body["name"] = name
    if description is not None:
        body["description"] = description
    if not body:
        rprint("[yellow]" + tr("Nothing to update (use --name or --description).") + "[/yellow]")
        return
    try:
        tpl = client.patch(f"/v1/custom-templates/{template_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint(f"[green]{tr('Template updated')}[/green]: {tpl['name']}")


@app.command(help=tr("Delete a custom template."))
def delete(
    template_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation")),
) -> None:
    if not yes:
        if not Confirm.ask(tr("Delete template {id}?").format(id=template_id), default=False):
            raise typer.Exit(0)
    try:
        client.delete(f"/v1/custom-templates/{template_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]" + tr("Template deleted") + "[/green]")
