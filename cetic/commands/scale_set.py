"""cetic scale-set / vm-scale-set : auto-scaling groups CETIC Cloud."""

from pathlib import Path

import typer
from rich import print as rprint

from cetic import client
from cetic.i18n import tr
from cetic.commands._catalog import (
    render_compute_plans,
    render_lxc_templates,
    render_qemu_templates,
)
from cetic.commands._compute import (
    apply_compute_access_options,
    validate_windows_password,
)
from cetic.commands._render import render_list, render_one

container_app = typer.Typer(help=tr("CETIC Cloud container scale sets"))
vm_app = typer.Typer(help=tr("CETIC Cloud VM scale sets"))


def _list(endpoint: str, kind: str, show_os: bool = False) -> None:
    try:
        items = client.get(endpoint)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": s["id"], "name": s["name"], "region": s["region"],
         "os": "Windows" if s.get("os_family") == "windows" else "Linux",
         "plan": s["plan"], "replicas": s.get("desired_instances", 0),
         "status": s["status"]}
        for s in items
    ]
    columns = [("id", "ID"), ("name", tr("Name")), ("region", tr("Region"))]
    if show_os:
        columns.append(("os", "OS"))
    columns += [("plan", tr("Plan")), ("replicas", tr("Replicas")), ("status", tr("Status"))]
    render_list(rows, title=f"{kind} ({len(rows)})", columns=columns)


def _scale(endpoint: str, replicas: int) -> None:
    try:
        # Pas de route `/scale` : la taille se règle par PATCH de
        # `desired_instances`.
        client.patch(endpoint, json={"desired_instances": replicas})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Scaling to {replicas} replicas requested.").format(
        replicas=replicas))


def _create(  # noqa: PLR0913
    *, endpoint: str, kind: str, name: str, region: str, plan: str, template: str,
    vnet: str | None, root_password: str, desired: int, min_: int, max_: int,
    ssh_key: list[str] | None, tag: list[str] | None,
    disk_gb: int | None = None,
    cloud_init: Path | None = None, bastion_access: bool = False,
    windows_license_consent: bool = False, docker: bool = False,
) -> None:
    if len(root_password) < 8:
        rprint("[red]" + tr("Error: the root password must be at least 8 characters long.")
               + "[/red]")
        raise typer.Exit(1)
    if windows_license_consent:
        validate_windows_password(root_password)
    body: dict = {
        "name": name, "region": region, "plan": plan, "template": template,
        "root_password": root_password,
        "desired_instances": desired, "min_instances": min_, "max_instances": max_,
    }
    if vnet:
        body["vnet_id"] = vnet
    if ssh_key:
        body["ssh_key_ids"] = ssh_key
    if tag:
        body["tags"] = tag
    if disk_gb is not None:
        body["disk_gb"] = disk_gb
    apply_compute_access_options(
        body, cloud_init=cloud_init, bastion_access=bastion_access,
        windows_license_consent=windows_license_consent, docker=docker,
    )
    try:
        s = client.post(endpoint, json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("{kind} created: {id} ({status}, {desired} replicas)").format(
        kind=kind, id=f"[bold]{s['id']}[/bold]", status=f"[dim]{s.get('status', '?')}[/dim]",
        desired=desired))
    render_one(s, title=s.get("name", s["id"]))


@container_app.command(name="list", help=tr("List the container scale sets."))
def list_css(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    suffix = f"?region={region}" if region else ""
    _list(f"/v1/container-scale-sets{suffix}", "Container Scale Sets")


@container_app.command(help=tr("Create a container scale set (auto-scaling group of containers)."))
def create(  # noqa: PLR0913
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
    plan: str = typer.Option("nano", "--plan", "-p", help="nano|micro|small|medium|large|xlarge"),
    template: str = typer.Option("debian-12", "--template", "-t"),
    vnet: str = typer.Option(..., "--vnet", help=tr("VNet UUID")),
    disk_gb: int | None = typer.Option(
        None, "--disk-gb",
        help=tr("OS disk size (GB); defaults to the plan disk, can be grown later."),
    ),
    desired: int = typer.Option(1, "--desired", help=tr("Desired replicas at start.")),
    min_: int = typer.Option(1, "--min", help=tr("Minimum replicas (autoscaling).")),
    max_: int = typer.Option(10, "--max", help=tr("Maximum replicas (autoscaling).")),
    ssh_key: list[str] = typer.Option(None, "--ssh-key", help=tr("SSH key UUID(s) (repeat).")),
    tag: list[str] = typer.Option(None, "--tag", help=tr("Tag(s) (repeat).")),
    cloud_init: Path = typer.Option(
        None, "--cloud-init",
        exists=True, file_okay=True, dir_okay=False, readable=True,
        help=tr("Shell script run by bash at first boot (no #cloud-config on a container)."),
    ),
    bastion_access: bool = typer.Option(
        False, "--bastion-access",
        help=tr("Allow SSH access through the tenant Bastion (opt-in)."),
    ),
    docker: bool = typer.Option(
        False, "--docker",
        help=tr("Required to run Docker on each replica (opt-in)."),
    ),
    root_password: str = typer.Option(
        ..., "--root-password", prompt=True, hide_input=True, confirmation_prompt=True,
        help=tr("Root password (8 characters min). Prompted for if not given."),
    ),
) -> None:
    _create(endpoint="/v1/container-scale-sets", kind="Container scale set",
            name=name, region=region, plan=plan, template=template, vnet=vnet,
            root_password=root_password, desired=desired, min_=min_, max_=max_,
            ssh_key=ssh_key, tag=tag, disk_gb=disk_gb,
            cloud_init=cloud_init, bastion_access=bastion_access, docker=docker)


@container_app.command(help=tr("Details of a scale set."))
def get(set_id: str = typer.Argument(...)) -> None:
    try:
        s = client.get(f"/v1/container-scale-sets/{set_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(s, title=s.get("name", set_id))


@container_app.command(help=tr("Change the number of replicas."))
def scale(
    set_id: str = typer.Argument(...),
    replicas: int = typer.Option(..., "--replicas", "-n"),
) -> None:
    _scale(f"/v1/container-scale-sets/{set_id}", replicas)


@container_app.command(help=tr("Delete a scale set (its replicas too)."))
def delete(
    set_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete scale set {id}?").format(id=set_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/container-scale-sets/{set_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Scale set deleted."))


@container_app.command(help=tr("List the available compute plans (shared by VMs and containers)."))
def plans() -> None:
    render_compute_plans(kind="container", title=tr("Container scale set plans"))


@container_app.command(help=tr("List the available container (CT) templates."))
def templates() -> None:
    render_lxc_templates()


@vm_app.command(name="list", help=tr("List the VM scale sets."))
def list_vmss(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    suffix = f"?region={region}" if region else ""
    _list(f"/v1/vm-scale-sets{suffix}", "VM Scale Sets", show_os=True)


@vm_app.command(help=tr(
    "Create a VM scale set (auto-scaling group of virtual machines, Linux or Windows).\n\n"
    "For a Windows scale set (`win-*` template or custom Windows template), pass "
    "`--windows-license-consent`: RDP access, `medium` or larger plan and an administrator "
    "password of at least 12 characters covering at least 3 categories."))
def create(  # noqa: PLR0913
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
    plan: str = typer.Option("nano", "--plan", "-p", help="nano|micro|small|medium|large|xlarge"),
    template: str = typer.Option("ubuntu-24.04", "--template", "-t"),
    vnet: str = typer.Option(..., "--vnet", help=tr("VNet UUID")),
    disk_gb: int | None = typer.Option(
        None, "--disk-gb",
        help=tr("OS disk size (GB); defaults to the plan disk, can be grown later."),
    ),
    desired: int = typer.Option(1, "--desired", help=tr("Desired replicas at start.")),
    min_: int = typer.Option(1, "--min", help=tr("Minimum replicas (autoscaling).")),
    max_: int = typer.Option(10, "--max", help=tr("Maximum replicas (autoscaling).")),
    ssh_key: list[str] = typer.Option(None, "--ssh-key", help=tr("SSH key UUID(s) (repeat).")),
    tag: list[str] = typer.Option(None, "--tag", help=tr("Tag(s) (repeat).")),
    cloud_init: Path = typer.Option(
        None, "--cloud-init",
        exists=True, file_okay=True, dir_okay=False, readable=True,
        help=tr("cloud-init file (cloud-config) applied at first boot."),
    ),
    bastion_access: bool = typer.Option(
        False, "--bastion-access",
        help=tr("Allow SSH access through the tenant Bastion (opt-in)."),
    ),
    windows_license_consent: bool = typer.Option(
        False, "--windows-license-consent",
        help=tr("Mandatory for a Windows template (win-*): acknowledge that CETIC Cloud "
                "does not provide Windows licenses. A medium or larger plan and a strong "
                "administrator password are required."),
    ),
    root_password: str = typer.Option(
        ..., "--root-password", prompt=True, hide_input=True, confirmation_prompt=True,
        help=tr("Root (Linux) or administrator (Windows) password. 8 characters min "
                "(Windows: 12 characters min and 3 categories). Prompted for if not given."),
    ),
) -> None:
    _create(endpoint="/v1/vm-scale-sets", kind="VM scale set",
            name=name, region=region, plan=plan, template=template, vnet=vnet,
            root_password=root_password, desired=desired, min_=min_, max_=max_,
            ssh_key=ssh_key, tag=tag, disk_gb=disk_gb,
            cloud_init=cloud_init, bastion_access=bastion_access,
            windows_license_consent=windows_license_consent)


@vm_app.command(help=tr("Details of a VM scale set."))
def get(set_id: str = typer.Argument(...)) -> None:
    try:
        s = client.get(f"/v1/vm-scale-sets/{set_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(s, title=s.get("name", set_id))


@vm_app.command(help=tr("Change the number of replicas."))
def scale(
    set_id: str = typer.Argument(...),
    replicas: int = typer.Option(..., "--replicas", "-n"),
) -> None:
    _scale(f"/v1/vm-scale-sets/{set_id}", replicas)


@vm_app.command(help=tr("Delete a VM scale set."))
def delete(
    set_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete VM scale set {id}?").format(id=set_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vm-scale-sets/{set_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VM scale set deleted."))


@vm_app.command(help=tr("List the available compute plans (shared by VMs and containers)."))
def plans() -> None:
    render_compute_plans(kind="vm", title=tr("VM scale set plans"))


@vm_app.command(help=tr("List the available virtual machine templates."))
def templates() -> None:
    render_qemu_templates()


def _patch_set(endpoint: str, set_id: str, body: dict, kind: str) -> None:
    if not body:
        rprint("[yellow]" + tr("Nothing to change.") + "[/yellow]")
        raise typer.Exit(0)
    try:
        s = client.patch(f"{endpoint}/{set_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("{kind} updated: {name}").format(
        kind=kind, name=f"[bold]{s.get('name', set_id)}[/bold]"))


@container_app.command(name="update", help=tr("Change the scaling of a container scale set."))
def update_css(
    set_id: str = typer.Argument(..., help=tr("Scale set UUID")),
    min_: int | None = typer.Option(None, "--min", help=tr("Minimum replicas (autoscaling)")),
    max_: int | None = typer.Option(None, "--max", help=tr("Maximum replicas (autoscaling)")),
    desired: int | None = typer.Option(None, "--desired", help=tr("Desired replicas")),
    auto_repair: bool | None = typer.Option(
        None, "--auto-repair/--no-auto-repair", help=tr("Automatic repair")),
) -> None:
    body: dict = {}
    if min_ is not None:
        body["min_instances"] = min_
    if max_ is not None:
        body["max_instances"] = max_
    if desired is not None:
        body["desired_instances"] = desired
    if auto_repair is not None:
        body["auto_repair"] = auto_repair
    _patch_set("/v1/container-scale-sets", set_id, body, "Container scale set")


@vm_app.command(name="update", help=tr("Change the name, the scaling or the tags of a VM scale set."))
def update_vmss(
    set_id: str = typer.Argument(..., help=tr("Scale set UUID")),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    min_: int | None = typer.Option(None, "--min", help=tr("Minimum replicas (autoscaling)")),
    max_: int | None = typer.Option(None, "--max", help=tr("Maximum replicas (autoscaling)")),
    desired: int | None = typer.Option(None, "--desired", help=tr("Desired replicas")),
    auto_repair: bool | None = typer.Option(
        None, "--auto-repair/--no-auto-repair", help=tr("Automatic repair")),
    tags: list[str] | None = typer.Option(
        None, "--tag", help=tr("Tag (repeatable; replaces the whole set of tags)")),
) -> None:
    body: dict = {}
    if name is not None:
        body["name"] = name
    if min_ is not None:
        body["min_instances"] = min_
    if max_ is not None:
        body["max_instances"] = max_
    if desired is not None:
        body["desired_instances"] = desired
    if auto_repair is not None:
        body["auto_repair"] = auto_repair
    if tags is not None:
        body["tags"] = tags
    _patch_set("/v1/vm-scale-sets", set_id, body, "VM scale set")
