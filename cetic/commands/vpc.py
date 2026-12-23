"""cetic vpc — gestion des VPCs, VNets et peerings CETIC Cloud."""

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud VPCs"))
vnet_app = typer.Typer(help=tr("VNets, sub-resources of a VPC"))
ip_resv_app = typer.Typer(help=tr("Private IP reservations in a VNet"))
fw_app = typer.Typer(help=tr("Firewall rules of a VNet"))
app.add_typer(vnet_app, name="vnet")
vnet_app.add_typer(ip_resv_app, name="ip-reservation")
vnet_app.add_typer(fw_app, name="firewall")


def _structured() -> bool:
    """Sortie json/yaml : valeurs figées d'avant la traduction (scripts)."""
    return config.get_output() != "table"


def _missing() -> str:
    return "-"


# Libellés historiques de json/yaml (avant la traduction), jamais traduits :
# des scripts les lisent.
_LEGACY_EGRESS = {
    "snat": "Sortie internet",
    "isolated": "Réseau isolé",  # i18n: keep
    "shared": "Partagée",  # i18n: keep
    "shared_ip": "Partagée (IP {ip} : {status})",  # i18n: keep
    "dedicated_pending": "Dédiée : IP en attente d'attribution",  # i18n: keep
    "dedicated": "Dédiée {ip} ({status})",  # i18n: keep
    "unknown": "statut inconnu",
}
_LEGACY_IP_STATUS = {
    "allocated": "réservée, pas encore en service",  # i18n: keep
    "attaching": "mise en service",
    "attached": "en service",
    "detaching": "retour au pool en cours",
    "error": "en erreur",
}


def fmt_egress(snat: object, *, legacy: bool = False) -> str:
    """Mode de sortie d'un VNet, dans les libellés retenus côté console.

    Un réseau sans sortie (`snat=false`) est parfaitement utilisable — un
    cluster Kubernetes y démarre depuis le préchargement des images et le relais
    DNS interne. Ce qu'il n'a pas, c'est Internet : sans l'afficher, on choisit
    un réseau sans savoir lequel des deux on prend.
    """
    if legacy:
        return _LEGACY_EGRESS["snat"] if snat else _LEGACY_EGRESS["isolated"]
    return tr("Internet egress") if snat else tr("Isolated network")


# ── IP de sortie dédiée du VPC (cetic-group/cetic-cloud-platform#1734) ──────

# Statuts de `egress_ip_status` rendus par l'API, en clair.
_EGRESS_IP_STATUS = {
    "allocated": tr("reserved, not in service yet"),
    "attaching": tr("being put in service"),
    "attached": tr("in service"),
    "detaching": tr("returning to the pool"),
    "error": tr("in error"),
}


def fmt_vpc_egress(v: dict, *, legacy: bool = False) -> str:
    """Sortie internet d'un VPC : partagée (défaut) ou IP dédiée et son statut.

    `dedicated_egress_ip` absent (plateforme antérieure à l'option) se lit
    comme la sortie partagée : c'est le seul mode qui existait alors.
    """
    ip = v.get("egress_ip")
    if legacy:
        return _legacy_vpc_egress(v, ip)
    if not v.get("dedicated_egress_ip"):
        # Désactivée mais IP encore tenue : retour au pool en cours.
        if ip:
            return tr("Shared (IP {ip}: {status})").format(
                ip=ip, status=_fmt_ip_status(v.get("egress_ip_status")))
        return tr("Shared")
    if not ip:
        return tr("Dedicated, IP awaiting allocation")
    return tr("Dedicated {ip} ({status})").format(
        ip=ip, status=_fmt_ip_status(v.get("egress_ip_status")))


def _legacy_vpc_egress(v: dict, ip: object) -> str:
    status = v.get("egress_ip_status")
    status_txt = (_LEGACY_IP_STATUS.get(str(status), str(status)) if status
                  else _LEGACY_EGRESS["unknown"])
    if not v.get("dedicated_egress_ip"):
        if ip:
            return _LEGACY_EGRESS["shared_ip"].format(ip=ip, status=status_txt)
        return _LEGACY_EGRESS["shared"]
    if not ip:
        return _LEGACY_EGRESS["dedicated_pending"]
    return _LEGACY_EGRESS["dedicated"].format(ip=ip, status=status_txt)


def _fmt_ip_status(status: object) -> str:
    if not status:
        return tr("unknown status")
    return _EGRESS_IP_STATUS.get(str(status), str(status))


def _egress_error(e: client.APIError) -> str:
    """Message lisible des refus de l'IP de sortie dédiée (409 / 422)."""
    detail = e.detail or tr("HTTP error {code}").format(code=e.status_code)
    if e.status_code == 409:
        return tr("Dedicated egress IP unavailable for now: {detail}").format(detail=detail)
    if e.status_code == 422:
        return tr("Dedicated egress IP refused: {detail}").format(detail=detail)
    return detail


def _error(detail: object) -> None:
    rprint("[red]" + tr("Error: {detail}").format(detail=detail) + "[/red]")


_EGRESS_UNSUPPORTED = tr(
    "the platform did not apply the dedicated egress IP option "
    "(feature not available on this platform yet)."
)


@app.command(name="list", help=tr("List the VPCs."))
def list_vpcs() -> None:
    try:
        items = client.get("/v1/vpcs")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        {"id": v["id"], "name": v["name"], "region": v["region"],
         "cidr": v.get("cidr") or _missing(),
         "status": v.get("status", _missing()),
         # Champs bruts de l'API (exploitables en JSON/YAML) ; `egress` en est
         # le libellé lisible, seul affiché en table.
         "dedicated_egress_ip": bool(v.get("dedicated_egress_ip")),
         "egress_ip": v.get("egress_ip"),
         "egress_ip_status": v.get("egress_ip_status"),
         "egress": fmt_vpc_egress(v, legacy=_structured())}
        for v in items
    ]
    render_list(rows, title=tr("VPCs ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         # Pas de colonne VNets : la liste de l'API ne porte pas
                         # les VNets (la colonne valait toujours 0)
                         # → `cetic vpc vnet list <vpc>`.
                         ("cidr", "CIDR"), ("status", tr("Status")),
                         ("egress", tr("Internet egress"))])


@app.command(help=tr("Details of a VPC."))
def get(vpc_id: str = typer.Argument(...)) -> None:
    try:
        v = client.get(f"/v1/vpcs/{vpc_id}")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    if config.get_output() == "table":
        # Libellé lisible en table seulement : JSON/YAML gardent la réponse brute.
        v = {**v, "internet_egress": fmt_vpc_egress(v)}
    render_one(v, title=f"VPC {v.get('name', vpc_id)}")


@app.command(help=tr("Create a VPC."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
    cidr: str | None = typer.Option(
        None, "--cidr",
        help=tr("Private address block of the VPC (RFC1918, /16-/24). Allocated "
                "automatically when omitted.")),
    dedicated_egress_ip: bool = typer.Option(
        False, "--dedicated-egress-ip",
        help=tr("Public egress IP of the VPC's own, kept while the option stays "
                "enabled (billed, outside the public IP quota). Without the option: "
                "shared platform internet egress, TCP 25 blocked.")),
) -> None:
    json: dict = {"name": name, "region": region}
    if cidr:
        json["cidr"] = cidr
    if dedicated_egress_ip:
        json["dedicated_egress_ip"] = True
    try:
        v = client.post("/v1/vpcs", json=json)
    except client.APIError as e:
        _error(_egress_error(e) if dedicated_egress_ip else e.detail)
        raise typer.Exit(1)
    if dedicated_egress_ip and v.get("dedicated_egress_ip") is not True:
        # Une plateforme qui ne connaît pas l'option l'ignore en silence : le
        # VPC existe, mais sort par la sortie partagée. On ne le supprime pas
        # (il ne coûte rien de plus), on le dit et on échoue.
        _error(_EGRESS_UNSUPPORTED + " " + tr(
            "VPC {id} was created with the shared internet egress.").format(id=v["id"]))
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VPC created: [bold]{id}[/bold]").format(id=v["id"]))
    if dedicated_egress_ip:
        rprint("  " + tr("Internet egress: {egress}").format(egress=fmt_vpc_egress(v)))


@app.command(help=tr("Delete a VPC."))
def delete(
    vpc_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete VPC {id}?").format(id=vpc_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vpcs/{vpc_id}")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VPC deleted."))


# ── VNets (sous-ressources du VPC) ────────────────────────────────────────


@vnet_app.command(name="list", help=tr("List the VNets of a VPC."))
def list_vnets(vpc_id: str = typer.Argument(..., help=tr("UUID of the parent VPC"))) -> None:
    try:
        items = client.get(f"/v1/vpcs/{vpc_id}/vnets")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        # `snat` reste le booléen brut (exploitable en JSON/YAML) ; `egress` en
        # est le libellé lisible, seul affiché en table.
        {"id": v["id"], "name": v["name"], "cidr": v["cidr"],
         "snat": bool(v.get("snat")), "egress": fmt_egress(v.get("snat"), legacy=_structured())}
        for v in items
    ]
    render_list(rows, title=tr("VNets of VPC {vpc} ({count})").format(
                    vpc=vpc_id[:8], count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("cidr", "CIDR"),
                         ("egress", tr("Egress"))])


@vnet_app.command(help=tr("Create a VNet in a VPC (isolated network by default; CIDR "
                           "allocated automatically when omitted)."))
def create(
    vpc_id: str = typer.Argument(...),
    name: str = typer.Option(..., "--name", "-n"),
    cidr: str | None = typer.Option(
        None, "--cidr", help=tr("e.g. 10.0.0.0/24, allocated automatically when omitted")),
    snat: bool = typer.Option(
        False, "--snat/--no-snat",
        help=tr("--snat = internet egress; --no-snat (default) = isolated network")),
) -> None:
    body: dict = {"name": name, "snat": snat}
    if cidr:
        body["cidr"] = cidr
    try:
        v = client.post(f"/v1/vpcs/{vpc_id}/vnets", json=body)
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VNet created: [bold]{id}[/bold]").format(id=v["id"]))


@vnet_app.command(help=tr("Delete a VNet."))
def delete(
    vpc_id: str = typer.Argument(...),
    vnet_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete VNet {id}?").format(id=vnet_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vpcs/{vpc_id}/vnets/{vnet_id}")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VNet deleted."))


@vnet_app.command(help=tr("Enable or disable the isolation (firewall) of a VNet."))
def isolate(
    vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet")),
    enabled: bool = typer.Option(..., "--enable/--disable",
                                 help=tr("Enable or disable the isolation")),
) -> None:
    try:
        r = client.put(f"/v1/vnets/{vnet_id}/firewall/isolation", json={"isolated": enabled})
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    msg = (tr("Isolation enabled on VNet {vnet}.") if r.get("isolated")
           else tr("Isolation disabled on VNet {vnet}."))
    rprint("[green]✓[/green] " + msg.format(vnet=vnet_id[:8]))


# ── IP Reservations (sous-ressources du VNet) ────────────────────────────


@ip_resv_app.command(name="list", help=tr("List the IP reservations of a VNet."))
def list_ip_reservations(vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet"))) -> None:
    try:
        items = client.get(f"/v1/vnets/{vnet_id}/ip-reservations")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        {
            "id": r["id"],
            "name": r["name"],
            "ip": r["ip"],
            "range_end": r.get("range_end") or _missing(),
            "kind": r.get("kind", _missing()),
            "count": r.get("count", _missing()),
        }
        for r in items
    ]
    render_list(rows, title=tr("IP reservations of VNet {vnet} ({count})").format(
                    vnet=vnet_id[:8], count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("ip", "IP"),
                         ("range_end", tr("Range end")), ("kind", tr("Type")),
                         ("count", tr("IP count"))])


@ip_resv_app.command(help=tr("Reserve a private IP or IP range in a VNet."))
def create(
    vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet")),
    name: str = typer.Option(..., "--name", "-n", help=tr("Reservation name")),
    ip: str = typer.Option(..., "--ip", help=tr("First IP (or single IP)")),
    range_end: str | None = typer.Option(None, "--range-end", help=tr("Last IP of a range")),
    description: str | None = typer.Option(None, "--desc"),
) -> None:
    body: dict = {"name": name, "ip": ip}
    if range_end:
        body["range_end"] = range_end
    if description:
        body["description"] = description
    try:
        r = client.post(f"/v1/vnets/{vnet_id}/ip-reservations", json=body)
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Reservation created: [bold]{id}[/bold]").format(id=r["id"]))
    render_one(r, title=r.get("name", r["id"]))


@ip_resv_app.command(help=tr("Delete an IP reservation."))
def delete(
    vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet")),
    reservation_id: str = typer.Argument(..., help=tr("UUID of the reservation")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
            tr("Delete reservation {id}?").format(id=reservation_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vnets/{vnet_id}/ip-reservations/{reservation_id}")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Reservation deleted."))


# ── Firewall rules (sous-ressources du VNet) ─────────────────────────────


@fw_app.command(name="list", help=tr("List the firewall rules of a VNet."))
def list_fw_rules(vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet"))) -> None:
    try:
        items = client.get(f"/v1/vnets/{vnet_id}/firewall/rules")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        {
            "id": r["id"],
            "dir": r.get("direction", _missing()),
            "action": r.get("action", _missing()),
            "proto": r.get("proto") or "any",
            "src": r.get("source_cidr") or "any",
            "dst": r.get("dest_cidr") or "any",
            "dport": r.get("dport") or "any",
            "pos": r.get("position", _missing()),
            "enabled": "✓" if r.get("enabled") else "✗",
        }
        for r in items
    ]
    render_list(rows, title=tr("Firewall rules of VNet {vnet} ({count})").format(
                    vnet=vnet_id[:8], count=len(rows)),
                columns=[("id", "ID"), ("dir", "Dir"), ("action", "Action"),
                         ("proto", "Proto"), ("src", "Source"), ("dst", "Dest"),
                         ("dport", "Port"), ("pos", "Pos"), ("enabled", tr("Enabled"))])


@fw_app.command(help=tr("Create a firewall rule on a VNet (with or without isolation "
                         "enabled)."))
def create(
    vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet")),
    direction: str = typer.Option(..., "--dir", "-d", help="in | out"),
    action: str = typer.Option(..., "--action", "-a", help="ACCEPT | DROP"),
    proto: str | None = typer.Option(None, "--proto", help="tcp | udp | icmp"),
    source_cidr: str | None = typer.Option(None, "--src", help=tr("Source CIDR, e.g. 10.0.0.0/24")),
    dest_cidr: str | None = typer.Option(None, "--dst", help=tr("Destination CIDR")),
    dport: str | None = typer.Option(
        None, "--dport", help=tr("Destination port, e.g. 443 or 8000-9000")),
    comment: str | None = typer.Option(None, "--comment"),
    position: int | None = typer.Option(None, "--pos", help=tr("Position (evaluation order)")),
    enabled: bool = typer.Option(True, "--enabled/--disabled"),
) -> None:
    body: dict = {"direction": direction, "action": action, "enabled": enabled}
    if proto:
        body["proto"] = proto
    if source_cidr:
        body["source_cidr"] = source_cidr
    if dest_cidr:
        body["dest_cidr"] = dest_cidr
    if dport:
        body["dport"] = dport
    if comment:
        body["comment"] = comment
    if position is not None:
        body["position"] = position
    try:
        r = client.post(f"/v1/vnets/{vnet_id}/firewall/rules", json=body)
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Rule created: [bold]{id}[/bold]").format(id=r["id"]))
    render_one(r, title=tr("Rule {id}").format(id=r["id"]))



@fw_app.command(help=tr("Delete a firewall rule."))
def delete(
    vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet")),
    rule_id: str = typer.Argument(..., help=tr("UUID of the rule")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete rule {id}?").format(id=rule_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/vnets/{vnet_id}/firewall/rules/{rule_id}")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Rule deleted."))




@vnet_app.command(name="update", help=tr("Change the name / internet access of a VNet."))
def update_vnet(
    vpc_id: str = typer.Argument(..., help=tr("UUID of the VPC")),
    vnet_id: str = typer.Argument(..., help=tr("UUID of the VNet")),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    snat: bool | None = typer.Option(
        None, "--snat/--no-snat",
        help=tr("Enable/disable outbound internet access")),
) -> None:
    body: dict = {}
    if name is not None:
        body["name"] = name
    if snat is not None:
        body["snat"] = snat
    if not body:
        rprint("[yellow]" + tr("Nothing to change (--name and/or --snat).") + "[/yellow]")
        raise typer.Exit(0)
    try:
        client.patch(f"/v1/vpcs/{vpc_id}/vnets/{vnet_id}", json=body)
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("VNet updated."))


@app.command(help=tr("Change the live settings of a VPC (name, tags, dedicated egress IP)."))
def update(
    vpc_id: str = typer.Argument(..., help=tr("UUID of the VPC")),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    tags: list[str] | None = typer.Option(
        None, "--tag", help=tr("Tag (repeatable; replaces the whole set of tags)")),
    dedicated_egress_ip: bool | None = typer.Option(
        None, "--dedicated-egress-ip/--no-dedicated-egress-ip",
        help=tr("Enable / disable the dedicated public egress IP of the VPC. "
                "Disabling returns the IP to the pool AT ONCE: it is lost.")),
    yes: bool = typer.Option(
        False, "--yes", "-y", help=tr("Do not ask for confirmation (disabling)")),
) -> None:
    body: dict = {}
    if name is not None:
        body["name"] = name
    if tags is not None:
        body["tags"] = tags
    if dedicated_egress_ip is not None:
        body["dedicated_egress_ip"] = dedicated_egress_ip
    if not body:
        rprint("[yellow]" + tr("Nothing to change (--name, --tag and/or "
                               "--dedicated-egress-ip/--no-dedicated-egress-ip).")
               + "[/yellow]")
        raise typer.Exit(0)
    if dedicated_egress_ip is False and not yes:
        _confirm_egress_release(vpc_id)
    try:
        v = client.patch(f"/v1/vpcs/{vpc_id}", json=body)
    except client.APIError as e:
        msg = _egress_error(e) if dedicated_egress_ip is not None else e.detail
        _error(msg)
        raise typer.Exit(1)
    if dedicated_egress_ip is not None and (
        not isinstance(v, dict) or v.get("dedicated_egress_ip") is not dedicated_egress_ip
    ):
        _error(_EGRESS_UNSUPPORTED)
        raise typer.Exit(1)
    label = v.get("name", vpc_id) if isinstance(v, dict) else vpc_id
    rprint("[green]✓[/green] " + tr("VPC updated: [bold]{name}[/bold]").format(name=label))
    if dedicated_egress_ip is not None:
        rprint("  " + tr("Internet egress: {egress}").format(egress=fmt_vpc_egress(v)))


def _confirm_egress_release(vpc_id: str) -> None:
    """Confirmation de la désactivation : l'IP de sortie est perdue sans retour."""
    ip = None
    try:
        current = client.get(f"/v1/vpcs/{vpc_id}")
    except client.APIError:
        current = None  # le PATCH dira ce qu'il en est (404, droits…)
    if isinstance(current, dict):
        ip = current.get("egress_ip")
        if not current.get("dedicated_egress_ip") and not ip:
            return  # option déjà inactive et aucune IP tenue : rien à perdre
    which = (tr("IP {ip} of VPC {vpc}") if ip
             else tr("The dedicated egress IP of VPC {vpc}")).format(ip=ip, vpc=vpc_id)
    rprint("[yellow]" + tr(
        "{which} will return to the pool AT ONCE, with no grace period: it is lost "
        "and cannot be recovered (enabling the option again allocates another IP). "
        "The VPC goes back to the shared internet egress (TCP 25 blocked): think of "
        "the partners that filter on this IP.").format(which=which) + "[/yellow]")
    if not typer.confirm(tr("Disable the dedicated egress IP?")):
        raise typer.Abort()
