"""cetic schedule — Planificateur marche/arrêt des ressources CETIC Cloud.

Programme l'arrêt et le redémarrage automatiques de vos ressources selon des
fenêtres hebdomadaires (par exemple : éteindre la nuit et le week-end). Une
ressource planifiée est **arrêtée**, jamais détruite : le stockage est conservé
et la ressource redémarre à l'identique en dehors des fenêtres.

Cibles supportées (une seule par planning, exclusives) :
    --vm ID|NOM               une machine virtuelle
    --container ID|NOM        un container
    --scale-set ID|NOM        un container scale set (tous ses membres)
    --vm-scale-set ID|NOM     un VM scale set (tous ses membres)
    --ccks-node-pool CLUSTER POOL   un pool de nœuds Kubernetes managé
    --db-instance ID          une instance de base de données managée

Fenêtres OFF (option `--off`, répétable) — syntaxe `JOUR:HEURE-JOUR:HEURE` :
    --off "fri:20-mon:08"     éteint du vendredi 20h au lundi 08h (week-end)
    --off "mon:22-tue:07"     éteint chaque nuit 22h → 07h (répéter par jour)

    - JOUR  : mon|tue|wed|thu|fri|sat|sun  (ou 0=lundi … 6=dimanche)
    - HEURE : entier 0..24, aligné à l'heure pleine (pas de minutes)
    - L'intervalle [début → fin) peut enjamber le dimanche→lundi (wrap-around) :
      la ressource est ÉTEINTE pendant la fenêtre, ALLUMÉE en dehors.

Période de validité (facultative, dates incluses, fuseau du planning) :
    --starts-on 2026-10-20    commence ce jour-là (avant : ressource allumée)
    --ends-on 2027-02-19      s'arrête après ce jour (ressource rallumée,
                              planning terminé)
    --for 4m | --for 6w       durée en mois (m) ou semaines (w) à partir de
                              --starts-on (à défaut : date de début déjà
                              enregistrée, sinon aujourd'hui dans le fuseau
                              du planning)

    Exemple : tous les lundis 8h-20h pendant 4 mois
        cetic schedule create lundis --vm web-01 --off "mon:08-mon:20" --for 4m

Sous-commandes :
    cetic schedule list
    cetic schedule get ID|NOM
    cetic schedule create NOM --vm <id> --off "fri:20-mon:08" [--timezone Europe/Paris]
    cetic schedule update ID|NOM [--name ...] [--off ...] [--timezone ...]
                              [--starts-on ...] [--ends-on ...] [--for ...]
                              [--no-start] [--no-end]
    cetic schedule delete ID|NOM [--yes]
    cetic schedule enable ID|NOM
    cetic schedule disable ID|NOM

Un arrêt de moins d'une heure ou plus de 2 cycles marche/arrêt par jour est
refusé (aucun gain : l'économie est facturée à l'heure).
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import typer
from rich import print as rprint

from cetic import client, config
from cetic._resolve import looks_like_uuid, resolve_id
from cetic.commands._render import render_list, render_one
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr

SCHEDULE_PATH = "/v1/schedules"

app = typer.Typer(help=tr("Start/stop scheduler for CETIC Cloud resources"))


# ---------------------------------------------------------------------------
# Jours / fenêtres
# ---------------------------------------------------------------------------

# 0 = lundi … 6 = dimanche (aligné sur le contrat API).
_DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_DAY_TO_INT = {name: i for i, name in enumerate(_DAY_NAMES)}
_INT_TO_DAY = {i: name for i, name in enumerate(_DAY_NAMES)}

# JOUR:HEURE-JOUR:HEURE  (JOUR = nom ou 0..6, HEURE = 0..24)
_OFF_RE = re.compile(
    r"^\s*(?P<sd>[a-zA-Z]+|\d)\s*:\s*(?P<sh>\d{1,2})\s*-\s*"
    r"(?P<ed>[a-zA-Z]+|\d)\s*:\s*(?P<eh>\d{1,2})\s*$"
)


def _parse_day(token: str) -> int:
    """Convertit un jour (`mon`..`sun` ou `0`..`6`) en entier 0=lundi..6=dimanche."""
    tok = token.strip().lower()
    if tok in _DAY_TO_INT:
        return _DAY_TO_INT[tok]
    if tok.isdigit():
        val = int(tok)
        if 0 <= val <= 6:
            return val
    raise typer.BadParameter(tr(
        "Invalid day: {token}. Expected mon|tue|wed|thu|fri|sat|sun or 0..6 "
        "(0=Monday)."
    ).format(token=repr(token)))


def _parse_hour(token: str) -> int:
    if not token.isdigit():
        raise typer.BadParameter(
            tr("Invalid hour: {token}. Expected an integer 0..24.").format(token=repr(token)))
    val = int(token)
    if not 0 <= val <= 24:
        raise typer.BadParameter(
            tr("Hour out of range: {value}. Expected 0..24 (whole hour).").format(value=val))
    return val


def _parse_off_window(spec: str) -> dict[str, int]:
    """Parse une fenêtre OFF `JOUR:HEURE-JOUR:HEURE` en dict du contrat.

    Renvoie `{start_day, start_hour, end_day, end_hour}`.
    """
    m = _OFF_RE.match(spec)
    if not m:
        raise typer.BadParameter(tr(
            "Invalid window: {spec}. Expected format 'DAY:HOUR-DAY:HOUR' "
            "(e.g. 'fri:20-mon:08')."
        ).format(spec=repr(spec)))
    return {
        "start_day": _parse_day(m.group("sd")),
        "start_hour": _parse_hour(m.group("sh")),
        "end_day": _parse_day(m.group("ed")),
        "end_hour": _parse_hour(m.group("eh")),
    }


def _parse_off_windows(specs: list[str]) -> list[dict[str, int]]:
    return [_parse_off_window(s) for s in specs]


def _fmt_window(w: dict[str, Any]) -> str:
    """Rend une fenêtre du contrat en forme lisible `fri:20→mon:08`."""
    sd = _INT_TO_DAY.get(int(w.get("start_day", 0)), str(w.get("start_day")))
    ed = _INT_TO_DAY.get(int(w.get("end_day", 0)), str(w.get("end_day")))
    return f"{sd}:{int(w.get('start_hour', 0)):02d}→{ed}:{int(w.get('end_hour', 0)):02d}"


def _fmt_windows(windows: list[dict[str, Any]] | None) -> str:
    if not windows:
        return "-"
    return ", ".join(_fmt_window(w) for w in windows)


# ---------------------------------------------------------------------------
# Cible polymorphe
# ---------------------------------------------------------------------------


def _resolve_pool(cluster: str, pool: str) -> str:
    """Résout un node pool CCKS en UUID (par UUID direct ou par nom dans le cluster)."""
    if looks_like_uuid(pool):
        return pool
    cluster_id = resolve_id("/v1/k8s/clusters", cluster)
    try:
        pools = client.get(f"/v1/k8s/clusters/{cluster_id}/node-pools")
    except client.APIError as e:
        raise _bail(e) from e
    matches = [p for p in pools if p.get("name") == pool]
    if not matches:
        rprint("[red]" + tr("No node pool named '{pool}' in cluster {cluster}.").format(
            pool=pool, cluster=cluster) + "[/red]")
        raise typer.Exit(1)
    if len(matches) > 1:
        rprint("[red]" + tr("Several node pools named '{pool}' ({count}). Use the UUID.").format(
            pool=pool, count=len(matches)) + "[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]


def _resolve_target(
    *,
    vm: str | None,
    container: str | None,
    scale_set: str | None,
    vm_scale_set: str | None,
    ccks_node_pool: tuple[str | None, str | None] | None,
    db_instance: str | None,
) -> tuple[str, str]:
    """Mappe les flags de cible exclusifs vers `(resource_type, resource_id)`.

    Exactement une cible doit être fournie.
    """
    cluster, pool = ccks_node_pool or (None, None)
    candidates: list[tuple[str, str]] = []
    if vm is not None:
        candidates.append(("vm", resolve_id("/v1/vm-instances", vm)))
    if container is not None:
        candidates.append(("container", resolve_id("/v1/containers", container)))
    if scale_set is not None:
        candidates.append(
            ("container_scale_set", resolve_id("/v1/container-scale-sets", scale_set))
        )
    if vm_scale_set is not None:
        candidates.append(
            ("vm_scale_set", resolve_id("/v1/vm-scale-sets", vm_scale_set))
        )
    if pool is not None:
        candidates.append(("ccks_node_pool", _resolve_pool(cluster, pool)))
    if db_instance is not None:
        # Les DBaaS sont adressées par UUID (chemin API scindé par moteur).
        candidates.append(("db_instance", db_instance))

    if not candidates:
        rprint("[red]" + tr(
            "No target: give exactly one of --vm / --container / "
            "--scale-set / --vm-scale-set / --ccks-node-pool / --db-instance.") + "[/red]")
        raise typer.Exit(1)
    if len(candidates) > 1:
        rprint("[red]" + tr(
            "Several targets: a single resource per schedule "
            "(mutually exclusive flags).") + "[/red]")
        raise typer.Exit(1)
    return candidates[0]


# ---------------------------------------------------------------------------
# Période de validité
# ---------------------------------------------------------------------------

_FOR_RE = re.compile(r"^\s*(?P<n>\d{1,3})\s*(?P<u>[wm])\s*$", re.IGNORECASE)


def _parse_date(value: str, flag: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise typer.BadParameter(tr("{flag} expects a YYYY-MM-DD date (got: {value}).").format(
            flag=flag, value=repr(value))) from exc


def _period_end(start: date, count: int, unit: str) -> date:
    """Dernier jour inclus d'une durée de `count` semaines (`w`) ou mois (`m`).

    « 4 mois à partir du 20/10 » → 19/02. Un jour absent du mois d'arrivée est
    ramené au dernier jour de ce mois (même calcul que la console)."""
    if unit == "w":
        return start + timedelta(days=count * 7 - 1)
    month_index = start.month - 1 + count
    year, month = start.year + month_index // 12, month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day) - timedelta(days=1)


def _parse_for(value: str, start: date) -> date:
    m = _FOR_RE.match(value)
    if not m or int(m["n"]) < 1:
        raise typer.BadParameter(tr(
            "--for expects a number followed by w (weeks) or m (months), e.g. 4m (got: {value})."
        ).format(value=repr(value)))
    return _period_end(start, int(m["n"]), m["u"].lower())


# Fuseau appliqué par la plateforme quand aucun n'est précisé.
_DEFAULT_TZ = "Europe/Paris"


def _today_in(tz_name: str | None) -> date:
    """Date du jour dans le fuseau du planning : la plateforme y lit les bornes."""
    try:
        return datetime.now(ZoneInfo(tz_name or _DEFAULT_TZ)).date()
    except (ZoneInfoNotFoundError, ValueError):
        return date.today()


def _check_period_options(
    *, starts_on: str | None, ends_on: str | None, for_: str | None,
    no_start: bool = False, no_end: bool = False,
) -> None:
    """Contrôles locaux, avant tout appel réseau."""
    if for_ and ends_on:
        raise typer.BadParameter(tr("--for and --ends-on are mutually exclusive."))
    if no_start and starts_on:
        raise typer.BadParameter(tr("--no-start and --starts-on are mutually exclusive."))
    if no_end and (ends_on or for_):
        raise typer.BadParameter(tr("--no-end excludes --ends-on and --for."))
    if starts_on:
        _parse_date(starts_on, "--starts-on")
    if ends_on:
        _parse_date(ends_on, "--ends-on")
    if for_:
        _parse_for(for_, date(2000, 1, 1))


def _period_body(
    *,
    starts_on: str | None,
    ends_on: str | None,
    for_: str | None,
    no_start: bool = False,
    no_end: bool = False,
    for_base: date | None = None,
) -> dict[str, Any]:
    """Champs `starts_on` / `ends_on` à envoyer (`None` = retirer la borne).

    `--for` part de `--starts-on`, à défaut de `for_base` (date de début déjà
    enregistrée, ou aujourd'hui dans le fuseau du planning)."""
    _check_period_options(
        starts_on=starts_on, ends_on=ends_on, for_=for_, no_start=no_start, no_end=no_end,
    )
    body: dict[str, Any] = {}
    start = _parse_date(starts_on, "--starts-on") if starts_on else None
    end = _parse_date(ends_on, "--ends-on") if ends_on else None
    if for_:
        base = start or for_base
        if base is None:
            raise typer.BadParameter(tr("--for: unknown start date."))
        end = _parse_for(for_, base)
    if start and end and end < start:
        raise typer.BadParameter(tr("The end date must follow the start date."))
    if start:
        body["starts_on"] = start.isoformat()
    if end:
        body["ends_on"] = end.isoformat()
    if no_start:
        body["starts_on"] = None
    if no_end:
        body["ends_on"] = None
    return body


def _period_ignored(sent: dict[str, Any], s: Any) -> bool:
    """Vrai si la plateforme n'a pas pris en compte la période envoyée.

    Une plateforme qui ne connaît pas encore la période ignore ces champs en
    silence : sans cette vérification, le planning s'appliquerait sans limite."""
    if not isinstance(s, dict):
        return False
    return any(key not in s or s.get(key) != value for key, value in sent.items())


_PERIOD_UNSUPPORTED = tr(
    "the platform did not record the validity period "
    "(feature not yet available on this platform)."
)


def _machine_output() -> bool:
    """`-o json|yaml` : valeurs d'avant #2540, figées et jamais traduites (scripts)."""
    return config.get_output() in ("json", "yaml")


def _fmt_period(s: dict[str, Any]) -> str:
    start, end = s.get("starts_on"), s.get("ends_on")
    machine = _machine_output()
    if s.get("ended_at"):
        if end:
            return ("terminé ({end})" if machine else tr("ended ({end})")).format(end=end)  # i18n: keep
        return "terminé" if machine else tr("ended")  # i18n: keep
    if start and end:
        return f"{start} → {end}"
    if start:
        return ("à partir du {start}" if machine else tr("from {start}")).format(  # i18n: keep
                start=start)
    if end:
        return ("jusqu'au {end}" if machine else tr("until {end}")).format(end=end)
    return "-"


# ---------------------------------------------------------------------------
# Erreurs API
# ---------------------------------------------------------------------------


def _detail_message(detail: Any) -> str:
    """Extrait le message métier d'un `detail` API (dict {code,message} ou str)."""
    if isinstance(detail, dict):
        return detail.get("message") or detail.get("code") or str(detail)
    return str(detail)


def _format_api_error(e: client.APIError) -> str:
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient permissions (action schedules:*).")
    if e.status_code == 404:
        return tr("Schedule or target resource not found.")
    if e.status_code == 422:
        # Message métier anti-flapping renvoyé tel quel (identique API/CLI/TF).
        return _detail_message(e.detail)
    if e.status_code == 429:
        msg = _detail_message(e.detail)
        return msg or tr("Schedule quota reached. Delete a schedule or raise the quota.")
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return _detail_message(e.detail) or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {message}").format(message=_format_api_error(e)) + "[/red]")
    return typer.Exit(1)


def _resolve_schedule(id_or_name: str) -> str:
    return resolve_id(SCHEDULE_PATH, id_or_name)


def _fee(cents: Any) -> str:
    if cents is None:
        return "-"
    try:
        amount = f"{int(cents) / 100:.2f}"
    except (TypeError, ValueError):
        return "-"
    return ("{amount} €/mois" if _machine_output() else tr("{amount} €/month")).format(
        amount=amount)


def _state(value: Any) -> str:
    if value == "off":
        return "OFF"
    if value == "on":
        return "ON"
    return "-"


# ---------------------------------------------------------------------------
# Commandes
# ---------------------------------------------------------------------------


@app.command(
    name="list",
    help=tr("List the schedules of the current organization (ON/OFF state and estimated cost)."),
)
def list_schedules() -> None:
    try:
        items = client.get(SCHEDULE_PATH)
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": s["id"],
            "name": s.get("name"),
            "type": s.get("resource_type"),
            "target": s.get("resource_id"),
            "state": _state(s.get("current_state")),
            "enabled": _enabled_label(s.get("enabled", True)),
            "windows": _fmt_windows(s.get("windows")),
            "period": _fmt_period(s),
            "starts_on": s.get("starts_on"),
            "ends_on": s.get("ends_on"),
            "ended_at": s.get("ended_at"),
            "fee": _fee(s.get("estimated_monthly_fee_cents")),
        }
        for s in items
    ]
    render_list(
        rows,
        title=tr("Schedules ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("type", tr("Type")),
            ("target", tr("Target")),
            ("state", tr("State")),
            ("enabled", tr("Enabled")),
            ("windows", tr("OFF windows")),
            ("period", tr("Period")),
            ("fee", tr("Estimated cost")),
        ],
    )


def _enabled_label(enabled: Any) -> str:
    # `-o json` garde « oui »/« non » : des scripts peuvent les comparer.
    if _machine_output():
        return "oui" if enabled else "non"
    return tr("yes") if enabled else tr("no")


@app.command(help=tr("Details of a schedule (current ON/OFF state, windows, estimated cost)."))
def get(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    sid = _resolve_schedule(id_or_name)
    try:
        s = client.get(f"{SCHEDULE_PATH}/{sid}")
    except client.APIError as e:
        raise _bail(e) from e
    view = dict(s)
    view["current_state"] = _state(s.get("current_state"))
    view["windows"] = _fmt_windows(s.get("windows"))
    view["period"] = _fmt_period(s)
    view["estimated_monthly_fee"] = _fee(s.get("estimated_monthly_fee_cents"))
    render_one(view, title=tr("Schedule {name}").format(name=s.get("name", sid)))


_CREATE_HELP = tr(
    "Create a start/stop schedule for a resource.\n\n"
    "The target is set at creation (a single resource, exclusive flags). The "
    "windows describe the intervals when the resource is STOPPED; it is "
    "RUNNING outside them.\n\n"
    "Examples:\n\n"
    "    cetic schedule create night-vm --vm web-01 --off \"mon:22-tue:07\" "
    "--off \"tue:22-wed:07\"\n\n"
    "    cetic schedule create weekend --vm-scale-set fleet "
    "--off \"fri:20-mon:08\" --timezone Europe/Paris\n\n"
    "    cetic schedule create night-pool --ccks-node-pool prod gpu --off \"mon:20-tue:08\"\n\n"
    "    cetic schedule create mondays --vm web-01 --off \"mon:08-mon:20\" --for 4m"
)


@app.command(help=_CREATE_HELP)
def create(
    name: str = typer.Argument(..., help=tr("Schedule name (unique in the organization).")),
    vm: str | None = typer.Option(
        None, "--vm", help=tr("Target: virtual machine (ID or name).")),
    container: str | None = typer.Option(
        None, "--container", help=tr("Target: container (ID or name).")
    ),
    scale_set: str | None = typer.Option(
        None, "--scale-set", help=tr("Target: container scale set (ID or name).")
    ),
    vm_scale_set: str | None = typer.Option(
        None, "--vm-scale-set", help=tr("Target: VM scale set (ID or name).")
    ),
    # `None` (option absente) plutôt qu'un défaut `(None, None)` : typer 0.29
    # valide le défaut contre `tuple[str, str]` et refusait toute commande
    # sans `--ccks-node-pool` (« None is not a valid string »).
    ccks_node_pool: tuple[str, str] | None = typer.Option(
        None,
        "--ccks-node-pool",
        metavar="CLUSTER POOL",
        help=tr("Target: Kubernetes node pool (cluster then pool, ID or name)."),
    ),
    db_instance: str | None = typer.Option(
        None, "--db-instance", help=tr("Target: managed database instance (UUID).")
    ),
    off: list[str] = typer.Option(
        ...,
        "--off",
        help=tr("Weekly OFF window 'DAY:HOUR-DAY:HOUR' (repeatable, at least one). "
                "E.g. --off 'fri:20-mon:08'."),
    ),
    timezone: str | None = typer.Option(
        None,
        "--timezone",
        "--tz",
        help=tr("IANA time zone (e.g. Africa/Abidjan). Default: Europe/Paris."),
    ),
    disabled: bool = typer.Option(
        False, "--disabled", help=tr("Create the schedule disabled (no transition applied).")
    ),
    starts_on: str | None = typer.Option(
        None, "--starts-on", metavar="YYYY-MM-DD",
        help=tr("First day (included) the schedule applies. Before it: resource running."),
    ),
    ends_on: str | None = typer.Option(
        None, "--ends-on", metavar="YYYY-MM-DD",
        help=tr("Last day (included). Then the resource is restarted and the schedule ended."),
    ),
    for_: str | None = typer.Option(
        None, "--for", metavar="DURATION",
        help=tr("Duration from --starts-on (or today): 6w (weeks) or 4m (months)."),
    ),
) -> None:
    resource_type, resource_id = _resolve_target(
        vm=vm,
        container=container,
        scale_set=scale_set,
        vm_scale_set=vm_scale_set,
        ccks_node_pool=ccks_node_pool,
        db_instance=db_instance,
    )
    windows = _parse_off_windows(off)
    period = _period_body(
        starts_on=starts_on, ends_on=ends_on, for_=for_, for_base=_today_in(timezone),
    )

    body: dict[str, Any] = {
        "name": name,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "windows": windows,
        "enabled": not disabled,
    }
    if timezone is not None:
        body["timezone"] = timezone
    body.update(period)

    try:
        s = client.post(SCHEDULE_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if period and _period_ignored(period, s):
        # Un planning sans sa borne s'appliquerait indéfiniment : on le retire.
        try:
            client.delete(f"{SCHEDULE_PATH}/{s['id']}")
            rprint("[red]" + tr("Error: {reason} The schedule was not created.").format(
                reason=_PERIOD_UNSUPPORTED) + "[/red]")
        except client.APIError:
            rprint("[red]" + tr(
                "Error: {reason} Schedule {id} was created WITHOUT a period: "
                "delete it (`cetic schedule delete`).").format(
                    reason=_PERIOD_UNSUPPORTED, id=s["id"]) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr(
        "Schedule created: [bold]{name}[/bold] ([dim]{id}[/dim]), target {type} {target}"
    ).format(name=s.get("name", name), id=s["id"], type=resource_type, target=resource_id))
    if period:
        rprint("  " + tr("Period: {period}").format(period=_fmt_period(s)))


@app.command(help=tr(
    "Update a schedule (name, windows, time zone, period).\n\n"
    "To enable or disable a schedule, use `cetic schedule enable|disable`. The "
    "target of a schedule cannot be changed (create a new one). To restart an "
    "ended schedule: push back its end (--ends-on DATE, --no-end, or a new "
    "duration counted from today: --no-start --for 4m) then "
    "`cetic schedule enable`. On its own, --for starts from the stored start date."
))
def update(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name.")),
    off: list[str] = typer.Option(
        None,
        "--off",
        help=tr("Replace ALL the OFF windows (repeatable). "
                "Without this argument, windows are unchanged."),
    ),
    timezone: str | None = typer.Option(
        None, "--timezone", "--tz", help=tr("New IANA time zone.")
    ),
    starts_on: str | None = typer.Option(
        None, "--starts-on", metavar="YYYY-MM-DD", help=tr("New first day (included).")
    ),
    ends_on: str | None = typer.Option(
        None, "--ends-on", metavar="YYYY-MM-DD", help=tr("New last day (included).")
    ),
    for_: str | None = typer.Option(
        None, "--for", metavar="DURATION",
        help=tr("New end: duration from --starts-on (or today), e.g. 4m, 6w."),
    ),
    no_start: bool = typer.Option(False, "--no-start", help=tr("Remove the start date.")),
    no_end: bool = typer.Option(False, "--no-end", help=tr("Remove the end date.")),
) -> None:
    _check_period_options(
        starts_on=starts_on, ends_on=ends_on, for_=for_, no_start=no_start, no_end=no_end,
    )
    sid = _resolve_schedule(id_or_name)
    for_base: date | None = None
    if for_ and not starts_on:
        # Même règle que la console : la durée part de la date de début déjà
        # enregistrée, sinon d'aujourd'hui dans le fuseau du planning.
        try:
            current = client.get(f"{SCHEDULE_PATH}/{sid}")
        except client.APIError as e:
            raise _bail(e) from e
        stored = current.get("starts_on") if isinstance(current, dict) else None
        tz_name = timezone or (current.get("timezone") if isinstance(current, dict) else None)
        for_base = (
            _parse_date(stored, "starts_on") if stored and not no_start else _today_in(tz_name)
        )
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if off:
        body["windows"] = _parse_off_windows(off)
    if timezone is not None:
        body["timezone"] = timezone
    period = _period_body(
        starts_on=starts_on, ends_on=ends_on, for_=for_, no_start=no_start, no_end=no_end,
        for_base=for_base,
    )
    body.update(period)
    if not body:
        rprint("[yellow]" + tr(
            "Nothing to change (use --name, --off, --timezone or a period option)."
        ) + "[/yellow]")
        raise typer.Exit(0)
    try:
        s = client.patch(f"{SCHEDULE_PATH}/{sid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if period and _period_ignored(period, s):
        others = tr("The other changes were applied.") if len(body) > len(period) else ""
        rprint("[red]" + tr("Error: {reason} {others}").format(
            reason=_PERIOD_UNSUPPORTED, others=others) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Schedule [bold]{name}[/bold] updated.").format(
        name=s.get("name", sid)))
    if period and isinstance(s, dict):
        rprint("  " + tr("Period: {period}").format(period=_fmt_period(s)))


@app.command(help=tr("Delete a schedule (the target resource is restarted)."))
def delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    sid = _resolve_schedule(id_or_name)
    if not yes and not typer.confirm(
        tr("Delete schedule {name}? The target resource will be restarted.").format(
            name=id_or_name)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{SCHEDULE_PATH}/{sid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Schedule deleted."))


@app.command(help=tr("Enable a schedule (start/stop transitions resume)."))
def enable(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    sid = _resolve_schedule(id_or_name)
    try:
        s = client.post(f"{SCHEDULE_PATH}/{sid}/enable")
    except client.APIError as e:
        raise _bail(e) from e
    name = s.get("name", sid) if isinstance(s, dict) else sid
    rprint("[green]✓[/green] " + tr("Schedule [bold]{name}[/bold] enabled.").format(name=name))


@app.command(help=tr(
    "Disable a schedule (no transition applied; the resource state is frozen)."))
def disable(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    sid = _resolve_schedule(id_or_name)
    try:
        s = client.post(f"{SCHEDULE_PATH}/{sid}/disable")
    except client.APIError as e:
        raise _bail(e) from e
    name = s.get("name", sid) if isinstance(s, dict) else sid
    rprint("[green]✓[/green] " + tr("Schedule [bold]{name}[/bold] disabled.").format(name=name))
