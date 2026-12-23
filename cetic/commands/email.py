"""cetic email — messagerie hébergée : domaines, adresses, alias, jetons.

    cetic email domain list
    cetic email domain create <FQDN>
    cetic email domain show <FQDN>        # enregistrements DNS à poser + leur état
    cetic email domain verify <FQDN>      # constate la preuve de possession
    cetic email domain recheck <FQDN>     # re-constate l'état des enregistrements
    cetic email domain delete <FQDN>

    cetic email account list [--domain <FQDN>]
    cetic email account create <ADRESSE> [--quota-gb N] [--comment ...] [--imap/--no-imap]
    cetic email account show <ADRESSE>    # + bloc « Configuration client »
    cetic email account update <ADRESSE> [--enable/--disable] [--forward <DEST>]...
    cetic email account password <ADRESSE>
    cetic email account delete <ADRESSE>
    cetic email account token list|create|revoke <ADRESSE>

    cetic email alias list [--domain <FQDN>]
    cetic email alias create <ADRESSE> --to <DEST> [--to <DEST>]... [--wildcard]
    cetic email alias update <ADRESSE> [--to <DEST>]... [--wildcard/--no-wildcard]
    cetic email alias delete <ADRESSE>

Points qui ne se devinent pas :

- **Le mot de passe ne passe jamais en argument** : il est demandé
  interactivement (saisie masquée), ou lu sur l'entrée standard quand celle-ci
  n'est pas un terminal. Un mot de passe en argument finit dans l'historique du
  shell et dans la liste des processus.
- **Un domaine naît en attente** : le nom est réservé, rien n'est routé tant que
  le TXT de possession n'est pas publié et constaté (`domain verify`).
- **`--to` et `--forward` REMPLACENT** la liste existante : envoyer une seule
  adresse retire toutes les autres.
- Les réglages antispam et « Envoyer en tant que » ne s'écrivent pas ici : les
  premiers sont forcés côté plateforme, le second est une élévation de privilège
  qui se délègue par l'IAM et se pilote depuis la console.
"""

from __future__ import annotations

import sys
from typing import Any

import typer
from rich import print as rprint

from cetic import client, config
from cetic._resolve import looks_like_uuid
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

DOMAINS_PATH = "/v1/email/domains"
ACCOUNTS_PATH = "/v1/email/accounts"
ALIASES_PATH = "/v1/email/aliases"

#: Plancher du mot de passe de boîte, aligné sur le contrat d'API. Un mot de
#: passe de boîte s'éprouve directement sur IMAP/SMTP, exposés à Internet et
#: sans limitation applicative — d'où un plancher plus haut que celui de la
#: console.
PASSWORD_MIN_LENGTH = 12

app = typer.Typer(help=tr("Hosted email: domains, addresses and aliases"))
domain_app = typer.Typer(help=tr("Email domains"))
account_app = typer.Typer(help=tr("Addresses (mailboxes)"))
token_app = typer.Typer(help=tr("App tokens of an address"))
alias_app = typer.Typer(help=tr("Aliases (redirections without a mailbox)"))
app.add_typer(domain_app, name="domain")
app.add_typer(account_app, name="account")
app.add_typer(alias_app, name="alias")
account_app.add_typer(token_app, name="token")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
    return typer.Exit(1)


def _fmt_bytes(value: Any) -> str:
    """Rend une taille en octets sous forme lisible (Go/Mo), « — » si absente."""
    if value is None:
        return "-"
    try:
        size = float(value)
    except (TypeError, ValueError):
        return str(value)
    if size >= 1024**3:
        return tr("{size} GB").format(size=f"{size / 1024**3:.1f}")
    if size >= 1024**2:
        return tr("{size} MB").format(size=f"{size / 1024**2:.1f}")
    return tr("{size} B").format(size=int(size))


def _fmt_list(values: Any) -> str:
    if isinstance(values, list):
        return ", ".join(str(v) for v in values) if values else "-"
    return str(values) if values else "-"


def _yes_no(value: Any) -> str:
    return tr("yes") if value else tr("no")


def read_password(label: str) -> str:
    """Obtient un mot de passe SANS jamais le prendre en argument de commande.

    Terminal → saisie masquée avec confirmation. Entrée standard redirigée
    (script, tube) → première ligne lue telle quelle : c'est le seul moyen
    d'automatiser sans écrire le secret dans l'historique du shell ni dans la
    liste des processus.

    ⚠️ `rstrip("\\r\\n")` et non `rstrip("\\n")` : un fichier de mots de passe
    écrit sous Windows (ou lu par le binaire PyInstaller Windows) porte des fins
    de ligne CRLF. Le `\\r` conservé partait dans le mot de passe, la boîte était
    créée avec un secret intypable, et l'échec ne ressortait que plus tard en
    erreur d'authentification IMAP.

    La longueur est vérifiée ICI, avant tout appel : sur un terminal, le plancher
    de l'API ferait saisir DEUX fois (confirmation) un mot de passe trop court
    avant de rendre son 422. L'API reste l'autorité — son refus est relayé tel
    quel si elle est plus stricte que ce plancher.
    """
    if not sys.stdin.isatty():
        password = sys.stdin.readline().rstrip("\r\n")
        if not password:
            rprint(
                "[red]" + tr("No password received on standard input.") + "[/red]\n"
                "[dim]" + tr("Example:") + " printf '%s' \"$PASSWORD\" | cetic email account create …[/dim]"
            )
            raise typer.Exit(1)
    else:
        password = typer.prompt(label, hide_input=True, confirmation_prompt=True)

    if len(password) < PASSWORD_MIN_LENGTH:
        rprint(
            "[red]" + tr("Password too short: {min} characters minimum.").format(
                min=PASSWORD_MIN_LENGTH) + "[/red]\n"
            "[dim]" + tr("A mailbox password can be tried directly on IMAP/SMTP, which are "
                         "exposed to the Internet without application rate limiting.") + "[/dim]"
        )
        raise typer.Exit(1)
    return password


def _find_by(path: str, field: str, value: str, *, missing: str) -> str:
    """UUID de la ressource dont `field` vaut `value` — ou l'UUID passé tel quel."""
    if looks_like_uuid(value):
        return value
    wanted = value.strip().lower()
    try:
        items = client.get(path)
    except client.APIError as e:
        raise _bail(e) from e
    matches = [it for it in items if str(it.get(field, "")).lower() == wanted]
    if not matches:
        rprint("[red]" + missing.format(value=value) + "[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]


def _domain_id(ref: str) -> str:
    return _find_by(DOMAINS_PATH, "name", ref, missing=tr("No email domain '{value}'."))


def _account_id(ref: str) -> str:
    return _find_by(ACCOUNTS_PATH, "address", ref, missing=tr("No address '{value}'."))


def _alias_id(ref: str) -> str:
    return _find_by(ALIASES_PATH, "address", ref, missing=tr("No alias '{value}'."))


def _raw_if_structured(items: list[dict[str, Any]]) -> bool:
    """Sortie JSON/YAML → la charge de l'API telle quelle, sans rien formater.

    Une liste rendue en JSON sert à être relue par un programme : `jq
    '.[].destinations[]'` a besoin du TABLEAU, pas de « a@ex.com, b@ex.com », et
    une jauge a besoin de `quota_bytes`, pas de « 5.0 Go ». Les libellés lisibles
    n'ont de sens qu'en table — et un champ que la table n'affiche pas ne doit
    pas disparaître de la sortie machine pour autant.
    """
    if config.get_output() not in ("json", "yaml"):
        return False
    render_list(items, title="", columns=[])
    return True


def _render_dns_records(domain: dict[str, Any]) -> None:
    """Affiche les enregistrements DNS attendus, un par ligne, copiables tels quels.

    La valeur est rendue ENTIÈRE (un MX porte sa priorité) ; `hostname` et
    `priority` sont donnés à côté parce que les interfaces DNS demandent presque
    toujours deux champs pour un MX — y coller la ligne complète invalide
    l'enregistrement, et plus aucun courrier n'arrive.
    """
    records: list[dict[str, Any]] = []
    verification = domain.get("verification")
    if verification:
        records.append(verification)
    records.extend(domain.get("records") or [])
    if not records:
        return
    rows = [
        {
            "type": r.get("type"),
            "name": r.get("name"),
            "value": r.get("value"),
            # `hostname` + `priority` vont par PAIRE, et c'est le couple que
            # réclament les interfaces DNS (IONOS, OVH, Cloudflare, Gandi…) pour
            # un MX. Rendre la seule `value` — « 10 mail.exemple.com. » — conduit
            # à coller la priorité dans le champ « serveur » : l'enregistrement
            # devient invalide et plus aucun courrier n'arrive, sans que rien ne
            # le signale. L'API sert le découpage déjà fait ; l'ignorer
            # reproduisait exactement la panne muette qu'il existe pour éviter.
            "hostname": r.get("hostname") or "-",
            "priority": r.get("priority") if r.get("priority") is not None else "-",
            "status": r.get("status"),
            "purpose": r.get("purpose"),
        }
        for r in records
    ]
    render_list(
        rows,
        title=tr("DNS records expected in the domain zone"),
        columns=[
            ("type", "Type"),
            ("name", tr("Name")),
            ("value", tr("Value")),
            ("hostname", tr("Server (MX)")),
            ("priority", tr("Priority")),
            ("status", tr("State")),
            ("purpose", tr("Purpose")),
        ],
    )
    if any(r.get("exceeds_lookup_limit") for r in records):
        rprint("[yellow]⚠[/yellow] " + tr(
            "The zone exceeds the 10 SPF DNS lookups: the value is right, "
            "but SPF returns an error for the whole domain."
        ))


def _render_client_config(config_block: dict[str, Any] | None) -> None:
    """Affiche le bloc « Configuration client » (IMAP/POP3 + SMTP)."""
    if not config_block:
        return
    rows = []
    for key in ("incoming", "outgoing"):
        ep = config_block.get(key)
        if not ep:
            continue
        rows.append(
            {
                "role": tr("Incoming") if key == "incoming" else tr("Outgoing"),
                "protocol": ep.get("protocol"),
                "hostname": ep.get("hostname"),
                "port": ep.get("port"),
                "security": ep.get("security"),
            }
        )
    if not rows:
        return
    render_list(
        rows,
        title=tr("Client configuration"),
        columns=[
            ("role", tr("Role")),
            ("protocol", tr("Protocol")),
            ("hostname", tr("Server")),
            ("port", tr("Port")),
            ("security", tr("Security")),
        ],
    )
    hint = config_block.get("username_hint")
    if hint:
        rprint(f"[dim]{hint}[/dim]")


# ---------------------------------------------------------------------------
# Domaines
# ---------------------------------------------------------------------------


@domain_app.command(name="list", help=tr("List the email domains of the organization."))
def list_domains() -> None:
    try:
        items = client.get(DOMAINS_PATH)
    except client.APIError as e:
        raise _bail(e) from e

    if _raw_if_structured(items):
        return
    rows = [
        {
            "id": d.get("id"),
            "name": d.get("name"),
            "status": d.get("status"),
            "accounts_count": d.get("accounts_count"),
            "aliases_count": d.get("aliases_count"),
            "verified_at": d.get("verified_at"),
            "externally_managed": _yes_no(d.get("externally_managed")),
        }
        for d in items
    ]
    render_list(
        rows,
        title=tr("Email domains ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("name", tr("Domain")),
            ("status", tr("Status")),
            ("accounts_count", tr("Addresses")),
            ("aliases_count", tr("Aliases")),
            ("verified_at", tr("Verified at")),
            ("externally_managed", tr("Managed by Terraform")),
        ],
    )


@domain_app.command(name="create", help=tr(
    "Declare a domain. The name is reserved, nothing is routed right away.\n\n"
    "Then publish the ownership TXT record (`cetic email domain show`) "
    "and run `cetic email domain verify`."))
def create_domain(
    fqdn: str = typer.Argument(..., help=tr("Domain name, e.g. example.com")),
) -> None:
    try:
        d = client.post(DOMAINS_PATH, json={"name": fqdn})
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Domain declared: [bold]{id}[/bold] (status: {status})").format(
        id=d["id"], status=d.get("status", "?")))
    rprint("[dim]" + tr("Records to publish: cetic email domain show {name}").format(
        name=d.get("name", fqdn)) + "[/dim]")


@domain_app.command(name="show", help=tr(
    "Domain sheet: DNS records to create, their state, and the "
    "configuration to copy into an email client."))
def show_domain(fqdn: str = typer.Argument(..., help=tr("UUID or name of the domain"))) -> None:
    domain_id = _domain_id(fqdn)
    try:
        d = client.get(f"{DOMAINS_PATH}/{domain_id}")
    except client.APIError as e:
        raise _bail(e) from e

    if config.get_output() in ("json", "yaml"):
        render_one(d, title=tr("Domain {name}").format(name=d.get("name", fqdn)))
        return

    render_one(
        {
            "id": d.get("id"),
            "name": d.get("name"),
            "status": d.get("status"),
            "verified_at": d.get("verified_at"),
            "dkim_generated_at": d.get("dkim_generated_at"),
            "externally_managed": d.get("externally_managed"),
            "accounts_count": d.get("accounts_count"),
            "aliases_count": d.get("aliases_count"),
            "created_at": d.get("created_at"),
        },
        title=tr("Domain {name}").format(name=d.get("name", fqdn)),
    )
    _render_dns_records(d)
    _render_client_config(d.get("client_config"))


@domain_app.command(name="verify", help=tr(
    "Check the ownership TXT record and activate the domain. Safe to run again."))
def verify_domain(fqdn: str = typer.Argument(..., help=tr("UUID or name of the domain"))) -> None:
    domain_id = _domain_id(fqdn)
    try:
        d = client.post(f"{DOMAINS_PATH}/{domain_id}/verify")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Domain [bold]{name}[/bold]: status {status}").format(
        name=d.get("name", fqdn), status=d.get("status", "?")))


@domain_app.command(name="recheck", help=tr(
    "Check the state of the zone records again and show the updated sheet.\n\n"
    "Use it right after publishing the records at the DNS provider."))
def recheck_domain(fqdn: str = typer.Argument(..., help=tr("UUID or name of the domain"))) -> None:
    domain_id = _domain_id(fqdn)
    try:
        d = client.post(f"{DOMAINS_PATH}/{domain_id}/recheck")
    except client.APIError as e:
        raise _bail(e) from e

    if config.get_output() in ("json", "yaml"):
        render_one(d, title=tr("Domain {name}").format(name=d.get("name", fqdn)))
        return
    rprint("[green]✓[/green] " + tr("State checked again: status {status}").format(
        status=d.get("status", "?")))
    _render_dns_records(d)


@domain_app.command(name="delete", help=tr(
    "Delete a domain. Refused while it holds addresses or aliases."))
def delete_domain(
    fqdn: str = typer.Argument(..., help=tr("UUID or name of the domain")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    domain_id = _domain_id(fqdn)
    if not yes and not typer.confirm(tr("Delete the domain {name}?").format(name=fqdn)):
        raise typer.Abort()
    try:
        client.delete(f"{DOMAINS_PATH}/{domain_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Domain deleted."))


# ---------------------------------------------------------------------------
# Adresses
# ---------------------------------------------------------------------------


@account_app.command(name="list", help=tr("List the addresses of the organization."))
def list_accounts(
    domain: str | None = typer.Option(
        None, "--domain", help=tr("Only return the addresses of this domain (UUID or name).")
    ),
) -> None:
    params: dict[str, str] = {}
    if domain:
        params["domain_id"] = _domain_id(domain)
    try:
        items = client.get(ACCOUNTS_PATH, params=params or None)
    except client.APIError as e:
        raise _bail(e) from e

    if _raw_if_structured(items):
        return
    rows = [
        {
            "id": a.get("id"),
            "address": a.get("address"),
            "quota": _fmt_bytes(a.get("quota_bytes")),
            "usage": _fmt_bytes(a.get("usage_bytes")),
            "enabled": _yes_no(a.get("enabled")),
            "imap": _yes_no(a.get("enable_imap")),
            "pop3": _yes_no(a.get("enable_pop")),
            "forward": _fmt_list(a.get("forward_destination"))
            if a.get("forward_enabled")
            else "-",
            "managed": tr("platform") if a.get("is_system_managed") else "-",
        }
        for a in items
    ]
    render_list(
        rows,
        title=tr("Addresses ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("address", tr("Address")),
            ("quota", tr("Quota")),
            ("usage", tr("Usage")),
            ("enabled", tr("Enabled")),
            ("imap", "IMAP"),
            ("pop3", "POP3"),
            ("forward", tr("Forward")),
            ("managed", tr("Managed by")),
        ],
    )


@account_app.command(name="create", help=tr(
    "Create a mailbox on a verified domain.\n\n"
    "The password is prompted for (masked input) or read from standard input, "
    "never passed as an argument. 12 characters minimum."))
def create_account(
    address: str = typer.Argument(..., help=tr("Full address, e.g. contact@example.com")),
    quota_gb: int | None = typer.Option(
        None, "--quota-gb", help=tr("Reserved space, in GB (1 to 1024). Omitted: platform default.")
    ),
    comment: str | None = typer.Option(None, "--comment", help=tr("What this mailbox is for.")),
    displayed_name: str | None = typer.Option(
        None, "--displayed-name", help=tr("Display name of the sender, e.g. \"Sales team\".")
    ),
    imap: bool = typer.Option(True, "--imap/--no-imap", help=tr("IMAP access (enabled by default).")),
    pop3: bool = typer.Option(
        False, "--pop3/--no-pop3",
        help=tr("POP3 access (disabled by default: POP3 downloads and deletes)."),
    ),
) -> None:
    password = read_password(tr("Mailbox password"))
    body: dict[str, Any] = {
        "address": address,
        "password": password,
        "enable_imap": imap,
        "enable_pop": pop3,
    }
    # Le quota par défaut vient de la plateforme : ne rien envoyer quand il n'est
    # pas demandé, plutôt que de figer une valeur ici.
    if quota_gb is not None:
        body["quota_gb"] = quota_gb
    if comment is not None:
        body["comment"] = comment
    if displayed_name is not None:
        body["displayed_name"] = displayed_name

    try:
        a = client.post(ACCOUNTS_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Address created: [bold]{address}[/bold]").format(
        address=a.get("address", address)))
    rprint("[dim]" + tr("Email client settings: cetic email account show {address}").format(
        address=address) + "[/dim]")


@account_app.command(name="show", help=tr(
    "Address sheet, with the \"Client configuration\" block."))
def show_account(address: str = typer.Argument(..., help=tr("UUID or address"))) -> None:
    account_id = _account_id(address)
    try:
        a = client.get(f"{ACCOUNTS_PATH}/{account_id}")
    except client.APIError as e:
        raise _bail(e) from e

    if config.get_output() in ("json", "yaml"):
        render_one(a, title=tr("Address {address}").format(address=a.get("address", address)))
        return

    render_one(
        {
            "id": a.get("id"),
            "address": a.get("address"),
            "quota": _fmt_bytes(a.get("quota_bytes")),
            "usage": _fmt_bytes(a.get("usage_bytes")),
            "usage_updated_at": a.get("usage_updated_at"),
            "enabled": a.get("enabled"),
            "enable_imap": a.get("enable_imap"),
            "enable_pop": a.get("enable_pop"),
            "forward_enabled": a.get("forward_enabled"),
            "forward_destination": _fmt_list(a.get("forward_destination")),
            "forward_keep": a.get("forward_keep"),
            # Lecture seule ici : cette capacité est une élévation de privilège
            # dans le domaine, elle a sa propre action IAM et ne s'active pas
            # depuis la ligne de commande.
            "send_as_any_address": a.get("send_as_any_address"),
            "send_as_pending": a.get("send_as_pending"),
            "is_system_managed": a.get("is_system_managed"),
            "displayed_name": a.get("displayed_name"),
            "comment": a.get("comment"),
            "created_at": a.get("created_at"),
        },
        title=tr("Address {address}").format(address=a.get("address", address)),
    )
    if a.get("usage_bytes") is not None and not a.get("usage_updated_at"):
        rprint("[dim]" + tr("Usage is a periodic reading, not a live measurement.") + "[/dim]")
    _render_client_config(a.get("client_config"))


@account_app.command(name="update", help=tr(
    "Modify a mailbox. Only the fields provided are sent."))
def update_account(
    address: str = typer.Argument(..., help=tr("UUID or address")),
    enabled: bool | None = typer.Option(
        None, "--enable/--disable",
        help=tr("Enable or disable the mailbox. Disabled, it is still billed "
                "(the space stays reserved)."),
    ),
    quota_gb: int | None = typer.Option(None, "--quota-gb", help=tr("Reserved space, in GB.")),
    comment: str | None = typer.Option(None, "--comment"),
    displayed_name: str | None = typer.Option(None, "--displayed-name"),
    imap: bool | None = typer.Option(None, "--imap/--no-imap"),
    pop3: bool | None = typer.Option(None, "--pop3/--no-pop3"),
    forward: list[str] = typer.Option(
        [], "--forward",
        help=tr("Forward destination (repeatable). ⚠️ REPLACES the existing list."),
    ),
    no_forward: bool = typer.Option(False, "--no-forward", help=tr("Disable forwarding.")),
    forward_keep: bool | None = typer.Option(
        None, "--forward-keep/--no-forward-keep",
        help=tr("Keep a copy in the mailbox (yes by default). Without a copy, "
                "a destination error loses the mail for good."),
    ),
    force_password_change: bool = typer.Option(
        False, "--force-password-change",
        help=tr("Force a password change at the next login."),
    ),
) -> None:
    body: dict[str, Any] = {}
    if enabled is not None:
        body["enabled"] = enabled
    if quota_gb is not None:
        body["quota_gb"] = quota_gb
    if comment is not None:
        body["comment"] = comment
    if displayed_name is not None:
        body["displayed_name"] = displayed_name
    if imap is not None:
        body["enable_imap"] = imap
    if pop3 is not None:
        body["enable_pop"] = pop3
    if forward and no_forward:
        rprint("[red]" + tr("--forward and --no-forward are mutually exclusive.") + "[/red]")
        raise typer.Exit(1)
    if forward:
        body["forward_destination"] = list(forward)
        body["forward_enabled"] = True
    if no_forward:
        body["forward_enabled"] = False
    if forward_keep is not None:
        body["forward_keep"] = forward_keep
    if force_password_change:
        body["change_pw_next_login"] = True

    if not body:
        rprint("[yellow]" + tr("Nothing to modify.") + "[/yellow]")
        raise typer.Exit(1)

    account_id = _account_id(address)
    try:
        a = client.patch(f"{ACCOUNTS_PATH}/{account_id}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Address updated: [bold]{address}[/bold]").format(
        address=a.get("address", address)))


@account_app.command(name="password", help=tr(
    "Reset the password of a mailbox.\n\n"
    "A reset, not a change: the platform does not know the current password. "
    "Input is masked, or read from standard input, never passed as a command argument."))
def reset_account_password(address: str = typer.Argument(..., help=tr("UUID or address"))) -> None:
    account_id = _account_id(address)
    password = read_password(tr("New mailbox password"))
    try:
        client.post(f"{ACCOUNTS_PATH}/{account_id}/password", json={"password": password})
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Password reset for [bold]{address}[/bold].").format(
        address=address))


@account_app.command(name="delete", help=tr(
    "Delete an address AND the content of its mailbox. Irreversible."))
def delete_account(
    address: str = typer.Argument(..., help=tr("UUID or address")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    account_id = _account_id(address)
    if not yes and not typer.confirm(
        tr("Delete the address {address} and all the mail it holds? "
           "There is no recycle bin.").format(address=address)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{ACCOUNTS_PATH}/{account_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Address deleted."))


# ---------------------------------------------------------------------------
# Jetons d'application
# ---------------------------------------------------------------------------


@token_app.command(name="list", help=tr(
    "List the app tokens of an address, never their value."))
def list_tokens(address: str = typer.Argument(..., help=tr("UUID or address"))) -> None:
    account_id = _account_id(address)
    try:
        items = client.get(f"{ACCOUNTS_PATH}/{account_id}/tokens")
    except client.APIError as e:
        raise _bail(e) from e

    if _raw_if_structured(items):
        return
    rows = [
        {
            "id": t.get("id"),
            "comment": t.get("comment"),
            "authorized_ips": _fmt_list(t.get("authorized_ips")),
            "created_at": t.get("created_at"),
        }
        for t in items
    ]
    render_list(
        rows,
        title=tr("App tokens of {address} ({count})").format(address=address, count=len(rows)),
        columns=[
            ("id", "ID"),
            ("comment", tr("Purpose")),
            ("authorized_ips", tr("Allowed IPs")),
            ("created_at", tr("Created at")),
        ],
    )


@token_app.command(name="create", help=tr(
    "Create an app token and show its value, only once.\n\n"
    "A token authenticates a program (backup, printer, business application) on "
    "IMAP/SMTP without handing it the mailbox password, and can be revoked on its "
    "own. The value can never be read again: copy it now."))
def create_token(
    address: str = typer.Argument(..., help=tr("UUID or address")),
    comment: str | None = typer.Option(
        None, "--comment", help=tr("What this token is for; without it, nobody will dare revoke it.")
    ),
    ip: list[str] = typer.Option(
        [], "--ip",
        help=tr("Restrict the token to this range (repeatable), e.g. 203.0.113.7/32."),
    ),
) -> None:
    account_id = _account_id(address)
    body: dict[str, Any] = {}
    if comment is not None:
        body["comment"] = comment
    if ip:
        body["authorized_ips"] = list(ip)
    try:
        t = client.post(f"{ACCOUNTS_PATH}/{account_id}/tokens", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Token created for [bold]{address}[/bold]:").format(
        address=address))
    rprint(f"[bold cyan]{t.get('token')}[/bold cyan]")
    rprint(
        "[yellow]" + tr("Copy it now: this value cannot be read afterwards.") + "[/yellow]"
    )
    rprint("[dim]" + tr(
        "The identifier returned here is indicative; before any revocation, "
        "list: cetic email account token list {address}"
    ).format(address=address) + "[/dim]")


@token_app.command(name="revoke", help=tr(
    "Revoke a token. The program holding it loses access at its next call."))
def revoke_token(
    address: str = typer.Argument(..., help=tr("UUID or address")),
    token_id: str = typer.Argument(..., help=tr("UUID of the token (see token list)")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    account_id = _account_id(address)
    if not yes and not typer.confirm(tr("Revoke the token {token} of {address}?").format(
            token=token_id, address=address)):
        raise typer.Abort()
    try:
        client.delete(f"{ACCOUNTS_PATH}/{account_id}/tokens/{token_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Token revoked."))


# ---------------------------------------------------------------------------
# Alias
# ---------------------------------------------------------------------------


@alias_app.command(name="list", help=tr("List the aliases of the organization."))
def list_aliases(
    domain: str | None = typer.Option(
        None, "--domain", help=tr("Only return the aliases of this domain (UUID or name).")
    ),
) -> None:
    params: dict[str, str] = {}
    if domain:
        params["domain_id"] = _domain_id(domain)
    try:
        items = client.get(ALIASES_PATH, params=params or None)
    except client.APIError as e:
        raise _bail(e) from e

    if _raw_if_structured(items):
        return
    rows = [
        {
            "id": a.get("id"),
            "address": a.get("address"),
            "destinations": _fmt_list(a.get("destinations")),
            "wildcard": _yes_no(a.get("wildcard")),
            "comment": a.get("comment"),
        }
        for a in items
    ]
    render_list(
        rows,
        title=tr("Aliases ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("address", tr("Alias")),
            ("destinations", tr("Destinations")),
            ("wildcard", tr("Catch-all")),
            ("comment", tr("Comment")),
        ],
    )


@alias_app.command(name="create", help=tr(
    "Create an alias: one source address, N destinations, no storage."))
def create_alias(
    address: str = typer.Argument(
        ...,
        help=tr("Address of the alias, e.g. contact@example.com. A catch-all "
                "('*@example.com') must be quoted for the shell."),
    ),
    to: list[str] = typer.Option(
        ..., "--to", help=tr("Destination (repeatable). Can be external (Gmail, partner).")
    ),
    wildcard: bool = typer.Option(
        False, "--wildcard", help=tr("Catch-all: receives everything that has no address of its own.")
    ),
    comment: str | None = typer.Option(None, "--comment"),
) -> None:
    body: dict[str, Any] = {"address": address, "destinations": list(to), "wildcard": wildcard}
    if comment is not None:
        body["comment"] = comment
    try:
        a = client.post(ALIASES_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Alias created: [bold]{address}[/bold] → {destinations}").format(
        address=a.get("address", address), destinations=_fmt_list(a.get("destinations"))))


@alias_app.command(name="update", help=tr(
    "Modify an alias. Only the fields provided are sent.\n\n"
    "⚠️ `--to` REPLACES the destinations: passing only one removes the others."))
def update_alias(
    address: str = typer.Argument(..., help=tr("UUID or address of the alias")),
    to: list[str] = typer.Option(
        [], "--to", help=tr("Destination (repeatable). ⚠️ REPLACES the existing list.")
    ),
    wildcard: bool | None = typer.Option(None, "--wildcard/--no-wildcard"),
    comment: str | None = typer.Option(None, "--comment"),
) -> None:
    body: dict[str, Any] = {}
    if to:
        body["destinations"] = list(to)
    if wildcard is not None:
        body["wildcard"] = wildcard
    if comment is not None:
        body["comment"] = comment
    if not body:
        rprint("[yellow]" + tr("Nothing to modify.") + "[/yellow]")
        raise typer.Exit(1)

    alias_id = _alias_id(address)
    try:
        a = client.patch(f"{ALIASES_PATH}/{alias_id}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Alias updated: [bold]{address}[/bold]").format(
        address=a.get("address", address)))


@alias_app.command(name="delete", help=tr(
    "Delete an alias. Mail stops being redirected immediately."))
def delete_alias(
    address: str = typer.Argument(..., help=tr("UUID or address of the alias")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    alias_id = _alias_id(address)
    if not yes and not typer.confirm(tr("Delete the alias {address}?").format(address=address)):
        raise typer.Abort()
    try:
        client.delete(f"{ALIASES_PATH}/{alias_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Alias deleted."))
