"""cetic bastion — Bastion SSH CETIC Cloud (accès SSH sécurisé).

Le Bastion CETIC Cloud fournit un point d'entrée SSH unique et auditable vers
vos ressources privées (VM, instances), sans exposer celles-ci sur Internet.
L'accès repose sur des certificats SSH éphémères signés à la demande par
l'autorité de certification (CA) de la plateforme : aucune clé statique à
déployer, révocation immédiate via KRL.

Sous-commandes :
    cetic bastion list
    cetic bastion get ID
    cetic bastion create --name N --region R --vpc VPC_ID
    cetic bastion delete ID [--yes]
    cetic bastion vpc list/add/rm BASTION [VPC_ID]
    cetic bastion attach-ip BASTION [--public-ip IP_ID]
    cetic bastion detach-ip BASTION [--yes]
    cetic bastion ca [--kind user|host]
    cetic bastion revoke [--serial N] [--key-id K] [--reason R]
    cetic bastion krl

Pour ouvrir une session interactive vers une cible privée, utilisez la
commande de premier niveau `cetic ssh <CIBLE>`.
"""
from __future__ import annotations

from typing import Any

import typer
from rich import print as rprint

from cetic import client
from cetic.i18n import tr
from cetic.commands._render import render_list, render_one
from cetic._auth_hint import NON_AUTHENTIFIE


BASTION_PATH = "/v1/bastions"

VALID_CA_KINDS = ("user", "host")


app = typer.Typer(help=tr("CETIC Cloud SSH bastion (secure SSH access)"))
vpc_app = typer.Typer(help=tr("VPCs covered by a bastion"))
app.add_typer(vpc_app, name="vpc")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_api_error(e: client.APIError) -> str:
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient rights to manage the bastion.")
    if e.status_code == 404:
        return tr("Bastion not found.")
    if e.status_code == 409:
        return tr("Conflict: {detail}").format(detail=e.detail)
    if e.status_code == 422:
        return tr("Invalid data: {detail}").format(detail=e.detail)
    if e.status_code == 429:
        return tr("Too many requests: rate limit exceeded. Try again in a few seconds.")
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return e.detail or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {detail}").format(detail=_format_api_error(e)) + "[/red]")
    return typer.Exit(1)


# ---------------------------------------------------------------------------
# Commandes — bastions
# ---------------------------------------------------------------------------


@app.command(name="list", help=tr("List the SSH bastions of the current organization."))
def list_bastions() -> None:
    try:
        items = client.get(BASTION_PATH)
    except client.APIError as e:
        raise _bail(e) from e

    render_list(
        items,
        title=tr("SSH bastions ({count})").format(count=len(items)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("region", tr("Region")),
            ("status", tr("Status")),
            ("endpoint_host", tr("Host")),
        ],
    )


@app.command(help=tr("Details of an SSH bastion."))
def get(bastion_id: str = typer.Argument(..., metavar="ID", help=tr("Bastion ID"))) -> None:
    try:
        bastion = client.get(f"{BASTION_PATH}/{bastion_id}")
    except client.APIError as e:
        raise _bail(e) from e
    render_one(bastion, title=f"Bastion {bastion.get('name', bastion_id)}")


@app.command(help=tr(
    "Create an SSH bastion in a VPC.\n\n"
    "The bastion exposes a single, auditable SSH entry point to the private "
    "resources of the VPC. Once it is `active`, open a session with "
    "`cetic ssh <TARGET> --bastion <host>`."
))
def create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Bastion name")),
    region: str = typer.Option(..., "--region", "-r", help=tr("Region (e.g. RNN, PAR, ABJ)")),
    vpc: str = typer.Option(..., "--vpc", help=tr("ID of the VPC where the bastion is deployed")),
    plan: str = typer.Option(
        "small", "--plan",
        help=tr("Sizing plan: small | medium | large (see `cetic bastion plans`)."),
    ),
) -> None:
    body: dict[str, Any] = {"name": name, "region": region, "vpc_id": vpc, "plan": plan}
    try:
        bastion = client.post(BASTION_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr(
        "Bastion created: [bold]{name}[/bold] ([dim]{id}[/dim], status {status})"
    ).format(name=bastion['name'], id=bastion['id'], status=bastion.get('status', '?')))
    endpoint = bastion.get("endpoint_host")
    if endpoint:
        rprint(
            "  " + tr("Host: [cyan]{host}[/cyan]:").format(host=endpoint) +
            f"{bastion.get('endpoint_port', 22)}"
        )


@app.command(help=tr("List the sizing plans of the SSH bastion (small/medium/large)."))
def plans() -> None:
    from cetic.commands._catalog import render_compute_plans
    render_compute_plans(kind="bastion", title=tr("SSH bastion plans"))


@app.command(help=tr("Delete an SSH bastion (irreversible)."))
def delete(
    bastion_id: str = typer.Argument(..., metavar="ID", help=tr("Bastion ID")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(
        tr("Delete bastion {id}? This action is irreversible.").format(id=bastion_id)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{BASTION_PATH}/{bastion_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Bastion deleted."))


# ---------------------------------------------------------------------------
# Commandes — VPC couverts (hot-plug)
# ---------------------------------------------------------------------------


@vpc_app.command(name="list", help=tr("List the VPCs covered by a bastion."))
def vpc_list(
    bastion_id: str = typer.Argument(..., metavar="BASTION", help=tr("Bastion ID.")),
) -> None:
    try:
        items = client.get(f"{BASTION_PATH}/{bastion_id}/vpcs")
    except client.APIError as e:
        raise _bail(e) from e
    render_list(
        items,
        title=tr("Covered VPCs ({count})").format(count=len(items)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("vnet_name", tr("Network")),
            ("vnet_cidr", "CIDR"),
        ],
    )


@vpc_app.command(name="add", help=tr("Add (hot-plug) a VPC to the coverage of a bastion."))
def vpc_add(
    bastion_id: str = typer.Argument(..., metavar="BASTION", help=tr("Bastion ID.")),
    vpc_id: str = typer.Argument(..., metavar="VPC_ID", help=tr("ID of the VPC to cover.")),
) -> None:
    try:
        vpc = client.post(f"{BASTION_PATH}/{bastion_id}/vpcs", json={"vpc_id": vpc_id})
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr(
        "VPC added to the coverage: [bold]{name}[/bold] ([dim]{id}[/dim])"
    ).format(name=vpc.get('name', vpc_id), id=vpc.get('id', vpc_id)))


@vpc_app.command(name="rm", help=tr("Remove a VPC from the coverage of a bastion."))
def vpc_rm(
    bastion_id: str = typer.Argument(..., metavar="BASTION", help=tr("Bastion ID.")),
    vpc_id: str = typer.Argument(..., metavar="VPC_ID", help=tr("ID of the VPC to remove.")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(
        tr("Remove VPC {vpc} from the coverage of bastion {bastion}?").format(
            vpc=vpc_id, bastion=bastion_id)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{BASTION_PATH}/{bastion_id}/vpcs/{vpc_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("VPC removed from the coverage."))


# ---------------------------------------------------------------------------
# Commandes — IP publique (attach / detach)
# ---------------------------------------------------------------------------


@app.command(name="attach-ip", help=tr(
    "Attach a public IP to a bastion.\n\n"
    "Without `--public-ip`, an available public IP of the bastion region is "
    "allocated automatically. The bastion host switches to this IP."
))
def attach_ip(
    bastion_id: str = typer.Argument(..., metavar="BASTION", help=tr("Bastion ID.")),
    public_ip: str | None = typer.Option(
        None, "--public-ip",
        help=tr("ID of an existing public IP to attach (otherwise an available IP "
                "of the region is allocated automatically)."),
    ),
) -> None:
    body: dict[str, Any] = {}
    if public_ip is not None:
        body["public_ip_id"] = public_ip
    try:
        bastion = client.post(f"{BASTION_PATH}/{bastion_id}/attach-ip", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    addr = bastion.get("public_ip_address") or bastion.get("endpoint_host") or "?"
    rprint("[green]✓[/green] " + tr("Public IP attached: [cyan]{address}[/cyan]").format(address=addr))


@app.command(name="detach-ip", help=tr(
    "Detach the public IP of a bastion.\n\n"
    "The host switches back to the private address; the IP goes back to the pool."
))
def detach_ip(
    bastion_id: str = typer.Argument(..., metavar="BASTION", help=tr("Bastion ID.")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(
        tr("Detach the public IP of bastion {id}?").format(id=bastion_id)
    ):
        raise typer.Abort()
    try:
        client.post(f"{BASTION_PATH}/{bastion_id}/detach-ip")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Public IP detached."))


# ---------------------------------------------------------------------------
# Commandes — CA / révocation
# ---------------------------------------------------------------------------


@app.command(help=tr(
    "Show the public key of the SSH certificate authority.\n\n"
    "The `user` CA signs the ephemeral client certificates (see `cetic ssh`); "
    "the `host` CA signs the host certificates. Add the `host` key to your "
    "`known_hosts` (`@cert-authority` directive) to check the identity of the "
    "bastion without TOFU."
))
def ca(
    kind: str = typer.Option(
        "user",
        "--kind",
        help=tr("SSH CA type to show (user = signs the client certificates, "
                "host = signs the host certificates)."),
        case_sensitive=False,
    ),
) -> None:
    kind_norm = kind.lower()
    if kind_norm not in VALID_CA_KINDS:
        rprint("[red]" + tr("Invalid --kind: '{kind}'. Allowed values: {values}.").format(
            kind=kind, values=', '.join(VALID_CA_KINDS)) + "[/red]")
        raise typer.Exit(1)

    try:
        resp = client.get(f"/v1/ssh/ca/{kind_norm}/public")
    except client.APIError as e:
        raise _bail(e) from e

    public_key = resp.get("public_key", "")
    # Sortie brute sur stdout — exploitable directement (>> known_hosts, etc.).
    print(public_key)  # noqa: T201


@app.command(help=tr(
    "Revoke an SSH certificate (by serial number or by key_id).\n\n"
    "The certificate is added to the revocation list (KRL) of the platform and "
    "refused at once by the bastion. Give at least `--serial` or `--key-id`."
))
def revoke(
    serial: int | None = typer.Option(
        None, "--serial", help=tr("Serial number of the certificate to revoke.")
    ),
    key_id: str | None = typer.Option(
        None, "--key-id", help=tr("Key identifier (key_id) of the certificate to revoke.")
    ),
    reason: str | None = typer.Option(
        None, "--reason", help=tr("Reason for the revocation (logged).")
    ),
) -> None:
    if serial is None and key_id is None:
        rprint("[red]" + tr("Error: give at least --serial or --key-id.") + "[/red]")
        raise typer.Exit(1)

    body: dict[str, Any] = {}
    if serial is not None:
        body["serial"] = serial
    if key_id is not None:
        body["key_id"] = key_id
    if reason is not None:
        body["reason"] = reason

    try:
        client.post("/v1/ssh/revoke", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Certificate revoked (added to the KRL)."))


@app.command(help=tr(
    "Show the revocation list of SSH certificates (KRL).\n\n"
    "Lists the certificates revoked by serial number and by key_id."
))
def krl() -> None:
    try:
        resp = client.get("/v1/ssh/krl")
    except client.APIError as e:
        raise _bail(e) from e

    serials = resp.get("serials") or []
    key_ids = resp.get("key_ids") or []

    from cetic import config

    fmt = config.get_output()
    if fmt in ("json", "yaml"):
        # Délègue le rendu structuré au helper (respecte CCP_OUTPUT).
        render_one({"serials": serials, "key_ids": key_ids}, title="KRL")
        return

    if not serials and not key_ids:
        rprint("[dim]" + tr("No revoked certificate.") + "[/dim]")
        return

    rows: list[dict[str, Any]] = []
    for s in serials:
        rows.append({"type": "serial", "value": str(s)})
    for k in key_ids:
        rows.append({"type": "key_id", "value": str(k)})
    render_list(
        rows,
        title=tr("Revoked certificates ({count})").format(count=len(rows)),
        columns=[("type", "Type"), ("value", tr("Value"))],
    )
