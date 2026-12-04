"""cetic registry — CETIC Container Registry (CCR).

Gère les registries de conteneurs managées : création, comptes utilisateurs,
ACL granulaires (repo × user × actions), navigation des dépôts/tags, login
docker, garbage collection, nettoyage planifié des images (`cleanup`).

Le mot de passe admin est stocké dans le trousseau système (keyring) et n'est
jamais persisté en clair dans la config.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import time
from typing import Any
from urllib.parse import unquote

import typer
from rich import print as rprint
from rich.console import Console

from cetic import client, config
from cetic._resolve import resolve_id
from cetic._secrets import (
    delete_admin_password,
    get_admin_password,
    offer_save_password,
    prompt_password,
    save_admin_password,
)
from cetic.commands._registry_cleanup import cleanup_app
from cetic.commands._render import render_list, render_one
from cetic._auth_hint import NON_AUTHENTIFIE

_err = Console(stderr=True)

REGISTRIES_PATH = "/v1/registries"

app = typer.Typer(help="CETIC Container Registry — registries Docker/OCI managées")
user_app = typer.Typer(help="Comptes utilisateurs additionnels (CI, robots, équipiers)")
acl_app = typer.Typer(help="Listes de contrôle d'accès (user × repo × actions)")
tag_app = typer.Typer(help="Tags d'images (manifests OCI)")
app.add_typer(user_app, name="user")
app.add_typer(acl_app, name="acl")
app.add_typer(tag_app, name="tag")
app.add_typer(cleanup_app, name="cleanup")


# ---------------------------------------------------------------------------
# Helpers internes (pas exportés)
# ---------------------------------------------------------------------------

# Clés dont la valeur est considérée sensible et masquée par défaut dans `get`.
SENSITIVE_FIELDS = (
    "admin_password",
    "admin_secret_ref",
    "s3_access_key",
    "s3_secret_key",
    "s3_secret_ref",
    "jwt_signing_key",
    "jwt_secret_ref",
)


def _redact(item: dict[str, Any]) -> dict[str, Any]:
    """Masque les clés sensibles d'une ressource pour affichage."""
    redacted = dict(item)
    for k in list(redacted.keys()):
        if k in SENSITIVE_FIELDS or k.endswith("_secret_ref"):
            if redacted[k]:
                redacted[k] = "***"
    return redacted


def _format_api_error(e: client.APIError) -> str:
    """Localise les erreurs API en messages français lisibles."""
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return "Accès refusé — droits insuffisants pour cette opération."
    if e.status_code == 404:
        return "Ressource introuvable."
    if e.status_code == 409:
        # Conflict : peut être un doublon ou un quota max_registries=2 atteint.
        detail = (e.detail or "").lower()
        if "max_registries" in detail or "quota" in detail or "limit" in detail:
            return (
                "Quota atteint — limite de registries dépassée pour ce tenant. "
                "Demandez une augmentation via `cetic quota request`."
            )
        return f"Conflit : {e.detail}"
    if e.status_code >= 500:
        return f"Erreur serveur ({e.status_code}). Réessayez plus tard."
    return e.detail or f"Erreur HTTP {e.status_code}"


def _bail(e: client.APIError) -> typer.Exit:
    """Affiche le message localisé puis renvoie un Exit(1) à propager."""
    rprint(f"[red]Erreur : {_format_api_error(e)}[/red]")
    return typer.Exit(1)


def _resolve_registry(id_or_name: str) -> str:
    return resolve_id(REGISTRIES_PATH, id_or_name)


def _parse_link_header(link: str | None) -> str | None:
    """Extrait l'URL `rel="next"` d'un header Link standard Distribution."""
    if not link:
        return None
    # Link: </v2/_catalog?n=100&last=foo>; rel="next"
    m = re.search(r"<([^>]+)>;\s*rel=\"next\"", link)
    return m.group(1) if m else None


def _tags(values: list[str]) -> list[str]:
    """Tags de la registry : l'API attend `list[str]` (un dictionnaire était
    refusé en 422). `env=prod` reste un tag valide."""
    return [v.strip() for v in values if v.strip()]


def _resoudre_utilisateur(rid: str, user: str) -> tuple[str, str]:
    """`(uuid, nom)` d'un utilisateur de la registry à partir de son UUID ou de
    son nom : les routes `users/{id}` et les ACL attendent l'UUID, le
    trousseau range le mot de passe sous le nom."""
    try:
        items = client.get(f"{REGISTRIES_PATH}/{rid}/users")
    except client.APIError as e:
        raise _bail(e) from e
    for u in items:
        # UUID sans tenir compte de la casse ; nom d'utilisateur exact.
        if user == u.get("username") or str(u.get("id", "")).lower() == user.strip().lower():
            return u["id"], u["username"]
    rprint(f"[red]Utilisateur introuvable dans cette registry : {user}[/red]")
    raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Top-level CRUD
# ---------------------------------------------------------------------------


@app.command()
def create(
    name: str = typer.Option(..., "--name", "-n", help="Nom de la registry (slug)"),
    region: str = typer.Option(..., "--region", "-r"),
    public: bool = typer.Option(
        False, "--public/--no-public",
        help="Expose la registry sur Internet via le Gateway public (défaut: désactivé)",
    ),
    private: bool = typer.Option(
        True, "--private/--no-private",
        help="Expose la registry sur le LAN privé via le Gateway privé (défaut: activé)",
    ),
    image_tag: str | None = typer.Option(
        None, "--image-tag",
        help="Tag de l'image Distribution à déployer (default: laisser le serveur choisir)",
    ),
    storage_gb: int | None = typer.Option(
        None, "--storage-gb",
        help="Taille du volume de stockage (Go) ; défaut serveur si omis, extensible ensuite.",
    ),
    tags: list[str] = typer.Option([], "--tag", help="Tag (répéter)"),
) -> None:
    """Crée une nouvelle registry (Distribution + auth JWT cesanta).

    L'exposition se choisit via `--public` / `--private` (au moins l'un des
    deux doit être activé). Aucune ressource réseau (VPC/VNet/IP) n'est
    requise — le routage s'appuie sur les Gateways de la plateforme et un
    hostname unique `<slug>-<id8>.registry-<region>.cloud.cetic-group.com`.

    Le mot de passe admin auto-généré est affiché UNE SEULE FOIS et peut être
    sauvegardé dans le trousseau système.
    """
    if not public and not private:
        rprint(
            "[red]Au moins une exposition doit être activée : "
            "utilisez `--public` et/ou `--private`.[/red]"
        )
        raise typer.Exit(1)
    body: dict[str, Any] = {
        "name": name,
        "region": region,
        "expose_public": public,
        "expose_private": private,
    }
    if image_tag:
        body["image_tag"] = image_tag
    if storage_gb is not None:
        body["storage_gb"] = storage_gb
    if tags:
        body["tags"] = _tags(tags)
    try:
        reg = client.post(REGISTRIES_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint(
        f"[green]✓[/green] Registry créée : [bold]{reg['id']}[/bold] "
        f"({reg.get('url') or '— url en cours de provisionnement'})"
    )
    pwd = reg.get("admin_password")
    admin_user = reg.get("admin_username", "admin")
    if pwd:
        rprint(
            "\n[bold yellow]Mot de passe admin (affiché une seule fois) :[/bold yellow]"
        )
        rprint(f"  utilisateur : [bold]{admin_user}[/bold]")
        rprint(f"  mot de passe: [bold]{pwd}[/bold]")
        offer_save_password(reg["id"], admin_user, pwd)


@app.command()
def update(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    public: bool | None = typer.Option(
        None, "--public/--no-public",
        help="Active/désactive l'exposition publique (toggle à chaud)",
    ),
    private: bool | None = typer.Option(
        None, "--private/--no-private",
        help="Active/désactive l'exposition privée (toggle à chaud)",
    ),
    tags: str | None = typer.Option(
        None, "--tags",
        help="Liste de tags CSV `prod,team-core` (remplace les tags existants ; vide pour tout retirer)",
    ),
) -> None:
    """Modifie une registry existante : toggle expose ou édite les tags.

    Au moins un de `--public/--no-public`, `--private/--no-private`, `--tags`
    doit être fourni. Remplace les anciens endpoints `attach-ip` / `detach-ip`.
    """
    if public is None and private is None and tags is None:
        rprint(
            "[red]Aucune modification demandée. Fournissez `--public`/"
            "`--no-public`, `--private`/`--no-private`, ou `--tags`.[/red]"
        )
        raise typer.Exit(1)
    body: dict[str, Any] = {}
    if public is not None:
        body["expose_public"] = public
    if private is not None:
        body["expose_private"] = private
    if tags is not None:
        body["tags"] = _tags(tags.split(","))
    rid = _resolve_registry(id_or_name)
    try:
        reg = client.patch(f"{REGISTRIES_PATH}/{rid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint(f"[green]✓[/green] Registry mise à jour : [bold]{reg.get('name', rid)}[/bold]")
    render_one(_redact(reg), title=f"Registry {reg.get('name', rid)}")


@app.command(name="attach-ip", hidden=True)
def attach_ip_deprecated(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    """[DÉPRÉCIÉ] Utilisez `cetic registry update <id> --public`."""
    _ = id_or_name
    rprint(
        "[red]La commande `attach-ip` a été supprimée dans v0.7.0.[/red]\n"
        "Utilisez plutôt :\n"
        f"  [bold]cetic registry update {id_or_name} --public[/bold]"
    )
    raise typer.Exit(2)


@app.command(name="detach-ip", hidden=True)
def detach_ip_deprecated(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    """[DÉPRÉCIÉ] Utilisez `cetic registry update <id> --no-public`."""
    _ = id_or_name
    rprint(
        "[red]La commande `detach-ip` a été supprimée dans v0.7.0.[/red]\n"
        "Utilisez plutôt :\n"
        f"  [bold]cetic registry update {id_or_name} --no-public[/bold]"
    )
    raise typer.Exit(2)


def _format_expose(reg: dict[str, Any]) -> str:
    """Représentation courte de l'exposition pour les tables."""
    pub = bool(reg.get("expose_public"))
    priv = bool(reg.get("expose_private"))
    if pub and priv:
        return "Internet+Privé"
    if pub:
        return "Internet"
    if priv:
        return "Privé"
    return "—"


@app.command(name="list")
def list_registries(
    region: str | None = typer.Option(None, "--region", "-r"),
) -> None:
    """Liste les registries du tenant."""
    try:
        items = client.get(
            REGISTRIES_PATH, params={"region": region} if region else None
        )
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": r["id"],
            "name": r["name"],
            "region": r.get("region", "—"),
            "expose": _format_expose(r),
            "status": r.get("status", "—"),
            "url": r.get("url") or "—",
            "storage": (
                f"{r['storage_used_gb']} Go" if r.get("storage_used_gb") is not None else "—"
            ),
            "last_push": (r.get("last_push_at") or "—")[:10],
        }
        for r in items
    ]
    render_list(
        rows,
        title=f"Registries ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("name", "Nom"),
            ("region", "Région"),
            ("expose", "Exposition"),
            ("status", "Statut"),
            ("url", "URL"),
            ("storage", "Stockage"),
            ("last_push", "Dernier push"),
        ],
    )


@app.command()
def get(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    reveal_secrets: bool = typer.Option(
        False, "--reveal-secrets", hidden=True,
        help="Révèle les secrets (password admin, clés S3) — masqués par défaut",
    ),
) -> None:
    """Détails d'une registry.

    L'API ne renvoie aucun secret ici : le mot de passe admin n'est affiché
    qu'à la création. `--reveal-secrets` est gardé, masqué, pour compatibilité
    (il était sans effet)."""
    rid = _resolve_registry(id_or_name)
    try:
        reg = client.get(f"{REGISTRIES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    payload = reg if reveal_secrets else _redact(reg)
    render_one(payload, title=f"Registry {reg.get('name', rid)}")


@app.command(name="resize-disk")
def resize_disk(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    storage_gb: int = typer.Option(
        ..., "--storage-gb", help="Nouvelle taille du volume de stockage (Go) — agrandissement uniquement."
    ),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Redimensionne le stockage d'une registry (agrandissement uniquement)."""
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(
        f"Redimensionner le stockage de la registry {id_or_name} à {storage_gb} Go ?"
    ):
        raise typer.Abort()
    try:
        reg = client.post(f"{REGISTRIES_PATH}/{rid}/resize-disk", json={"storage_gb": storage_gb})
    except client.APIError as e:
        raise _bail(e) from e
    rprint(f"[green]✓[/green] Redimensionnement demandé. Nouveau statut : {reg.get('status', '—')}")


@app.command()
def delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime une registry (et tous ses repos/tags). Action irréversible."""
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(
        f"Supprimer la registry {id_or_name} ? Cette action est irréversible."
    ):
        raise typer.Abort()
    try:
        client.delete(f"{REGISTRIES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    # Best-effort : supprime aussi le mot de passe stocké localement.
    delete_admin_password(rid, "admin")
    rprint("[green]✓[/green] Registry supprimée.")


# ---------------------------------------------------------------------------
# `registry login` — délègue à docker login via subprocess
# ---------------------------------------------------------------------------


@app.command()
def login(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Option(
        "admin", "--username", "-u",
        help="Nom d'utilisateur (default: admin)",
    ),
) -> None:
    """`docker login` sur la registry — utilise le trousseau ou prompt."""
    if shutil.which("docker") is None:
        rprint(
            "[red]docker non trouvé sur le PATH. "
            "Installez Docker, ou définissez DOCKER_HOST pour Podman.[/red]"
        )
        raise typer.Exit(1)
    rid = _resolve_registry(id_or_name)
    try:
        reg = client.get(f"{REGISTRIES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    # L'URL est de la forme `https://<host>` ; on extrait juste le hostname
    # pour `docker login`.
    url = reg.get("url")
    hostname = url.replace("https://", "").replace("http://", "").rstrip("/") if url else None
    if not hostname:
        rprint("[red]Registry sans URL — provisioning peut-être en cours.[/red]")
        raise typer.Exit(1)
    pwd = get_admin_password(rid, username)
    if pwd is None:
        rprint(f"[yellow]Aucun mot de passe enregistré pour {username}@{hostname}.[/yellow]")
        pwd = prompt_password(f"Mot de passe pour {username}")
    try:
        proc = subprocess.run(
            ["docker", "login", hostname, "-u", username, "--password-stdin"],
            input=pwd,
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        rprint("[red]docker introuvable — installation manquante.[/red]")
        raise typer.Exit(1) from None
    if proc.returncode != 0:
        rprint(f"[red]Échec docker login : {proc.stderr.strip() or proc.stdout.strip()}[/red]")
        raise typer.Exit(proc.returncode)
    rprint(f"[green]✓[/green] Connecté à [bold]{hostname}[/bold] en tant que [bold]{username}[/bold].")


# ---------------------------------------------------------------------------
# `registry gc` — déclenche garbage collection
# ---------------------------------------------------------------------------


_GC_TERMINAUX = ("succeeded", "failed", "refused")
_GC_LIBELLES = {
    "pending": "en attente", "running": "en cours", "succeeded": "réussi",
    "failed": "échoué", "refused": "refusé",
}


_GC_CONNUS = ("pending", "running", *_GC_TERMINAUX)
_GC_SANS_SUIVI = (
    "L'API ne publie pas le statut du nettoyage (plateforme antérieure) : "
    "son issue ne peut pas être suivie ici."
)


def _afficher_statut_gc(reg: dict[str, Any]) -> None:
    """Issue du dernier nettoyage, telle que renvoyée par l'API."""
    if "gc_last_status" not in reg:
        # Clé absente (API antérieure) ≠ `null` (aucun nettoyage demandé).
        rprint(f"[yellow]{_GC_SANS_SUIVI}[/yellow]")
        return
    statut = reg.get("gc_last_status")
    if not statut:
        rprint("Aucun nettoyage demandé pour cette registry.")
        return
    couleur = {"succeeded": "green", "failed": "red", "refused": "yellow"}.get(statut, "white")
    quand = _short_dt(reg.get("gc_last_status_at"))
    rprint(f"Dernier nettoyage : [{couleur}]{_GC_LIBELLES.get(statut, statut)}[/] ({quand})")
    if reg.get("gc_last_error"):
        rprint(f"  {reg['gc_last_error']}")


@app.command()
def gc(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    wait: bool = typer.Option(False, "--wait", help="Attend l'issue du nettoyage"),
    poll_interval: float = typer.Option(5.0, "--poll-interval", help="Secondes entre 2 lectures"),
    timeout: float = typer.Option(3600.0, "--timeout", help="Attente maximale (secondes)"),
) -> None:
    """Demande un nettoyage (garbage collection) de la registry.

    Le nettoyage n'est lancé que si le contenu de la registry est lu
    entièrement ; sinon il est refusé et rien n'est supprimé. Son issue se
    suit avec `--wait` ou `cetic registry gc-status`.
    """
    rid = _resolve_registry(id_or_name)
    try:
        client.post(f"{REGISTRIES_PATH}/{rid}/garbage-collect")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] Nettoyage demandé.")
    if not wait:
        return
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            reg = client.get(f"{REGISTRIES_PATH}/{rid}")
        except client.APIError as e:
            raise _bail(e) from e
        if "gc_last_status" not in reg:
            # API antérieure : la clé n'apparaîtra jamais, inutile d'attendre
            # jusqu'au délai (1 h par défaut) pour conclure « peut-être en cours ».
            rprint(f"[yellow]{_GC_SANS_SUIVI}[/yellow]")
            raise typer.Exit(code=2)
        statut = reg.get("gc_last_status")
        if statut in _GC_TERMINAUX:
            _afficher_statut_gc(reg)
            if statut != "succeeded":
                raise typer.Exit(code=1)
            return
        if statut is not None and statut not in _GC_CONNUS:
            rprint(f"[red]Statut de nettoyage inconnu : {statut}.[/red]")
            raise typer.Exit(code=1)
        time.sleep(poll_interval)
    rprint("[yellow]Délai dépassé : le nettoyage est peut-être encore en cours.[/yellow]")
    raise typer.Exit(code=1)


@app.command(name="gc-status")
def gc_status(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    """Issue du dernier nettoyage (statut, date, message)."""
    rid = _resolve_registry(id_or_name)
    try:
        reg = client.get(f"{REGISTRIES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    if config.get_output() in ("json", "yaml"):
        render_one({k: reg.get(k) for k in
                    ("gc_last_status", "gc_last_error", "gc_last_status_at", "gc_last_run_at")},
                   title="Nettoyage")
        return
    _afficher_statut_gc(reg)


# ---------------------------------------------------------------------------
# Sub-app `user`
# ---------------------------------------------------------------------------


@user_app.command(name="add")
def user_add(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Option(..., "--username", help="Nom d'utilisateur à créer"),
) -> None:
    """Crée un compte utilisateur additionnel. Mot de passe affiché 1×."""
    rid = _resolve_registry(id_or_name)
    try:
        u = client.post(f"{REGISTRIES_PATH}/{rid}/users", json={"username": username})
    except client.APIError as e:
        raise _bail(e) from e
    rprint(f"[green]✓[/green] Utilisateur créé : [bold]{u['username']}[/bold]")
    pwd = u.get("password")
    if pwd:
        rprint("\n[bold yellow]Mot de passe (à copier maintenant) :[/bold yellow]")
        rprint(f"  [bold]{pwd}[/bold]")
        if typer.confirm("Sauvegarder dans le trousseau système ?", default=False):
            save_admin_password(rid, username, pwd)
            rprint("[green]✓[/green] Mot de passe enregistré.")


@user_app.command(name="list")
def user_list(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    """Liste les utilisateurs d'une registry."""
    rid = _resolve_registry(id_or_name)
    try:
        items = client.get(f"{REGISTRIES_PATH}/{rid}/users")
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": u["id"],
            "username": u["username"],
            "created": (u.get("created_at") or "—")[:10],
            "last_login": (u.get("last_login_at") or "—")[:10],
        }
        for u in items
    ]
    render_list(
        rows,
        title=f"Utilisateurs ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("username", "Utilisateur"),
            ("created", "Créé le"),
            ("last_login", "Dernière connexion"),
        ],
    )


@user_app.command(name="reset")
def user_reset(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Argument(..., help="Utilisateur (nom ou UUID) dont le mot de passe est réinitialisé"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Réinitialise le mot de passe d'un utilisateur. Nouveau mdp affiché 1×."""
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(
        f"Réinitialiser le mot de passe de {username} ?"
    ):
        raise typer.Abort()
    try:
        uid, username = _resoudre_utilisateur(rid, username)
        u = client.post(f"{REGISTRIES_PATH}/{rid}/users/{uid}/reset-password")
    except client.APIError as e:
        raise _bail(e) from e
    pwd = u.get("password")
    if pwd:
        rprint(f"[green]✓[/green] Mot de passe réinitialisé pour [bold]{username}[/bold].")
        rprint("\n[bold yellow]Nouveau mot de passe (1×) :[/bold yellow]")
        rprint(f"  [bold]{pwd}[/bold]")
        if typer.confirm("Mettre à jour le trousseau système ?", default=True):
            save_admin_password(rid, username, pwd)


@user_app.command(name="delete")
def user_delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Argument(..., help="Utilisateur (nom ou UUID)"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime un compte utilisateur."""
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(f"Supprimer l'utilisateur {username} ?"):
        raise typer.Abort()
    try:
        uid, username = _resoudre_utilisateur(rid, username)
        client.delete(f"{REGISTRIES_PATH}/{rid}/users/{uid}")
    except client.APIError as e:
        raise _bail(e) from e
    delete_admin_password(rid, username)
    rprint("[green]✓[/green] Utilisateur supprimé.")


# ---------------------------------------------------------------------------
# Sub-app `acl`
# ---------------------------------------------------------------------------


@acl_app.command(name="set")
def acl_set(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    repo: str = typer.Option(..., "--repo", help="Pattern repo (ex: myapp/*)"),
    actions: str = typer.Option(
        ..., "--actions",
        help="Actions séparées par virgule : pull, push, all",
    ),
    user: str | None = typer.Option(
        None, "--user", help="Utilisateur ciblé (nom ou UUID) ; sans --user : règle globale"
    ),
) -> None:
    """Crée ou met à jour la règle ACL de (utilisateur, motif) — idempotent."""
    rid = _resolve_registry(id_or_name)
    actions_list = [a.strip() for a in actions.split(",") if a.strip()]
    if not actions_list:
        rprint("[red]--actions ne peut pas être vide.[/red]")
        raise typer.Exit(1)
    # Contrat de l'API : POST (pas de PUT), `repo_pattern` et `user_id`
    # (`repo`/`username` en PUT étaient refusés).
    body: dict[str, Any] = {"repo_pattern": repo, "actions": actions_list}
    try:
        if user:
            body["user_id"] = _resoudre_utilisateur(rid, user)[0]
        # L'API n'a pas de PUT idempotent : POST insère une ligne à chaque
        # appel. Une règle existante de même (utilisateur, motif) est donc
        # modifiée par PATCH, sinon créée.
        memes = [x for x in client.get(f"{REGISTRIES_PATH}/{rid}/acls")
                 if x.get("repo_pattern") == repo and x.get("user_id") == body.get("user_id")]
        if memes:
            a = client.patch(f"{REGISTRIES_PATH}/{rid}/acls/{memes[0]['id']}", json=body)
            # Doublons créés avant cette correction (console, API, ancien
            # `acl set` en POST) : le registre accorde l'UNION des règles, un
            # retrait de droit ne prendrait donc pas effet. Ils sont supprimés.
            for doublon in memes[1:]:
                client.delete(f"{REGISTRIES_PATH}/{rid}/acls/{doublon['id']}")
            if len(memes) > 1:
                rprint(f"[yellow]{len(memes) - 1} règle(s) en double pour ce motif supprimée(s).[/yellow]")
        else:
            a = client.post(f"{REGISTRIES_PATH}/{rid}/acls", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint(
        f"[green]✓[/green] ACL appliquée : "
        f"[bold]{a.get('username') or 'tous les utilisateurs'}[/bold] → {repo} ({','.join(actions_list)})"
    )


@acl_app.command(name="list")
def acl_list(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    """Liste les ACL d'une registry."""
    rid = _resolve_registry(id_or_name)
    try:
        items = client.get(f"{REGISTRIES_PATH}/{rid}/acls")
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": a["id"],
            "username": a.get("username") or "—",
            "repo": a.get("repo_pattern", "—"),
            "actions": ",".join(a.get("actions", [])),
        }
        for a in items
    ]
    render_list(
        rows,
        title=f"ACL ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("username", "Utilisateur"),
            ("repo", "Repo"),
            ("actions", "Actions"),
        ],
    )


@acl_app.command(name="remove")
def acl_remove(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    acl_id: str = typer.Argument(..., help="UUID de la règle ACL"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime une règle ACL."""
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(f"Supprimer l'ACL {acl_id} ?"):
        raise typer.Abort()
    try:
        client.delete(f"{REGISTRIES_PATH}/{rid}/acls/{acl_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] ACL supprimée.")


# ---------------------------------------------------------------------------
# `repos`, `tags`, `tag delete`
# ---------------------------------------------------------------------------


def _fetch_repos_page(
    rid: str, params: dict[str, Any],
) -> tuple[list[dict[str, Any]], str | None, bool]:
    """Récupère une page de repos. Renvoie (items, next_url_path, syncing).

    `syncing` = l'API construit encore l'index des dépôts : une liste vide
    n'est alors PAS un registre vide.
    """
    # On utilise httpx directement pour récupérer le header `Link`.
    import httpx

    from cetic import config

    url = config.get_api_url().rstrip("/") + f"{REGISTRIES_PATH}/{rid}/repositories"
    headers: dict[str, str] = {}
    token = config.get("api_key")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with httpx.Client(timeout=30) as c:
        resp = c.get(url, headers=headers, params=params)
    # Passe par le point central `_raise_for_status` (comme tous les autres
    # appels) pour APLATIR le `detail` structuré (#618, review PR #42) : sans
    # ça, `e.detail` resterait un dict sur ce chemin (httpx direct pour lire le
    # header `Link`) → repr Python affiché + `_format_api_error` planterait sur
    # `(e.detail or "").lower()` en 409.
    client._raise_for_status(resp)
    payload = resp.json()
    items = payload if isinstance(payload, list) else payload.get("repositories", [])
    syncing = isinstance(payload, dict) and bool(payload.get("syncing"))
    next_url = _parse_link_header(resp.headers.get("Link"))
    return items, next_url, syncing


def _human_size(value: Any) -> str:
    """Taille en octets → texte lisible (unités décimales, comme docker)."""
    if value is None or value == "":
        return "—"
    try:
        n = float(value)
    except (TypeError, ValueError):
        return str(value)
    for unit in ("B", "kB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} TB"


def _short_dt(value: Any) -> str:
    """ISO 8601 → `AAAA-MM-JJ HH:MM UTC`, fuseau toujours affiché.

    Une date sans fuseau est supposée UTC (format des réponses de l'API).
    """
    if not value:
        return "—"
    from datetime import datetime, timezone

    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return str(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _syncing_notice() -> None:
    typer.echo(
        "Indexation du registre en cours : la liste peut être incomplète, "
        "relancez la commande dans quelques secondes.",
        err=True,
    )


@app.command()
def repos(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    limit: int = typer.Option(100, "--limit", help="Taille de page (default 100)"),
    all_pages: bool = typer.Option(False, "--all", help="Boucle sur toutes les pages"),
) -> None:
    """Liste les dépôts d'images de la registry (paginé Distribution v2)."""
    rid = _resolve_registry(id_or_name)
    collected: list[dict[str, Any]] = []
    syncing = False
    params: dict[str, Any] = {"n": limit}
    try:
        while True:
            items, next_url, page_syncing = _fetch_repos_page(rid, params)
            syncing = syncing or page_syncing
            collected.extend(items)
            if not all_pages or not next_url:
                break
            # Distribution renvoie /v2/_catalog?n=...&last=...; on extrait `last`.
            m = re.search(r"[?&]last=([^&]+)", next_url)
            if not m:
                break
            # Le header Link est percent-encodé (`myapp%2Fb`) ; on décode avant
            # de le repasser en paramètre, sinon httpx ré-encode le `%` → `%252F`
            # (double-encodage) et le curseur envoyé au registry est corrompu.
            params = {"n": limit, "last": unquote(m.group(1))}
    except client.APIError as e:
        raise _bail(e) from e
    # Normalize : Distribution renvoie souvent juste {"repositories": ["foo/bar"]}
    rows: list[dict[str, Any]] = []
    for it in collected:
        if isinstance(it, str):
            rows.append({"name": it, "tags": "—", "size": "—", "pushed": "—"})
        else:
            # `tags_count` est le nom renvoyé par l'API ; `tag_count` reste lu
            # pour les versions antérieures.
            count = it.get("tags_count", it.get("tag_count"))
            rows.append({
                "name": it.get("name", "—"),
                "tags": "—" if count is None else str(count),
                "size": it.get("size_human") or _human_size(it.get("size")),
                "pushed": _short_dt(it.get("last_pushed")),
            })
    if syncing:
        _syncing_notice()
    if config.get_output() in ("json", "yaml"):
        # Valeurs brutes de l'API (octets, ISO 8601), pas le rendu de table.
        render_list(collected, title="Repositories", columns=[])
        return
    render_list(
        rows,
        title=f"Repositories ({len(rows)})",
        columns=[("name", "Repo"), ("tags", "Tags"), ("size", "Taille"),
                 ("pushed", "Dernier push")],
    )


@app.command()
def tags(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    repo: str = typer.Argument(..., help="Nom du dépôt (ex: myapp/api)"),
) -> None:
    """Liste les tags d'un dépôt d'images."""
    rid = _resolve_registry(id_or_name)
    try:
        data = client.get(f"{REGISTRIES_PATH}/{rid}/repositories/{repo}/tags")
    except client.APIError as e:
        raise _bail(e) from e
    items = data if isinstance(data, list) else data.get("tags", [])
    if isinstance(data, dict) and data.get("syncing"):
        # Index du dépôt en construction : « 0 tag » serait faux.
        _syncing_notice()
    if config.get_output() in ("json", "yaml"):
        render_list(list(items), title="Tags", columns=[])
        return
    rows: list[dict[str, Any]] = []
    for t in items:
        if isinstance(t, str):
            rows.append({"tag": t, "digest": "—", "pushed": "—", "size": "—"})
        else:
            rows.append({
                "tag": t.get("name", "—"),
                "digest": (t.get("digest") or "—")[:19],
                "pushed": _short_dt(t.get("pushed_at")),
                "size": t.get("size_human") or _human_size(t.get("size")),
            })
    render_list(
        rows,
        title=f"Tags de {repo} ({len(rows)})",
        columns=[
            ("tag", "Tag"),
            ("digest", "Digest"),
            ("pushed", "Poussé le"),
            ("size", "Taille"),
        ],
    )


@tag_app.command(name="delete")
def tag_delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    repo: str = typer.Argument(..., help="Nom du dépôt"),
    tag: str = typer.Argument(..., help="Tag à supprimer"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime un tag (le blob est récupéré au prochain GC).

    L'image désignée par le tag est supprimée : les autres tags qui pointent
    sur la même image disparaissent aussi."""
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(f"Supprimer le tag {repo}:{tag} ?"):
        raise typer.Abort()
    # Avertissement seulement : l'index des tags est rafraîchi toutes les
    # 5 min, il peut dater. Le digest supprimé est lu par l'API AUPRÈS DU
    # REGISTRE : jamais celui de l'index, qui
    # pouvait désigner l'image d'un AUTRE tag.
    index = _index_des_tags(rid, repo)
    digest_index = index.get(tag)
    autres = sorted(n for n, d in index.items() if d and d == digest_index and n != tag)
    if autres and not yes and not typer.confirm(
        f"D'après l'index (jusqu'à 5 min de retard), les tags {', '.join(autres)} pointent "
        "sur la même image et seront supprimés aussi. Continuer ?"
    ):
        raise typer.Abort()
    try:
        # `…/repositories/{repo}/tags/{tag}` tombait sur la route de
        # suppression du DÉPÔT (`{name:path}`) : le tag se supprime par son
        # manifest.
        rep = client.delete(f"{REGISTRIES_PATH}/{rid}/repositories/{repo}/manifests/{tag}") or {}
    except client.APIError as e:
        raise _bail(e) from e
    digest = rep.get("digest") if isinstance(rep, dict) else None
    rprint("[green]✓[/green] Tag supprimé"
           + (f" (image {digest[:19]}…)" if digest else "")
           + ". Le blob sera recyclé au prochain GC.")
    if digest and digest_index and digest != digest_index:
        _err.print("[yellow]L'index des tags était en retard : la suppression a porté sur "
                   "l'image actuelle du tag, pas sur celle de l'index.[/yellow]")


def _index_des_tags(rid: str, repo: str) -> dict[str, str | None]:
    """{tag: digest} d'après l'index de l'API ; vide s'il est illisible (il
    ne sert qu'à prévenir)."""
    try:
        data = client.get(f"{REGISTRIES_PATH}/{rid}/repositories/{repo}/tags")
    except client.APIError:
        return {}
    items = data if isinstance(data, list) else (data or {}).get("tags", [])
    return {t.get("name"): t.get("digest") for t in items if isinstance(t, dict) and t.get("name")}
