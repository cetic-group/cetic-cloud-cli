"""cetic dns — DNS privé : zones et enregistrements servis dans votre réseau.

Une zone DNS déclarée ici n'est servie QUE dans le réseau privé (VPC) du client :
aucun serveur public, aucune délégation depuis Internet. Les machines créées
dans ce réseau reçoivent automatiquement le résolveur comme serveur de noms.

    cetic dns zone list
    cetic dns zone get <ZONE>
    cetic dns zone create <NOM> --vpc <VPC> [--tier dev|prod] [--ttl 3600] [--dnssec]
    cetic dns zone verify <ZONE>          # domaine public uniquement
    cetic dns zone delete <ZONE>

    cetic dns record list <ZONE>
    cetic dns record set <ZONE> <NOM> <TYPE> <VALEUR>... [--ttl 3600]
    cetic dns record delete <ZONE> <NOM> <TYPE>

Trois points qui ne se devinent pas (contrat de l'API DNS) :

1. **`record set` REMPLACE** — l'unité d'édition est le rrset, c'est-à-dire le
   couple (nom, type) et TOUTES ses valeurs. Poser une valeur sur un nom qui en
   portait déjà supprime les précédentes. D'où `set` et non `add`, qui mentirait.
2. **La portée est le VPC, pas le sous-réseau** — le résolveur a une patte dans
   chaque sous-réseau du VPC et y répond les mêmes zones. D'où `--vpc`.
3. **Le niveau (`--tier`) est une propriété du RÉSEAU** — toutes les zones d'un
   même VPC partagent leur résolveur, donc son niveau.

Le résolveur est posé dans la configuration d'une machine **à sa création** :
activer le DNS privé sur un réseau déjà peuplé ne rend pas la zone visible
depuis les machines existantes.
"""

from __future__ import annotations

from typing import Any

import typer
from rich import print as rprint

from cetic import client, config
from cetic._resolve import looks_like_uuid, resolve_id
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

ZONES_PATH = "/v1/dns/zones"

#: Types ouverts au client (contrat d'API — `models/dns_record.ALLOWED_RECORD_TYPES`).
#: `NS` y figure : celui de l'apex est posé par la plateforme et rendu en lecture
#: seule ; une délégation sur un sous-nom est refusée (422) — une zone privée ne
#: délègue rien.
RECORD_TYPES: tuple[str, ...] = ("A", "AAAA", "CNAME", "MX", "TXT", "SRV", "CAA", "NS")

app = typer.Typer(help=tr("Private DNS: zones and records served in your network"))
zone_app = typer.Typer(help=tr("Private DNS zones"))
record_app = typer.Typer(help=tr("Records of a zone (rrsets)"))
app.add_typer(zone_app, name="zone")
app.add_typer(record_app, name="record")


# ---------------------------------------------------------------------------
# Helpers purs (testables unitairement)
# ---------------------------------------------------------------------------


def qualify(name: str, zone_name: str) -> str:
    """Rend la forme pleinement qualifiée d'un nom d'enregistrement.

    Accepte le relatif (`www`), l'absolu (`www.corp.internal`) et `@` pour
    l'apex — les trois formes que l'API accepte. C'est cette forme qui sert à
    retrouver le rrset dans le listing, dont les noms sont toujours qualifiés.
    """
    n = (name or "").strip().lower().rstrip(".")
    z = (zone_name or "").strip().lower().rstrip(".")
    if n in ("", "@"):
        return z
    if n == z or n.endswith(f".{z}"):
        return n
    return f"{n}.{z}"


def find_record_set(
    rrsets: list[dict[str, Any]], *, fqdn: str, record_type: str
) -> dict[str, Any] | None:
    """Retrouve le rrset par son couple (nom, type) — jamais par UUID.

    En ligne de commande on pense « le A de www », pas un identifiant : l'UUID
    du rrset n'est exposé que dans la sortie JSON/YAML.
    """
    for r in rrsets:
        if (
            str(r.get("name", "")).lower().rstrip(".") == fqdn
            and str(r.get("record_type", "")).upper() == record_type
        ):
            return r
    return None


def normalize_record_type(value: str) -> str:
    """Normalise et valide un type d'enregistrement contre le catalogue ouvert."""
    rtype = (value or "").strip().upper()
    if rtype not in RECORD_TYPES:
        raise typer.BadParameter(
            tr("Invalid record type: {value}. Expected one of {allowed}.").format(
                value=repr(value), allowed=", ".join(RECORD_TYPES))
        )
    return rtype


def _fmt_values(values: Any) -> str:
    if isinstance(values, list):
        return ", ".join(str(v) for v in values) if values else "-"
    return str(values) if values else "-"


# ---------------------------------------------------------------------------
# Erreurs
# ---------------------------------------------------------------------------


def _bail(e: client.APIError) -> typer.Exit:
    """Affiche l'erreur API telle qu'elle vient. Rien de plus, et c'est voulu.

    Les messages de l'API portent déjà le geste à faire : autre nom, niveau
    effectif du réseau, enregistrements à retirer d'abord.

    ⚠️ **Ne pas ré-ajouter de glose sur le 503.** Une version antérieure de ce
    fichier ajoutait « le service DNS n'est pas déployé ici : réessayer n'y
    changera rien » — une ancienne description de l'API, qui
    n'est plus vraie. Les deux seuls 503 que le domaine DNS émet disent
    l'inverse et demandent de réessayer : « Votre serveur DNS n'est pas
    encore prêt » et la vérification de zone (résolveur de vérification en
    panne, « votre enregistrement TXT n'est pas en cause »). Le client lisait
    donc deux phrases contradictoires — et sur `zone verify`, celui qui renonce
    perd sa zone : `_expire_unverified_zones` la supprime 7 jours après sa
    CRÉATION, pas après la dernière tentative.
    """
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
    return typer.Exit(1)


# ---------------------------------------------------------------------------
# Résolution d'une zone
# ---------------------------------------------------------------------------


def _zone_by_name(name: str) -> str:
    """UUID de la zone portant ce nom (unicité par organisation)."""
    wanted = name.strip().lower().rstrip(".")
    try:
        zones = client.get(ZONES_PATH)
    except client.APIError as e:
        raise _bail(e) from e
    matches = [z for z in zones if str(z.get("name", "")).lower() == wanted]
    if not matches:
        rprint("[red]" + tr("No DNS zone named '{name}'.").format(name=name) + "[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]


def _fetch_zone(zone_ref: str) -> dict[str, Any]:
    """Fiche complète de la zone désignée par son UUID ou son nom.

    La fiche — et pas seulement l'identifiant : le nom de la zone est ce qui
    permet de qualifier un nom d'enregistrement saisi en relatif.
    """
    zone_id = zone_ref if looks_like_uuid(zone_ref) else _zone_by_name(zone_ref)
    try:
        return client.get(f"{ZONES_PATH}/{zone_id}")
    except client.APIError as e:
        raise _bail(e) from e


def _print_challenge(zone: dict[str, Any]) -> None:
    """Affiche la preuve de possession à publier, s'il y en a une.

    Rendue uniquement sur un **domaine public** en attente : personne ne possède
    `.local`, une zone à suffixe interne part directement en provisionnement.
    """
    challenge = zone.get("ownership_challenge")
    if not challenge:
        return
    rprint("\n[yellow]" + tr(
        "This name is a public domain: publish this record in its public DNS, "
        "then run the verification again."
    ) + "[/yellow]")
    render_list(
        [
            {
                "type": challenge.get("record_type", "TXT"),
                "name": challenge.get("record_name"),
                "value": challenge.get("record_value"),
            }
        ],
        title=tr("Ownership record to publish"),
        columns=[("type", tr("Type")), ("name", tr("Name")), ("value", tr("Value"))],
    )
    rprint("[dim]" + tr("Then: cetic dns zone verify {zone}").format(
        zone=zone.get("name") or zone.get("id")) + "[/dim]")


# ---------------------------------------------------------------------------
# Zones
# ---------------------------------------------------------------------------


@zone_app.command(name="list", help=tr("List the private DNS zones of the organization."))
def list_zones() -> None:
    try:
        items = client.get(ZONES_PATH)
    except client.APIError as e:
        raise _bail(e) from e

    if config.get_output() in ("json", "yaml"):
        # Charge de l'API telle quelle : `dnssec_enabled`, `error_message` et
        # `created_at` ne sont pas dans la table, ils ne doivent pas disparaître
        # de la sortie machine pour autant.
        render_list(items, title="", columns=[])
        return

    rows = [
        {
            "id": z.get("id"),
            "name": z.get("name"),
            "vpc_id": z.get("vpc_id"),
            "region": z.get("region"),
            "status": z.get("status"),
            "default_ttl": z.get("default_ttl"),
            "record_sets_count": z.get("record_sets_count"),
        }
        for z in items
    ]
    render_list(
        rows,
        title=tr("DNS zones ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("name", "Zone"),
            ("vpc_id", "VPC"),
            ("region", tr("Region")),
            ("status", tr("Status")),
            ("default_ttl", "TTL"),
            ("record_sets_count", tr("Records")),
        ],
    )


@zone_app.command(name="get", help=tr(
    "Zone sheet: state, resolver to query, ownership proof."))
def get_zone(zone: str = typer.Argument(..., help=tr("UUID or name of the zone"))) -> None:
    z = _fetch_zone(zone)

    if config.get_output() in ("json", "yaml"):
        # Fiche brute — `resolver.endpoints` et `ownership_challenge` compris.
        render_one(z, title=f"Zone {z.get('name', zone)}")
        return

    resolver = z.get("resolver") or {}
    render_one(
        {
            "id": z.get("id"),
            "name": z.get("name"),
            "vpc_id": z.get("vpc_id"),
            "region": z.get("region"),
            "status": z.get("status"),
            "default_ttl": z.get("default_ttl"),
            "dnssec_enabled": z.get("dnssec_enabled"),
            "record_sets_count": z.get("record_sets_count"),
            "error_message": z.get("error_message"),
            "created_at": z.get("created_at"),
            "resolver_tier": resolver.get("tier"),
            "resolver_status": resolver.get("status"),
            "resolver_ns": resolver.get("ns_hostname"),
        },
        title=f"Zone {z.get('name', zone)}",
    )

    # Une adresse PAR SOUS-RÉSEAU : depuis une machine, il faut celle de SON
    # sous-réseau — toutes répondent la même chose, mais chacune n'est joignable
    # que depuis le sien. `endpoints` est le seul champ qui dit laquelle.
    endpoints = resolver.get("endpoints") or []
    if endpoints:
        render_list(
            [
                {
                    "address": ep.get("address"),
                    "vnet_name": ep.get("vnet_name"),
                    "vnet_cidr": ep.get("vnet_cidr"),
                    "vnet_id": ep.get("vnet_id"),
                }
                for ep in endpoints
            ],
            title=tr("Resolver: one address per subnet"),
            columns=[
                ("address", tr("Address")),
                ("vnet_name", tr("Subnet")),
                ("vnet_cidr", "CIDR"),
                ("vnet_id", tr("Subnet ID")),
            ],
        )
        rprint("[dim]" + tr(
            "From a machine, use the address of ITS subnet: an address taken from "
            "another network does not answer."
        ) + "[/dim]")
    elif resolver.get("addresses"):
        # Repli : une API antérieure au champ `endpoints` ne rend que les adresses.
        rprint(tr("Resolver: {addresses}").format(addresses=", ".join(resolver["addresses"])))
    else:
        rprint("[dim]" + tr("Resolver not up yet: no address to query.") + "[/dim]")

    if resolver.get("applies_to_new_guests_only"):
        rprint("[yellow]⚠[/yellow] " + tr(
            "Machines receive this resolver [bold]when they are created[/bold]: "
            "those that already existed in this network keep theirs and will not "
            "see the zone."
        ))

    _print_challenge(z)


@zone_app.command(name="create", help=tr(
    "Create a private DNS zone served in a VPC. An internal suffix (`corp.internal`, "
    "`home.arpa`, `lan`) goes straight to provisioning. A **public domain** "
    "(`example.com`) starts pending proof: nothing is created until the TXT shown "
    "here is published in its public DNS and checked by `cetic dns zone verify`."))
def create_zone(
    name: str = typer.Argument(..., help=tr("Name of the zone, e.g. corp.internal")),
    vpc: str = typer.Option(
        ...,
        "--vpc",
        help=tr(
            "UUID or name of the served VPC. It is the PRIVATE NETWORK, not the subnet: "
            "the resolver has a leg in each of them and answers the same zones there."
        ),
    ),
    tier: str = typer.Option(
        "dev",
        "--tier",
        case_sensitive=False,
        help=tr(
            "dev = one server, prod = redundant pair (automatic failover). Property of "
            "the NETWORK: all the zones of the VPC share it. A tier other than the one "
            "already in place is refused (409), with the effective tier."
        ),
    ),
    ttl: int | None = typer.Option(
        None,
        "--ttl",
        help=tr("Default TTL of the records (60 to 604800 s). Omitted = platform setting."),
    ),
    dnssec: bool = typer.Option(
        False,
        "--dnssec",
        help=tr("Sign the zone. Pointless on a private zone (no chain of trust)."),
    ),
) -> None:
    tier_norm = tier.lower()
    if tier_norm not in ("dev", "prod"):
        rprint("[red]" + tr("Invalid --tier: '{tier}'. Allowed values: dev, prod.").format(tier=tier)
               + "[/red]")
        raise typer.Exit(1)

    vpc_id = resolve_id("/v1/vpcs", vpc)
    body: dict[str, Any] = {
        "name": name,
        "vpc_id": vpc_id,
        "tier": tier_norm,
        "dnssec_enabled": dnssec,
    }
    # Omis = « prendre le réglage de la plateforme ». Envoyer un défaut en dur
    # rendrait ce réglage mort.
    if ttl is not None:
        body["default_ttl"] = ttl

    try:
        z = client.post(ZONES_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e

    rprint("[green]✓[/green] " + tr("Zone created: [bold]{id}[/bold] (status: {status})").format(
        id=z["id"], status=z.get("status", "?")))
    if z.get("status") == "pending_verification":
        _print_challenge(z)
    else:
        rprint("[dim]" + tr(
            "The resolver is provisioned in a few minutes. Follow with: "
            "cetic dns zone get {zone}"
        ).format(zone=z.get("name") or z["id"]) + "[/dim]")


@zone_app.command(name="verify", help=tr(
    "Check the ownership proof of a public domain, then provision. Pointless on an "
    "internal suffix: nobody owns `.local`, there is nothing to prove."))
def verify_zone(zone: str = typer.Argument(..., help=tr("UUID or name of the zone"))) -> None:
    z = _fetch_zone(zone)
    try:
        z = client.post(f"{ZONES_PATH}/{z['id']}/verify")
    except client.APIError as e:
        raise _bail(e) from e

    status = z.get("status", "?")
    if status == "pending_verification":
        rprint("[yellow]" + tr("Proof not found: the zone stays pending.") + "[/yellow]")
        _print_challenge(z)
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Zone verified: [bold]{name}[/bold] (status: {status})").format(
        name=z.get("name"), status=status))


@zone_app.command(name="delete", help=tr(
    "Delete a zone. Refused while it holds records. If it is the last zone of the "
    "network, the resolver is removed, and the machines already created keep querying "
    "it first: each uncached resolution waits for its timeout before falling back on "
    "the platform relay, until they are recreated."))
def delete_zone(
    zone: str = typer.Argument(..., help=tr("UUID or name of the zone")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    z = _fetch_zone(zone)
    if not yes and not typer.confirm(
        tr("Delete zone {name}? If it is the last one of the network, its resolver "
           "will be removed.").format(name=z.get("name"))
    ):
        raise typer.Abort()
    try:
        client.delete(f"{ZONES_PATH}/{z['id']}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Zone deleted."))


# ---------------------------------------------------------------------------
# Enregistrements (rrsets)
# ---------------------------------------------------------------------------


@record_app.command(name="list", help=tr(
    "List the records of the zone, values included. Those set by the platform (the "
    "NS of the apex) are read-only: they describe the zone, they cannot be changed."))
def list_records(zone: str = typer.Argument(..., help=tr("UUID or name of the zone"))) -> None:
    z = _fetch_zone(zone)
    try:
        items = client.get(f"{ZONES_PATH}/{z['id']}/records")
    except client.APIError as e:
        raise _bail(e) from e

    if config.get_output() in ("json", "yaml"):
        # Brut : l'UUID du rrset et la liste de valeurs n'ont de sens que là.
        render_list(items, title="", columns=[])
        return

    rows = [
        {
            "name": r.get("name"),
            "record_type": r.get("record_type"),
            "ttl": r.get("ttl"),
            "records": _fmt_values(r.get("records")),
            "managed": tr("platform") if r.get("is_system_managed") else "-",
        }
        for r in items
    ]
    render_list(
        rows,
        title=tr("Records of {zone} ({count})").format(zone=z.get("name"), count=len(rows)),
        columns=[
            ("name", tr("Name")),
            ("record_type", tr("Type")),
            ("ttl", "TTL"),
            ("records", tr("Values")),
            ("managed", tr("Managed by")),
        ],
    )


@record_app.command(name="set", help=tr(
    "Set the (name, type) pair and ALL its values. [bold]REPLACES, does not add.[/bold] "
    "The unit of editing is the rrset: `cetic dns record set corp.internal www A "
    "10.0.0.11` on a name that already held `10.0.0.10` [bold]deletes[/bold] "
    "`10.0.0.10`. To add a value, list first (`cetic dns record list`) and send the "
    "full list again. That is why the command is called `set`: an `add` would lie."))
def set_record(
    zone: str = typer.Argument(..., help=tr("UUID or name of the zone")),
    name: str = typer.Argument(
        ...,
        help=tr("Relative name (www), absolute name, or @ for the apex "
                "(253 characters at most, zone name included)"),
    ),
    record_type: str = typer.Argument(
        ..., help=tr("Type: {types}").format(types=", ".join(RECORD_TYPES))),
    values: list[str] = typer.Argument(
        ...,
        help=tr("Values, in presentation syntax ('10 mail.example.com.', '\"v=spf1 -all\"')"),
    ),
    ttl: int | None = typer.Option(
        None, "--ttl", help=tr("TTL in seconds (60 to 604800). API default: 3600.")
    ),
) -> None:
    rtype = normalize_record_type(record_type)
    z = _fetch_zone(zone)
    fqdn = qualify(name, z.get("name", ""))

    # Le rrset s'adresse par (nom, type) — on résout l'UUID depuis le listing,
    # jamais en le demandant à l'utilisateur.
    try:
        existing = client.get(f"{ZONES_PATH}/{z['id']}/records")
    except client.APIError as e:
        raise _bail(e) from e
    current = find_record_set(existing, fqdn=fqdn, record_type=rtype)

    try:
        if current is None:
            body: dict[str, Any] = {
                "name": name,
                "record_type": rtype,
                "records": list(values),
            }
            if ttl is not None:
                body["ttl"] = ttl
            r = client.post(f"{ZONES_PATH}/{z['id']}/records", json=body)
            created = True
        else:
            patch: dict[str, Any] = {"records": list(values)}
            if ttl is not None:
                patch["ttl"] = ttl
            r = client.patch(
                f"{ZONES_PATH}/{z['id']}/records/{current['id']}", json=patch
            )
            created = False
    except client.APIError as e:
        raise _bail(e) from e

    message = (tr("Record created: [bold]{name} {type}[/bold] → {values}") if created
               else tr("Record replaced: [bold]{name} {type}[/bold] → {values}"))
    rprint("[green]✓[/green] " + message.format(
        name=r.get("name", fqdn), type=rtype, values=_fmt_values(r.get("records"))))


@record_app.command(name="delete", help=tr("Delete the (name, type) pair and all its values."))
def delete_record(
    zone: str = typer.Argument(..., help=tr("UUID or name of the zone")),
    name: str = typer.Argument(
        ...,
        help=tr("Relative name (www), absolute name, or @ for the apex "
                "(253 characters at most, zone name included)"),
    ),
    record_type: str = typer.Argument(
        ..., help=tr("Type: {types}").format(types=", ".join(RECORD_TYPES))),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rtype = normalize_record_type(record_type)
    z = _fetch_zone(zone)
    fqdn = qualify(name, z.get("name", ""))

    try:
        existing = client.get(f"{ZONES_PATH}/{z['id']}/records")
    except client.APIError as e:
        raise _bail(e) from e
    current = find_record_set(existing, fqdn=fqdn, record_type=rtype)
    if current is None:
        rprint("[red]" + tr("No {type} record on '{name}'.").format(type=rtype, name=fqdn) + "[/red]")
        raise typer.Exit(1)

    if not yes and not typer.confirm(
        tr("Delete {name} {type} ({values})?").format(
            name=fqdn, type=rtype, values=_fmt_values(current.get("records")))
    ):
        raise typer.Abort()

    try:
        client.delete(f"{ZONES_PATH}/{z['id']}/records/{current['id']}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Record deleted: [bold]{name} {type}[/bold].").format(
        name=fqdn, type=rtype))
