"""cetic vpn — VPN CETIC Cloud (accès privé client → ressources internes).

Le VPN CETIC Cloud fournit un accès privé chiffré depuis votre poste vers les
ressources de vos VPC (VM, instances, services), sans les exposer sur Internet.
Une passerelle VPN (« gateway ») est déployée par organisation et couvre un ou
plusieurs VPC ; vous y déclarez des « peers » (un par poste/utilisateur).

Deux modèles de clé pour les peers :

* **Souverain (défaut)** — la CLI génère la paire de clés *localement* ; la clé
  privée ne quitte jamais votre poste. Seule la clé publique est envoyée à la
  plateforme. Le fichier ``<nom>.conf`` est écrit avec votre clé privée locale.
* **Géré (`--managed`)** — la plateforme génère la paire et vous renvoie la
  configuration complète (one-click). Pratique pour démarrer vite ; la clé
  privée est alors connue de la plateforme (sauf `--no-store`).

Un peer peut aussi être un site-à-site (`peer add --site CIDR[,CIDR...]`) : la
config produite est destinée au routeur/pare-feu distant d'un site, qui relie un
réseau entier au VPN (au lieu d'un poste isolé).

Sous-commandes :
    cetic vpn gateway create/list/get/delete
    cetic vpn gateway vpc list/add/rm GATEWAY [VPC_ID]
    cetic vpn gateway attach-ip/detach-ip GATEWAY
    cetic vpn peer add/list/rm
    cetic vpn config GATEWAY PEER_ID
    cetic vpn rotate GATEWAY PEER_ID
    cetic vpn policy get/set GATEWAY
"""
from __future__ import annotations

import errno
import json
import locale
import os
import re
import sys
from pathlib import Path
from typing import Any

import httpx
import typer
from rich import print as rprint
from rich.markup import escape

from cetic import client
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.commands._render import render_list, render_one, structured
from cetic.i18n import tr

VPN_PATH = "/v1/vpn/gateways"

# Placeholder posé par l'API dans la config Model A (clé privée jamais transmise).
LOCAL_KEY_PLACEHOLDER = "__INJECT_LOCAL_PRIVATE_KEY__"


app = typer.Typer(help=tr("CETIC Cloud VPN (encrypted private access)"))
gateway_app = typer.Typer(help=tr("VPN gateways"))
gateway_vpc_app = typer.Typer(help=tr("VPCs covered by a VPN gateway"))
peer_app = typer.Typer(help=tr("VPN peers (one per workstation/user)"))
policy_app = typer.Typer(help=tr("Access policy of the VPN gateway"))

app.add_typer(gateway_app, name="gateway")
gateway_app.add_typer(gateway_vpc_app, name="vpc")
app.add_typer(peer_app, name="peer")
app.add_typer(policy_app, name="policy")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------



_BALISE = re.compile(r"(\\*)(\[[a-z#/@][^[]*?])")


def _echapper(texte: str) -> str:
    """`rich.markup.escape` SANS sa règle de fin : elle double une barre
    oblique finale pour protéger une balise qui suivrait, or rien ne suit une
    cellule ni un titre (`gw\\` s'affichait `gw\\\\`)."""
    return _BALISE.sub(lambda m: f"{m.group(1)}{m.group(1)}\\{m.group(2)}", texte)


def _texte_sans_balisage(valeur: Any) -> Any:
    """Une valeur de cellule : chaîne échappée, conteneur rendu en texte PUIS
    échappé (échapper les feuilles puis appeler `str()` doublerait les
    barres obliques, et Rich relirait la balise)."""
    if isinstance(valeur, str):
        return _echapper(valeur)
    if isinstance(valeur, list) and all(isinstance(x, str | int | float) for x in valeur):
        # Chaîne jointe : `_cell` de `render_list` ferait un `str()` de la
        # liste (repr, barres obliques doublées, balise relue).
        return _echapper(", ".join(str(x) for x in valeur)) if valeur else "-"
    if isinstance(valeur, list | dict):
        return _echapper(str(valeur))
    return valeur


def _sans_balisage(valeur: Any) -> Any:
    """Ligne (dict) ou liste de lignes rendue en tableau Rich : les crochets
    restent du texte (un nom `gw[/red]` faisait planter le rendu).
    json/yaml : valeur brute."""
    if structured():
        return valeur
    if isinstance(valeur, list):
        return [_sans_balisage(v) for v in valeur]
    if isinstance(valeur, dict):
        # Les clés aussi : `render_one` les rend en balisage Rich.
        return {_echapper(str(k)): _texte_sans_balisage(v) for k, v in valeur.items()}
    return _texte_sans_balisage(valeur)

def _format_api_error(e: client.APIError) -> str:
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient permissions to manage the VPN.")
    if e.status_code == 404:
        return tr("VPN resource not found.")
    # Détail du serveur échappé : il est rendu dans une chaîne à balises Rich.
    if e.status_code == 409:
        return tr("Conflict: {detail}").format(detail=escape(e.detail or ""))
    if e.status_code == 410:
        return tr("Unavailable: {detail}").format(detail=escape(e.detail or ""))
    if e.status_code == 422:
        return tr("Invalid data: {detail}").format(detail=escape(e.detail or ""))
    if e.status_code == 429:
        return tr("Too many requests: rate limit exceeded. Retry in a few seconds.")
    if e.status_code >= 500:
        return tr("Server error ({status}). Retry later.").format(status=e.status_code)
    return escape(e.detail) if e.detail else tr("HTTP error {status}").format(status=e.status_code)


def _erreur_serveur(e: client.APIError) -> str:
    """5xx dont la plateforme a pu agir : sans « réessayez » (un nouvel essai
    créerait un doublon), la consigne qui suit dit quoi vérifier."""
    message = tr("server error ({status}).").format(status=e.status_code)
    return f"{message} {escape(e.detail)}" if e.detail else message


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {message}").format(message=_format_api_error(e)) + "[/red]")
    return typer.Exit(1)


def _generate_keypair() -> tuple[str, str]:
    """Génère une paire de clés locale (private_b64, public_b64).

    Clamping Curve25519 standard — identique au comportement de la plateforme
    (cf. backend vpn_keys.generate_keypair).
    """
    import base64

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

    raw = bytearray(os.urandom(32))
    raw[0] &= 248
    raw[31] &= 127
    raw[31] |= 64
    priv = X25519PrivateKey.from_private_bytes(bytes(raw))
    pub = priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return base64.b64encode(bytes(raw)).decode(), base64.b64encode(pub).decode()


def _restreindre(fd: int, path: Path) -> None:
    """Droits 0600 sur le fichier ouvert, avant toute écriture.

    `os.fchmod` manque sous Windows en Python 3.12 : `os.chmod` du chemin.
    Une erreur est ignorée ici : `_write_conf` contrôle ensuite le résultat
    (`_fichier_sur`) et refuse tout fichier qui n'est pas exactement 0600."""
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
        else:
            os.chmod(path, 0o600)
    except OSError:
        pass


def _droits() -> str:
    """Mention des droits du message de succès. POSIX : `_write_conf` n'écrit
    la clé que dans un fichier 0600 de l'utilisateur, la mention est exacte.
    Windows : aucun droit POSIX, les ACL héritées du dossier s'appliquent."""
    if os.name == "nt":
        return tr("permissions inherited from the folder")
    return tr("mode 0600")


def _fichier_sur(fd: int) -> bool:
    """Le fichier ouvert est en 0600 exactement et appartient à l'utilisateur
    (POSIX ; root : tout propriétaire, cas d'un fichier monté dans un
    conteneur ou d'un `sudo`). Sous Windows, pas de droits POSIX : vrai."""
    if os.name == "nt":
        return True
    st = os.fstat(fd)
    return (st.st_mode & 0o777) == 0o600 and _a_moi(st.st_uid)


def _a_moi(uid: int) -> bool:
    """POSIX : propriétaire = l'utilisateur effectif, ou l'utilisateur est root."""
    return os.geteuid() in (0, uid)


def _refus_non_prive() -> PermissionError:
    return PermissionError(errno.EACCES, tr(
        "the file is not private (mode 0600, owned by you) and its permissions could "
        "not be restricted; on a file system without POSIX permissions (WSL /mnt/c, "
        "SMB share, USB drive), use a path in your home directory"))


def _write_conf(name: str, config: str) -> Path:
    """Écrit la config VPN dans <name>.conf (mode 0600) et retourne le chemin.

    Écriture EN PLACE, volontairement (pas de fichier temporaire suivi d'un
    `os.replace`) : l'inode est gardé, donc le propriétaire, les ACL, un lien
    symbolique ou dur, et un fichier monté seul dans un conteneur WireGuard
    voient la nouvelle clé. Ordre : ouverture SANS troncature, droits 0600,
    contrôle, troncature, écriture.

    Règle (POSIX) : la clé privée n'est écrite QUE dans un fichier 0600 qui
    appartient à l'utilisateur. Sinon (fichier d'un autre utilisateur, système
    de fichiers sans droits POSIX comme vfat, droits non modifiables), rien
    n'est écrit, le fichier reste intact et `_save_conf` passe au fichier de
    secours 0600. Une interruption ou un échec en cours d'écriture vide le
    fichier (jamais une clé partielle) ; un fichier créé par cet appel est
    retiré (la cible d'un lien symbolique, jamais le lien)."""
    path = Path(f"{name}.conf")
    donnees = config.encode("utf-8")  # avant toute ouverture (texte validé en amont)
    if os.name != "nt" and path.is_symlink() and path.lstat().st_uid != os.geteuid():
        # Lien posé par un autre utilisateur (dossier partagé, /tmp) : le
        # suivre écraserait un fichier choisi par lui. Refusé, rien touché.
        raise PermissionError(errno.EACCES, tr(
            "the file is a symbolic link owned by another user"))
    existait = os.path.exists(path)  # suit les liens : un lien pendant = cible à créer
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT, 0o600)
    tronque = False
    try:
        if os.name != "nt" and not _a_moi(os.fstat(fd).st_uid):
            # Fichier d'un autre : refusé AVANT tout changement de droits.
            raise _refus_non_prive()
        _restreindre(fd, path)
        if not _fichier_sur(fd):
            raise _refus_non_prive()
        os.ftruncate(fd, 0)
        tronque = True
        ecrit = 0
        while ecrit < len(donnees):
            ecrit += os.write(fd, donnees[ecrit:])
    except BaseException:
        if tronque:
            # Ctrl+C, disque plein… : jamais le début d'une clé dans le fichier.
            try:
                os.ftruncate(fd, 0)
            except OSError:
                pass
        os.close(fd)
        if not existait:
            # Créé par cet appel : retiré (la cible, un lien symbolique reste).
            try:
                os.unlink(os.path.realpath(path))
            except OSError:
                pass
        raise
    os.close(fd)
    return path


#: Marqueurs d'exécuteurs qui ne posent pas toujours `CI` (Jenkins, Azure
#: Pipelines, TeamCity, Bamboo, GoCD, Buildkite).
_MARQUEURS_CI = ("JENKINS_URL", "TF_BUILD", "TEAMCITY_VERSION", "bamboo_buildKey",
                 "GO_SERVER_URL", "BUILDKITE", "GITLAB_CI", "GITHUB_ACTIONS")


def _en_ci() -> bool:
    """`CI` posée à une valeur vraie (`CI=false`, `CI=0` : pas en CI), ou un
    marqueur d'exécuteur connu posé."""
    if os.environ.get("CI", "").strip().lower() not in ("", "0", "false", "no", "off"):
        return True
    return any(os.environ.get(m) for m in _MARQUEURS_CI)


def _peut_afficher_un_secret() -> bool:
    """Un humain devant un terminal, pas un job (CI avec pseudo-terminal), ni
    un exécutable sans console (`sys.stdin`/`sys.stdout` à None)."""
    try:
        return bool(sys.stdin.isatty() and sys.stdout.isatty()) and not _en_ci()
    except (AttributeError, ValueError):
        return False


def _save_conf(name: str, config: str, consigne: str) -> Path:
    """`_write_conf`, sans jamais perdre une configuration déjà rendue.

    Le serveur a déjà agi (révélation consommée, peer créé, clé renouvelée) :
    si `<name>.conf` ne s'écrit pas, la config part dans un fichier 0600 du
    dossier temporaire ; à défaut, sur la sortie standard SEULEMENT devant un
    terminal interactif hors CI. Sort toujours en erreur. `consigne` : la
    commande complète pour obtenir une nouvelle config (dernier recours)."""
    import tempfile

    try:
        return _write_conf(name, config)
    except KeyboardInterrupt as e:
        # `_write_conf` a vidé ou retiré le fichier : aucune clé partielle,
        # mais la configuration est perdue. La consigne dit comment en obtenir une.
        raise _sortie_reponse_perdue(tr("interrupted while saving the configuration."),
                                     consigne, code=130) from e
    except OSError as e:
        rprint("[red]" + tr("Error: {message}").format(message=tr(
            "cannot write {file} ({error}).").format(
                file=_echapper(f"{name}.conf"), error=_echapper(e.strerror or type(e).__name__)))
            + "[/red]", file=sys.stderr)
        secours: str | None = None
        try:
            fd, secours = tempfile.mkstemp(prefix="cetic-vpn-", suffix=".conf")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(config)
            os.chmod(secours, 0o600)
        except OSError:
            # Jamais de fichier de secours partiel (il porterait la clé).
            if secours is not None:
                try:
                    os.unlink(secours)
                except OSError:
                    pass
            if _peut_afficher_un_secret():
                rprint(tr(
                    "The configuration is printed below: save it now, it may not be "
                    "returned again."), file=sys.stderr)
                sys.stdout.write(config if config.endswith("\n") else config + "\n")
            else:
                rprint(tr("The configuration could not be saved."), file=sys.stderr)
                rprint(consigne, file=sys.stderr)
            raise typer.Exit(1) from e
        rprint(tr(
            "Configuration saved instead in [cyan]{path}[/cyan] (mode 0600): move it, "
            "it may not be returned again.").format(path=escape(secours)), file=sys.stderr)
        raise typer.Exit(1) from e


#: Erreurs levées AVANT que la requête n'atteigne la plateforme.
_REQUETE_NON_PARTIE = (
    httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ProxyError,
    httpx.UnsupportedProtocol, httpx.LocalProtocolError,
)
#: Requête partie, réponse perdue ou illisible : la plateforme a pu agir.
_REPONSE_PERDUE = (httpx.RequestError, json.JSONDecodeError, UnicodeDecodeError)


def _cause(e: BaseException) -> str:
    """Classe et détail de l'erreur réseau (hôte introuvable, refus, proxy),
    échappés pour Rich."""
    detail = str(e).strip()
    nom = type(e).__name__
    return _echapper(f"{nom}: {detail}" if detail else nom)


def _sortie_non_partie(e: Exception) -> typer.Exit:
    rprint("[red]" + tr("Error: {message}").format(message=tr(
        "the platform could not be reached ({error}).").format(error=_cause(e)))
        + "[/red]")
    return typer.Exit(1)


def _reponse_peut_etre_perdue(e: client.APIError) -> bool:
    """5xx (plateforme en erreur après avoir agi, proxy, passerelle) : la
    plateforme a pu agir avant l'erreur."""
    return e.status_code >= 500


def _sortie_reponse_perdue(cause: str, consigne: str, code: int = 1) -> typer.Exit:
    rprint("[red]" + tr("Error: {message}").format(message=cause) + "[/red]")
    rprint(consigne)
    return typer.Exit(code)


def _sortie_interrompue(consigne: str) -> typer.Exit:
    """Ctrl+C pendant la requête : on ne sait pas si elle est partie. Code
    130, comme toute interruption par SIGINT."""
    return _sortie_reponse_perdue(
        tr("interrupted: the request may have reached the platform."), consigne, code=130)


def _config_rendue(resp: Any, consigne: str) -> str:
    """La config d'une réponse 2xx, ou une sortie en erreur explicite."""
    if not isinstance(resp, dict):
        raise _sortie_reponse_perdue(tr("unexpected response from the platform."), consigne)
    config = resp.get("config")
    if not isinstance(config, str) or not config.strip():
        # L'action a pu avoir lieu (révélation consommée, clé renouvelée) :
        # la consigne est donnée aussi pour une config vide.
        raise _sortie_reponse_perdue(tr("no configuration returned."), consigne)
    if not _encodable(config):
        raise _sortie_reponse_perdue(tr("unexpected response from the platform."), consigne)
    return config


#: Séquences UTF-8 multi-octets valides : leur présence montre un fichier
#: UTF-8 (abîmé ailleurs), à ne jamais relire dans l'encodage local.
_MULTIOCTET_UTF8 = re.compile(
    rb"[\xc2-\xdf][\x80-\xbf]|[\xe0-\xef][\x80-\xbf]{2}|[\xf0-\xf4][\x80-\xbf]{3}")


def _decoder(donnees: bytes, secondaire: str | None) -> str:
    """UTF-16/32 si une marque d'ordre l'annonce (redirection `>` de Windows
    PowerShell 5.1), sinon UTF-8 (BOM toléré), à défaut l'encodage local
    (cp1252 sous Windows) mais SEULEMENT pour un texte sans aucune séquence
    UTF-8 : un fichier UTF-8 abîmé n'est jamais relu en cp1252, qui
    transformerait chaque « é » en « Ã© » sans erreur. Lève
    `UnicodeDecodeError` sinon."""
    import codecs

    for bom, codec in ((codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"),
                       (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16")):
        if donnees.startswith(bom):
            return donnees.decode(codec)
    try:
        return donnees.decode("utf-8-sig")
    except UnicodeDecodeError:
        if not secondaire or secondaire.lower().replace("-", "") in ("utf8", "utf8sig"):
            raise
        if _MULTIOCTET_UTF8.search(donnees):
            raise
        return donnees.decode(secondaire)


def _encodable(texte: str) -> bool:
    """Texte écrivable en UTF-8 (un `\\ud800` isolé, admis par JSON, ne l'est pas)."""
    try:
        texte.encode("utf-8")
    except UnicodeError:
        return False
    return True


def _parse_site_cidrs(values: list[str]) -> list[str]:
    """Aplatit une liste d'options --site (répétables ou séparées par virgule)."""
    cidrs: list[str] = []
    for value in values:
        for part in value.split(","):
            part = part.strip()
            if part:
                cidrs.append(part)
    return cidrs


def _print_usage_hint(path: Path, peer_type: str) -> None:
    """Explique à l'utilisateur quoi faire du fichier .conf selon le type de peer.

    * client : à importer dans l'application WireGuard officielle (poste/mobile).
    * site   : à déployer sur le routeur/pare-feu distant (site-à-site).

    NB : « WireGuard » est nommé ici à dessein — c'est le format de l'artefact
    et le nom de l'application cliente à utiliser.
    """
    if peer_type == "site":
        rprint("  " + tr(
            "[bold]Site-to-site:[/bold] deploy [cyan]{path}[/cyan] on your remote "
            "WireGuard-compatible router/firewall (the site end)."
        ).format(path=escape(str(path))))
        rprint("  " + tr(
            "On this device, enable IP routing (IP forwarding) and "
            "route your LAN / VNet through the tunnel."
        ))
    else:
        rprint("  " + tr(
            "Import [cyan]{path}[/cyan] into the [bold]WireGuard[/bold] app "
            "(Windows / macOS / Linux / iOS / Android) to connect to your private VPN."
        ).format(path=escape(str(path))))
        rprint(
            "  " + tr("Download the app:") + " "
            "[link=https://www.wireguard.com/install/]https://www.wireguard.com/install/[/link]"
        )


# ---------------------------------------------------------------------------
# Gateways
# ---------------------------------------------------------------------------


@gateway_app.command(name="create", help=tr("Create a VPN gateway covering one or more VPCs."))
def gateway_create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Name of the VPN gateway.")),
    region: str = typer.Option(..., "--region", "-r", help=tr("Region (e.g. RNN, PAR, ABJ).")),
    vpc: list[str] = typer.Option(
        ..., "--vpc", help=tr("ID of a VPC to cover (repeatable, 1 to 5).")
    ),
    plan: str = typer.Option(
        "small", "--plan", help=tr("Sizing plan: small | medium | large.")
    ),
    public_ip: str | None = typer.Option(
        None, "--public-ip", help=tr("ID of an existing public IP to use (automatic otherwise).")
    ),
    dns: str | None = typer.Option(
        None, "--dns", help=tr("Internal DNS server served to clients (split DNS).")
    ),
    pool_cidr: str | None = typer.Option(
        None, "--pool-cidr", help=tr("Private address range allocated to peers (RFC1918).")
    ),
    tags: list[str] = typer.Option(
        None, "--tags", help=tr("Tag (repeatable).")
    ),
) -> None:
    body: dict[str, Any] = {
        "name": name,
        "region": region,
        "vpc_ids": vpc,
        "plan": plan,
    }
    if public_ip is not None:
        body["public_ip_id"] = public_ip
    if dns is not None:
        body["dns"] = dns
    if pool_cidr is not None:
        body["peer_pool_cidr"] = pool_cidr
    if tags:
        body["tags"] = tags

    try:
        gw = client.post(VPN_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr(
        "VPN gateway created: [bold]{name}[/bold] ([dim]{id}[/dim], status {status})"
    ).format(name=escape(str(gw.get("name", "?"))), id=escape(str(gw.get("id", "?"))),
             status=_echapper(str(gw.get("status", "?")))))
    endpoint = gw.get("endpoint_host")
    if endpoint:
        rprint("  " + tr("Endpoint: [cyan]{host}[/cyan]:{port}").format(
            host=escape(str(endpoint)), port=_echapper(str(gw.get("endpoint_port", 51820)))))


@gateway_app.command(name="list", help=tr("List the VPN gateways of the current organization."))
def gateway_list() -> None:
    try:
        items = client.get(VPN_PATH)
    except client.APIError as e:
        raise _bail(e) from e
    render_list(
        _sans_balisage(items),
        title=tr("VPN gateways ({count})").format(count=len(items)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("region", tr("Region")),
            ("plan", "Plan"),
            ("status", tr("Status")),
            ("endpoint_host", tr("Endpoint")),
        ],
    )


@gateway_app.command(name="get", help=tr("Details of a VPN gateway."))
def gateway_get(
    gateway_id: str = typer.Argument(..., metavar="ID", help=tr("ID of the VPN gateway.")),
) -> None:
    try:
        gw = client.get(f"{VPN_PATH}/{gateway_id}")
    except client.APIError as e:
        raise _bail(e) from e
    render_one(_sans_balisage(gw), title=tr("VPN gateway {name}").format(name=_echapper(str(gw.get("name", gateway_id)))))


@gateway_app.command(name="delete", help=tr("Delete a VPN gateway (irreversible)."))
def gateway_delete(
    gateway_id: str = typer.Argument(..., metavar="ID", help=tr("ID of the VPN gateway.")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(
        tr("Delete the VPN gateway {id}? This action is irreversible.").format(id=gateway_id)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{VPN_PATH}/{gateway_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("VPN gateway deleted."))


# ---------------------------------------------------------------------------
# VPC couverts (hot-plug)
# ---------------------------------------------------------------------------


@gateway_vpc_app.command(name="list", help=tr("List the VPCs covered by a VPN gateway."))
def gateway_vpc_list(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
) -> None:
    try:
        items = client.get(f"{VPN_PATH}/{gateway_id}/vpcs")
    except client.APIError as e:
        raise _bail(e) from e
    render_list(
        _sans_balisage(items),
        title=tr("Covered VPCs ({count})").format(count=len(items)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("vnet_name", tr("Network")),
            ("vnet_cidr", "CIDR"),
        ],
    )


@gateway_vpc_app.command(name="add", help=tr("Add (hot-plug) a VPC to the coverage of a VPN gateway."))
def gateway_vpc_add(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    vpc_id: str = typer.Argument(..., metavar="VPC_ID", help=tr("ID of the VPC to cover.")),
) -> None:
    try:
        vpc = client.post(f"{VPN_PATH}/{gateway_id}/vpcs", json={"vpc_id": vpc_id})
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr(
        "VPC added to the coverage: [bold]{name}[/bold] ([dim]{id}[/dim])"
    ).format(name=escape(str(vpc.get("name", vpc_id))), id=escape(str(vpc.get("id", vpc_id)))))


@gateway_vpc_app.command(name="rm", help=tr("Remove a VPC from the coverage of a VPN gateway."))
def gateway_vpc_rm(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    vpc_id: str = typer.Argument(..., metavar="VPC_ID", help=tr("ID of the VPC to remove.")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(
        tr("Remove the VPC {vpc} from the coverage of the gateway {gateway}?").format(
            vpc=vpc_id, gateway=gateway_id)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{VPN_PATH}/{gateway_id}/vpcs/{vpc_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("VPC removed from the coverage."))


# ---------------------------------------------------------------------------
# IP publique (attach / detach)
# ---------------------------------------------------------------------------


@gateway_app.command(name="attach-ip", help=tr(
    "Attach a public IP to a VPN gateway.\n\n"
    "An available public IP of the gateway region is allocated automatically, "
    "then the VPN endpoint switches to it."))
def gateway_attach_ip(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
) -> None:
    try:
        gw = client.post(f"{VPN_PATH}/{gateway_id}/attach-ip")
    except client.APIError as e:
        raise _bail(e) from e
    addr = gw.get("public_ip_address") or gw.get("endpoint_host") or "?"
    rprint("[green]✓[/green] " + tr("Public IP attached: [cyan]{address}[/cyan]").format(address=escape(str(addr))))


@gateway_app.command(name="detach-ip", help=tr(
    "Detach the public IP from a VPN gateway.\n\n"
    "The endpoint switches back to the private address; the IP returns to the pool."))
def gateway_detach_ip(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(
        tr("Detach the public IP from the gateway {id}?").format(id=gateway_id)
    ):
        raise typer.Abort()
    try:
        client.post(f"{VPN_PATH}/{gateway_id}/detach-ip")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Public IP detached."))


# ---------------------------------------------------------------------------
# Peers
# ---------------------------------------------------------------------------


@peer_app.command(name="add", help=tr(
    "Add a peer to a VPN gateway and write <NAME>.conf (mode 0600).\n\n"
    "In sovereign mode (default), the private key is generated locally and injected "
    "into the file; the platform never knows it. In `--managed` mode, the platform "
    "generates the key pair and returns the complete configuration.\n\n"
    "With `--site`, the peer is site-to-site: the generated configuration is meant "
    "for a remote router/firewall that connects a whole network to the VPN."))
def peer_add(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    name: str = typer.Argument(..., metavar="NAME", help=tr("Name of the peer (e.g. alice-laptop).")),
    managed: bool = typer.Option(
        False,
        "--managed",
        help=tr("Managed mode: the platform generates the key (one-click). "
                "By default the key is generated locally (sovereign)."),
    ),
    no_store: bool = typer.Option(
        False,
        "--no-store",
        help=tr("(--managed mode) Do not keep the private key on the platform."),
    ),
    one_time: bool = typer.Option(
        False,
        "--one-time",
        help=tr("(--managed mode) Configuration downloadable only once."),
    ),
    site: list[str] = typer.Option(
        None,
        "--site",
        help=tr("Site-to-site peer: one or more remote networks (CIDR) to "
                "make reachable through this peer. Repeatable or comma-separated "
                "(e.g. 192.168.10.0/24,192.168.20.0/24). The generated configuration "
                "is meant for the remote router/firewall, not for a workstation."),
    ),
) -> None:
    body: dict[str, Any] = {"name": name}
    local_private_key: str | None = None

    site_cidrs = _parse_site_cidrs(site) if site else []
    if site_cidrs:
        body["peer_type"] = "site"
        body["site_cidrs"] = site_cidrs

    if managed:
        # Model B : la plateforme génère la paire. Pas de public_key envoyée.
        body["store_private_key"] = not no_store
        body["one_time"] = one_time
    else:
        # Model A : génération locale, on n'envoie que la clé publique.
        if no_store or one_time:
            rprint("[red]" + tr(
                "Error: --no-store and --one-time only apply to --managed mode."
            ) + "[/red]")
            raise typer.Exit(1)
        local_private_key, public_key = _generate_keypair()
        body["public_key"] = public_key

    consigne_creation = tr(
        "The peer may already be created: check with `cetic vpn peer list {gateway}` "
        "before trying again.").format(gateway=_echapper(gateway_id))
    if not managed:
        # Mode souverain : la clé privée locale est perdue avec la réponse.
        consigne_creation += " " + tr(
            "If it is listed, its private key was generated locally and is lost: run "
            "`cetic vpn rotate {gateway} PEER_ID` to use it.").format(gateway=_echapper(gateway_id))
    elif no_store or one_time:
        # Clé non conservée ou téléchargement unique : la config est perdue
        # avec la réponse, seule une rotation rend le peer utilisable.
        consigne_creation += " " + tr(
            "If it is listed, its configuration is lost: run "
            "`cetic vpn rotate {gateway} PEER_ID --managed` to use it.").format(
                gateway=_echapper(gateway_id))
    try:
        peer = client.post(f"{VPN_PATH}/{gateway_id}/peers", json=body)
    except client.APIError as e:
        if _reponse_peut_etre_perdue(e):
            raise _sortie_reponse_perdue(_erreur_serveur(e), consigne_creation) from e
        raise _bail(e) from e
    except _REQUETE_NON_PARTIE as e:
        raise _sortie_non_partie(e) from e
    except _REPONSE_PERDUE as e:
        raise _sortie_reponse_perdue(tr("the request did not complete ({error}).").format(
            error=_cause(e)), consigne_creation) from e
    except KeyboardInterrupt as e:
        # Ctrl+C requête partie : la plateforme a pu agir.
        raise _sortie_interrompue(consigne_creation) from e
    if not isinstance(peer, dict):
        raise _sortie_reponse_perdue(tr("unexpected response from the platform."), consigne_creation)

    config = peer.get("config")
    # Le peer est créé : son ID est connu, la consigne le donne en entier.
    consigne_cree = tr(
        "The peer is created ({id}) but its configuration cannot be used: run "
        "`cetic vpn rotate {gateway} {id}{managed}` to get one.").format(
            id=_echapper(str(peer.get("id", "PEER_ID"))), gateway=_echapper(gateway_id),
            managed=" --managed" if managed else "")
    if config is not None and (not isinstance(config, str) or not _encodable(config)):
        raise _sortie_reponse_perdue(tr("unexpected response from the platform."), consigne_cree)
    if not config or not config.strip():
        inutilisable = local_private_key is not None or (managed and (no_store or one_time))
        rprint(("[yellow]![/yellow] " if inutilisable else "[green]✓[/green] ") + tr(
            "Peer created: [bold]{name}[/bold] ([dim]{id}[/dim]); no configuration returned."
        ).format(name=escape(str(peer.get("name", "?"))), id=escape(str(peer.get("id", "?")))))
        if inutilisable:
            # Souverain (clé locale sans destination), clé non stockée ou
            # téléchargement unique : la config ne pourra plus être obtenue.
            rprint(consigne_cree)
            raise typer.Exit(1)
        return

    if local_private_key is not None:
        config = config.replace(LOCAL_KEY_PLACEHOLDER, local_private_key)

    # Le peer existe : son ID est affiché AVANT l'écriture, même si elle échoue.
    rprint("[green]✓[/green] " + tr(
        "Peer created: [bold]{name}[/bold] ([dim]{id}[/dim], IP {ip})"
    ).format(name=escape(str(peer.get("name", "?"))), id=escape(str(peer.get("id", "?"))),
             ip=_echapper(str(peer.get("ip", "?")))))
    path = _save_conf(name, config, consigne_cree)
    rprint("  " + tr("Configuration written: [cyan]{path}[/cyan] ({rights})").format(
        path=escape(str(path)), rights=_droits()))
    if managed and one_time:
        rprint("  [yellow]" + tr(
            "One-time download: keep this file, it cannot be downloaded again."
        ) + "[/yellow]")
    peer_type = peer.get("peer_type") or ("site" if site_cidrs else "client")
    _print_usage_hint(path, peer_type)


@peer_app.command(name="list", help=tr("List the peers of a VPN gateway."))
def peer_list(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
) -> None:
    try:
        items = client.get(f"{VPN_PATH}/{gateway_id}/peers")
    except client.APIError as e:
        raise _bail(e) from e
    render_list(
        _sans_balisage(items),
        title=tr("VPN peers ({count})").format(count=len(items)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("ip", "IP"),
            ("model", tr("Model")),
            ("last_handshake_at", tr("Last connection")),
        ],
    )


@peer_app.command(name="rm", help=tr("Remove a peer from a VPN gateway (irreversible)."))
def peer_rm(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    peer_id: str = typer.Argument(..., metavar="PEER_ID", help=tr("ID of the peer.")),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    if not yes and not typer.confirm(
        tr("Remove the peer {id}? This action is irreversible.").format(id=peer_id)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{VPN_PATH}/{gateway_id}/peers/{peer_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Peer removed."))


# ---------------------------------------------------------------------------
# config (re-download) — commande de niveau vpn
# ---------------------------------------------------------------------------


@app.command(name="config", help=tr(
    "Download the configuration of a peer again (managed mode with stored key only).\n\n"
    "In sovereign mode (key generated locally) or with `--no-store`, the platform does "
    "not know the private key: use `cetic vpn rotate` instead."))
def config_download(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    peer_id: str = typer.Argument(..., metavar="PEER_ID", help=tr("ID of the peer.")),
    name: str | None = typer.Option(
        None, "--name", help=tr("Name of the .conf file (<peer_id> otherwise).")
    ),
) -> None:
    path_config = f"{VPN_PATH}/{gateway_id}/peers/{peer_id}/config"
    # Seul un peer géré est à usage unique : la rotation se fait en `--managed`.
    consigne_revelation = tr(
        "For a one-time peer, the configuration may already be consumed: if a new "
        "attempt answers 410, run `cetic vpn rotate {gateway} {peer} --managed` to get "
        "a new one.").format(gateway=_echapper(gateway_id), peer=_echapper(peer_id))
    repli_get = False
    try:
        try:
            # POST : la révélation consomme celle d'un peer `one_time`
            # (plateforme #2575).
            resp = client.post(path_config, json={})
        except client.APIError as e:
            if e.status_code != 405:
                raise
            # Plateforme antérieure à #2575 : seul le GET existe.
            repli_get = True
            resp = client.get(path_config)
    except client.APIError as e:
        if e.status_code == 403:
            # Le détail du serveur reste affiché : un 403 peut avoir une autre
            # cause (Deny d'un rôle personnalisé, organisation bloquée).
            rprint("[red]" + tr("Error: {message}").format(message=tr(
                "Access denied: {detail}").format(detail=escape(e.detail or "403"))) + "[/red]")
            if not repli_get:
                rprint(tr(
                    "If the refusal comes from the role: the configuration contains the private "
                    "key of the peer and is refused to the read-only role, hence to viewer "
                    "members and to read and write API keys, whatever role is added. Members "
                    "with the member or admin role, the owner and admin API keys holding neither "
                    "the read nor the write scope have access."))
            raise typer.Exit(1) from e
        if e.status_code == 410:
            # Révélation déjà consommée : seule une rotation en redonne une.
            rprint("[red]" + tr("Error: {message}").format(message=_format_api_error(e)) + "[/red]")
            rprint(tr("Run `cetic vpn rotate {gateway} {peer} --managed` to get a new "
                      "configuration.").format(
                gateway=_echapper(gateway_id), peer=_echapper(peer_id)))
            raise typer.Exit(1) from e
        if _reponse_peut_etre_perdue(e):
            raise _sortie_reponse_perdue(_erreur_serveur(e), consigne_revelation) from e
        raise _bail(e) from e
    except _REQUETE_NON_PARTIE as e:
        # La requête n'a jamais atteint la plateforme : rien n'est consommé.
        raise _sortie_non_partie(e) from e
    except _REPONSE_PERDUE as e:
        # Requête partie, réponse perdue ou illisible (délai, coupure, corps
        # corrompu ou non JSON) : la plateforme a pu consommer la révélation.
        raise _sortie_reponse_perdue(tr("the request did not complete ({error}).").format(
            error=_cause(e)), consigne_revelation) from e
    except KeyboardInterrupt as e:
        raise _sortie_interrompue(consigne_revelation) from e
    config = _config_rendue(resp, consigne_revelation)

    out_name = name or peer_id
    # La révélation est peut-être consommée : ne jamais perdre la config.
    path = _save_conf(out_name, config, tr(
        "Run `cetic vpn rotate {gateway} {peer} --managed` to get a new "
        "configuration.").format(gateway=_echapper(gateway_id), peer=_echapper(peer_id)))
    rprint("[green]✓[/green] " + tr("Configuration written: [cyan]{path}[/cyan] ({rights})").format(
        path=escape(str(path)), rights=_droits()))
    _print_usage_hint(path, resp.get("peer_type") or "client")


# ---------------------------------------------------------------------------
# rotate — commande de niveau vpn
# ---------------------------------------------------------------------------


@app.command(name="rotate", help=tr(
    "Renew the key of a peer and rewrite its configuration.\n\n"
    "Sovereign mode (default): generates a new key pair locally and sends the new "
    "public key. `--managed` mode: the platform generates the new key pair."))
def rotate(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    peer_id: str = typer.Argument(..., metavar="PEER_ID", help=tr("ID of the peer.")),
    managed: bool = typer.Option(
        False,
        "--managed",
        help=tr("The peer is in managed mode: the platform generates the new key. "
                "By default, sovereign rotation (key generated again locally)."),
    ),
    name: str | None = typer.Option(
        None, "--name", help=tr("Name of the .conf file (<peer_id> otherwise).")
    ),
) -> None:
    body: dict[str, Any] = {}
    local_private_key: str | None = None

    if not managed:
        local_private_key, public_key = _generate_keypair()
        body["public_key"] = public_key

    consigne_rotation = tr(
        "The key may already be renewed on the platform: run "
        "`cetic vpn rotate {gateway} {peer}{managed}` again to get a working "
        "configuration.").format(gateway=_echapper(gateway_id), peer=_echapper(peer_id),
                                 managed=" --managed" if managed else "")
    try:
        resp = client.post(f"{VPN_PATH}/{gateway_id}/peers/{peer_id}/rotate", json=body)
    except client.APIError as e:
        if _reponse_peut_etre_perdue(e):
            raise _sortie_reponse_perdue(_erreur_serveur(e), consigne_rotation) from e
        raise _bail(e) from e
    except _REQUETE_NON_PARTIE as e:
        raise _sortie_non_partie(e) from e
    except _REPONSE_PERDUE as e:
        raise _sortie_reponse_perdue(tr("the request did not complete ({error}).").format(
            error=_cause(e)), consigne_rotation) from e
    except KeyboardInterrupt as e:
        raise _sortie_interrompue(consigne_rotation) from e
    config = _config_rendue(resp, consigne_rotation)

    if local_private_key is not None:
        config = config.replace(LOCAL_KEY_PLACEHOLDER, local_private_key)

    out_name = name or peer_id
    path = _save_conf(out_name, config, consigne_rotation)
    rprint("[green]✓[/green] " + tr(
        "Key renewed. Configuration written: [cyan]{path}[/cyan] ({rights})"
    ).format(path=escape(str(path)), rights=_droits()))
    _print_usage_hint(path, resp.get("peer_type") or "client")


# ---------------------------------------------------------------------------
# policy
# ---------------------------------------------------------------------------


@policy_app.command(name="get", help=tr("Show the access policy of a VPN gateway (JSON)."))
def policy_get(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
) -> None:
    try:
        doc = client.get(f"{VPN_PATH}/{gateway_id}/policy")
    except client.APIError as e:
        raise _bail(e) from e

    # Sortie JSON brute exploitable (>> fichier, jq, etc.).
    print(json.dumps(doc, ensure_ascii=False, indent=2))  # noqa: T201


@policy_app.command(name="set", help=tr(
    "Replace the access policy of a VPN gateway.\n\n"
    "The policy (groups and rules, Rule Builder JSON format) is read from a file "
    "(`--file`) or from standard input."))
def policy_set(
    gateway_id: str = typer.Argument(..., metavar="GATEWAY", help=tr("ID of the VPN gateway.")),
    file: str | None = typer.Option(
        None, "--file", "-f", help=tr("JSON policy file (read from stdin otherwise).")
    ),
) -> None:
    if file is not None:
        path = Path(file)
        if not path.is_file():
            rprint("[red]" + tr("File not found: {file}").format(file=escape(file)) + "[/red]")
            raise typer.Exit(1)
        try:
            raw = _decoder(path.read_bytes(), locale.getpreferredencoding(False))
        except (OSError, UnicodeDecodeError) as e:
            # Fichier non UTF-8 (Latin-1…) : message, pas de trace.
            rprint("[red]" + tr("Cannot read {file}: {error}").format(
                file=_echapper(file), error=escape(str(e))) + "[/red]")
            raise typer.Exit(1) from e
    else:
        try:
            raw = _decoder(sys.stdin.buffer.read(), getattr(sys.stdin, "encoding", None))
        except (OSError, UnicodeDecodeError, AttributeError) as e:
            rprint("[red]" + tr("Cannot read {file}: {error}").format(
                file="stdin", error=escape(str(e))) + "[/red]")
            raise typer.Exit(1) from e

    if not raw.strip():
        rprint("[red]" + tr("Error: no policy provided (empty file or empty stdin).") + "[/red]")
        raise typer.Exit(1)

    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as e:
        rprint("[red]" + tr("Invalid JSON (line {line}): {error}").format(line=e.lineno, error=e.msg)
               + "[/red]")
        raise typer.Exit(1) from e

    if not isinstance(doc, dict):
        rprint("[red]" + tr("The policy must be a JSON object (got {type}).").format(
            type=type(doc).__name__) + "[/red]")
        raise typer.Exit(1)

    body: dict[str, Any] = {
        "groups": doc.get("groups", {}),
        "rules": doc.get("rules", []),
    }
    try:
        updated = client.put(f"{VPN_PATH}/{gateway_id}/policy", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rules = updated.get("rules", []) if isinstance(updated, dict) else []
    rprint("[green]✓[/green] " + tr("Access policy updated ({count} rule(s)).").format(
        count=len(rules)))
