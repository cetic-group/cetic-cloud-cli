"""cetic appgw — Application Gateways L7 CETIC Cloud.

Gère les Application Gateways managées : aiguillage HTTP/HTTPS par
hostname + path, certificats Let's Encrypt automatiques (SNI multi-domaine),
politiques de routage (rate limit, IP allow/deny, WAF, CORS, basic auth).

Service distinct du Load Balancer L4 (`cetic lb`) :
- LB L4 : forward TCP/UDP brut (Postgres, gRPC, jeux)
- AppGW L7 : routage HTTP avec règles host/path et policies

Fonctionnement :
- Une gateway expose 1 IP publique flottante partagée par plusieurs
  hostnames via SNI.
- Hostnames sous-domaine auto (`<slug>-<id8>.app.cloud.cetic-group.com`) ou
  custom domain (CNAME vers CETIC + validation DNS-01).
- Les politiques ont un état d’application distinct du statut de la gateway.
- Leur révocation peut fermer les connexions persistantes.
"""

from __future__ import annotations

import json
import re
from enum import Enum
from pathlib import Path
from typing import Any

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._appgw_security import policy_bail, policy_payload, prepare_policy_write, verify_policy_response
from cetic._resolve import resolve_id
from cetic.commands._catalog import render_compute_plans
from cetic.commands._gateway import (
    render_acme_providers,
    cert_expiry_label,
    legacy_cert_expiry_label,
    network_label,
    read_cert_pair,
    read_error_page,
    table_view,
    target_label,
    validate_created_replica_count,
)
from cetic.commands._render import render_list, render_one, shown, filter_region
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr

APPGW_PATH = "/v1/app-gateways"

# `custom` = certificat fourni par le client (#1579), remplacé avec
# `cetic appgw listener rotate-cert` (il ne se renouvelle pas tout seul).
_ACME_CHALLENGES = ("http01", "dns01", "custom")


def _parse_credentials(entries: list[str]) -> dict[str, str]:
    """["api_token=xxx", ...] → {"api_token": "xxx"} ; ValueError si pas de '='."""
    out: dict[str, str] = {}
    for raw in entries:
        if "=" not in raw:
            raise ValueError(
                tr('Invalid credential "{raw}". Expected format: KEY=VALUE.').format(raw=raw)
            )
        key, value = raw.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError(tr('Credential "{raw}": missing key.').format(raw=raw))
        out[key] = value
    return out

app = typer.Typer(help=tr("L7 Application Gateways: managed HTTP/HTTPS routing"))
listener_app = typer.Typer(help=tr("Listeners (hostnames + SNI certificates)"))
tg_app = typer.Typer(help=tr("Target groups (backend pools + health check)"))
tg_member_app = typer.Typer(help=tr("Members of a target group (container / VM / IP)"))
route_app = typer.Typer(help=tr("Routes (host+path conditions to target group + policies)"))

app.add_typer(listener_app, name="listener")
app.add_typer(tg_app, name="tg")
tg_app.add_typer(tg_member_app, name="member")
app.add_typer(route_app, name="route")
cache_app = typer.Typer(help=tr("Public HTTP cache of the gateway"))
app.add_typer(cache_app, name="cache")


class CacheMode(str, Enum):
    off = "off"
    respect = "respect"
    force = "force"


def _cache_route_payload(
    mode: CacheMode | None, ttl: int | None, maximum: int | None,
    cookies: list[str] | None, debug: bool | None,
) -> dict[str, Any]:
    """Ne transmet que les politiques explicitement fournies pour la route."""
    payload: dict[str, Any] = {}
    if mode is not None:
        payload["cache_mode"] = mode.value
    if ttl is not None:
        payload["cache_default_ttl_s"] = ttl
    if maximum is not None:
        payload["cache_max_ttl_s"] = maximum
    if cookies is not None:
        payload["cache_bypass_cookies"] = [value.strip() for value in cookies if value.strip()]
    if debug is not None:
        payload["cache_debug_headers"] = debug
    return payload


@cache_app.command(name="show", help=tr("Show the plan template, the statistics and the last purge."))
def cache_show(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        result = client.get(f"{APPGW_PATH}/{gid}/cache")
    except client.APIError as exc:
        raise _bail(exc) from exc
    render_one(result, title=tr("HTTP cache"))


@cache_app.command(name="purge", help=tr("Schedule a purge of the provisioned instances. Follow its result with cache show."))
def cache_purge(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        result = client.post(f"{APPGW_PATH}/{gid}/cache/purge", json={})
    except client.APIError as exc:
        raise _bail(exc) from exc
    render_one(result, title=tr("Cache purge"))



@app.command(help=tr("List the Application Gateway plans (appgw-small/medium/large)."))
def plans() -> None:
    render_compute_plans(kind="appgw", title=tr("Application Gateway plans"))


# ---------------------------------------------------------------------------
# Helpers internes
# ---------------------------------------------------------------------------


def _format_api_error(e: client.APIError) -> str:
    """Localise les erreurs API en messages français lisibles."""
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient permissions for this operation.")
    if e.status_code == 404:
        return tr("Resource not found.")
    if e.status_code == 409:
        detail = (e.detail or "").lower()
        if "quota" in detail or "max_app_gateways" in detail or "limit" in detail:
            return tr(
                "Quota reached: Application Gateway limit exceeded for this tenant. "
                "Request an increase with `cetic quota request`."
            )
        return tr("Conflict: {detail}").format(detail=e.detail)
    if e.status_code == 422:
        return tr("Invalid parameters: {detail}").format(detail=e.detail)
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return e.detail or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    """Affiche le message localisé puis renvoie un Exit(1) à propager."""
    rprint("[red]" + tr("Error: {message}").format(message=_format_api_error(e)) + "[/red]")
    return typer.Exit(1)


def _resolve_appgw(id_or_name: str) -> str:
    return resolve_id(APPGW_PATH, id_or_name)


def _status_color(status: str) -> str:
    """Couleur Rich selon l'état d'une gateway / backend."""
    s = (status or "").lower()
    if s in ("active", "running", "up", "issued"):
        return "green"
    if s in ("error", "failed", "down"):
        return "red"
    if s in ("creating", "deleting", "pending", "transient"):
        return "yellow"
    return "white"


def _format_health_status(status: str) -> str:
    """N'annonce jamais un membre sain sans mesure UP explicite."""
    labels = {
        "UP": ("green", tr("Healthy (UP)")),
        "DOWN": ("red", tr("Down (DOWN)")),
        "MAINT": ("yellow", tr("In maintenance")),
        "no_check": ("yellow", tr("Not monitored")),
        "unknown": ("yellow", tr("State unavailable")),
    }
    color, label = labels.get(status, labels["unknown"])
    return f"[{color}]{label}[/{color}]"


# ---------------------------------------------------------------------------
# Top-level : list / get / create / delete / attach-ip / detach-ip / health
# ---------------------------------------------------------------------------


@app.command(name="list", help=tr(
        "List the Application Gateways of the tenant.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw list\n"
        "  cetic appgw list --region RNN"
    ))
def list_gateways(
    region: str | None = typer.Option(
        None, "--region", "-r", help=tr("Filter by region (e.g. RNN, PAR, ABJ)")
    ),
) -> None:
    try:
        items = client.get(APPGW_PATH, params={"region": region} if region else None)
    except client.APIError as e:
        raise _bail(e) from e
    items = filter_region(items, region)  # l'API ignore ?region=
    rows = [
        {
            "id": gw["id"],
            "name": gw["name"],
            "region": gw.get("region", "-"),
            "plan": gw.get("plan", "-"),
            "replica_count": gw.get("replica_count", 2),
            "status": gw.get("status", "-"),
            "public_ip": gw.get("public_ip_address") or "-",
            "listeners": str(gw.get("listener_count", "-")),
            "routes": str(gw.get("route_count", "-")),
        }
        for gw in items
    ]
    render_list(
        rows,
        title=f"Application Gateways ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("region", tr("Region")),
            ("plan", "Plan"),
            ("replica_count", tr("Instances")),
            ("status", tr("Status")),
            ("public_ip", tr("Public IP")),
            ("listeners", "Listeners"),
            ("routes", "Routes"),
        ],
    )


@app.command(help=tr(
        "Show the details of an Application Gateway.\n"
        "\n"
        "Accepts a UUID or a name (resolved automatically)."
    ))
def get(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        gw = client.get(f"{APPGW_PATH}/{gid}")
    except client.APIError as e:
        raise _bail(e) from e
    if config.get_output() != "table":
        # JSON/YAML : la ressource telle que l'API la renvoie (page HTML comprise).
        render_one(gw, title=f"Application Gateway {gw.get('name', gid)}")
        return
    view = table_view(gw)
    view["network"] = network_label(gw)
    render_one(view, title=f"Application Gateway {gw.get('name', gid)}")


@app.command(help=tr(
        "Change the plan, the cache or the unavailability page of an Application Gateway.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw update web-edge --error-page-file maintenance.html\n"
        "  cetic appgw update web-edge --reset-error-page\n"
        "  cetic appgw update web-edge --plan appgw-medium --cache-enabled"
    ))
def update(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    plan: str | None = typer.Option(
        None, "--plan", "-p", help=tr("Plan of the gateway; also adjusts the cache template."),
    ),
    error_page_file: Path | None = typer.Option(  # noqa: B008
        None, "--error-page-file", exists=True, dir_okay=False,
        help=tr("HTML unavailability page, served when no backend responds "
                "(7 KiB max, UTF-8)."),
    ),
    reset_error_page: bool = typer.Option(
        False, "--reset-error-page", help=tr("Restore the default unavailability page."),
    ),
    cache_enabled: bool | None = typer.Option(None, "--cache-enabled/--no-cache-enabled", help=tr("Enable or disable the paid HTTP cache option, sized by the plan")),
    l4_policy_file: Path | None = typer.Option(None, "--l4-policy-file", help=tr("JSON access policy file; omitted = keep.")),
    clear_l4_policy: bool = typer.Option(False, "--clear-l4-policy", help=tr("Remove this policy explicitly.")),
    l7_policy_file: Path | None = typer.Option(None, "--l7-policy-file", help=tr("JSON access policy file; omitted = keep.")),
    clear_l7_policy: bool = typer.Option(False, "--clear-l7-policy", help=tr("Remove this policy explicitly.")),
    client_ip_policy_file: Path | None = typer.Option(None, "--client-ip-policy-file", help=tr("JSON access policy file; omitted = keep.")),
    clear_client_ip_policy: bool = typer.Option(False, "--clear-client-ip-policy", help=tr("Remove this policy explicitly.")),
) -> None:
    security_policies = policy_payload(l4_policy=(l4_policy_file, clear_l4_policy), l7_policy=(l7_policy_file, clear_l7_policy), client_ip_policy=(client_ip_policy_file, clear_client_ip_policy))
    if error_page_file and reset_error_page:
        rprint("[red]" + tr("Error: --error-page-file and --reset-error-page are mutually exclusive.") + "[/red]")
        raise typer.Exit(1)
    if error_page_file:
        try:
            body: dict[str, Any] = {"custom_error_page_html": read_error_page(error_page_file)}
        except ValueError as e:
            rprint("[red]" + tr("Error: {message}").format(message=e) + "[/red]")
            raise typer.Exit(1)
    elif reset_error_page:
        # Présence du champ à null = retour à la page par défaut.
        body = {"custom_error_page_html": None}
    else:
        body = {}
    for key, value in {"plan": plan, "cache_enabled": cache_enabled}.items():
        if value is not None:
            body[key] = value
    body.update(security_policies)
    if not body:
        rprint("[red]" + tr("Error: specify --plan, --cache-enabled, --no-cache-enabled, --error-page-file, --reset-error-page or a policy option.") + "[/red]")
        raise typer.Exit(1)
    gid = _resolve_appgw(id_or_name)
    try:
        prepare_policy_write(body, gid, updating=True)
        security_response = client.patch(f"{APPGW_PATH}/{gid}", json=body)
        verify_policy_response(body, security_response)
    except client.APIError as e:
        raise (policy_bail(e) if security_policies else _bail(e)) from None
    rprint("[green]✓[/green] " + tr("Application Gateway updated."))


@app.command(help=tr(
        "Create a new Application Gateway.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw create --name web-edge --region RNN --plan small \\\n"
        "    --vnet <VNET_UUID>\n"
        "\n"
        "  cetic appgw create -n api-gw -r PAR -p medium \\\n"
        "    --vnet <VNET_UUID> --public-ip <IP_UUID>\n"
        "\n"
        "Provisioning takes about 3-5 minutes. The state goes from `creating` to `active`."
    ))
def create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Name of the gateway (slug)")),
    region: str = typer.Option(..., "--region", "-r", help=tr("Region (RNN/PAR/ABJ)")),
    replica_count: int = typer.Option(
        2, "--replica-count", min=1, max=2,
        help=tr("1 instance without redundancy, or 2 in high availability (default). "
                "Immutable after creation."),
    ),
    plan: str = typer.Option(
        "small", "--plan", "-p",
        help=tr("Pricing plan: small / medium / large"),
    ),
    # L'API déduit le VPC du VNet (`AppGwCreate` n'a pas de `vpc_id`) : --vpc
    # était obligatoire mais ignoré, et seul l'UUID est accepté pour --vnet.
    # --vpc reste accepté, masqué.
    vpc: str | None = typer.Option(None, "--vpc", hidden=True, help=tr("Ignored: the VPC is the one of the VNet")),
    vnet: str = typer.Option(..., "--vnet", help=tr("UUID of the VNet")),
    public_ip: str | None = typer.Option(
        None, "--public-ip",
        help=tr("UUID of a pre-allocated public IP to attach (optional)"),
    ),
    cache_enabled: bool | None = typer.Option(None, "--cache-enabled/--no-cache-enabled", help=tr("Enable or disable the paid HTTP cache option, sized by the plan")),
    l4_policy_file: Path | None = typer.Option(None, "--l4-policy-file", help=tr("JSON access policy file; omitted = keep.")),
    l7_policy_file: Path | None = typer.Option(None, "--l7-policy-file", help=tr("JSON access policy file; omitted = keep.")),
    client_ip_policy_file: Path | None = typer.Option(None, "--client-ip-policy-file", help=tr("JSON access policy file; omitted = keep.")),
) -> None:
    _ = vpc  # accepté pour compatibilité, sans effet
    security_policies = policy_payload(l4_policy=(l4_policy_file, False), l7_policy=(l7_policy_file, False), client_ip_policy=(client_ip_policy_file, False))
    body: dict[str, Any] = {
        "name": name,
        "region": region,
        "plan": plan,
        "replica_count": replica_count,
        "vnet_id": vnet,
    }
    if cache_enabled is not None:
        body["cache_enabled"] = cache_enabled
    if public_ip:
        body["public_ip_id"] = public_ip
    try:
        body.update(security_policies)
        prepare_policy_write(body, None, updating=False)
        gw = client.post(APPGW_PATH, json=body)
        verify_policy_response(body, gw)
    except client.APIError as e:
        raise (policy_bail(e) if security_policies else _bail(e)) from None
    try:
        validate_created_replica_count(gw, replica_count)
    except ValueError as exc:
        rprint("[red]" + tr("Error: {message}").format(message=exc) + "[/red]")
        raise typer.Exit(1) from exc
    rprint("[green]✓[/green] " + tr(
        "Application Gateway created: [bold]{id}[/bold] (provisioning in progress)"
    ).format(id=gw["id"]))
    render_one(gw, title=gw.get("name", gw["id"]))


@app.command(help=tr(
        "Delete an Application Gateway and all its associated resources.\n"
        "\n"
        "Irreversible action: the listeners, routes, target groups and members\n"
        "are destroyed; the attached public IP is released."
    ))
def delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the interactive confirmation")),
) -> None:
    gid = _resolve_appgw(id_or_name)
    if not yes and not typer.confirm(
        tr("Delete the Application Gateway {name}? This action is irreversible.").format(
            name=id_or_name)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{APPGW_PATH}/{gid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Application Gateway deleted (teardown in progress)."))


@app.command(name="attach-ip", help=tr("Attach a floating public IP to the gateway."))
def attach_ip(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    public_ip_id: str = typer.Option(
        ..., "--public-ip-id", help=tr("UUID of the public IP to attach")
    ),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        client.post(
            f"{APPGW_PATH}/{gid}/attach-ip",
            json={"public_ip_id": public_ip_id},
        )
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("IP attachment requested."))


@app.command(name="detach-ip", help=tr("Detach the public IP from the gateway (it becomes internal only again)."))
def detach_ip(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        client.post(f"{APPGW_PATH}/{gid}/detach-ip")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("IP detachment requested."))


@app.command(help=tr("Show the actually observed health of the members, per replica."))
def health(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        h = client.get(f"{APPGW_PATH}/{gid}/health")
    except client.APIError as e:
        raise _bail(e) from e

    # Les formats machine gardent le contrat API, sans table ni réécriture.
    if config.get_output() != "table" or not isinstance(h, dict):
        render_one(h, title=tr("Application Gateway health"))
        return
    # Le contrat est {appgw_id, state, replicas, backends}. L'ancienne API
    # expose déjà `backends=[]` sans observation : absence de state = indisponible.
    state = h.get("state", "unavailable")
    replicas = h.get("replicas") or []
    observed = sum(
        replica.get("available") is True
        for replica in replicas if isinstance(replica, dict)
    )
    suffix = (
        " " + tr("({observed}/{total} replicas)").format(
            observed=observed, total=len(replicas))
        if replicas else ""
    )
    if state == "available":
        rprint("[green]" + tr("Measure available{suffix}.").format(suffix=suffix) + "[/green]")
    elif state == "partial":
        rprint("[yellow]" + tr(
            "Partial measure{suffix}: members that were not observed stay undetermined."
        ).format(suffix=suffix) + "[/yellow]")
    else:
        rprint("[yellow]" + tr(
            "Measure unavailable{suffix}: no member is reported healthy without an observation."
        ).format(suffix=suffix) + "[/yellow]")

    backends = h.get("backends") or []
    rows: list[dict[str, Any]] = []
    for backend in backends:
        if not isinstance(backend, dict):
            continue
        role = {"primary": tr("Primary"), "secondary": tr("Secondary")}.get(
            backend.get("replica_role"), "-"
        )
        rows.append({
            "target_group": backend.get("target_group_id") or "-",
            "member_id": backend.get("member_id") or "-",
            "instance": backend.get("instance_key") or "-",
            "replica": role,
            "status": _format_health_status(backend.get("status", "unknown")),
        })
    if not rows:
        rprint("[yellow]" + tr("No member state measured.") + "[/yellow]")
        return
    render_list(
        rows,
        title=tr("Member health ({count} observations)").format(count=len(rows)),
        columns=[
            ("target_group", "Target group"),
            ("member_id", "Member"),
            ("instance", tr("Instance")),
            ("replica", tr("Replica")),
            ("status", tr("State")),
        ],
    )


# ---------------------------------------------------------------------------
# Sub-app : listener
# ---------------------------------------------------------------------------


@listener_app.command(name="add", help=tr(
        "Add a listener (hostname + optional Let's Encrypt certificate).\n"
        "\n"
        "Without `--acme-challenge`, the listener is created without a certificate (HTTP only, or\n"
        "SNI to configure later). To issue a Let's Encrypt certificate,\n"
        "specify the ACME challenge:\n"
        "  • http01 : validation by HTTP file (the hostname must point to the GW)\n"
        "  • dns01  : validation by DNS record (provider + credentials required)\n"
        "\n"
        "Examples:\n"
        "  # Listener without certificate\n"
        "  cetic appgw listener add web-edge --hostname myapp-xyz.app.cloud.cetic-group.com\n"
        "\n"
        "  # Let's Encrypt certificate via HTTP-01\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge http01\n"
        "\n"
        "  # Let's Encrypt certificate via DNS-01 (provider + credentials required)\n"
        "  # Supported providers: see `cetic appgw acme-providers` (e.g. cloudflare,\n"
        "  # ionos with the prefix + secret fields).\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge dns01 \\\n"
        "    --acme-dns-provider cloudflare --acme-dns-credential api_token=xxx\n"
        "\n"
        "  # Your own certificate (checked on upload: key, validity, covered name)\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem"
    ))
def listener_add(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    hostname: str = typer.Option(
        ..., "--hostname",
        help=tr("Hostname to serve (e.g. api.example.com)"),
    ),
    acme_challenge: str | None = typer.Option(
        None, "--acme-challenge",
        help=tr(
            "Certificate: http01 or dns01 (Let's Encrypt), or custom (your certificate, with --cert-file "
            "and --key-file). Without this option, no certificate is issued."
        ),
    ),
    cert_file: Path | None = typer.Option(  # noqa: B008
        None, "--cert-file", exists=True, dir_okay=False,
        help=tr("PEM certificate (+ chain) for --acme-challenge custom."),
    ),
    key_file: Path | None = typer.Option(  # noqa: B008
        None, "--key-file", exists=True, dir_okay=False,
        help=tr("UNENCRYPTED PEM private key for --acme-challenge custom."),
    ),
    acme_dns_provider: str | None = typer.Option(
        None, "--acme-dns-provider",
        help=tr("DNS provider for dns01 (see cetic appgw acme-providers)."),
    ),
    acme_dns_credential: list[str] = typer.Option(  # noqa: B008 — Typer pattern
        None, "--acme-dns-credential",
        help=tr("DNS credential, repeatable. Format: KEY=VALUE (e.g. api_token=xxx)."),
    ),
    l7_policy_file: Path | None = typer.Option(None, "--l7-policy-file", help=tr("JSON access policy file; omitted = keep.")),
) -> None:
    security_policies = policy_payload(l7_policy=(l7_policy_file, False))
    acme_dns_credential = acme_dns_credential or []

    body: dict[str, Any] = {"hostname": hostname}
    if (cert_file or key_file) and acme_challenge != "custom":
        rprint("[red]" + tr("Error: --cert-file/--key-file require --acme-challenge custom.")
               + "[/red]")
        raise typer.Exit(1)

    if acme_challenge is not None:
        if acme_challenge not in _ACME_CHALLENGES:
            rprint("[red]" + tr("Error: --acme-challenge must be one of {values}.").format(
                values=", ".join(_ACME_CHALLENGES)) + "[/red]")
            raise typer.Exit(1)
        body["acme_challenge"] = acme_challenge
        if acme_challenge == "custom":
            try:
                body.update(read_cert_pair(cert_file, key_file))
            except ValueError as e:
                rprint("[red]" + tr("Error: {message}").format(message=e) + "[/red]")
                raise typer.Exit(1)
        if acme_challenge == "dns01":
            if not acme_dns_provider:
                rprint("[red]" + tr(
                    "Error: the dns01 challenge requires --acme-dns-provider "
                    "(see cetic appgw acme-providers).") + "[/red]")
                raise typer.Exit(1)
            if not acme_dns_credential:
                rprint("[red]" + tr(
                    "Error: the dns01 challenge requires at least one "
                    "--acme-dns-credential KEY=VALUE.") + "[/red]")
                raise typer.Exit(1)
            try:
                creds = _parse_credentials(acme_dns_credential)
            except ValueError as e:
                rprint("[red]" + tr("Error: {message}").format(message=e) + "[/red]")
                raise typer.Exit(1)
            body["acme_dns_provider"] = acme_dns_provider
            body["acme_dns_credentials"] = creds

    gid = _resolve_appgw(id_or_name)
    try:
        body.update(security_policies)
        prepare_policy_write(body, gid, updating=False)
        listener = client.post(f"{APPGW_PATH}/{gid}/listeners", json=body)
        verify_policy_response(body, listener)
    except client.APIError as e:
        raise (policy_bail(e) if security_policies else _bail(e)) from None

    name = listener.get("hostname", hostname)
    if acme_challenge == "custom":
        expires = cert_expiry_label(listener.get("tls_cert_not_after"))
        rprint("[green]✓[/green] " + tr(
            "Listener added: [bold]{name}[/bold] (your certificate, expires on {expires})"
        ).format(name=name, expires=expires))
    elif acme_challenge is not None:
        rprint("[green]✓[/green] " + tr(
            "Listener added: [bold]{name}[/bold] (certificate issuance in progress, status: {status})"
        ).format(name=name, status=listener.get("acme_status", "pending")))
    else:
        rprint("[green]✓[/green] " + tr("Listener added: [bold]{name}[/bold]").format(name=name))
        rprint(
            "[yellow]" + tr("⚠ no certificate will be issued (no --acme-challenge).") + "[/yellow]"
        )


@listener_app.command(name="list", help=tr("List the listeners of a gateway."))
def listener_list(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        items = client.get(f"{APPGW_PATH}/{gid}/listeners")
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": item["id"],
            "hostname": item.get("hostname", "-"),
            "acme_challenge": item.get("acme_challenge") or "-",
            "acme_status": item.get("acme_status", "-"),
            "last_renewal": (item.get("acme_last_renewal_at") or "-")[:10],
            "expires": shown(cert_expiry_label(item.get("tls_cert_not_after")),
                             legacy_cert_expiry_label(item.get("tls_cert_not_after"))),
        }
        for item in items
    ]
    render_list(
        rows,
        title=f"Listeners ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("hostname", "Hostname"),
            ("acme_challenge", "Challenge"),
            ("acme_status", "Cert"),
            ("last_renewal", tr("Renewed on")),
            ("expires", tr("Expires on")),
        ],
    )


@listener_app.command(name="get", help=tr(
        "Show the details of a listener (local search in the list).\n"
        "\n"
        "The backend offers no singleton GET for listeners; this\n"
        "command lists the gateway then filters on the client side by UUID (a prefix\n"
        "is accepted too, if the prefix is unique)."
    ))
def listener_get(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("UUID of the listener")),
) -> None:
    gid = _resolve_appgw(id_or_name)
    listener = _find_listener(gid, listener_id)
    render_one(
        listener,
        title=f"Listener {listener.get('hostname', listener['id'])}",
    )


def _find_listener(gid: str, listener_id: str) -> dict[str, Any]:
    """Trouve un listener par UUID ou préfixe unique dans la liste API."""
    try:
        items = client.get(f"{APPGW_PATH}/{gid}/listeners")
    except client.APIError as e:
        raise _bail(e) from e
    matches = [
        item for item in items
        if item.get("id") == listener_id
        or (item.get("id") or "").startswith(listener_id)
    ]
    if not matches:
        rprint("[red]" + tr("Error: no listener {id} on this gateway.").format(id=listener_id)
               + "[/red]")
        raise typer.Exit(1)
    if len(matches) > 1:
        rprint("[red]" + tr("Error: ambiguous prefix {id} ({count} listeners match).").format(
            id=listener_id, count=len(matches)) + "[/red]")
        raise typer.Exit(1)
    return matches[0]


# Valeurs json/yaml de `configuration`, indépendantes de la langue.
_DOMAIN_CACHE_STATES = {
    "unsupported": "unsupported",
    "unset": "unset",
    "mtls": "disabled_mtls",
    True: "enabled",
    False: "disabled",
}


@listener_app.command(name="cache", help=tr(
        "Read or change the HTTP cache of a domain.\n"
        "\n"
        "The cache must first be enabled on the gateway. A historical domain\n"
        "without a choice keeps an unset state, distinct from disabled. On a mTLS\n"
        "domain, --enable is stored but no cache is served while mTLS is active.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw listener cache web-edge --listener-id <listener-uuid>\n"
        "  cetic appgw listener cache web-edge --listener-id <listener-uuid> --enable"
    ))
def listener_cache(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("UUID of the listener")),
    enabled: bool | None = typer.Option(
        None, "--enable/--disable",
        help=tr("Enable or disable the cache for this domain; without an option, read the state"),
    ),
) -> None:
    gid = _resolve_appgw(id_or_name)
    listener = _find_listener(gid, listener_id)
    if "cache_enabled" not in listener and enabled is not None:
        rprint("[red]" + tr(
            "Error: this API does not provide the per-domain cache yet. "
            "Deploy the compatible version before changing it."
        ) + "[/red]")
        raise typer.Exit(1)
    if enabled is not None:
        try:
            listener = client.patch(
                f"{APPGW_PATH}/{gid}/listeners/{listener['id']}/cache",
                json={"cache_enabled": enabled},
            )
        except client.APIError as e:
            raise _bail(e) from e
        if listener.get("cache_enabled") is not enabled:
            rprint("[red]" + tr(
                "Error: the API did not confirm the requested cache state. "
                "Read the domain again before going on."
            ) + "[/red]")
            raise typer.Exit(1)
        # L'API enregistre le choix mais ne sert jamais de cache sur un domaine
        # mTLS (#2481). Préparer le cache avant de retirer le mTLS reste légitime.
        if enabled is True and listener.get("mtls"):
            rprint("[yellow]" + tr(
                "Stored, but no cache is served while mTLS is active on this domain."
            ) + "[/yellow]")

    supported = "cache_enabled" in listener
    state = listener.get("cache_enabled")
    if not supported:
        key, label = "unsupported", tr("Unavailable (old API)")
    elif listener.get("mtls"):
        key, label = "mtls", tr("Disabled (mTLS domain)")
    elif state is None:
        key, label = "unset", tr("Unset (historical domain)")
    else:
        key, label = state, tr("Enabled") if state else tr("Disabled")
    render_one(
        {
            "listener_id": listener["id"],
            "hostname": listener.get("hostname"),
            "cache_enabled": state,
            "supported": supported,
            "configuration": shown(label, _DOMAIN_CACHE_STATES[key]),
        },
        title=tr("HTTP cache of the domain"),
    )


def _validation_listener(gid: str, listener_id: str) -> dict[str, Any]:
    """Lit un listener exact avant toute demande de rotation ACME."""
    try:
        listeners = client.get(f"{APPGW_PATH}/{gid}/listeners")
    except client.APIError as e:
        raise _bail(e) from e
    listener = next((item for item in listeners if item.get("id") == listener_id), None)
    if listener is None:
        rprint("[red]" + tr("Error: listener not found. Give its full UUID.") + "[/red]")
        raise typer.Exit(1)
    return listener


def _dns_credentials_from_file(path: Path) -> dict[str, str]:
    """Lit un objet JSON sans jamais inclure sa valeur dans les erreurs."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        raise ValueError(tr("Unreadable DNS credentials file or invalid JSON.")) from e
    if not isinstance(payload, dict) or not payload or not all(
        isinstance(key, str) and key and isinstance(value, str) and value
        for key, value in payload.items()
    ):
        raise ValueError(tr("The DNS file must hold a JSON object of non-empty keys and values."))
    return payload


def _validation_conflict(
    gid: str, listener_id: str, sent_revision: str | None, *, retry: bool,
) -> str:
    """Cause d'un 409, lue dans l'état structuré relu (jamais dans le texte).

    L'API ne renvoie ni code ni champ structuré pour ces 409 : la CLI relit
    la passerelle et le domaine, et retombe sur un message générique."""
    generic = tr(
        "Conflict: the gateway or the domain changed. Read the listener again.")
    try:
        gateway = client.get(f"{APPGW_PATH}/{gid}")
        listeners = client.get(f"{APPGW_PATH}/{gid}/listeners")
    except client.APIError:
        return generic
    listener = next((item for item in listeners or []
                     if isinstance(item, dict) and item.get("id") == listener_id), None)
    if not isinstance(gateway, dict) or listener is None:
        return generic
    if gateway.get("status") != "active":
        return tr("The gateway is not active. Wait until it is active, then retry.")
    if listener.get("acme_status") != "issued" or not listener.get("cert_path"):
        return tr("No certificate is in service on this domain.")
    if sent_revision is not None and listener.get("certificate_revision") != sent_revision:
        return tr("The certificate revision changed. Read the listener again.")
    pending = listener.get("pending_validation")
    if not retry and isinstance(pending, dict) and pending.get("status") in {
        "pending", "issuing", "ready",
    }:
        return tr("A validation is already in progress on this domain.")
    return generic


def _validation_api_error(
    e: client.APIError, gid: str, listener_id: str, sent_revision: str | None,
    *, retry: bool = False,
) -> typer.Exit:
    """Messages fixes : un détail API pourrait contenir un secret DNS."""
    if e.status_code == 409:
        message = _validation_conflict(gid, listener_id, sent_revision, retry=retry)
    else:
        message = {
            400: tr("The API rejected the request: check the challenge type and DNS provider."),
            403: tr("Access denied to change the certificate validation."),
            404: tr("Gateway or domain not found."),
        }.get(
            e.status_code,
            tr("The validation request failed. Check the listener configuration."),
        )
    rprint("[red]" + tr("Error: {message}").format(message=message) + "[/red]")
    return typer.Exit(1)


def _show_validation_result(
    listener: dict[str, Any], before: dict[str, Any], challenge: str,
    provider: str | None, request_id: str | None = None,
    previous_request_id: str | None = None,
) -> None:
    if not isinstance(listener, dict):
        rprint("[red]" + tr(
            "Error: incomplete validation response. Read the listener again.") + "[/red]")
        raise typer.Exit(1)
    pending = listener.get("pending_validation")
    revision_before = before.get("certificate_revision")
    same_request = (
        isinstance(pending, dict)
        and bool(pending.get("id"))
        and (request_id is None or pending.get("id") == request_id)
        and (previous_request_id is None or pending.get("id") != previous_request_id)
        and pending.get("acme_challenge") == challenge
        and pending.get("acme_dns_provider") == provider
        and pending.get("status") in {"pending", "issuing", "ready", "failed"}
        and listener.get("certificate_revision") == revision_before
        and listener.get("cert_path") == before.get("cert_path")
        and listener.get("acme_challenge") == before.get("acme_challenge")
        and listener.get("acme_dns_provider") == before.get("acme_dns_provider")
        and listener.get("id") == before.get("id")
    )
    already_promoted = (
        pending is None
        and listener.get("certificate_revision") != revision_before
        and listener.get("acme_status") == "issued"
        and listener.get("acme_challenge") == challenge
        and listener.get("acme_dns_provider") == provider
        and listener.get("id") == before.get("id")
    )
    if not (same_request or already_promoted):
        rprint("[red]" + tr(
            "Error: the API did not confirm the request. "
            "Read the listener again before any new action."
        ) + "[/red]")
        raise typer.Exit(1)
    render_one(
        {
            "listener_id": listener["id"],
            "hostname": listener.get("hostname"),
            # Statut API brut ; `completed` hors langue en json/yaml.
            "validation": (
                shown(tr("Completed"), "completed") if already_promoted else pending["status"]
            ),
            "pending_request_id": None if already_promoted else pending["id"],
            "active_challenge": listener.get("acme_challenge"),
            "active_dns_provider": listener.get("acme_dns_provider"),
            "certificate_revision": listener.get("certificate_revision"),
        },
        title=tr("Certificate validation"),
    )


@listener_app.command(name="validation-change", help=tr(
        "Request a new ACME validation without removing the active certificate.\n"
        "\n"
        "The CLI reads the current certificate revision first and sends it as\n"
        "expected_certificate_revision: a stale revision or a validation already\n"
        "in progress is refused (409). Follow the state with `listener get`; a\n"
        "failure keeps the certificate in service.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw listener validation-change web-edge \\\n"
        "    --listener-id <listener-uuid> --acme-challenge http01\n"
        "  cetic appgw listener validation-change web-edge \\\n"
        "    --listener-id <listener-uuid> --acme-challenge dns01 \\\n"
        "    --dns-provider ovh --dns-credentials-file ./dns-credentials.json"
    ))
def listener_validation_change(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("Full UUID of the listener")),
    acme_challenge: str = typer.Option(
        ..., "--acme-challenge", help=tr("New method: http01 or dns01"),
    ),
    dns_provider: str | None = typer.Option(
        None, "--dns-provider", help=tr("DNS provider for dns01"),
    ),
    dns_credentials_file: Path | None = typer.Option(  # noqa: B008
        None, "--dns-credentials-file", exists=True, dir_okay=False,
        help=tr("Local JSON file of the DNS credentials; no value on the command line"),
    ),
) -> None:
    if acme_challenge not in ("http01", "dns01"):
        rprint("[red]" + tr("Error: --acme-challenge must be http01 or dns01.") + "[/red]")
        raise typer.Exit(1)
    if acme_challenge == "dns01" and (not dns_provider or dns_credentials_file is None):
        rprint("[red]" + tr(
            "Error: dns01 requires --dns-provider and --dns-credentials-file.") + "[/red]")
        raise typer.Exit(1)
    if acme_challenge == "http01" and (dns_provider or dns_credentials_file):
        rprint("[red]" + tr("Error: http01 takes no DNS credentials.") + "[/red]")
        raise typer.Exit(1)
    gid = _resolve_appgw(id_or_name)
    before = _validation_listener(gid, listener_id)
    revision = before.get("certificate_revision")
    if (before.get("acme_status") != "issued" or not before.get("cert_path")
            or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision)):
        rprint("[red]" + tr(
            "Error: no certificate in service or no certificate revision. "
            "Read the listener again."
        ) + "[/red]")
        raise typer.Exit(1)
    body: dict[str, Any] = {
        "acme_challenge": acme_challenge,
        "expected_certificate_revision": revision,
    }
    if acme_challenge == "dns01":
        try:
            body["acme_dns_credentials"] = _dns_credentials_from_file(dns_credentials_file)
        except ValueError as e:
            rprint("[red]" + tr("Error: {message}").format(message=e) + "[/red]")
            raise typer.Exit(1) from e
        body["acme_dns_provider"] = dns_provider
    try:
        result = client.post(
            f"{APPGW_PATH}/{gid}/listeners/{listener_id}/validation-change", json=body,
        )
    except client.APIError as e:
        raise _validation_api_error(e, gid, listener_id, revision) from e
    previous = before.get("pending_validation")
    _show_validation_result(
        result, before, acme_challenge, dns_provider,
        previous_request_id=previous.get("id") if isinstance(previous, dict) else None,
    )


@listener_app.command(name="validation-retry", help=tr(
    "Retry a staged validation after a failure or a lost dispatch."))
def listener_validation_retry(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("Full UUID of the listener")),
) -> None:
    gid = _resolve_appgw(id_or_name)
    before = _validation_listener(gid, listener_id)
    pending = before.get("pending_validation")
    if (not isinstance(pending, dict) or not pending.get("id")
            or pending.get("acme_challenge") not in ("http01", "dns01")):
        rprint("[red]" + tr("Error: no pending validation to retry.") + "[/red]")
        raise typer.Exit(1)
    # expected_request_id : l'API refuse (409) si la demande a été remplacée.
    try:
        result = client.post(
            f"{APPGW_PATH}/{gid}/listeners/{listener_id}/validation-change/retry"
            f"?expected_request_id={pending['id']}",
        )
    except client.APIError as e:
        raise _validation_api_error(
            e, gid, listener_id, before.get("certificate_revision"), retry=True,
        ) from e
    _show_validation_result(
        result, before, pending["acme_challenge"],
        pending.get("acme_dns_provider"), pending["id"],
    )


@listener_app.command(name="delete", help=tr("Delete a listener (the hostname will no longer be served)."))
def listener_delete(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("UUID of the listener")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    if not yes and not typer.confirm(tr("Delete the listener {id}?").format(id=listener_id)):
        raise typer.Abort()
    try:
        client.delete(f"{APPGW_PATH}/{gid}/listeners/{listener_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Listener deleted."))


@listener_app.command(name="renew-cert", help=tr(
        "Force the renewal of the Let's Encrypt certificate.\n"
        "\n"
        "Renewal normally happens automatically 14 days before\n"
        "expiry. This command is useful in case of an ACME problem or to\n"
        "trigger an early renewal."
    ))
def listener_renew_cert(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("UUID of the listener")),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        client.post(f"{APPGW_PATH}/{gid}/listeners/{listener_id}/renew-cert")
    except client.APIError as e:
        if e.status_code == 409:
            rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
            rprint("[yellow]" + tr("To replace your certificate: cetic appgw listener "
                                  "rotate-cert GW --listener-id … --cert-file … --key-file …")
                   + "[/yellow]")
            raise typer.Exit(1) from e
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Certificate renewal triggered."))


@listener_app.command(name="rotate-cert", help=tr(
        "Replace the certificate of a listener with yours.\n"
        "\n"
        "Used to rotate a certificate you provided (it does not renew\n"
        "by itself), or to replace a Let's Encrypt certificate with yours."
    ))
def listener_rotate_cert(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("UUID of the listener")),
    cert_file: Path = typer.Option(  # noqa: B008
        ..., "--cert-file", exists=True, dir_okay=False,
        help=tr("New PEM certificate (+ chain)."),
    ),
    key_file: Path = typer.Option(  # noqa: B008
        ..., "--key-file", exists=True, dir_okay=False,
        help=tr("Matching UNENCRYPTED PEM private key."),
    ),
) -> None:
    try:
        body = read_cert_pair(cert_file, key_file)
    except ValueError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e) + "[/red]")
        raise typer.Exit(1)
    gid = _resolve_appgw(id_or_name)
    try:
        listener = client.post(
            f"{APPGW_PATH}/{gid}/listeners/{listener_id}/renew-cert", json=body,
        )
    except client.APIError as e:
        raise _bail(e) from e
    expires = cert_expiry_label((listener or {}).get("tls_cert_not_after"))
    rprint("[green]✓[/green] " + tr("Certificate replaced (expires on {expires}).").format(expires=expires))


# ---------------------------------------------------------------------------
# Sub-app : tg (target groups)
# ---------------------------------------------------------------------------


@tg_app.command(name="create", help=tr(
        "Create a target group (pool of backends + health check).\n"
        "\n"
        "Examples:\n"
        "  cetic appgw tg create web-edge --name api-pool\n"
        "  cetic appgw tg create web-edge --name web-pool --algorithm leastconn\n"
        "  cetic appgw tg create web-edge --name unmanaged --no-hc-enabled"
    ))
def tg_create(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    name: str = typer.Option(..., "--name", help=tr("Name of the target group (slug)")),
    algorithm: str = typer.Option(
        "roundrobin", "--algorithm",
        help=tr("Load balancing algorithm: roundrobin / leastconn / source / random"),
    ),
    hc_enabled: bool | None = typer.Option(
        None, "--hc-enabled/--no-hc-enabled",
        help=tr("Enable or disable the health check (enabled by default)"),
    ),
) -> None:
    gid = _resolve_appgw(id_or_name)
    # Groupe `upstream` seul : la CLI ne crée pas de groupe `bucket`, dont
    # l'API force hc_enabled à false.
    body: dict[str, Any] = {"name": name, "algorithm": algorithm}
    if hc_enabled is not None:
        body["hc_enabled"] = hc_enabled
    try:
        tg = client.post(f"{APPGW_PATH}/{gid}/target-groups", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if hc_enabled is not None and tg.get("hc_enabled") is not hc_enabled:
        rprint("[red]" + tr(
            "The target group was created, but the API did not confirm the requested "
            "health check state. Check the group {id} before going on."
        ).format(id=tg.get("id", "-")) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Target group created: [bold]{id}[/bold] ({name})").format(
        id=tg["id"], name=tg.get("name", name)))


def _hc_label(enabled: Any) -> str:
    if enabled is True:
        return tr("Enabled")
    if enabled is False:
        return tr("Disabled")
    return "-"


@tg_app.command(name="list", help=tr("List the target groups of a gateway."))
def tg_list(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        items = client.get(f"{APPGW_PATH}/{gid}/target-groups")
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": tg["id"],
            "name": tg.get("name", "-"),
            "algorithm": tg.get("algorithm", "-"),
            "health_check": shown(_hc_label(tg.get("hc_enabled")), tg.get("hc_enabled")),
            "hc_path": (
                tg.get("hc_path", "-") if tg.get("hc_enabled") is not False
                else shown("-", tg.get("hc_path", "-"))
            ),
            "members": str(len(tg.get("members") or [])),
        }
        for tg in items
    ]
    render_list(
        rows,
        title=f"Target groups ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("algorithm", tr("Algorithm")),
            ("health_check", "Health check"),
            ("hc_path", "Health path"),
            ("members", tr("Members")),
        ],
    )


@tg_app.command(name="delete", help=tr("Delete a target group (the routes using it must be detached first)."))
def tg_delete(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    tg_id: str = typer.Option(..., "--tg-id", help=tr("UUID of the target group")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    if not yes and not typer.confirm(tr("Delete the target group {id}?").format(id=tg_id)):
        raise typer.Abort()
    try:
        client.delete(f"{APPGW_PATH}/{gid}/target-groups/{tg_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Target group deleted."))


_TG_ALGORITHMS = {"roundrobin", "leastconn", "source", "random"}
_TG_HC_PROTOCOLS = {"http", "https", "tcp"}
_TG_HC_METHODS = {"GET", "HEAD", "POST"}


@tg_app.command(name="update", help=tr(
        "Update a target group (partial PATCH, only the given fields are changed).\n"
        "\n"
        "Examples:\n"
        "  # Rename + change the algorithm\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> \\\n"
        "    --name api-pool-v2 --algorithm leastconn\n"
        "\n"
        "  # Fine-tune the health check\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> \\\n"
        "    --hc-path /health --hc-interval-sec 10 --hc-healthy-threshold 3\n"
        "\n"
        "  # Disable the health check (the members become unmonitored)\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> --no-hc-enabled\n"
        "\n"
        "A bucket target group never has a health check: --hc-enabled is refused there."
    ))
def tg_update(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    tg_id: str = typer.Option(..., "--tg-id", help=tr("UUID of the target group")),
    name: str | None = typer.Option(
        None, "--name", help=tr("New name of the target group (slug)")
    ),
    algorithm: str | None = typer.Option(
        None, "--algorithm",
        help=tr("Load balancing algorithm: roundrobin / leastconn / source / random"),
    ),
    hc_enabled: bool | None = typer.Option(
        None, "--hc-enabled/--no-hc-enabled",
        help=tr("Enable or disable the health check (never on a bucket target group)"),
    ),
    hc_protocol: str | None = typer.Option(
        None, "--hc-protocol",
        help=tr("Health check protocol: http / https / tcp"),
    ),
    hc_method: str | None = typer.Option(
        None, "--hc-method",
        help=tr("Health check HTTP method: GET / HEAD / POST"),
    ),
    hc_path: str | None = typer.Option(
        None, "--hc-path", help=tr("Health check path (e.g. /health)")
    ),
    hc_expect_status: int | None = typer.Option(
        None, "--hc-expect-status",
        help=tr("HTTP code expected to consider the backend UP (100-599)"),
    ),
    hc_interval_sec: int | None = typer.Option(
        None, "--hc-interval-sec",
        help=tr("Interval between two checks, in seconds (1-300)"),
    ),
    hc_timeout_sec: int | None = typer.Option(
        None, "--hc-timeout-sec",
        help=tr("Timeout of a check, in seconds (1-60)"),
    ),
    hc_healthy_threshold: int | None = typer.Option(
        None, "--hc-healthy-threshold",
        help=tr("Number of consecutive successful checks before UP (1-10)"),
    ),
    hc_unhealthy_threshold: int | None = typer.Option(
        None, "--hc-unhealthy-threshold",
        help=tr("Number of consecutive failed checks before DOWN (1-10)"),
    ),
) -> None:
    if algorithm is not None and algorithm not in _TG_ALGORITHMS:
        rprint("[red]" + tr("Invalid algorithm '{value}'. Expected values: {values}.").format(
            value=algorithm, values=", ".join(sorted(_TG_ALGORITHMS))) + "[/red]")
        raise typer.Exit(1)
    if hc_protocol is not None and hc_protocol not in _TG_HC_PROTOCOLS:
        rprint("[red]" + tr(
            "Invalid health check protocol '{value}'. Expected values: {values}.").format(
            value=hc_protocol, values=", ".join(sorted(_TG_HC_PROTOCOLS))) + "[/red]")
        raise typer.Exit(1)
    if hc_method is not None and hc_method.upper() not in _TG_HC_METHODS:
        rprint("[red]" + tr(
            "Invalid health check HTTP method '{value}'. Expected values: {values}.").format(
            value=hc_method, values=", ".join(sorted(_TG_HC_METHODS))) + "[/red]")
        raise typer.Exit(1)
    if hc_expect_status is not None and (hc_expect_status < 100 or hc_expect_status > 599):
        rprint("[red]" + tr("Error: {option} must be between {low} and {high}.").format(
            option="--hc-expect-status", low=100, high=599) + "[/red]")
        raise typer.Exit(1)
    if hc_interval_sec is not None and (hc_interval_sec < 1 or hc_interval_sec > 300):
        rprint("[red]" + tr("Error: {option} must be between {low} and {high}.").format(
            option="--hc-interval-sec", low=1, high=300) + "[/red]")
        raise typer.Exit(1)
    if hc_timeout_sec is not None and (hc_timeout_sec < 1 or hc_timeout_sec > 60):
        rprint("[red]" + tr("Error: {option} must be between {low} and {high}.").format(
            option="--hc-timeout-sec", low=1, high=60) + "[/red]")
        raise typer.Exit(1)
    if hc_healthy_threshold is not None and (hc_healthy_threshold < 1 or hc_healthy_threshold > 10):
        rprint("[red]" + tr("Error: {option} must be between {low} and {high}.").format(
            option="--hc-healthy-threshold", low=1, high=10) + "[/red]")
        raise typer.Exit(1)
    if hc_unhealthy_threshold is not None and (
        hc_unhealthy_threshold < 1 or hc_unhealthy_threshold > 10
    ):
        rprint("[red]" + tr("Error: {option} must be between {low} and {high}.").format(
            option="--hc-unhealthy-threshold", low=1, high=10) + "[/red]")
        raise typer.Exit(1)

    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if algorithm is not None:
        body["algorithm"] = algorithm
    if hc_enabled is not None:
        body["hc_enabled"] = hc_enabled
    if hc_protocol is not None:
        body["hc_protocol"] = hc_protocol
    if hc_method is not None:
        body["hc_method"] = hc_method.upper()
    if hc_path is not None:
        body["hc_path"] = hc_path
    if hc_expect_status is not None:
        body["hc_expect_status"] = hc_expect_status
    if hc_interval_sec is not None:
        body["hc_interval_sec"] = hc_interval_sec
    if hc_timeout_sec is not None:
        body["hc_timeout_sec"] = hc_timeout_sec
    if hc_healthy_threshold is not None:
        body["hc_healthy_threshold"] = hc_healthy_threshold
    if hc_unhealthy_threshold is not None:
        body["hc_unhealthy_threshold"] = hc_unhealthy_threshold

    if not body:
        rprint("[red]" + tr(
            "Error: nothing to change. Give at least one option (--name, --algorithm, --hc-*)."
        ) + "[/red]")
        raise typer.Exit(1)

    gid = _resolve_appgw(id_or_name)
    if hc_enabled is True:
        # L'API force hc_enabled à false sur un groupe `bucket` : refuser
        # avant d'écrire plutôt que d'annoncer une sonde qui n'existera pas.
        try:
            groups = client.get(f"{APPGW_PATH}/{gid}/target-groups")
        except client.APIError as e:
            raise _bail(e) from e
        current = next((g for g in groups or [] if g.get("id") == tg_id), None)
        if current is None:
            rprint("[red]" + tr(
                "Error: no target group {id} on this gateway. Give its full UUID."
            ).format(id=tg_id) + "[/red]")
            raise typer.Exit(1)
        if current.get("kind") == "bucket":
            rprint("[red]" + tr(
                "Error: a bucket target group has no health check, --hc-enabled is refused."
            ) + "[/red]")
            raise typer.Exit(1)
    try:
        tg = client.patch(f"{APPGW_PATH}/{gid}/target-groups/{tg_id}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if hc_enabled is not None and (tg or {}).get("hc_enabled") is not hc_enabled:
        rprint("[red]" + tr(
            "The API did not confirm the requested health check state. "
            "Check the target group {id} before going on."
        ).format(id=tg_id) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Target group updated: [bold]{id}[/bold]").format(
        id=(tg or {}).get("id", tg_id)))


# ---------------------------------------------------------------------------
# Sub-app : tg member (members d'un target group)
# ---------------------------------------------------------------------------


@tg_member_app.command(name="add", help=tr(
        "Add a member (container, VM, scale set or raw IP) to a target group.\n"
        "\n"
        "Exactly one of --container / --vm / --container-scale-set /\n"
        "--vm-scale-set / --target-ip must be given. A scale set is ONE dynamic\n"
        "target: all its instances in service receive the traffic, including\n"
        "the ones added later.\n"
        "\n"
        "Examples:\n"
        "  # Container backend\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --container <ct-uuid> --port 8080\n"
        "\n"
        "  # VM backend\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --vm <vm-uuid> --port 3000\n"
        "\n"
        "  # VM scale set (instances added later are served too)\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --vm-scale-set <vmss-uuid> --port 8080\n"
        "\n"
        "  # Raw IP (legacy / unmanaged)\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --target-ip 10.0.0.5 --port 8080"
    ))
def tg_member_add(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    tg_id: str = typer.Option(..., "--tg-id", help=tr("UUID of the target group")),
    container: str | None = typer.Option(
        None, "--container", help=tr("UUID of a backend container")
    ),
    vm: str | None = typer.Option(
        None, "--vm", help=tr("UUID of a backend VM")
    ),
    target_ip: str | None = typer.Option(
        None, "--target-ip",
        help=tr("Raw IP in the VNet (unmanaged backend)"),
    ),
    container_scale_set: str | None = typer.Option(
        None, "--container-scale-set",
        help=tr("UUID of a container scale set (dynamic target)"),
    ),
    vm_scale_set: str | None = typer.Option(
        None, "--vm-scale-set", help=tr("UUID of a VM scale set (dynamic target)"),
    ),
    port: int = typer.Option(..., "--port", help=tr("Listening port of the backend (1-65535)")),
    weight: int = typer.Option(
        100, "--weight", help=tr("Relative weight (0-1000, default 100)")
    ),
) -> None:
    targets = {
        "container_id": container,
        "vm_instance_id": vm,
        "target_ip": target_ip,
        "container_scale_set_id": container_scale_set,
        "vm_scale_set_id": vm_scale_set,
    }
    chosen = {k: v for k, v in targets.items() if v}
    if len(chosen) != 1:
        rprint("[red]" + tr(
            "Error: give exactly one of --container, --vm, "
            "--container-scale-set, --vm-scale-set or --target-ip.") + "[/red]")
        raise typer.Exit(1)
    if port < 1 or port > 65535:
        rprint("[red]" + tr("Error: the port must be between 1 and 65535.") + "[/red]")
        raise typer.Exit(1)
    if weight < 0 or weight > 1000:
        rprint("[red]" + tr("Error: the weight must be between 0 and 1000.") + "[/red]")
        raise typer.Exit(1)
    gid = _resolve_appgw(id_or_name)
    body: dict[str, Any] = {"port": port, "weight": weight, **chosen}
    try:
        member = client.post(
            f"{APPGW_PATH}/{gid}/target-groups/{tg_id}/members",
            json=body,
        )
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Member added to the target group: [bold]{id}[/bold]").format(
        id=member.get("id", "-")))


@tg_member_app.command(name="list", help=tr("List the members of a target group (a scale set target is dynamic)."))
def tg_member_list(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    tg_id: str = typer.Option(..., "--tg-id", help=tr("UUID of the target group")),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        groups = client.get(f"{APPGW_PATH}/{gid}/target-groups")
    except client.APIError as e:
        raise _bail(e) from e
    tg = next((g for g in groups if g.get("id") == tg_id), None)
    if tg is None:
        rprint("[red]" + tr("Error: no target group {id} on this gateway.").format(id=tg_id) + "[/red]")
        raise typer.Exit(1)
    members = tg.get("members") or []
    if config.get_output() != "table":
        render_list(members, title="", columns=[])
        return
    rows = [
        {"id": m.get("id"), "target": target_label(m), "port": m.get("port"),
         "weight": m.get("weight"),
         "enabled": tr("yes") if m.get("enabled", True) else tr("no")}
        for m in members
    ]
    render_list(rows, title=tr("Members of {name} ({count})").format(
                    name=tg.get("name", tg_id), count=len(rows)),
                columns=[("id", "ID"), ("target", tr("Target")), ("port", "Port"),
                         ("weight", tr("Weight")), ("enabled", tr("Enabled"))])


@tg_member_app.command(name="remove", help=tr("Remove a member from a target group."))
def tg_member_remove(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    tg_id: str = typer.Option(..., "--tg-id", help=tr("UUID of the target group")),
    member_id: str = typer.Option(..., "--member-id", help=tr("UUID of the member")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    if not yes and not typer.confirm(tr("Remove the member {id}?").format(id=member_id)):
        raise typer.Abort()
    try:
        client.delete(
            f"{APPGW_PATH}/{gid}/target-groups/{tg_id}/members/{member_id}"
        )
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Member removed from the target group."))


# ---------------------------------------------------------------------------
# Sub-app : route
# ---------------------------------------------------------------------------


_WAF_PRESETS = {"off", "permissive", "strict"}


def _parse_basic_auth_users(entries: list[str]) -> list[dict[str, str]]:
    """Parse les `--basic-auth-user user:password` en liste de dicts.

    Le séparateur est le PREMIER `:` (les passwords peuvent contenir des `:`).
    Lève typer.Exit(1) si une entrée est mal formée ou si un nom est dupliqué.
    """
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for raw in entries:
        if ":" not in raw:
            rprint("[red]" + tr(
                "Error: --basic-auth-user '{raw}' must use the user:password format."
            ).format(raw=raw) + "[/red]")
            raise typer.Exit(1)
        user, password = raw.split(":", 1)
        user = user.strip()
        if not user or not password:
            rprint("[red]" + tr(
                "Error: --basic-auth-user '{raw}': user and password are required "
                "(format user:password).").format(raw=raw) + "[/red]")
            raise typer.Exit(1)
        if len(user) > 64:
            rprint("[red]" + tr(
                "Error: user name '{user}' too long (max 64 characters).").format(user=user)
                + "[/red]")
            raise typer.Exit(1)
        if len(password) > 128:
            rprint("[red]" + tr(
                "Error: password of the user '{user}' too long (max 128 characters)."
            ).format(user=user) + "[/red]")
            raise typer.Exit(1)
        if user in seen:
            rprint("[red]" + tr("Error: user '{user}' duplicated in --basic-auth-user.").format(
                user=user) + "[/red]")
            raise typer.Exit(1)
        seen.add(user)
        out.append({"user": user, "password": password})
    return out


@route_app.command(name="create", help=tr(
        "Create a route (host+path condition to target group + L7 policies).\n"
        "\n"
        "Examples:\n"
        "  # Simple route: everything to one target group\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <tg-uuid>\n"
        "\n"
        "  # Path-based route with rate limit + strict WAF\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <api-tg-uuid> \\\n"
        "    --path /api --priority 50 --rate-limit 100 --waf-preset strict\n"
        "\n"
        "  # Route with IP allowlist\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \\\n"
        "    --path /admin --allow-cidr 10.0.0.0/8 --allow-cidr 192.168.1.0/24\n"
        "\n"
        "  # Route protected by basic auth (2 users)\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \\\n"
        "    --path /admin \\\n"
        "    --basic-auth-user alice:s3cret \\\n"
        "    --basic-auth-user bob:hunter2"
    ))
def route_create(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id", help=tr("UUID of the target listener")),
    target_group_id: str = typer.Option(
        ..., "--target-group-id", help=tr("UUID of the destination target group")
    ),
    path: str | None = typer.Option(
        None, "--path",
        help=tr("Path pattern (prefix by default, e.g. /api or /api/*)"),
    ),
    priority: int = typer.Option(
        100, "--priority",
        help=tr("Evaluation order (integer; lower = evaluated first)"),
    ),
    rate_limit: int | None = typer.Option(
        None, "--rate-limit",
        help=tr("Requests/second/IP limit for this route (NULL = inherits from the gateway)"),
    ),
    allow_cidr: list[str] = typer.Option(
        [], "--allow-cidr",
        help=tr("Allowed CIDR (repeatable). If empty: no restriction."),
    ),
    deny_cidr: list[str] = typer.Option(
        [], "--deny-cidr",
        help=tr("Blocked CIDR (repeatable). Evaluated before allow."),
    ),
    waf_preset: str = typer.Option(
        "off", "--waf-preset",
        help=tr("WAF preset: off / permissive / strict"),
    ),
    basic_auth_user: list[str] = typer.Option(
        [], "--basic-auth-user",
        help=tr(
            "Enable basic auth for this route. Format user:password (repeatable). Passwords are bcrypt-hashed "
            "and encrypted on the server side; they are never returned when reading."
        ),
    ),
    strip_prefix: bool = typer.Option(
        False, "--strip-prefix/--no-strip-prefix",
        help=tr(
            "If enabled and `--path` is not empty (prefix/exact mode), strip the prefix before forwarding to "
            "the backend. E.g. `/web-app/foo` becomes `/foo`."
        ),
    ),
    cache_mode: CacheMode | None = typer.Option(None, "--cache-mode", help=tr("off, respect or force")),
    cache_ttl: int | None = typer.Option(None, "--cache-ttl", min=1, max=3600, help=tr("Default duration in force mode (seconds)")),
    cache_max_ttl: int | None = typer.Option(None, "--cache-max-ttl", min=1, max=3600, help=tr("Maximum duration (seconds)")),
    cache_bypass_cookie: list[str] | None = typer.Option(None, "--cache-bypass-cookie", help=tr("Excluded session cookie, repeatable. Empty string = exclude any cookie.")),
    cache_debug_headers: bool | None = typer.Option(None, "--cache-debug-headers/--no-cache-debug-headers", help=tr("Show X-Cache: HIT or MISS")),
    l7_policy_file: Path | None = typer.Option(None, "--l7-policy-file", help=tr("JSON access policy file; omitted = keep.")),
) -> None:
    security_policies = policy_payload(l7_policy=(l7_policy_file, False))
    if waf_preset not in _WAF_PRESETS:
        rprint("[red]" + tr("Invalid WAF preset '{value}'. Expected values: {values}.").format(
            value=waf_preset, values=", ".join(sorted(_WAF_PRESETS))) + "[/red]")
        raise typer.Exit(1)
    basic_auth_users = _parse_basic_auth_users(list(basic_auth_user))
    gid = _resolve_appgw(id_or_name)
    body: dict[str, Any] = {
        "listener_id": listener_id,
        "target_group_id": target_group_id,
        "priority": priority,
        "waf_preset": waf_preset,
        "strip_prefix": strip_prefix,
    }
    body.update(_cache_route_payload(cache_mode, cache_ttl, cache_max_ttl, cache_bypass_cookie, cache_debug_headers))
    if path:
        body["path_match"] = path
    if rate_limit is not None:
        body["rate_limit_per_sec"] = rate_limit
    if allow_cidr:
        body["allow_cidrs"] = list(allow_cidr)
    if deny_cidr:
        body["deny_cidrs"] = list(deny_cidr)
    if basic_auth_users:
        body["basic_auth_users"] = basic_auth_users
    try:
        body.update(security_policies)
        prepare_policy_write(body, gid, updating=False)
        route = client.post(f"{APPGW_PATH}/{gid}/routes", json=body)
        verify_policy_response(body, route)
    except client.APIError as e:
        raise (policy_bail(e) if security_policies else _bail(e)) from None
    rprint("[green]✓[/green] " + tr("Route created: [bold]{id}[/bold] (priority {priority})").format(
        id=route.get("id", "-"), priority=route.get("priority", priority)))


@route_app.command(name="list", help=tr("List the routes of a gateway (sorted by ascending priority)."))
def route_list(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        items = client.get(f"{APPGW_PATH}/{gid}/routes")
    except client.APIError as e:
        raise _bail(e) from e
    # Tri par priority asc côté CLI au cas où l'API ne le fait pas.
    items = sorted(items, key=lambda r: r.get("priority", 100))
    rows = [
        {
            "id": r["id"],
            "priority": str(r.get("priority", "-")),
            "listener": (r.get("listener_id") or "-"),
            "path": r.get("path_match") or shown(tr("(all)"), "(tous)"),  # i18n: keep
            "strip_prefix": (shown(tr("yes"), "oui") if r.get("strip_prefix")  # i18n: keep
                             else shown(tr("no"), "non")),  # i18n: keep
            "target_group": (r.get("target_group_id") or "-"),
            "rate_limit": str(r.get("rate_limit_per_sec") or "-"),
            "waf": r.get("waf_preset", "off"),
        }
        for r in items
    ]
    render_list(
        rows,
        title=f"Routes ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("priority", tr("Priority")),
            ("listener", "Listener"),
            ("path", "Path"),
            ("strip_prefix", "Strip prefix"),
            ("target_group", "Target group"),
            ("rate_limit", "Rate limit"),
            ("waf", "WAF"),
        ],
    )


@route_app.command(name="get", help=tr(
        "Show the details of a route (local search in the list).\n"
        "\n"
        "For the table output, the basic auth status is summarized as\n"
        "\"configured\" from `basic_auth_secret_ref`;\n"
        "the individual credentials are NEVER returned by the backend."
    ))
def route_get(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    route_id: str = typer.Option(..., "--route-id", help=tr("UUID of the route")),
) -> None:
    gid = _resolve_appgw(id_or_name)
    try:
        items = client.get(f"{APPGW_PATH}/{gid}/routes")
    except client.APIError as e:
        raise _bail(e) from e
    matches = [
        r for r in items
        if r.get("id") == route_id
        or (r.get("id") or "").startswith(route_id)
    ]
    if not matches:
        rprint("[red]" + tr("Error: no route {id} on this gateway.").format(id=route_id) + "[/red]")
        raise typer.Exit(1)
    if len(matches) > 1:
        rprint("[red]" + tr("Error: ambiguous prefix {id} ({count} routes match).").format(
            id=route_id, count=len(matches)) + "[/red]")
        raise typer.Exit(1)
    route = matches[0]

    # Masquer la présence/absence d'un secret basic auth derrière un libellé
    # lisible. On ne touche au champ qu'en sortie table — json/yaml gardent la
    # forme brute (basic_auth_secret_ref string ou null, comme le backend).
    display = dict(route)
    secret_ref = route.get("basic_auth_secret_ref")
    if secret_ref:
        display["basic_auth"] = tr("configured (credentials masked on the server side)")
    else:
        display["basic_auth"] = tr("disabled")
    display.pop("basic_auth_secret_ref", None)

    render_one(display, title=f"Route {route.get('id', route_id)}")


@route_app.command(name="update", help=tr(
        "Update a route (partial PATCH: only the given fields are changed).\n"
        "\n"
        "Basic auth handling (3 cases):\n"
        "  • `--basic-auth-user user:pwd ...` (1 or more) → enable/replace the list\n"
        "  • `--no-basic-auth`                            → disable\n"
        "  • neither                                      → keep the current state\n"
        "\n"
        "Examples:\n"
        "  # Raise the priority (=> evaluated later)\n"
        "  cetic appgw route update web-edge --route-id <uuid> --priority 200\n"
        "\n"
        "  # Change the rate limit and the WAF preset\n"
        "  cetic appgw route update web-edge --route-id <uuid> \\\n"
        "    --rate-limit 50 --waf-preset strict\n"
        "\n"
        "  # Replace the basic auth users entirely\n"
        "  cetic appgw route update web-edge --route-id <uuid> \\\n"
        "    --basic-auth-user alice:newpwd --basic-auth-user bob:newpwd\n"
        "\n"
        "  # Remove the basic auth protection\n"
        "  cetic appgw route update web-edge --route-id <uuid> --no-basic-auth\n"
        "\n"
        "  # Replace the deny list with an empty list (= no restriction)\n"
        "  cetic appgw route update web-edge --route-id <uuid> --deny-cidr \"\""
    ))
def route_update(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    route_id: str = typer.Option(..., "--route-id", help=tr("UUID of the route")),
    priority: int | None = typer.Option(
        None, "--priority",
        help=tr("Evaluation order (integer; lower = evaluated first)"),
    ),
    path: str | None = typer.Option(
        None, "--path",
        help=tr("New path pattern (e.g. /api or /api/*)"),
    ),
    target_group_id: str | None = typer.Option(
        None, "--target-group-id",
        help=tr("New destination target group (UUID)"),
    ),
    rate_limit: int | None = typer.Option(
        None, "--rate-limit",
        help=tr("New requests/second/IP limit for this route (1-100000)"),
    ),
    allow_cidr: list[str] = typer.Option(
        [], "--allow-cidr",
        help=tr("Replace the allow list with these CIDRs (repeatable). Omitted = unchanged."),
    ),
    deny_cidr: list[str] = typer.Option(
        [], "--deny-cidr",
        help=tr("Replace the deny list with these CIDRs (repeatable). Omitted = unchanged."),
    ),
    waf_preset: str | None = typer.Option(
        None, "--waf-preset",
        help=tr("New WAF preset: off / permissive / strict"),
    ),
    basic_auth_user: list[str] = typer.Option(
        [], "--basic-auth-user",
        help=tr(
            "Enable basic auth, replacing the existing users. Format user:password (repeatable). "
            "Incompatible with --no-basic-auth."
        ),
    ),
    no_basic_auth: bool = typer.Option(
        False, "--no-basic-auth",
        help=tr("Disable basic auth on this route. Incompatible with --basic-auth-user."),
    ),
    strip_prefix: bool | None = typer.Option(
        None, "--strip-prefix/--no-strip-prefix",
        help=tr(
            "Enable/disable stripping the `path_match` prefix before forwarding to the backend "
            "(e.g. `/web-app/foo` → `/foo`). Omitted = unchanged."
        ),
    ),
    cache_mode: CacheMode | None = typer.Option(None, "--cache-mode", help=tr("off, respect or force")),
    cache_ttl: int | None = typer.Option(None, "--cache-ttl", min=1, max=3600, help=tr("Default duration in force mode (seconds)")),
    cache_max_ttl: int | None = typer.Option(None, "--cache-max-ttl", min=1, max=3600, help=tr("Maximum duration (seconds)")),
    cache_bypass_cookie: list[str] | None = typer.Option(None, "--cache-bypass-cookie", help=tr("Excluded session cookie, repeatable. Empty string = exclude any cookie.")),
    cache_debug_headers: bool | None = typer.Option(None, "--cache-debug-headers/--no-cache-debug-headers", help=tr("Show X-Cache: HIT or MISS")),
    l7_policy_file: Path | None = typer.Option(None, "--l7-policy-file", help=tr("JSON access policy file; omitted = keep.")),
    clear_l7_policy: bool = typer.Option(False, "--clear-l7-policy", help=tr("Remove this policy explicitly.")),
) -> None:
    security_policies = policy_payload(l7_policy=(l7_policy_file, clear_l7_policy))
    if basic_auth_user and no_basic_auth:
        rprint("[red]" + tr("Error: --basic-auth-user and --no-basic-auth are incompatible.")
               + "[/red]")
        raise typer.Exit(1)
    if waf_preset is not None and waf_preset not in _WAF_PRESETS:
        rprint("[red]" + tr("Invalid WAF preset '{value}'. Expected values: {values}.").format(
            value=waf_preset, values=", ".join(sorted(_WAF_PRESETS))) + "[/red]")
        raise typer.Exit(1)
    if rate_limit is not None and (rate_limit < 1 or rate_limit > 100_000):
        rprint("[red]" + tr("Error: {option} must be between {low} and {high}.").format(
            option="--rate-limit", low=1, high=100000) + "[/red]")
        raise typer.Exit(1)

    body: dict[str, Any] = {}
    body.update(_cache_route_payload(cache_mode, cache_ttl, cache_max_ttl, cache_bypass_cookie, cache_debug_headers))
    if priority is not None:
        body["priority"] = priority
    if path is not None:
        body["path_match"] = path
    if target_group_id is not None:
        body["target_group_id"] = target_group_id
    if rate_limit is not None:
        body["rate_limit_per_sec"] = rate_limit
    if allow_cidr:
        body["allow_cidrs"] = list(allow_cidr)
    if deny_cidr:
        body["deny_cidrs"] = list(deny_cidr)
    if waf_preset is not None:
        body["waf_preset"] = waf_preset
    if strip_prefix is not None:
        body["strip_prefix"] = strip_prefix

    if basic_auth_user:
        body["basic_auth_users"] = _parse_basic_auth_users(list(basic_auth_user))
    elif no_basic_auth:
        # L'API désactive sur `basic_auth_users: []` ; `basic_auth_secret_ref:
        # null` vaut « pas de changement » : la commande annonçait un succès
        # sans rien changer.
        body["basic_auth_users"] = []

    body.update(security_policies)
    if not body:
        rprint("[red]" + tr(
            "Error: nothing to change. Give at least one option (--priority, --path, --rate-limit, --waf-preset, "
            "--allow-cidr, --deny-cidr, --target-group-id, --basic-auth-user, --no-basic-auth or "
            "--strip-prefix/--no-strip-prefix).") + "[/red]")
        raise typer.Exit(1)

    gid = _resolve_appgw(id_or_name)
    try:
        prepare_policy_write(body, gid, updating=True)
        route = client.patch(
            f"{APPGW_PATH}/{gid}/routes/{route_id}", json=body
        )
        verify_policy_response(body, route)
    except client.APIError as e:
        raise (policy_bail(e) if security_policies else _bail(e)) from None
    rprint("[green]✓[/green] " + tr("Route updated: [bold]{id}[/bold]").format(
        id=(route or {}).get("id", route_id)))


@route_app.command(name="delete", help=tr("Delete a route."))
def route_delete(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    route_id: str = typer.Option(..., "--route-id", help=tr("UUID of the route")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    gid = _resolve_appgw(id_or_name)
    if not yes and not typer.confirm(tr("Delete the route {id}?").format(id=route_id)):
        raise typer.Abort()
    try:
        client.delete(f"{APPGW_PATH}/{gid}/routes/{route_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Route deleted."))


# ---------------------------------------------------------------------------
# acme-providers : catalogue providers DNS-01 supportés
# ---------------------------------------------------------------------------


@app.command(name="acme-providers", help=tr(
        "List the DNS-01 providers supported for ACME certificates.\n"
        "\n"
        "Useful to choose the value to pass to the backend when configuring\n"
        "a custom domain certificate (looked up in the server catalog, not hard-coded\n"
        "in the CLI)."
    ))
def acme_providers() -> None:
    try:
        data = client.get(f"{APPGW_PATH}/acme/dns-providers")
    except client.APIError as e:
        raise _bail(e) from e
    render_acme_providers(data)


@listener_app.command(name="update", help=tr("Change the HTTP policy of a domain without recreating its certificate."))
def listener_update(
    id_or_name: str = typer.Argument(..., metavar="GW_ID|GW_NAME"),
    listener_id: str = typer.Option(..., "--listener-id"),
    l7_policy_file: Path | None = typer.Option(None, "--l7-policy-file"),
    clear_l7_policy: bool = typer.Option(False, "--clear-l7-policy"),
) -> None:
    body = policy_payload(l7_policy=(l7_policy_file, clear_l7_policy))
    if not body:
        rprint("[red]" + tr("Specify --l7-policy-file or --clear-l7-policy.") + "[/red]")
        raise typer.Exit(1)
    gid = _resolve_appgw(id_or_name)
    try:
        prepare_policy_write(body, gid, updating=True)
        response = client.patch(f"{APPGW_PATH}/{gid}/listeners/{listener_id}", json=body)
        verify_policy_response(body, response)
    except client.APIError as exc:
        raise policy_bail(exc) from None
