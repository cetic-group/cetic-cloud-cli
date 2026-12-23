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
from cetic.commands._render import render_list, render_one, shown
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr

_err = Console(stderr=True)

REGISTRIES_PATH = "/v1/registries"

app = typer.Typer(help=tr("CETIC Container Registry: managed Docker/OCI registries"))
user_app = typer.Typer(help=tr("Additional user accounts (CI, robots, teammates)"))
acl_app = typer.Typer(help=tr("Access control lists (user × repo × actions)"))
tag_app = typer.Typer(help=tr("Image tags (OCI manifests)"))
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
        return tr("Access denied: insufficient permissions for this operation.")
    if e.status_code == 404:
        return tr("Resource not found.")
    if e.status_code == 409:
        # Conflict : peut être un doublon ou un quota max_registries=2 atteint.
        detail = (e.detail or "").lower()
        if "max_registries" in detail or "quota" in detail or "limit" in detail:
            return tr(
                "Quota reached: registry limit exceeded for this tenant. "
                "Request an increase with `cetic quota request`."
            )
        return tr("Conflict: {detail}").format(detail=e.detail)
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return e.detail or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    """Affiche le message localisé puis renvoie un Exit(1) à propager."""
    rprint("[red]" + tr("Error: {message}").format(message=_format_api_error(e)) + "[/red]")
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
    rprint("[red]" + tr("User not found in this registry: {user}").format(user=user) + "[/red]")
    raise typer.Exit(1)


# ---------------------------------------------------------------------------
# Top-level CRUD
# ---------------------------------------------------------------------------


@app.command(help=tr(
    "Create a new registry (Distribution + cesanta JWT auth).\n\n"
    "Exposure is chosen with `--public` / `--private` (at least one of them "
    "must be enabled). No network resource (VPC/VNet/IP) is required: routing "
    "relies on the platform Gateways and a unique hostname "
    "`<slug>-<id8>.registry-<region>.cloud.cetic-group.com`.\n\n"
    "The auto-generated admin password is shown ONLY ONCE and can be saved in "
    "the system keyring."
))
def create(
    name: str = typer.Option(..., "--name", "-n", help=tr("Registry name (slug)")),
    region: str = typer.Option(..., "--region", "-r"),
    public: bool = typer.Option(
        False, "--public/--no-public",
        help=tr("Expose the registry on the Internet through the public Gateway (default: disabled)"),
    ),
    private: bool = typer.Option(
        True, "--private/--no-private",
        help=tr("Expose the registry on the private LAN through the private Gateway (default: enabled)"),
    ),
    image_tag: str | None = typer.Option(
        None, "--image-tag",
        help=tr("Tag of the Distribution image to deploy (default: let the server choose)"),
    ),
    storage_gb: int | None = typer.Option(
        None, "--storage-gb",
        help=tr("Storage volume size (GB); server default if omitted, can be grown later."),
    ),
    tags: list[str] = typer.Option([], "--tag", help=tr("Tag (repeat)")),
) -> None:
    if not public and not private:
        rprint(
            "[red]" + tr("At least one exposure must be enabled: "
                         "use `--public` and/or `--private`.") + "[/red]"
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
        "[green]✓[/green] " + tr("Registry created: {id} ({url})").format(
            id=f"[bold]{reg['id']}[/bold]",
            url=reg.get("url") or tr("URL being provisioned"))
    )
    pwd = reg.get("admin_password")
    admin_user = reg.get("admin_username", "admin")
    if pwd:
        rprint(
            "\n[bold yellow]" + tr("Admin password (shown only once):") + "[/bold yellow]"
        )
        rprint("  " + tr("user:") + f" [bold]{admin_user}[/bold]")
        rprint("  " + tr("password:") + f" [bold]{pwd}[/bold]")
        offer_save_password(reg["id"], admin_user, pwd)


@app.command(help=tr(
    "Update an existing registry: toggle exposure or edit the tags.\n\n"
    "At least one of `--public/--no-public`, `--private/--no-private`, `--tags` "
    "must be given. Replaces the former `attach-ip` / `detach-ip` endpoints."
))
def update(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    public: bool | None = typer.Option(
        None, "--public/--no-public",
        help=tr("Enable/disable public exposure (live toggle)"),
    ),
    private: bool | None = typer.Option(
        None, "--private/--no-private",
        help=tr("Enable/disable private exposure (live toggle)"),
    ),
    tags: str | None = typer.Option(
        None, "--tags",
        help=tr("CSV list of tags `prod,team-core` (replaces the existing tags; empty to remove all)"),
    ),
) -> None:
    if public is None and private is None and tags is None:
        rprint(
            "[red]" + tr("No change requested. Pass `--public`/"
                         "`--no-public`, `--private`/`--no-private`, or `--tags`.") + "[/red]"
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
    rprint("[green]✓[/green] " + tr("Registry updated: {name}").format(
        name=f"[bold]{reg.get('name', rid)}[/bold]"))
    render_one(_redact(reg), title=f"Registry {reg.get('name', rid)}")


@app.command(name="attach-ip", hidden=True,
             help=tr("[DEPRECATED] Use `cetic registry update <id> --public`."))
def attach_ip_deprecated(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    _ = id_or_name
    rprint(
        "[red]" + tr("The `{command}` command was removed in v0.7.0.").format(command="attach-ip")
        + "[/red]\n" + tr("Use instead:") + "\n"
        f"  [bold]cetic registry update {id_or_name} --public[/bold]"
    )
    raise typer.Exit(2)


@app.command(name="detach-ip", hidden=True,
             help=tr("[DEPRECATED] Use `cetic registry update <id> --no-public`."))
def detach_ip_deprecated(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    _ = id_or_name
    rprint(
        "[red]" + tr("The `{command}` command was removed in v0.7.0.").format(command="detach-ip")
        + "[/red]\n" + tr("Use instead:") + "\n"
        f"  [bold]cetic registry update {id_or_name} --no-public[/bold]"
    )
    raise typer.Exit(2)


def _format_expose(reg: dict[str, Any]) -> str:
    """Représentation courte de l'exposition pour les tables."""
    pub = bool(reg.get("expose_public"))
    priv = bool(reg.get("expose_private"))
    if pub and priv:
        return shown(tr("Internet+Private"), "Internet+Privé")  # i18n: keep
    if pub:
        return "Internet"
    if priv:
        return shown(tr("Private"), "Privé")  # i18n: keep
    return "-"


@app.command(name="list", help=tr("List the tenant registries."))
def list_registries(
    region: str | None = typer.Option(None, "--region", "-r"),
) -> None:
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
            "region": r.get("region", "-"),
            "expose": _format_expose(r),
            "status": r.get("status", "-"),
            "url": r.get("url") or "-",
            "storage": (
                shown(tr("{size} GB"), "{size} Go").format(size=r["storage_used_gb"])
                if r.get("storage_used_gb") is not None else "-"
            ),
            "last_push": (r.get("last_push_at") or "-")[:10],
        }
        for r in items
    ]
    render_list(
        rows,
        title=f"Registries ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("region", tr("Region")),
            ("expose", tr("Exposure")),
            ("status", tr("Status")),
            ("url", "URL"),
            ("storage", tr("Storage")),
            ("last_push", tr("Last push")),
        ],
    )


# L'API ne renvoie aucun secret ici : le mot de passe admin n'est affiché
# qu'à la création. `--reveal-secrets` est gardé, masqué, pour compatibilité
# (il était sans effet).
@app.command(help=tr("Registry details."))
def get(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    reveal_secrets: bool = typer.Option(
        False, "--reveal-secrets", hidden=True,
        help=tr("Reveal the secrets (admin password, S3 keys), masked by default"),
    ),
) -> None:
    rid = _resolve_registry(id_or_name)
    try:
        reg = client.get(f"{REGISTRIES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    payload = reg if reveal_secrets else _redact(reg)
    render_one(payload, title=f"Registry {reg.get('name', rid)}")


@app.command(name="resize-disk", help=tr("Resize the storage of a registry (growing only)."))
def resize_disk(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    storage_gb: int = typer.Option(
        ..., "--storage-gb", help=tr("New size of the storage volume (GB), growing only.")
    ),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(
        tr("Resize the storage of registry {name} to {size} GB?").format(
            name=id_or_name, size=storage_gb)
    ):
        raise typer.Abort()
    try:
        reg = client.post(f"{REGISTRIES_PATH}/{rid}/resize-disk", json={"storage_gb": storage_gb})
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Resize requested. New status: {status}").format(
        status=reg.get("status", "-")))


@app.command(help=tr("Delete a registry (and all its repos/tags). This cannot be undone."))
def delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(
        tr("Delete registry {name}? This cannot be undone.").format(name=id_or_name)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{REGISTRIES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    # Best-effort : supprime aussi le mot de passe stocké localement.
    delete_admin_password(rid, "admin")
    rprint("[green]✓[/green] " + tr("Registry deleted."))


# ---------------------------------------------------------------------------
# `registry login` — délègue à docker login via subprocess
# ---------------------------------------------------------------------------


@app.command(help=tr("`docker login` to the registry, using the keyring or a prompt."))
def login(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Option(
        "admin", "--username", "-u",
        help=tr("User name (default: admin)"),
    ),
) -> None:
    if shutil.which("docker") is None:
        rprint(
            "[red]" + tr("docker not found on the PATH. "
                         "Install Docker, or set DOCKER_HOST for Podman.") + "[/red]"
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
        rprint("[red]" + tr("Registry without URL: provisioning may still be in progress.")
               + "[/red]")
        raise typer.Exit(1)
    pwd = get_admin_password(rid, username)
    if pwd is None:
        rprint("[yellow]" + tr("No password saved for {user}@{host}.").format(
            user=username, host=hostname) + "[/yellow]")
        pwd = prompt_password(tr("Password for {user}").format(user=username))
    try:
        proc = subprocess.run(
            ["docker", "login", hostname, "-u", username, "--password-stdin"],
            input=pwd,
            text=True,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        rprint("[red]" + tr("docker not found: it is not installed.") + "[/red]")
        raise typer.Exit(1) from None
    if proc.returncode != 0:
        rprint("[red]" + tr("docker login failed: {output}").format(
            output=proc.stderr.strip() or proc.stdout.strip()) + "[/red]")
        raise typer.Exit(proc.returncode)
    rprint("[green]✓[/green] " + tr("Logged in to {host} as {user}.").format(
        host=f"[bold]{hostname}[/bold]", user=f"[bold]{username}[/bold]"))


# ---------------------------------------------------------------------------
# `registry gc` — déclenche garbage collection
# ---------------------------------------------------------------------------


_GC_TERMINAUX = ("succeeded", "failed", "refused")
_GC_LIBELLES = {
    "pending": tr("pending"), "running": tr("running"), "succeeded": tr("succeeded"),
    "failed": tr("failed"), "refused": tr("refused"),
}


_GC_CONNUS = ("pending", "running", *_GC_TERMINAUX)
_GC_SANS_SUIVI = tr(
    "The API does not publish the cleanup status (older platform): "
    "its outcome cannot be followed here."
)


def _afficher_statut_gc(reg: dict[str, Any]) -> None:
    """Issue du dernier nettoyage, telle que renvoyée par l'API."""
    if "gc_last_status" not in reg:
        # Clé absente (API antérieure) ≠ `null` (aucun nettoyage demandé).
        rprint(f"[yellow]{_GC_SANS_SUIVI}[/yellow]")
        return
    statut = reg.get("gc_last_status")
    if not statut:
        rprint(tr("No cleanup requested for this registry."))
        return
    couleur = {"succeeded": "green", "failed": "red", "refused": "yellow"}.get(statut, "white")
    quand = _short_dt(reg.get("gc_last_status_at"))
    rprint(tr("Last cleanup: {status} ({when})").format(
        status=f"[{couleur}]{_GC_LIBELLES.get(statut, statut)}[/]", when=quand))
    if reg.get("gc_last_error"):
        rprint(f"  {reg['gc_last_error']}")


@app.command(help=tr(
    "Request a cleanup (garbage collection) of the registry.\n\n"
    "The cleanup only starts if the registry content is read in full; "
    "otherwise it is refused and nothing is deleted. Follow its outcome with "
    "`--wait` or `cetic registry gc-status`."
))
def gc(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    wait: bool = typer.Option(False, "--wait", help=tr("Wait for the cleanup outcome")),
    poll_interval: float = typer.Option(5.0, "--poll-interval",
                                        help=tr("Seconds between 2 reads")),
    timeout: float = typer.Option(3600.0, "--timeout", help=tr("Maximum wait (seconds)")),
) -> None:
    rid = _resolve_registry(id_or_name)
    try:
        client.post(f"{REGISTRIES_PATH}/{rid}/garbage-collect")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Cleanup requested."))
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
            rprint("[red]" + tr("Unknown cleanup status: {status}.").format(status=statut)
                   + "[/red]")
            raise typer.Exit(code=1)
        time.sleep(poll_interval)
    rprint("[yellow]" + tr("Timed out: the cleanup may still be running.") + "[/yellow]")
    raise typer.Exit(code=1)


@app.command(name="gc-status", help=tr("Outcome of the last cleanup (status, date, message)."))
def gc_status(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    rid = _resolve_registry(id_or_name)
    try:
        reg = client.get(f"{REGISTRIES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    if config.get_output() in ("json", "yaml"):
        render_one({k: reg.get(k) for k in
                    ("gc_last_status", "gc_last_error", "gc_last_status_at", "gc_last_run_at")},
                   title=tr("Cleanup"))
        return
    _afficher_statut_gc(reg)


# ---------------------------------------------------------------------------
# Sub-app `user`
# ---------------------------------------------------------------------------


@user_app.command(name="add", help=tr("Create an additional user account. Password shown once."))
def user_add(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Option(..., "--username", help=tr("User name to create")),
) -> None:
    rid = _resolve_registry(id_or_name)
    try:
        u = client.post(f"{REGISTRIES_PATH}/{rid}/users", json={"username": username})
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("User created: {user}").format(
        user=f"[bold]{u['username']}[/bold]"))
    pwd = u.get("password")
    if pwd:
        rprint("\n[bold yellow]" + tr("Password (copy it now):") + "[/bold yellow]")
        rprint(f"  [bold]{pwd}[/bold]")
        if typer.confirm(tr("Save it in the system keyring?"), default=False):
            save_admin_password(rid, username, pwd)
            rprint("[green]✓[/green] " + tr("Password saved."))


@user_app.command(name="list", help=tr("List the users of a registry."))
def user_list(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    rid = _resolve_registry(id_or_name)
    try:
        items = client.get(f"{REGISTRIES_PATH}/{rid}/users")
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": u["id"],
            "username": u["username"],
            "created": (u.get("created_at") or "-")[:10],
            "last_login": (u.get("last_login_at") or "-")[:10],
        }
        for u in items
    ]
    render_list(
        rows,
        title=tr("Users ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("username", tr("User")),
            ("created", tr("Created on")),
            ("last_login", tr("Last login")),
        ],
    )


@user_app.command(name="reset",
                  help=tr("Reset the password of a user. New password shown once."))
def user_reset(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Argument(
        ..., help=tr("User (name or UUID) whose password is reset")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(
        tr("Reset the password of {user}?").format(user=username)
    ):
        raise typer.Abort()
    try:
        uid, username = _resoudre_utilisateur(rid, username)
        u = client.post(f"{REGISTRIES_PATH}/{rid}/users/{uid}/reset-password")
    except client.APIError as e:
        raise _bail(e) from e
    pwd = u.get("password")
    if pwd:
        rprint("[green]✓[/green] " + tr("Password reset for {user}.").format(
            user=f"[bold]{username}[/bold]"))
        rprint("\n[bold yellow]" + tr("New password (shown once):") + "[/bold yellow]")
        rprint(f"  [bold]{pwd}[/bold]")
        if typer.confirm(tr("Update the system keyring?"), default=True):
            save_admin_password(rid, username, pwd)


@user_app.command(name="delete", help=tr("Delete a user account."))
def user_delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    username: str = typer.Argument(..., help=tr("User (name or UUID)")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(tr("Delete user {user}?").format(user=username)):
        raise typer.Abort()
    try:
        uid, username = _resoudre_utilisateur(rid, username)
        client.delete(f"{REGISTRIES_PATH}/{rid}/users/{uid}")
    except client.APIError as e:
        raise _bail(e) from e
    delete_admin_password(rid, username)
    rprint("[green]✓[/green] " + tr("User deleted."))


# ---------------------------------------------------------------------------
# Sub-app `acl`
# ---------------------------------------------------------------------------


@acl_app.command(name="set",
                 help=tr("Create or update the ACL rule of (user, pattern), idempotent."))
def acl_set(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    repo: str = typer.Option(..., "--repo", help=tr("Repo pattern (e.g. myapp/*)")),
    actions: str = typer.Option(
        ..., "--actions",
        help=tr("Comma-separated actions: pull, push, all"),
    ),
    user: str | None = typer.Option(
        None, "--user", help=tr("Target user (name or UUID); without --user: global rule")
    ),
) -> None:
    rid = _resolve_registry(id_or_name)
    actions_list = [a.strip() for a in actions.split(",") if a.strip()]
    if not actions_list:
        rprint("[red]" + tr("--actions cannot be empty.") + "[/red]")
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
                rprint("[yellow]" + tr("{count} duplicate rule(s) for this pattern deleted.").format(
                    count=len(memes) - 1) + "[/yellow]")
        else:
            a = client.post(f"{REGISTRIES_PATH}/{rid}/acls", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint(
        "[green]✓[/green] " + tr("ACL applied: {user} → {repo} ({actions})").format(
            user=f"[bold]{a.get('username') or tr('all users')}[/bold]",
            repo=repo, actions=",".join(actions_list))
    )


@acl_app.command(name="list", help=tr("List the ACLs of a registry."))
def acl_list(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
) -> None:
    rid = _resolve_registry(id_or_name)
    try:
        items = client.get(f"{REGISTRIES_PATH}/{rid}/acls")
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": a["id"],
            "username": a.get("username") or "-",
            "repo": a.get("repo_pattern", "-"),
            "actions": ",".join(a.get("actions", [])),
        }
        for a in items
    ]
    render_list(
        rows,
        title=f"ACL ({len(rows)})",
        columns=[
            ("id", "ID"),
            ("username", tr("User")),
            ("repo", "Repo"),
            ("actions", "Actions"),
        ],
    )


@acl_app.command(name="remove", help=tr("Delete an ACL rule."))
def acl_remove(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    acl_id: str = typer.Argument(..., help=tr("UUID of the ACL rule")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(tr("Delete ACL {id}?").format(id=acl_id)):
        raise typer.Abort()
    try:
        client.delete(f"{REGISTRIES_PATH}/{rid}/acls/{acl_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("ACL deleted."))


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
        return "-"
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
        return "-"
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
        tr("Registry indexing in progress: the list may be incomplete, "
           "run the command again in a few seconds."),
        err=True,
    )


@app.command(help=tr("List the image repositories of the registry (Distribution v2 paging)."))
def repos(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    limit: int = typer.Option(100, "--limit", help=tr("Page size (default 100)")),
    all_pages: bool = typer.Option(False, "--all", help=tr("Loop over all the pages")),
) -> None:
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
            rows.append({"name": it, "tags": "-", "size": "-", "pushed": "-"})
        else:
            # `tags_count` est le nom renvoyé par l'API ; `tag_count` reste lu
            # pour les versions antérieures.
            count = it.get("tags_count", it.get("tag_count"))
            rows.append({
                "name": it.get("name", "-"),
                "tags": "-" if count is None else str(count),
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
        columns=[("name", "Repo"), ("tags", "Tags"), ("size", tr("Size")),
                 ("pushed", tr("Last push"))],
    )


@app.command(help=tr("List the tags of an image repository."))
def tags(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    repo: str = typer.Argument(..., help=tr("Repository name (e.g. myapp/api)")),
) -> None:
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
            rows.append({"tag": t, "digest": "-", "pushed": "-", "size": "-"})
        else:
            rows.append({
                "tag": t.get("name", "-"),
                "digest": (t.get("digest") or "-")[:19],
                "pushed": _short_dt(t.get("pushed_at")),
                "size": t.get("size_human") or _human_size(t.get("size")),
            })
    render_list(
        rows,
        title=tr("Tags of {repo} ({count})").format(repo=repo, count=len(rows)),
        columns=[
            ("tag", "Tag"),
            ("digest", "Digest"),
            ("pushed", tr("Pushed on")),
            ("size", tr("Size")),
        ],
    )


@tag_app.command(name="delete", help=tr(
    "Delete a tag (the blob is reclaimed at the next GC).\n\n"
    "The image the tag points to is deleted: the other tags pointing to the "
    "same image disappear too."
))
def tag_delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    repo: str = typer.Argument(..., help=tr("Repository name")),
    tag: str = typer.Argument(..., help=tr("Tag to delete")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(id_or_name)
    if not yes and not typer.confirm(tr("Delete tag {repo}:{tag}?").format(repo=repo, tag=tag)):
        raise typer.Abort()
    # Avertissement seulement : l'index des tags est rafraîchi toutes les
    # 5 min, il peut dater. Le digest supprimé est lu par l'API AUPRÈS DU
    # REGISTRE : jamais celui de l'index, qui
    # pouvait désigner l'image d'un AUTRE tag.
    index = _index_des_tags(rid, repo)
    digest_index = index.get(tag)
    autres = sorted(n for n, d in index.items() if d and d == digest_index and n != tag)
    if autres and not yes and not typer.confirm(
        tr("According to the index (up to 5 min behind), the tags {tags} point "
           "to the same image and will be deleted too. Continue?").format(tags=", ".join(autres))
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
    rprint("[green]✓[/green] " + tr("Tag deleted")
           + (f" (image {digest[:19]}…)" if digest else "")
           + ". " + tr("The blob will be reclaimed at the next GC."))
    if digest and digest_index and digest != digest_index:
        _err.print("[yellow]" + tr("The tag index was behind: the deletion applied to "
                                   "the current image of the tag, not the one in the index.")
                   + "[/yellow]")


def _index_des_tags(rid: str, repo: str) -> dict[str, str | None]:
    """{tag: digest} d'après l'index de l'API ; vide s'il est illisible (il
    ne sert qu'à prévenir)."""
    try:
        data = client.get(f"{REGISTRIES_PATH}/{rid}/repositories/{repo}/tags")
    except client.APIError:
        return {}
    items = data if isinstance(data, list) else (data or {}).get("tags", [])
    return {t.get("name"): t.get("digest") for t in items if isinstance(t, dict) and t.get("name")}
