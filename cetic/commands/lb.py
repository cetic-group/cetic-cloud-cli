"""cetic lb : load balancers CETIC Cloud."""

from pathlib import Path

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._catalog import render_compute_plans
from cetic.commands._gateway import (
    render_acme_providers,
    cert_expiry_label,
    network_label,
    read_cert_pair,
    read_error_page,
    table_view,
    target_label,
    validate_created_replica_count,
)
from cetic.commands._render import render_list, render_one, filter_region
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud Load Balancers"))
backend_app = typer.Typer(help=tr("Backends of an LB listener"))
listener_app = typer.Typer(help=tr("Listeners of an LB (add, certificate rotation)"))
app.add_typer(backend_app, name="backend")
app.add_typer(listener_app, name="listener")


@app.command(help=tr("List the available Load Balancer plans (lb-small/medium/large)."))
def plans() -> None:
    render_compute_plans(kind="lb", title=tr("Load Balancer plans"))

_LB_PLANS = ("small", "medium", "large")
_LB_PROTOCOLS = ("tcp", "http", "https")
_LB_ALGORITHMS = ("roundrobin", "leastconn", "source", "random")
# `custom` = certificat fourni par le client (#1579) : il ne se renouvelle
# pas tout seul, on le remplace avec `cetic lb listener rotate-cert`.
_ACME_CHALLENGES = ("http01", "dns01", "custom")

# Type de cible d'un backend → champ de l'API. Un scale set est UNE cible
# dynamique : toutes ses instances en service reçoivent le trafic, y compris
# celles ajoutées plus tard. Il ne faut surtout pas le développer en N backends.
_BACKEND_TARGETS = {
    "container": "container_id",
    "vm": "vm_instance_id",
    "ctss": "container_scale_set_id",
    "vmss": "vm_scale_set_id",
}
_BACKEND_FORMAT = tr(
    "container:UUID:PORT[:WEIGHT], vm:UUID:PORT[:WEIGHT], "
    "ctss:UUID:PORT[:WEIGHT] (container scale set) or "
    "vmss:UUID:PORT[:WEIGHT] (VM scale set)"
)


def _parse_backend_spec(spec: str) -> dict:
    """container|vm|ctss|vmss:UUID:PORT[:WEIGHT] → dict backend API.

    Lève ValueError avec un message clair en français si le format est invalide.
    """
    parts = spec.split(":")
    if len(parts) not in (3, 4):
        raise ValueError(tr("Invalid backend \"{spec}\". Expected format: {format}.").format(
            spec=spec, format=_BACKEND_FORMAT))
    kind, uuid_, port_str = parts[0], parts[1], parts[2]
    if kind not in _BACKEND_TARGETS:
        raise ValueError(tr(
            "Backend \"{spec}\": the type must be \"container\", \"vm\", \"ctss\" or \"vmss\"."
        ).format(spec=spec))
    if not uuid_:
        raise ValueError(tr("Backend \"{spec}\": missing UUID.").format(spec=spec))
    try:
        port = int(port_str)
    except ValueError:
        raise ValueError(tr("Backend \"{spec}\": invalid port \"{port}\".").format(
            spec=spec, port=port_str))
    if not (1 <= port <= 65535):
        raise ValueError(tr("Backend \"{spec}\": port must be between 1 and 65535.").format(
            spec=spec))
    out: dict = {"port": port, "weight": 1}
    if len(parts) == 4:
        try:
            weight = int(parts[3])
        except ValueError:
            raise ValueError(tr("Backend \"{spec}\": invalid weight \"{weight}\".").format(
                spec=spec, weight=parts[3]))
        if not (0 <= weight <= 256):
            raise ValueError(tr("Backend \"{spec}\": weight must be between 0 and 256.").format(
                spec=spec))
        out["weight"] = weight
    out[_BACKEND_TARGETS[kind]] = uuid_
    return out


def _build_listener(
    *,
    protocol: str,
    port: int,
    algorithm: str,
    backends: list[str],
    domain: str | None,
    acme_challenge: str | None,
    acme_dns_provider: str | None,
    acme_dns_credentials: list[str],
    cert_file: Path | None,
    key_file: Path | None,
) -> dict[str, object]:
    """Corps d'un listener (création du LB ou ajout) ; ValueError si incohérent."""
    if protocol not in _LB_PROTOCOLS:
        raise ValueError(tr("--listener-protocol must be one of {values}.").format(
            values=", ".join(_LB_PROTOCOLS)))
    if algorithm not in _LB_ALGORITHMS:
        raise ValueError(tr("--algorithm must be one of {values}.").format(
            values=", ".join(_LB_ALGORITHMS)))
    listener: dict[str, object] = {
        "protocol": protocol,
        "listen_port": port,
        "algorithm": algorithm,
    }
    parsed = [_parse_backend_spec(b) for b in backends]
    if parsed:
        listener["backends"] = parsed

    if (cert_file or key_file) and acme_challenge != "custom":
        raise ValueError(tr("--cert-file/--key-file require --acme-challenge custom."))
    if acme_challenge is None:
        if domain:
            listener["domain"] = domain
        return listener

    if acme_challenge not in _ACME_CHALLENGES:
        raise ValueError(tr("--acme-challenge must be one of {values}.").format(
            values=", ".join(_ACME_CHALLENGES)))
    if protocol != "https":
        raise ValueError(tr("--acme-challenge requires an https listener."))
    if not domain:
        # Pour un certificat client, l'API accepterait l'absence de domaine,
        # mais n'en vérifierait alors pas les noms : on l'exige.
        raise ValueError(tr("--acme-challenge requires --domain."))
    listener["domain"] = domain
    listener["acme_challenge"] = acme_challenge
    if acme_challenge == "custom":
        listener.update(read_cert_pair(cert_file, key_file))
    elif acme_challenge == "dns01":
        if not acme_dns_provider:
            raise ValueError(tr(
                "the dns01 challenge requires --acme-dns-provider "
                "(see cetic lb acme-providers)."
            ))
        if not acme_dns_credentials:
            raise ValueError(tr(
                "the dns01 challenge requires at least one --acme-dns-credential KEY=VALUE."
            ))
        listener["acme_dns_provider"] = acme_dns_provider
        listener["acme_dns_credentials"] = _parse_credentials(acme_dns_credentials)
    return listener


def _parse_credentials(entries: list[str]) -> dict[str, str]:
    """["api_token=xxx", ...] → {"api_token": "xxx"} ; ValueError si pas de '='."""
    out: dict[str, str] = {}
    for raw in entries:
        if "=" not in raw:
            raise ValueError(tr(
                "Invalid credential \"{raw}\". Expected format: KEY=VALUE.").format(raw=raw))
        key, value = raw.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError(tr("Credential \"{raw}\": missing key.").format(raw=raw))
        out[key] = value
    return out


@app.command(name="list", help=tr("List the load balancers."))
def list_lbs(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    try:
        items = client.get("/v1/load-balancers", params={"region": region} if region else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    items = filter_region(items, region)  # l'API ignore ?region=
    rows = [
        {"id": lb["id"], "name": lb["name"], "region": lb["region"],
         "plan": lb.get("plan") or "-",
         "replica_count": lb.get("replica_count", 2),
         "status": lb["status"],
         "vip": lb.get("vip_address") or "-",
         "public_ip": lb.get("public_ip_address") or "-"}
        for lb in items
    ]
    render_list(rows, title=f"Load Balancers ({len(rows)})",
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         ("plan", "Plan"), ("replica_count", "Instances"),
                         ("status", tr("Status")), ("vip", tr("Private VIP")),
                         ("public_ip", tr("Public IP"))])


@app.command(help=tr("Details of a load balancer."))
def get(lb_id: str = typer.Argument(...)) -> None:
    try:
        lb = client.get(f"/v1/load-balancers/{lb_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    if config.get_output() != "table":
        # JSON/YAML : la ressource telle que l'API la renvoie (page HTML comprise).
        render_one(lb, title=f"LB {lb.get('name', lb_id)}")
        return
    view = table_view(lb)
    view["network"] = network_label(lb)
    render_one(view, title=f"LB {lb.get('name', lb_id)}")
    listeners = lb.get("listeners") or []
    if listeners:
        rows = [
            {"id": ls.get("id"), "protocol": ls.get("protocol"),
             "listen_port": ls.get("listen_port"), "algorithm": ls.get("algorithm"),
             "domain": ls.get("domain") or "-",
             "cert": (tr("your certificate") if ls.get("acme_challenge") == "custom"
                      else ls.get("acme_status") or "-"),
             "expires": cert_expiry_label(ls.get("tls_cert_not_after")),
             "backends": str(len(ls.get("backends") or []))}
            for ls in listeners
        ]
        render_list(rows, title=f"Listeners ({len(rows)})",
                    columns=[("id", "ID"), ("protocol", "Proto"),
                             ("listen_port", "Port"), ("algorithm", "Algo"),
                             ("domain", tr("Domain")), ("cert", "Cert"),
                             ("expires", tr("Expires on")), ("backends", "Backends")])
        backends = [
            {"listener": f"{ls.get('protocol')}:{ls.get('listen_port')}",
             "id": b.get("id"), "target": target_label(b),
             "port": b.get("port"), "weight": b.get("weight")}
            for ls in listeners for b in (ls.get("backends") or [])
        ]
        if backends:
            render_list(backends, title=f"Backends ({len(backends)})",
                        columns=[("listener", "Listener"), ("id", "ID"),
                                 ("target", tr("Target")), ("port", "Port"),
                                 ("weight", tr("Weight"))])


@app.command(help=tr(
    "Create a load balancer, optionally with an HTTPS listener + Let's Encrypt.\n\n"
    "The plan sets the capacity of each instance. The number of instances is "
    "chosen at creation: 1 without redundancy or 2 for high availability.\n\n"
    "A single listener can be defined at creation with `--listener-protocol` + "
    "`--listener-port` (both required together), with its backends (`--backend`, "
    "repeatable) and, for an `https` listener, a Let's Encrypt certificate "
    "(`--domain` + `--acme-challenge`).\n\n"
    "Examples:\n\n"
    "  # Bare LB (add listeners with Terraform for multi-listener topologies)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid>\n\n"
    "  # LB with an HTTPS listener + Let's Encrypt cert (HTTP-01 validation)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
    "    --listener-protocol https --listener-port 443 \\\n"
    "    --domain www.example.com --acme-challenge http01 \\\n"
    "    --backend container:<ct-uuid>:8080\n\n"
    "  # DNS-01 validation (provider + credentials required)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
    "    --listener-protocol https --listener-port 443 \\\n"
    "    --domain www.example.com --acme-challenge dns01 \\\n"
    "    --acme-dns-provider cloudflare --acme-dns-credential api_token=xxx\n\n"
    "  # Your own certificate, in front of a scale set (dynamic target)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
    "    --listener-protocol https --listener-port 443 --domain www.example.com \\\n"
    "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem \\\n"
    "    --backend vmss:<vmss-uuid>:8080\n\n"
    "More listeners are added later with `cetic lb listener add`."
))
def create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Load balancer name (1-100 chars).")),
    region: str = typer.Option(..., "--region", "-r", help=tr("Region: RNN, PAR or ABJ.")),
    vnet_id: str = typer.Option(..., "--vnet", help=tr("UUID of the VNet hosting the VIP.")),
    replica_count: int = typer.Option(
        2, "--replica-count", min=1, max=2,
        help=tr("1 instance without redundancy, or 2 for high availability (default). "
                 "Immutable after creation."),
    ),
    plan: str = typer.Option(
        "small", "--plan", "-p",
        help=tr(
            "LB capacity plan: small (default), medium or large. "
            "See cetic lb plans for the capacities and prices of the catalog. "
            "Immutable plan: changing the plan later means recreating the LB."
        ),
    ),
    public_ip_id: str | None = typer.Option(
        None, "--public-ip",
        help=tr("UUID of a public IP to attach (same region). Omit it for an internal-only LB."),
    ),
    tag: list[str] = typer.Option(  # noqa: B008 (Typer pattern)
        None, "--tag",
        help=tr("Free-form tag, repeatable (`--tag web --tag env:prod`)."),
    ),
    # Listener (optionnel, un seul définissable via flags)
    listener_protocol: str | None = typer.Option(None, "--listener-protocol",
        help=tr("Listener protocol: tcp, http or https.")),
    listener_port: int | None = typer.Option(None, "--listener-port", min=1, max=65535,
        help=tr("Listening port of the listener.")),
    algorithm: str = typer.Option("roundrobin", "--algorithm",
        help=tr("Algorithm: roundrobin, leastconn, source or random.")),
    backend: list[str] = typer.Option(None, "--backend",  # noqa: B008
        help=tr("Backend, repeatable. Format: {format}. A scale set is a dynamic target "
                "(its new instances receive the traffic).").format(format=_BACKEND_FORMAT)),
    # Certificat Let's Encrypt (listener https uniquement)
    domain: str | None = typer.Option(None, "--domain",
        help=tr("Domain of the Let's Encrypt certificate (e.g. www.example.com).")),
    acme_challenge: str | None = typer.Option(None, "--acme-challenge",
        help=tr("Certificate: http01 or dns01 (Let's Encrypt), or custom (your "
                "certificate, with --cert-file and --key-file).")),
    acme_dns_provider: str | None = typer.Option(None, "--acme-dns-provider",
        help=tr("DNS provider for dns01 (see cetic lb acme-providers; e.g. cloudflare, "
                "ionos (prefix + secret fields)).")),
    acme_dns_credential: list[str] = typer.Option(None, "--acme-dns-credential",  # noqa: B008
        help=tr("DNS credential, repeatable. Format: KEY=VALUE (e.g. api_token=xxx).")),
    cert_file: Path | None = typer.Option(None, "--cert-file", exists=True, dir_okay=False,  # noqa: B008
        help=tr("PEM certificate (+ chain) for --acme-challenge custom.")),
    key_file: Path | None = typer.Option(None, "--key-file", exists=True, dir_okay=False,  # noqa: B008
        help=tr("UNENCRYPTED PEM private key for --acme-challenge custom.")),
) -> None:
    if plan not in _LB_PLANS:
        rprint("[red]" + tr("Error: --plan must be one of {values}.").format(
            values=", ".join(_LB_PLANS)) + "[/red]")
        raise typer.Exit(1)

    backend = backend or []
    acme_dns_credential = acme_dns_credential or []

    # Listener : protocole et port vont par paire.
    if bool(listener_protocol) != bool(listener_port):
        rprint("[red]" + tr("Error: --listener-protocol and --listener-port must be "
                            "passed together.") + "[/red]")
        raise typer.Exit(1)

    listener_dict: dict[str, object] | None = None
    if listener_protocol and listener_port:
        try:
            listener_dict = _build_listener(
                protocol=listener_protocol, port=listener_port, algorithm=algorithm,
                backends=backend, domain=domain, acme_challenge=acme_challenge,
                acme_dns_provider=acme_dns_provider,
                acme_dns_credentials=acme_dns_credential,
                cert_file=cert_file, key_file=key_file,
            )
        except ValueError as e:
            rprint("[red]" + tr("Error: {detail}").format(detail=e) + "[/red]")
            raise typer.Exit(1)

    body: dict[str, object] = {
        "name": name,
        "region": region,
        "plan": plan,
        "replica_count": replica_count,
        "vnet_id": vnet_id,
    }
    if public_ip_id:
        body["public_ip_id"] = public_ip_id
    if tag:
        body["tags"] = list(tag)
    if listener_dict is not None:
        body["listeners"] = [listener_dict]
    try:
        lb = client.post("/v1/load-balancers", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    try:
        validate_created_replica_count(lb, replica_count)
    except ValueError as exc:
        rprint("[red]" + tr("Error: {detail}").format(detail=exc) + "[/red]")
        raise typer.Exit(1) from exc
    rprint("[green]✓[/green] " + tr("LB created: {id} (plan: {plan}, status: {status})").format(
        id=f"[bold]{lb['id']}[/bold]", plan=lb.get("plan", plan),
        status=lb.get("status", "provisioning")))


@app.command(help=tr(
    "UP/DOWN state of the backends of an LB (real-time state).\n\n"
    "For a scale set target, the row counts its instances in service "
    "(\"2/3\": 2 instances in service out of 3)."))
def health(lb_id: str = typer.Argument(...)) -> None:
    try:
        h = client.get(f"/v1/load-balancers/{lb_id}/health")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    if config.get_output() != "table" or not isinstance(h, dict):
        render_one(h if isinstance(h, dict) else {"health": h}, title=tr("Backend health"))
        return
    rows = [
        {"backend": backend_id, "status": (info or {}).get("status") or "-",
         "check": (info or {}).get("check_status") or "-",
         "instances": (f"{info['instances_up']}/{info['instances_total']}"
                       if info and "instances_total" in info else "-")}
        for backend_id, info in h.items()
    ]
    render_list(rows, title=tr("Backend health ({count})").format(count=len(rows)),
                columns=[("backend", "Backend"), ("status", tr("State")),
                         ("check", "Check"), ("instances", tr("Instances in service"))])


@app.command(help=tr(
    "Change a load balancer (name, unavailability page).\n\n"
    "Examples:\n\n"
    "  cetic lb update <lb> --error-page-file maintenance.html\n"
    "  cetic lb update <lb> --reset-error-page"))
def update(
    lb_id: str = typer.Argument(...),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name.")),
    error_page_file: Path | None = typer.Option(  # noqa: B008
        None, "--error-page-file", exists=True, dir_okay=False,
        help=tr("HTML unavailability page, served when no backend answers "
                "(7 KiB max, UTF-8)."),
    ),
    reset_error_page: bool = typer.Option(
        False, "--reset-error-page", help=tr("Restore the default unavailability page."),
    ),
) -> None:
    if error_page_file and reset_error_page:
        rprint("[red]" + tr("Error: --error-page-file and --reset-error-page are mutually "
                        "exclusive.") + "[/red]")
        raise typer.Exit(1)
    body: dict[str, object] = {}
    if name:
        body["name"] = name
    if error_page_file:
        try:
            body["custom_error_page_html"] = read_error_page(error_page_file)
        except ValueError as e:
            rprint("[red]" + tr("Error: {detail}").format(detail=e) + "[/red]")
            raise typer.Exit(1)
    elif reset_error_page:
        # Présence du champ à null = retour à la page par défaut.
        body["custom_error_page_html"] = None
    if not body:
        rprint("[red]" + tr("Error: nothing to change (--name, --error-page-file or "
                            "--reset-error-page).") + "[/red]")
        raise typer.Exit(1)
    try:
        client.patch(f"/v1/load-balancers/{lb_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Load balancer updated."))


@app.command(help=tr("Delete an LB."))
def delete(
    lb_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Do not ask for confirmation")),
) -> None:
    if not yes and not typer.confirm(tr("Delete LB {id}?").format(id=lb_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/load-balancers/{lb_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("LB deleted."))


@app.command(name="attach-ip", help=tr("Attach a public IP to an LB (floating address)."))
def attach_ip(
    lb_id: str = typer.Argument(...),
    ip_id: str = typer.Argument(..., help=tr("UUID of the public IP to attach")),
) -> None:
    try:
        client.post(f"/v1/load-balancers/{lb_id}/attach-ip", json={"public_ip_id": ip_id})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("IP attachment requested."))


@app.command(name="detach-ip", help=tr("Detach the public IP from the LB."))
def detach_ip(lb_id: str = typer.Argument(...)) -> None:
    try:
        client.post(f"/v1/load-balancers/{lb_id}/detach-ip")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("IP detachment requested."))


# ---------------------------------------------------------------------------
# ACME / Let's Encrypt
# ---------------------------------------------------------------------------


@app.command(name="acme-providers", help=tr("List the DNS-01 providers supported for Let's Encrypt certificates."))
def acme_providers() -> None:
    try:
        data = client.get("/v1/load-balancers/acme/dns-providers")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    # Forme de sortie d'avant la factorisation : `key` / `fields`.
    render_acme_providers(data, cle="key", identifiants="fields", titre=tr("DNS-01 providers"))


@app.command(name="acme-retry", help=tr(
    "Retry issuing the Let's Encrypt certificate of an HTTPS listener.\n\n"
    "For a listener that uses your own certificate, use "
    "`cetic lb listener rotate-cert`."))
def acme_retry(
    lb_id: str = typer.Argument(...),
    listener_id: str = typer.Argument(...),
) -> None:
    try:
        client.post(
            f"/v1/load-balancers/{lb_id}/listeners/{listener_id}/acme/retry"
        )
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        if e.status_code == 409:
            rprint("[yellow]" + tr("To replace your certificate: cetic lb listener "
                                   "rotate-cert LB LISTENER --cert-file ... --key-file ...")
                   + "[/yellow]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Certificate reissue requested."))


# ---------------------------------------------------------------------------
# Listeners
# ---------------------------------------------------------------------------


@listener_app.command(name="add", help=tr(
    "Add a listener to an existing load balancer.\n\n"
    "Example (your certificate):\n\n"
    "  cetic lb listener add <lb> --protocol https --port 443 --domain www.example.com \\\n"
    "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem \\\n"
    "    --backend ctss:<scale-set-uuid>:8080"))
def listener_add(
    lb_id: str = typer.Argument(...),
    protocol: str = typer.Option(..., "--protocol", help=tr("tcp, http or https.")),
    port: int = typer.Option(..., "--port", min=1, max=65535, help=tr("Listening port.")),
    algorithm: str = typer.Option("roundrobin", "--algorithm",
        help=tr("Algorithm: roundrobin, leastconn, source or random.")),
    backend: list[str] = typer.Option(None, "--backend",  # noqa: B008
        help=tr("Backend, repeatable. Format: {format}.").format(format=_BACKEND_FORMAT)),
    domain: str | None = typer.Option(None, "--domain", help=tr("Certificate domain.")),
    acme_challenge: str | None = typer.Option(None, "--acme-challenge",
        help=tr("http01 or dns01 (Let's Encrypt), or custom (your certificate).")),
    acme_dns_provider: str | None = typer.Option(None, "--acme-dns-provider",
        help=tr("DNS provider for dns01 (see cetic lb acme-providers).")),
    acme_dns_credential: list[str] = typer.Option(None, "--acme-dns-credential",  # noqa: B008
        help=tr("DNS credential, repeatable. Format: KEY=VALUE.")),
    cert_file: Path | None = typer.Option(None, "--cert-file", exists=True, dir_okay=False,  # noqa: B008
        help=tr("PEM certificate (+ chain) for --acme-challenge custom.")),
    key_file: Path | None = typer.Option(None, "--key-file", exists=True, dir_okay=False,  # noqa: B008
        help=tr("UNENCRYPTED PEM private key for --acme-challenge custom.")),
) -> None:
    try:
        body = _build_listener(
            protocol=protocol, port=port, algorithm=algorithm, backends=backend or [],
            domain=domain, acme_challenge=acme_challenge,
            acme_dns_provider=acme_dns_provider,
            acme_dns_credentials=acme_dns_credential or [],
            cert_file=cert_file, key_file=key_file,
        )
    except ValueError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e) + "[/red]")
        raise typer.Exit(1)
    try:
        client.post(f"/v1/load-balancers/{lb_id}/listeners", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Listener {listener} added.").format(
        listener=f"{protocol}:{port}"))


@listener_app.command(name="rotate-cert", help=tr(
    "Replace the certificate of an HTTPS listener with yours.\n\n"
    "Used to rotate a certificate you provided (it does not renew by itself), "
    "or to replace a Let's Encrypt certificate with yours. The certificate is "
    "checked on upload: matching key, validity, covered name."))
def listener_rotate_cert(
    lb_id: str = typer.Argument(...),
    listener_id: str = typer.Argument(...),
    cert_file: Path = typer.Option(..., "--cert-file", exists=True, dir_okay=False,  # noqa: B008
        help=tr("New PEM certificate (+ chain).")),
    key_file: Path = typer.Option(..., "--key-file", exists=True, dir_okay=False,  # noqa: B008
        help=tr("Matching UNENCRYPTED PEM private key.")),
) -> None:
    try:
        body = read_cert_pair(cert_file, key_file)
    except ValueError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e) + "[/red]")
        raise typer.Exit(1)
    try:
        lb = client.post(
            f"/v1/load-balancers/{lb_id}/listeners/{listener_id}/acme/retry", json=body,
        )
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    listener = next((ls for ls in (lb or {}).get("listeners") or []
                     if ls.get("id") == listener_id), {})
    expires = cert_expiry_label(listener.get("tls_cert_not_after"))
    rprint("[green]✓[/green] " + tr("Certificate replaced (expires on {date}).").format(date=expires))


# ---------------------------------------------------------------------------
# Backends d'un listener
# ---------------------------------------------------------------------------


@backend_app.command(name="add", help=tr(
    "Add a backend to a listener: container, VM or scale set.\n\n"
    "A scale set is ONE dynamic target: all its instances in service receive "
    "the traffic, including those added later."))
def backend_add(
    lb_id: str = typer.Argument(...),
    listener_id: str = typer.Argument(...),
    container: str | None = typer.Option(None, "--container", help=tr("UUID of a backend container")),
    vm: str | None = typer.Option(None, "--vm", help=tr("UUID of a backend VM")),
    container_scale_set: str | None = typer.Option(
        None, "--container-scale-set",
        help=tr("UUID of a container scale set (dynamic target)")),
    vm_scale_set: str | None = typer.Option(
        None, "--vm-scale-set", help=tr("UUID of a VM scale set (dynamic target)")),
    port: int = typer.Option(..., "--port", min=1, max=65535, help=tr("Listening port of the backend")),
    weight: int = typer.Option(1, "--weight", min=0, max=256, help=tr("Weight (0-256, default 1)")),
) -> None:
    targets = {
        "container_id": container,
        "vm_instance_id": vm,
        "container_scale_set_id": container_scale_set,
        "vm_scale_set_id": vm_scale_set,
    }
    chosen = {k: v for k, v in targets.items() if v}
    if len(chosen) != 1:
        rprint("[red]" + tr("Error: pass exactly one of --container, --vm, "
                            "--container-scale-set or --vm-scale-set.") + "[/red]")
        raise typer.Exit(1)
    body: dict[str, object] = {"port": port, "weight": weight, **chosen}
    try:
        client.post(
            f"/v1/load-balancers/{lb_id}/listeners/{listener_id}/backends",
            json=body,
        )
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Backend added."))


@backend_app.command(name="update", help=tr("Change the port and/or the weight of a backend."))
def backend_update(
    lb_id: str = typer.Argument(...),
    listener_id: str = typer.Argument(...),
    backend_id: str = typer.Argument(...),
    port: int | None = typer.Option(None, "--port", min=1, max=65535, help=tr("New port")),
    weight: int | None = typer.Option(None, "--weight", min=0, max=256, help=tr("New weight (0-256)")),
) -> None:
    body: dict[str, object] = {}
    if port is not None:
        body["port"] = port
    if weight is not None:
        body["weight"] = weight
    if not body:
        rprint("[red]" + tr("Error: pass --port and/or --weight.") + "[/red]")
        raise typer.Exit(1)
    try:
        client.patch(
            f"/v1/load-balancers/{lb_id}/listeners/{listener_id}/backends/{backend_id}",
            json=body,
        )
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Backend updated."))


@backend_app.command(name="remove", help=tr("Remove a backend from a listener."))
def backend_remove(
    lb_id: str = typer.Argument(...),
    listener_id: str = typer.Argument(...),
    backend_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Do not ask for confirmation")),
) -> None:
    if not yes and not typer.confirm(tr("Remove backend {id}?").format(id=backend_id)):
        raise typer.Abort()
    try:
        client.delete(
            f"/v1/load-balancers/{lb_id}/listeners/{listener_id}/backends/{backend_id}"
        )
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Backend removed."))
