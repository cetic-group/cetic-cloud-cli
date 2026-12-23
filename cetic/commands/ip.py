"""cetic ip : IPs publiques CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one, shown, filter_region
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud public IPs"))

# Types d'IP publique (#1612). La plateforme décide lesquels elle propose :
# `cetic ip types --region X` les liste, l'API refuse un type non proposé.
VALID_TYPES = ("edge", "firewall", "nat")
# `firewall` ne sert que le cloud privé CCP (#1630) : l'adresse vient du réseau
# privé de l'interface firewall câblée sur le bridge, et c'est le firewall du
# client qui décide de l'exposer. Jamais proposé sur le cloud public.
TYPE_LABELS = {
    "edge": tr("Routed by edge"),
    "firewall": tr("Through firewall"),
    "nat": "NAT 1:1",
}
# Valeurs json/yaml d'avant la traduction (cetic-cloud-platform#2540).
_LEGACY_TYPE_LABELS = {
    "edge": "Routée par edge",  # i18n: keep
    "firewall": "Via firewall",
    "nat": "NAT 1:1",
}


# Une plateforme antérieure aux types ignore le champ `type` : sans ce
# contrôle, `--type firewall` allouait (et facturait) une IP d'un autre type,
# sans erreur. Les pools d'une plateforme qui connaît les types portent tous
# la clé `type`.
_TYPES_NOT_SUPPORTED = tr("The platform does not offer a choice of public IP type yet: "
                          "run again without --type.")


def _platform_knows_types(pools: list[dict]) -> bool:
    return not pools or any("type" in p for p in pools)


def _attachee_a(p: dict) -> str:
    """Ressource qui tient l'IP. La sortie internet d'un VPC (#1734) n'est
    attachée à aucune instance : elle est nommée par son VPC."""
    if p.get("egress_vpc_id"):
        vpc = p.get("egress_vpc_name") or p["egress_vpc_id"]
        return shown(tr("VPC egress {vpc}").format(vpc=vpc), f"Sortie VPC {vpc}")
    return (p.get("container_id") or p.get("vm_instance_id")
            or p.get("load_balancer_id") or "-")


@app.command(name="list", help=tr("List the public IPs of the tenant."))
def list_ips(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    try:
        items = client.get("/v1/public-ips", params={"region": region} if region else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    items = filter_region(items, region)  # l'API ignore ?region=
    rows = [
        {"id": p["id"], "address": p.get("ip_address") or "-",
         "label": p.get("label") or "-",
         # L'IP de sortie d'un VPC arrive sans type (cetic-cloud-platform#1977).
         "type": p.get("type") or "-",
         "region": p["region"], "status": p["status"],
         "attached_to": _attachee_a(p)}
        for p in items
    ]
    render_list(rows, title=tr("Public IPs ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("address", tr("Address")), ("label", tr("Name")),
                         ("type", "Type"), ("region", tr("Region")), ("status", tr("Status")),
                         ("attached_to", tr("Attached to"))])


@app.command(help=tr("Public IP types offered in a region, with the free IPs."))
def types(region: str = typer.Option(..., "--region", "-r")) -> None:
    try:
        pools = client.get("/v1/public-ips/pools", params={"region": region})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    if not _platform_knows_types(pools):
        rprint(f"[yellow]{_TYPES_NOT_SUPPORTED}[/yellow]")
        return
    # Les pools arrivent dans l'ordre de préférence de la plateforme : sans
    # `--type`, `cetic ip allocate` prend le premier qui a assez d'IPs libres.
    available: dict[str, int] = {}
    for p in pools:
        t = p.get("type") or "-"
        available[t] = available.get(t, 0) + int(p.get("available_ips") or 0)
    rows = [
        {"type": t, "label": shown(TYPE_LABELS.get(t, t), _LEGACY_TYPE_LABELS.get(t, t)),
         "available": n,
         "default": shown(tr("yes"), "oui") if i == 0 else ""}
        for i, (t, n) in enumerate(available.items())
    ]
    render_list(rows, title=tr("Public IP types: {region} ({count})").format(
                    region=region, count=len(rows)),
                columns=[("type", "Type"), ("label", tr("Label")),
                         ("available", tr("Free IPs")), ("default", tr("Default"))])


@app.command(help=tr("Allocate one or more public IPs."))
def allocate(
    region: str = typer.Option(..., "--region", "-r"),
    ip_type: str | None = typer.Option(
        None, "--type", "-t",
        help=tr("Public IP type: edge (routed by edge), firewall (address from the "
                "firewall private network, private cloud only; every resource), nat "
                "(NAT 1:1). Without --type: the first offered type that still has "
                "free IPs in the region (see `cetic ip types`)."),
        case_sensitive=False,
    ),
    label: str | None = typer.Option(None, "--label", "-l",
                                     help=tr("IP name (e.g. gateway-prod, fixed-ip-api)")),
    description: str | None = typer.Option(None, "--description", "-d",
                                           help=tr("What is this IP for?")),
    quantity: int = typer.Option(1, "--quantity", "-n", min=1, max=8,
                                 help=tr("Number of IPs to allocate (1-8). If > 1, the name gets the suffix -1, -2, ...")),
) -> None:
    body: dict = {"region": region}
    if ip_type:
        type_norm = ip_type.lower()
        if type_norm not in VALID_TYPES:
            rprint("[red]" + tr("Invalid --type: '{value}'. Allowed values: {values}.").format(
                value=ip_type, values=", ".join(VALID_TYPES)) + "[/red]")
            raise typer.Exit(1)
        try:
            pools = client.get("/v1/public-ips/pools", params={"region": region})
        except client.APIError as e:
            rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
            raise typer.Exit(1)
        if not _platform_knows_types(pools):
            rprint(f"[red]{_TYPES_NOT_SUPPORTED}[/red]")
            raise typer.Exit(1)
        body["type"] = type_norm
    if label:
        body["label"] = label
    if description:
        body["description"] = description
    try:
        if quantity > 1:
            body["quantity"] = quantity
            ips = client.post("/v1/public-ips/batch", json=body)
        else:
            ips = [client.post("/v1/public-ips", json=body)]
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    for ip in ips:
        suffix = f" ({ip['label']})" if ip.get("label") else ""
        kind = f", {TYPE_LABELS.get(ip['type'], ip['type'])}" if ip.get("type") else ""
        rprint("[green]✓[/green] " + tr("IP allocated: {ip}").format(
            ip=f"[bold]{ip.get('ip_address', ip['id'])}[/bold]{suffix}{kind}"))


@app.command(help=tr("Details of an IP."))
def get(ip_id: str = typer.Argument(...)) -> None:
    # Pas de route `GET /v1/public-ips/{id}` : l'IP est lue dans la liste de
    # l'organisation.
    try:
        items = client.get("/v1/public-ips")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    ip = next((p for p in items if _meme_uuid(p.get("id"), ip_id)), None)
    if ip is None:
        # La liste ne rend que les IP allouées ou attachées.
        rprint("[red]" + tr("Error: public IP not found or released: {ip}").format(ip=ip_id) + "[/red]")
        raise typer.Exit(1)
    render_one(ip, title=f"IP {ip.get('ip_address', ip_id)}")


@app.command(help=tr("Change the name / description of a public IP."))
def update(
    ip_id: str = typer.Argument(...),
    label: str | None = typer.Option(None, "--label", "-l", help=tr("New name (empty string to clear)")),
    description: str | None = typer.Option(None, "--description", "-d",
                                           help=tr("New description (empty string to clear)")),
) -> None:
    body: dict = {}
    if label is not None:
        body["label"] = label or None
    if description is not None:
        body["description"] = description or None
    if not body:
        rprint("[red]" + tr("Pass --label and/or --description") + "[/red]")
        raise typer.Exit(1)
    try:
        ip = client.patch(f"/v1/public-ips/{ip_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("IP updated: {ip}").format(
        ip=f"[bold]{ip.get('ip_address', ip_id)}[/bold]"))


@app.command(help=tr("Release a public IP."))
def release(
    ip_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Release IP {ip}?").format(ip=ip_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/public-ips/{ip_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("IP released."))


@app.command(help=tr("Attach the IP to a container, VM or LB."))
def attach(
    ip_id: str = typer.Argument(...),
    container: str | None = typer.Option(None, "--container"),
    vm: str | None = typer.Option(None, "--vm"),
    lb: str | None = typer.Option(None, "--lb"),
) -> None:
    cibles = [c for c in (container, vm, lb) if c]
    if len(cibles) != 1:
        rprint("[red]" + tr("Pass a single target: --container, --vm or --lb") + "[/red]")
        raise typer.Exit(1)
    try:
        if lb:
            # L'IP d'un load balancer s'attache par la route du LB.
            client.post(f"/v1/load-balancers/{lb}/attach-ip", json={"public_ip_id": ip_id})
        else:
            # Contrat de l'API : `resource_type` + `resource_id`.
            body = ({"resource_type": "container", "resource_id": container} if container
                    else {"resource_type": "vm_instance", "resource_id": vm})
            client.post(f"/v1/public-ips/{ip_id}/attach", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Attachment requested."))


# Champ de l'IP → route de détachement de la ressource qui la tient
# (symétriques de `ip attach --lb`, des fiches gateway, bastion et VPN).
_DETACH_PAR_RESSOURCE = (
    ("load_balancer_id", "/v1/load-balancers/{}/detach-ip"),
    ("app_gateway_id", "/v1/app-gateways/{}/detach-ip"),
    ("bastion_id", "/v1/bastions/{}/detach-ip"),
    ("vpn_gateway_id", "/v1/vpn/gateways/{}/detach-ip"),
    ("k8s_cluster_id", "/v1/k8s/clusters/{}/detach-ip"),
)


def _meme_uuid(a: object, b: str) -> bool:
    """Compare un UUID de l'API (minuscules) à l'argument, sans tenir compte de
    la casse : l'API, elle, parsait l'UUID."""
    return isinstance(a, str) and a.lower() == b.strip().lower()


@app.command(help=tr("Detach the IP."))
def detach(ip_id: str = typer.Argument(...)) -> None:
    try:
        # L'IP d'un load balancer se détache par la route du LB, symétrique de
        # `ip attach --lb` : la route de l'IP passait l'IP en `allocated` sans
        # nettoyer le LB.
        # Même chose pour toute ressource qui référence l'IP par une clé
        # étrangère (gateway, bastion, VPN) : la route générique ne la nettoie
        # pas, et l'IP serait libérée alors que la ressource la tient encore.
        ip = next((p for p in client.get("/v1/public-ips") if _meme_uuid(p.get("id"), ip_id)), None)
        if ip and ip.get("db_instance_id"):
            # Le moteur ne se déduit pas de l'IP et la route générique laisserait
            # `db_instances.public_ip_id` pointer sur une IP libérée.
            nom = ip.get("db_instance_name") or ip["db_instance_id"]
            rprint("[red]" + tr("This IP is attached to the database {name}.").format(name=nom)
                   + "[/red] " + tr("Detach it with: {command} (engine: pg, mysql, redis or "
                                    "mongo).").format(
                       command=f"[cyan]cetic db <engine> detach-ip {ip['db_instance_id']}[/cyan]"))
            raise typer.Exit(1)
        chemin = next(
            (route.format(ip[champ]) for champ, route in _DETACH_PAR_RESSOURCE if ip and ip.get(champ)),
            f"/v1/public-ips/{ip_id}/detach",
        )
        client.post(chemin)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Detachment requested."))
