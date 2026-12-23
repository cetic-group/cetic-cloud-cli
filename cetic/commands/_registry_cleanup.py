"""`cetic registry cleanup` — nettoyage planifié des images CCR
(cetic-cloud-platform#1984).

Une planification (4 au plus par registry) désigne des images par motifs de
dépôt × motifs de tag et un critère (`all`, `older_than_days`,
`keep_last_n`). Ses passages et ses condamnations sont ceux de la rétention :
`…/retention/runs` et `…/retention/deletions` (corbeille, délai de grâce de
la registry), filtrés par `origine`.

Toute la validation (motifs, cron, garde-fou des motifs universels, limite de
4, cohérence `critere`/`valeur`, simulation exigée avant `run`) est faite par
l'API : la CLI n'en duplique aucune et affiche ses messages d'erreur TELS
QUELS (jamais de reformulation qui pourrait affirmer autre chose que l'API).

Il n'existe pas de `GET` d'une planification seule : `get` et la résolution
par nom lisent la liste.
"""

from __future__ import annotations

from typing import Any, NoReturn

import typer
from rich import print as rprint

from cetic import client, config
from cetic._resolve import resolve_id
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

REGISTRIES_PATH = "/v1/registries"
ORIGINES = ("retention", "nettoyage", "tout")

cleanup_app = typer.Typer(
    help=tr("Scheduled image cleanup (schedules, runs, trash)")
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bail(e: client.APIError) -> NoReturn:
    """Message de l'API affiché tel quel, code HTTP en tête."""
    rprint("[red]" + tr("Error {status}: {detail}").format(
        status=e.status_code, detail=e.detail or tr("response without detail")) + "[/red]")
    raise typer.Exit(1)


def _fail(message: str) -> NoReturn:
    rprint("[red]" + tr("Error: {message}").format(message=message) + "[/red]")
    raise typer.Exit(1)


def _machine() -> bool:
    return config.get_output() in ("json", "yaml")


def _resolve_registry(id_or_name: str) -> str:
    return resolve_id(REGISTRIES_PATH, id_or_name)


def _schedules_path(rid: str) -> str:
    return f"{REGISTRIES_PATH}/{rid}/cleanup/schedules"


def _list_schedules(rid: str) -> list[dict[str, Any]]:
    try:
        return client.get(_schedules_path(rid))
    except client.APIError as e:
        _bail(e)


def _find_schedule(rid: str, ref: str) -> dict[str, Any]:
    """Planification désignée par son UUID ou son nom (lecture de la liste,
    4 planifications au plus). L'id est cherché d'abord, puis le nom : l'API
    accepte un NOM au format UUID, qui ne doit pas devenir introuvable."""
    items = _list_schedules(rid)
    matches = [s for s in items if str(s.get("id")) == ref] or \
        [s for s in items if str(s.get("name")) == ref]
    if not matches:
        _fail(tr("No cleanup schedule \"{ref}\" on this registry.").format(ref=ref))
    return matches[0]


def _resolve_schedule(rid: str, ref: str) -> str:
    return _find_schedule(rid, ref)["id"]


def _critere_label(s: dict[str, Any]) -> str:
    critere, valeur = s.get("critere"), s.get("valeur")
    if critere == "all":
        return tr("everything that matches")
    if critere == "older_than_days":
        return tr("older than {days} d").format(days=valeur)
    if critere == "keep_last_n":
        return tr("keep the {count} most recent").format(count=valeur)
    return str(critere)


def _dt(value: Any) -> str:
    from cetic.commands.registry import _short_dt

    return _short_dt(value)


def _size(value: Any) -> str:
    from cetic.commands.registry import _human_size

    return _human_size(value)


def _print_schedule(s: dict[str, Any], *, title: str) -> None:
    if _machine():
        render_one(s, title=title)
        return
    render_one(
        {
            "id": s.get("id"),
            "slot": s.get("slot"),
            "name": s.get("name"),
            "repo_patterns": s.get("repo_patterns") or [],
            "tag_patterns": s.get("tag_patterns") or [],
            "critere": _critere_label(s),
            "cron": s.get("cron") or tr("none (on demand only)"),
            "enabled": tr("yes") if s.get("enabled") else tr("no"),
            "last_dispatched_at": _dt(s.get("last_dispatched_at")),
            "created_at": _dt(s.get("created_at")),
            "updated_at": _dt(s.get("updated_at")),
        },
        title=title,
    )


def _check_origine(origine: str) -> None:
    if origine not in ORIGINES:
        _fail(tr("--origine must be one of {values}.").format(values=", ".join(ORIGINES)))


# ---------------------------------------------------------------------------
# Planifications
# ---------------------------------------------------------------------------


@cleanup_app.command(name="list",
                     help=tr("List the cleanup schedules of a registry (4 at most)."))
def cleanup_list(registry: str = typer.Argument(..., metavar="REGISTRY")) -> None:
    rid = _resolve_registry(registry)
    items = _list_schedules(rid)
    if _machine():
        render_list(items, title=tr("Schedules"), columns=[])
        return
    rows = [
        {
            "id": s.get("id"),
            "slot": s.get("slot"),
            "name": s.get("name"),
            "repos": ", ".join(s.get("repo_patterns") or []),
            "tags": ", ".join(s.get("tag_patterns") or []),
            "critere": _critere_label(s),
            "cron": s.get("cron") or tr("on demand"),
            "enabled": tr("yes") if s.get("enabled") else tr("no"),
            "last": _dt(s.get("last_dispatched_at")),
        }
        for s in items
    ]
    render_list(
        rows,
        title=tr("Cleanup schedules ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"), ("slot", tr("Slot")), ("name", tr("Name")), ("repos", tr("Repositories")),
            ("tags", "Tags"), ("critere", tr("Criterion")), ("cron", "Cron (UTC)"),
            ("enabled", tr("Enabled")), ("last", tr("Last dispatch")),
        ],
    )


@cleanup_app.command(name="get", help=tr("Details of a schedule."))
def cleanup_get(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    schedule: str = typer.Argument(..., metavar="ID|NAME", help=tr("Schedule")),
) -> None:
    rid = _resolve_registry(registry)
    s = _find_schedule(rid, schedule)
    _print_schedule(s, title=tr("Schedule {name}").format(name=s.get("name")))


@cleanup_app.command(name="create", help=tr(
    "Create a cleanup schedule.\n\n"
    "⚠️ A scheduled run (cron) condemns the targeted images WITHOUT a prior "
    "simulation: simulate the schedule before giving it a cron. Condemned "
    "images go to the trash (grace period of the registry) and can be restored "
    "until then."
))
def cleanup_create(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    name: str = typer.Option(..., "--name", "-n", help=tr("Name (unique in the registry)")),
    repos: list[str] = typer.Option(
        ..., "--repo", help=tr("Repository pattern, wildcards * ? (repeat, 10 at most)")
    ),
    tags: list[str] = typer.Option(
        ..., "--tag", help=tr("Tag pattern, wildcards * ? (repeat, 10 at most)")
    ),
    critere: str = typer.Option(
        ..., "--critere", help="all | older_than_days | keep_last_n"
    ),
    valeur: int | None = typer.Option(
        None, "--valeur",
        help=tr("Days (older_than_days) or number of images kept (keep_last_n); omitted for all"),
    ),
    cron: str | None = typer.Option(
        None, "--cron",
        help=tr("5-field cron in UTC; omitted: on-demand runs only"),
    ),
    enabled: bool = typer.Option(True, "--enabled/--disabled", help=tr("Initial state")),
) -> None:
    body: dict[str, Any] = {
        "name": name,
        "repo_patterns": list(repos),
        "tag_patterns": list(tags),
        "critere": critere,
        "enabled": enabled,
    }
    if valeur is not None:
        body["valeur"] = valeur
    if cron is not None:
        body["cron"] = cron
    rid = _resolve_registry(registry)
    try:
        s = client.post(_schedules_path(rid), json=body)
    except client.APIError as e:
        _bail(e)
    if not _machine():
        rprint("[green]✓[/green] " + tr("Schedule created: {name} (slot {slot})").format(
            name=f"[bold]{s.get('name')}[/bold]", slot=s.get("slot")))
    _print_schedule(s, title=tr("Schedule {name}").format(name=s.get("name")))


@cleanup_app.command(name="update", help=tr(
    "Update a schedule (only the given fields are sent).\n\n"
    "Changing `--critere` (other than `all`) without `--valeur` is refused by "
    "the API. After a change of patterns, criterion or value, `run` requires a "
    "new simulation."
))
def cleanup_update(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    schedule: str = typer.Argument(..., metavar="ID|NAME", help=tr("Schedule")),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    repos: list[str] | None = typer.Option(
        None, "--repo", help=tr("Repository pattern (repeat); REPLACES the list")
    ),
    tags: list[str] | None = typer.Option(
        None, "--tag", help=tr("Tag pattern (repeat); REPLACES the list")
    ),
    critere: str | None = typer.Option(
        None, "--critere", help="all | older_than_days | keep_last_n"
    ),
    valeur: int | None = typer.Option(None, "--valeur", help=tr("New value of the criterion")),
    cron: str | None = typer.Option(None, "--cron", help=tr("New cron (5 fields, UTC)")),
    no_cron: bool = typer.Option(
        False, "--no-cron", help=tr("Remove the cron: on-demand runs only")
    ),
    enabled: bool | None = typer.Option(None, "--enabled/--disabled", help=tr("Enable/disable")),
) -> None:
    if cron is not None and no_cron:
        _fail(tr("--cron and --no-cron are mutually exclusive."))
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if repos:
        body["repo_patterns"] = list(repos)
    if tags:
        body["tag_patterns"] = list(tags)
    if critere is not None:
        body["critere"] = critere
    if valeur is not None:
        body["valeur"] = valeur
    if no_cron:
        body["cron"] = None
    elif cron is not None:
        body["cron"] = cron
    if enabled is not None:
        body["enabled"] = enabled
    if not body:
        _fail(tr("No change requested."))
    rid = _resolve_registry(registry)
    sid = _resolve_schedule(rid, schedule)
    try:
        s = client.patch(f"{_schedules_path(rid)}/{sid}", json=body)
    except client.APIError as e:
        _bail(e)
    if not _machine():
        rprint("[green]✓[/green] " + tr("Schedule updated: {name}").format(
            name=f"[bold]{s.get('name')}[/bold]"))
    _print_schedule(s, title=tr("Schedule {name}").format(name=s.get("name")))


@cleanup_app.command(name="delete", help=tr(
    "Delete a schedule. Its runs and the trash are kept: the images pending "
    "in the trash will still be deleted when the grace period ends (restore "
    "them before), and the exclusions of the images restored by this schedule "
    "no longer apply."
))
def cleanup_delete(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    schedule: str = typer.Argument(..., metavar="ID|NAME", help=tr("Schedule")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(registry)
    sid = _resolve_schedule(rid, schedule)
    if not yes and not typer.confirm(tr("Delete schedule {name}?").format(name=schedule)):
        raise typer.Abort()
    try:
        client.delete(f"{_schedules_path(rid)}/{sid}")
    except client.APIError as e:
        _bail(e)
    if not _machine():
        rprint("[green]✓[/green] " + tr("Schedule deleted (history and trash kept)."))
        rprint("[yellow]![/yellow] " + tr(
            "The images still pending in the trash will be deleted when the grace "
            "period ends: restore them before ({command}).").format(
                command=f"`cetic registry cleanup trash {registry} --en-attente`"))


def _dispatch(registry: str, schedule: str, action: str) -> None:
    rid = _resolve_registry(registry)
    sid = _resolve_schedule(rid, schedule)
    try:
        out = client.post(f"{_schedules_path(rid)}/{sid}/{action}")
    except client.APIError as e:
        _bail(e)
    if _machine():
        render_one(out or {}, title=action)
        return
    message = (tr("Simulation requested (status {status}, task {task}).") if action == "simulate"
               else tr("Run requested (status {status}, task {task})."))
    rprint("[green]✓[/green] " + message.format(status=out.get("status"), task=out.get("task_id")))
    rprint("  " + tr("Result:") + f" [bold]cetic registry cleanup runs {registry} "
           f"--schedule {schedule}[/bold]")


@cleanup_app.command(
    name="simulate",
    help=tr("Simulate the schedule: count the targeted images, condemn nothing."))
def cleanup_simulate(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    schedule: str = typer.Argument(..., metavar="ID|NAME", help=tr("Schedule")),
) -> None:
    _dispatch(registry, schedule, "simulate")


@cleanup_app.command(name="run", help=tr(
    "Run now: the targeted images go to the trash.\n\n"
    "The API requires a successful simulation of this schedule on its current "
    "rules (patterns, criterion, retention rules of the registry) and an "
    "enabled schedule (409 otherwise)."
))
def cleanup_run(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    schedule: str = typer.Argument(..., metavar="ID|NAME", help=tr("Schedule")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
        tr("Run schedule {name}? The targeted images will go to the trash.").format(name=schedule)
    ):
        raise typer.Abort()
    _dispatch(registry, schedule, "run")


# ---------------------------------------------------------------------------
# Passages et corbeille (`…/retention/runs`, `…/retention/deletions`)
# ---------------------------------------------------------------------------


@cleanup_app.command(name="runs", help=tr(
    "Runs (simulations, executions), most recent first.\n\n"
    "`--origine` is always sent: without it, the API only returns the runs of "
    "the retention rules (`retention`)."
))
def cleanup_runs(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    schedule: str | None = typer.Option(
        None, "--schedule", "-s", metavar="ID|NAME",
        help=tr("Runs of a single schedule (ignores --origine)"),
    ),
    origine: str = typer.Option(
        "nettoyage", "--origine",
        help=tr("nettoyage (default here) | retention | tout"),
    ),
    mode: str | None = typer.Option(None, "--mode", help="simulation | application"),
    statut: str | None = typer.Option(None, "--statut", help=tr("Filter on the status")),
    limit: int = typer.Option(50, "--limit", help=tr("200 at most")),
    offset: int = typer.Option(0, "--offset"),
) -> None:
    _check_origine(origine)
    rid = _resolve_registry(registry)
    params: dict[str, Any] = {"limit": limit, "offset": offset}
    if schedule is not None:
        params["schedule_id"] = _resolve_schedule(rid, schedule)
    else:
        params["origine"] = origine
    if mode is not None:
        params["mode"] = mode
    if statut is not None:
        params["statut"] = statut
    try:
        items = client.get(f"{REGISTRIES_PATH}/{rid}/retention/runs", params=params)
    except client.APIError as e:
        _bail(e)
    if _machine():
        render_list(items, title=tr("Runs"), columns=[])
        return
    rows = [
        {
            "id": r.get("id"),
            "started": _dt(r.get("started_at")),
            "source": r.get("schedule_name") or r.get("origine"),
            "mode": r.get("mode"),
            "statut": r.get("statut"),
            "par": r.get("declenche_par"),
            "evalues": r.get("tags_evalues"),
            "selectionnes": r.get("tags_selectionnes"),
            "octets": _size(r.get("octets_liberables")),
            "erreur": r.get("message_erreur"),
        }
        for r in items
    ]
    render_list(
        rows,
        title=tr("Runs ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"), ("started", tr("Start")), ("source", tr("Schedule / origin")),
            ("mode", "Mode"), ("statut", tr("Status")), ("par", tr("Triggered by")),
            ("evalues", tr("Tags evaluated")), ("selectionnes", tr("Tags targeted")),
            ("octets", tr("Reclaimable")), ("erreur", tr("Error")),
        ],
    )


def _etat_condamnation(d: dict[str, Any]) -> str:
    if d.get("purged_at"):
        return tr("deleted on {date}").format(date=_dt(d["purged_at"]))
    if d.get("cancelled_at"):
        if d.get("exclusion_active"):
            return tr("restored (exclusion active)")
        if d.get("exclusion_levee_at"):
            return tr("restored (exclusion lifted)")
        return tr("restored")
    return tr("pending (deletion after {date})").format(date=_dt(d.get("purge_after")))


@cleanup_app.command(name="trash", help=tr(
    "Trash: condemned images, most recent first.\n\n"
    "`--origine` is always sent: without it, the API only returns the "
    "condemnations of the retention rules (`retention`)."
))
def cleanup_trash(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    origine: str = typer.Option(
        "nettoyage", "--origine",
        help=tr("nettoyage (default here) | retention | tout"),
    ),
    en_attente: bool = typer.Option(
        False, "--en-attente", help=tr("Only the images neither deleted nor restored")
    ),
    limit: int = typer.Option(100, "--limit", help=tr("500 at most")),
    offset: int = typer.Option(0, "--offset"),
) -> None:
    _check_origine(origine)
    rid = _resolve_registry(registry)
    params: dict[str, Any] = {"origine": origine, "limit": limit, "offset": offset}
    if en_attente:
        params["en_attente"] = "true"
    try:
        items = client.get(f"{REGISTRIES_PATH}/{rid}/retention/deletions", params=params)
    except client.APIError as e:
        _bail(e)
    if _machine():
        render_list(items, title=tr("Trash"), columns=[])
        return
    rows = [
        {
            "id": d.get("id"),
            "image": f"{d.get('repo')}:{d.get('tag')}",
            "digest": (d.get("manifest_digest") or "-")[:19],
            "taille": _size(d.get("taille")),
            "source": d.get("schedule_name") or d.get("origine"),
            "raison": d.get("raison"),
            "etat": _etat_condamnation(d),
        }
        for d in items
    ]
    render_list(
        rows,
        title=tr("Trash ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"), ("image", "Image"), ("digest", "Digest"), ("taille", tr("Size")),
            ("source", tr("Schedule / origin")), ("raison", tr("Reason")), ("etat", tr("State")),
        ],
    )


@cleanup_app.command(name="restore",
                     help=tr("Restore an image from the trash as long as it is not deleted."))
def cleanup_restore(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    deletion_id: str = typer.Argument(..., metavar="DELETION_ID", help=tr("Trash entry")),
) -> None:
    rid = _resolve_registry(registry)
    try:
        out = client.post(
            f"{REGISTRIES_PATH}/{rid}/retention/deletions/{deletion_id}/cancel"
        )
    except client.APIError as e:
        _bail(e)
    if _machine():
        render_one(out or {}, title=tr("Restore"))
        return
    rprint("[green]✓[/green] " + tr("Image restored ({date}).").format(
        date=_dt((out or {}).get("cancelled_at"))))


@cleanup_app.command(name="lift-exclusion", help=tr(
    "Lift the exclusion of a restored image (it can be condemned again).\n\n"
    "The mechanism that condemned it (its schedule, or the retention rules) "
    "may condemn it again at its next run, into the trash with the grace period."
))
def cleanup_lift_exclusion(
    registry: str = typer.Argument(..., metavar="REGISTRY"),
    deletion_id: str = typer.Argument(
        ..., metavar="DELETION_ID", help=tr("Restored trash entry")
    ),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_registry(registry)
    if not yes and not typer.confirm(
        tr("Lift the exclusion? The image may be condemned again at the next run.")
    ):
        raise typer.Abort()
    try:
        out = client.delete(
            f"{REGISTRIES_PATH}/{rid}/retention/deletions/{deletion_id}/exclusion"
        )
    except client.APIError as e:
        _bail(e)
    if _machine():
        render_one(out or {}, title="Exclusion")
        return
    out = out or {}
    rprint("[green]✓[/green] " + tr("Exclusion lifted for {image} ({state}).").format(
        image=f"{out.get('repo')}:{out.get('tag')}",
        state=f"exclusion_active={str(out.get('exclusion_active')).lower()}"))
