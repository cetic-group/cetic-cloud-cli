"""cetic vm : gestion des machines virtuelles CETIC Cloud."""

from pathlib import Path

import typer
from rich import print as rprint

from cetic import client
from cetic.i18n import tr
from cetic.commands._catalog import (
    render_compute_plans,
    render_custom_templates,
    render_qemu_templates,
)
from cetic.commands._compute import (
    apply_compute_access_options,
    validate_windows_password,
)
from cetic.commands._render import render_list, render_one

app = typer.Typer(help=tr("CETIC Cloud virtual machines"))


@app.command(name="list", help=tr("List the VMs."))
def list_vms(
    region: str | None = typer.Option(None, "--region", "-r"),
) -> None:
    try:
        items = client.get("/v1/vm-instances", params={"region": region} if region else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [
        {
            "id": v["id"], "name": v["name"], "region": v["region"],
            "os": "Windows" if v.get("os_family") == "windows" else "Linux",
            "plan": v["plan"],
            "disk_gb": v.get("disk_gb") if v.get("disk_gb") is not None else "-",
            "status": v["status"], "ip": v.get("ip_address") or "-",
        }
        for v in items
    ]
    render_list(rows, title=f"VMs ({len(rows)})",
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         ("os", "OS"), ("plan", tr("Plan")), ("disk_gb", tr("Disk (GB)")),
                         ("status", tr("Status")), ("ip", "IP")])


@app.command(help=tr("Details of a VM."))
def get(vm_id: str = typer.Argument(...)) -> None:
    try:
        v = client.get(f"/v1/vm-instances/{vm_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(v, title=f"VM {v.get('name', vm_id)}")


@app.command(help=tr(
    "Create a VM (Linux or Windows).\n\nThe root password is mandatory (CCP v1.4.0+ "
    "policy, 8 characters min). If it is not given with `--root-password`, Typer prompts "
    "for it (masked, with confirmation).\n\nFor a Windows VM (`win-*` template or custom "
    "Windows template), pass `--windows-license-consent`: access is over RDP "
    "(administrator account), the plan must be `medium` or larger and the password must "
    "be at least 12 characters long, covering at least 3 categories (lowercase, "
    "uppercase, digit, symbol)."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
    plan: str = typer.Option("small", "--plan", "-p"),
    template: str = typer.Option("ubuntu-24.04", "--template", "-t"),
    vnet_id: str = typer.Option(..., "--vnet"),
    disk_gb: int | None = typer.Option(
        None, "--disk-gb",
        help=tr("OS disk size (GB); defaults to the plan disk, can be grown later."),
    ),
    ssh_key_ids: list[str] = typer.Option(None, "--ssh-key"),
    cloud_init: Path = typer.Option(
        None, "--cloud-init",
        exists=True, file_okay=True, dir_okay=False, readable=True,
        help=tr("cloud-init file (cloud-config) applied at first boot."),
    ),
    bastion_access: bool = typer.Option(
        False, "--bastion-access",
        help=tr("Allow SSH access through the tenant Bastion (opt-in)."),
    ),
    template_source: bool = typer.Option(
        False, "--template-source",
        help=tr("Create a template preparation instance (shown in \"My templates\")."),
    ),
    windows_license_consent: bool = typer.Option(
        False, "--windows-license-consent",
        help=tr("Mandatory for a Windows template (win-*): acknowledge that CETIC Cloud "
                "does not provide Windows licenses (you hold a valid license per VM). "
                "A Windows VM requires a medium or larger plan and a strong administrator "
                "password."),
    ),
    root_password: str = typer.Option(
        ..., "--root-password",
        prompt=True, hide_input=True, confirmation_prompt=True,
        help=tr("Root (Linux) or administrator (Windows) password. 8 characters min "
                "(Windows: 12 characters min and 3 categories). Prompted for if not given."),
    ),
) -> None:
    if len(root_password) < 8:
        rprint("[red]" + tr("Error: the root password must be at least 8 characters long.")
               + "[/red]")
        raise typer.Exit(1)
    if windows_license_consent:
        validate_windows_password(root_password)
    body = {
        "name": name, "region": region, "plan": plan, "template": template,
        "vnet_id": vnet_id, "root_password": root_password,
    }
    if ssh_key_ids:
        body["ssh_key_ids"] = ssh_key_ids
    if disk_gb is not None:
        body["disk_gb"] = disk_gb
    apply_compute_access_options(
        body, cloud_init=cloud_init, bastion_access=bastion_access,
        template_source=template_source,
        windows_license_consent=windows_license_consent,
    )
    try:
        v = client.post("/v1/vm-instances", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VM created: {id}").format(id=f"[bold]{v['id']}[/bold]"))


@app.command(help=tr("Delete a VM."))
def delete(
    vm_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete VM {id}?").format(id=vm_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vm-instances/{vm_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VM deleted."))


@app.command(help=tr("Start a VM."))
def start(vm_id: str = typer.Argument(...)) -> None:
    try:
        client.post(f"/v1/vm-instances/{vm_id}/actions", json={"action": "start"})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Start requested."))


@app.command(help=tr("Stop a VM."))
def stop(vm_id: str = typer.Argument(...)) -> None:
    try:
        client.post(f"/v1/vm-instances/{vm_id}/actions", json={"action": "stop"})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Stop requested."))


@app.command(help=tr("Restart a VM."))
def reboot(vm_id: str = typer.Argument(...)) -> None:
    try:
        client.post(f"/v1/vm-instances/{vm_id}/actions", json={"action": "reboot"})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Restart requested."))


@app.command(name="resize-disk", help=tr("Resize the OS disk of a VM (grow only)."))
def resize_disk(
    vm_id: str = typer.Argument(...),
    disk_gb: int = typer.Option(
        ..., "--disk-gb", help=tr("New OS disk size (GB), grow only.")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
            tr("Resize the OS disk of {id} to {size} GB?").format(id=vm_id, size=disk_gb)):
        raise typer.Abort()
    try:
        v = client.post(f"/v1/vm-instances/{vm_id}/resize-disk", json={"disk_gb": disk_gb})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Resize requested. New status: {status}").format(
        status=v.get("status", "-")))


# ── Catalogue (plans & templates) ─────────────────────────────────────────


@app.command(help=tr("List the available compute plans (shared by VMs and containers)."))
def plans() -> None:
    render_compute_plans(kind="vm", title=tr("VM plans"))


@app.command(help=tr("List the available virtual machine templates."))
def templates() -> None:
    render_qemu_templates()


@app.command(name="custom-templates", help=tr(
    "List the organization's custom VM templates (reusable snapshots)."))
def custom_templates() -> None:
    render_custom_templates(template_type="vm")


# ── Snapshots ─────────────────────────────────────────────────────────────

snapshot_app = typer.Typer(help=tr("Snapshots of a VM"))
app.add_typer(snapshot_app, name="snapshot")


@snapshot_app.command(name="list", help=tr("List the snapshots of a VM."))
def list_snapshots(vm_id: str = typer.Argument(...)) -> None:
    try:
        items = client.get(f"/v1/vms/{vm_id}/snapshots")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [{"id": s["id"], "name": s["name"], "status": s["status"],
             "size": s.get("size_bytes") or "-", "created_at": s.get("created_at", "")[:10]}
            for s in items]
    render_list(rows, title=tr("Snapshots of VM {id} ({count})").format(
                    id=vm_id[:8], count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("status", tr("Status")),
                         ("size", tr("Size")), ("created_at", tr("Created"))])


@snapshot_app.command(help=tr("Create a snapshot of the VM."))
def create(
    vm_id: str = typer.Argument(...),
    name: str = typer.Option(..., "--name", "-n"),
    description: str | None = typer.Option(None, "--desc"),
) -> None:
    body: dict = {"name": name}
    if description:
        body["description"] = description
    try:
        s = client.post(f"/v1/vms/{vm_id}/snapshots", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Snapshot created: {id}").format(id=f"[bold]{s['id']}[/bold]"))


@snapshot_app.command(help=tr("Delete a snapshot."))
def delete(
    vm_id: str = typer.Argument(...),
    snapshot_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete snapshot {id}?").format(id=snapshot_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vms/{vm_id}/snapshots/{snapshot_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Snapshot deleted."))


@snapshot_app.command(help=tr("Restore the VM from a snapshot (rollback)."))
def restore(
    vm_id: str = typer.Argument(...),
    snapshot_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
        tr("Restore VM {id} from snapshot {snapshot}?").format(
            id=vm_id[:8], snapshot=snapshot_id[:8])
    ):
        raise typer.Abort()
    try:
        client.post(f"/v1/vms/{vm_id}/snapshots/{snapshot_id}/rollback")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Restore in progress."))


@app.command(help=tr("Change the live settings of a VM (name, tags)."))
def update(
    vm_id: str = typer.Argument(..., help=tr("VM UUID")),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    tags: list[str] | None = typer.Option(
        None, "--tag", help=tr("Tag (repeatable; replaces the whole set of tags)")),
) -> None:
    body: dict = {}
    if name is not None:
        body["name"] = name
    if tags is not None:
        body["tags"] = tags
    if not body:
        rprint("[yellow]" + tr("Nothing to change (use --name and/or --tag).") + "[/yellow]")
        raise typer.Exit(0)
    try:
        v = client.patch(f"/v1/vm-instances/{vm_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VM updated: {name}").format(
        name=f"[bold]{v.get('name', vm_id)}[/bold]"))
