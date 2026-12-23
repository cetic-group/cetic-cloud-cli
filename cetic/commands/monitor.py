"""cetic monitor : CCP Monitor, espaces, clés, ressources connectées, alertes et adresses surveillées.

Une **règle d'alerte** évalue une requête PromQL (signal `metrics`) ou LogQL
(signal `logs`) d'un espace Monitor et la compare à un seuil. Quand la
condition reste vraie pendant `--for`, l'alerte se déclenche et CCP notifie
les **groupes d'actions** de la règle (e-mail aux membres de l'organisation,
webhook signé, Slack, Teams). La règle est synchronisée de façon asynchrone :
une requête invalide donne `sync_status = error` et un `sync_error` lisible
(`cetic monitor alert rule get`).

Sous-commandes (`--workspace` accepte l'UUID ou le nom de l'espace) :
    cetic monitor workspace create|list|get|delete
    cetic monitor key create|list|rotate|revoke --workspace WS
    cetic monitor alert templates --workspace WS
    cetic monitor alert rule list|get|create|update|delete --workspace WS
    cetic monitor alert action-group list|get|create|update|delete --workspace WS
    cetic monitor alert action-group rotate-secret|test ID|NOM --workspace WS
    cetic monitor alert history --workspace WS [--rule ID|NOM] [--limit N] [--before ISO]
    cetic monitor probe list|get|create|update|delete --workspace WS
    cetic monitor source list|get|connect|disconnect --workspace WS
    cetic monitor source logs NOM --enable|--disable --workspace WS

Exemples :
    cetic monitor workspace create --name prod --region RNN
    cetic monitor key create -w prod --name api --signals metrics,logs
    cetic monitor alert action-group create -w prod --name astreinte \\
        --email ops@exemple.fr --slack https://hooks.slack.com/services/T…/B…/…
    cetic monitor alert rule create -w prod --name "CPU des VM" \\
        --from-template vm_cpu_high --threshold 0.8 --action-group astreinte
    cetic monitor alert rule create -w prod --name erreurs --signal logs \\
        --query 'sum(count_over_time({app="api"} |= "ERROR" [5m]))' \\
        --operator '>' --threshold 10 --for 0 --severity critical
    cetic monitor probe create -w prod --name site --target https://www.exemple.fr
    cetic monitor probe create -w prod --name base --kind tcp --target 10.0.1.12:5432 --vpc prod
    cetic monitor source connect -w prod web-1 vpn-paris registry-prod
    cetic monitor source logs web-1 -w prod --enable
"""

from __future__ import annotations

import math
import re
import sys
from typing import Any

import typer
from rich import print as rprint
from rich.console import Console
from rich.markup import escape

from cetic import client, config
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic._resolve import looks_like_uuid, resolve_id
from cetic.i18n import tr
from cetic.commands._render import render_list, render_one

_err = Console(stderr=True)

WORKSPACES_PATH = "/v1/monitor/workspaces"

app = typer.Typer(help=tr("CCP Monitor: workspaces, keys, connected resources, alerts and "
                          "monitored addresses"),
                  no_args_is_help=True)
alert_app = typer.Typer(
    help=tr("Alerts of a Monitor workspace: rules, action groups, history"),
    no_args_is_help=True,
)
rule_app = typer.Typer(help=tr("Alert rules (PromQL or LogQL compared with a threshold)"),
                       no_args_is_help=True)
ag_app = typer.Typer(
    help=tr("Action groups: who to notify (email, signed webhook, Slack, Teams)"),
    no_args_is_help=True,
)
app.add_typer(alert_app, name="alert")
alert_app.add_typer(rule_app, name="rule")
alert_app.add_typer(ag_app, name="action-group")
probe_app = typer.Typer(
    help=tr("Monitored addresses of a Monitor workspace, public or in a VPC"),
    no_args_is_help=True,
)
app.add_typer(probe_app, name="probe")
workspace_app = typer.Typer(help=tr("Monitor workspaces: where your metrics, logs and traces "
                                    "land"),
                            no_args_is_help=True)
app.add_typer(workspace_app, name="workspace")
key_app = typer.Typer(help=tr("Keys of a Monitor workspace, to send or read data"),
                      no_args_is_help=True)
app.add_typer(key_app, name="key")


# ---------------------------------------------------------------------------
# Constantes du contrat (#2227)
# ---------------------------------------------------------------------------

SIGNALS = ("metrics", "logs")
SEVERITIES = ("critical", "warning", "info")
OPERATORS = (">", ">=", "<", "<=", "==", "!=")
# Alias sans caractère spécial du shell (`>` redirige si on oublie les guillemets).
_OPERATOR_ALIASES = {"gt": ">", "ge": ">=", "gte": ">=", "lt": "<", "le": "<=",
                     "lte": "<=", "eq": "==", "ne": "!="}
_TEMPLATE_FIELDS = ("signal", "query", "operator", "threshold", "for_seconds", "severity")

_DURATION_RE = re.compile(r"^\s*(\d+)\s*([smh]?)\s*$", re.IGNORECASE)
_DURATION_UNITS = {"": 1, "s": 1, "m": 60, "h": 3600}

_WS_OPTION_HELP = tr("Monitor workspace (UUID or name)")
_YES_HELP = tr("Do not ask for confirmation")

# Messages par code d'erreur structuré de l'API.
_CODE_MESSAGES = {
    "monitor_alert_rules_quota": tr("Limit reached: 100 alert rules per workspace."),
    "monitor_action_groups_quota": tr("Limit reached: 20 action groups per workspace."),
    "monitor_action_group_in_use": tr(
        "This action group is used by at least one rule: remove it from the rules "
        "(`cetic monitor alert rule update … --action-group …` or `--clear-action-groups`) "
        "before deleting it."
    ),
    "monitor_alerting_unavailable": tr(
        "Alerts are not available yet in the region of this workspace "
        "(the Monitor stack of the region is not up to date yet). Try again later."
    ),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_api_error(e: client.APIError) -> str:
    if e.code and e.code in _CODE_MESSAGES:
        return _CODE_MESSAGES[e.code]
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient rights (write scope required to modify).")
    if e.status_code == 404:
        return tr("Not found (workspace, rule or action group missing from the organization).")
    if e.status_code == 409:
        return tr("Conflict: {detail}").format(detail=e.detail)
    if e.status_code == 422:
        return tr("Invalid data: {detail}").format(detail=e.detail)
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return e.detail or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {message}").format(message=escape(_format_api_error(e)))
           + "[/red]")
    return typer.Exit(1)


def _fail(message: str) -> typer.Exit:
    _err.print(f"[red]{escape(message)}[/red]")
    return typer.Exit(2)


def _structured() -> bool:
    return config.get_output() in ("json", "yaml")


def _items(data: Any) -> list[dict[str, Any]]:
    """Liste rendue par l'API : tableau nu, ou `{"items": [...]}`."""
    if isinstance(data, dict):
        return list(data.get("items") or [])
    return list(data or [])


def _ws_path(workspace: str) -> str:
    return f"{WORKSPACES_PATH}/{resolve_id(WORKSPACES_PATH, workspace)}"


def _resolve_in(collection: str, id_or_name: str, what: str) -> str:
    """UUID d'une règle ou d'un groupe d'actions désigné par UUID ou nom."""
    if looks_like_uuid(id_or_name):
        return id_or_name
    try:
        items = _items(client.get(collection))
    except client.APIError as e:
        raise _bail(e) from e
    matches = [it for it in items if it.get("name") == id_or_name]
    if not matches:
        rprint("[red]" + tr("No {what} named '{name}' in this workspace.").format(
            what=what, name=escape(id_or_name)) + "[/red]")
        raise typer.Exit(1)
    if len(matches) > 1:
        rprint("[red]" + tr("Several {what} items named '{name}'. Use the UUID.").format(
            what=what, name=escape(id_or_name)) + "[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]


def _parse_duration(value: str, option: str, lo: int, hi: int) -> int:
    """`300`, `300s`, `5m`, `1h` → secondes, bornées par le contrat."""
    m = _DURATION_RE.match(value)
    if not m:
        raise _fail(tr("Invalid {option}: {value} (expected a number of seconds, "
                       "or 30s, 5m, 1h).").format(option=option, value=repr(value)))
    secondes = int(m.group(1)) * _DURATION_UNITS[m.group(2).lower()]
    if not lo <= secondes <= hi:
        raise _fail(tr("{option} out of range: {seconds} s (expected {lo}..{hi} s).").format(
            option=option, seconds=secondes, lo=lo, hi=hi))
    return secondes


def _parse_operator(value: str) -> str:
    op = _OPERATOR_ALIASES.get(value.strip().lower(), value.strip())
    if op not in OPERATORS:
        raise _fail(tr("Invalid --operator: {value} (expected {operators}, "
                       "or gt ge lt le eq ne).").format(value=repr(value),
                                                         operators=" ".join(OPERATORS)))
    return op


def _parse_choice(value: str, option: str, choices: tuple[str, ...]) -> str:
    v = value.strip().lower()
    if v not in choices:
        raise _fail(tr("Invalid {option}: {value} (expected {choices}).").format(
            option=option, value=repr(value), choices=" | ".join(choices)))
    return v


def _parse_threshold(value: float) -> float:
    if not math.isfinite(value):
        raise _fail(tr("--threshold must be a finite number."))
    return value


def _parse_labels(specs: list[str]) -> dict[str, str]:
    """`--label k=v` répétable → dict. Les règles de clé sont vérifiées par l'API."""
    labels: dict[str, str] = {}
    for spec in specs:
        key, sep, val = spec.partition("=")
        key = key.strip()
        if not sep or not key:
            raise _fail(tr("Invalid --label: {spec} (expected key=value).").format(spec=repr(spec)))
        if key in labels:
            raise _fail(tr("--label {key} given twice.").format(key=key))
        labels[key] = val
    return labels


def _fmt_seconds(value: Any) -> str:
    if not isinstance(value, int):
        return "-" if value is None else str(value)
    if value and value % 3600 == 0:
        return f"{value // 3600}h"
    if value and value % 60 == 0:
        return f"{value // 60}m"
    return f"{value}s"


# ---------------------------------------------------------------------------
# Modèles
# ---------------------------------------------------------------------------


def _fetch_templates(ws_path: str) -> list[dict[str, Any]]:
    try:
        return _items(client.get(f"{ws_path}/alert-templates"))
    except client.APIError as e:
        raise _bail(e) from e


@alert_app.command(name="templates",
                   help=tr("Ready-to-use rule templates (`rule create --from-template ID`)."))
def list_templates(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(
        None, "--type", "-t",
        help=tr("Only the templates of this resource type (e.g. vm, database, bastion, "
                "load_balancer)")),
) -> None:
    items = _fetch_templates(_ws_path(workspace))
    if (voulu := _norm_type(type_)) is not None:
        connus = {str(t.get("resource_type")) for t in items}
        if voulu not in connus | set(_TYPE_LABELS):
            # Type inconnu (faute de frappe) : refusé. Un type connu sans
            # modèle rend une liste vide (code 0), pas une erreur.
            raise _fail(tr("Unknown --type: {value} (template types: {types}).").format(
                value=repr(type_), types=", ".join(sorted(connus))))
        items = [t for t in items if t.get("resource_type") == voulu]
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [
        {
            "id": t.get("id"),
            "resource_type": _type_label(t.get("resource_type")),
            "signal": t.get("signal"),
            "condition": f"({t.get('query')}) {t.get('operator')} {t.get('threshold')}",
            "for": _fmt_seconds(t.get("for_seconds")),
            "severity": t.get("severity"),
        }
        for t in items
    ]
    render_list(rows, title=tr("Alert templates ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("resource_type", tr("Resource")), ("signal", "Signal"),
                         ("condition", "Condition"), ("for", tr("Duration")),
                         ("severity", tr("Severity"))])


# ---------------------------------------------------------------------------
# Règles
# ---------------------------------------------------------------------------


def _rule_row(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": r.get("id"),
        "name": r.get("name"),
        "signal": r.get("signal"),
        "severity": r.get("severity"),
        "expression": r.get("expression"),
        "for": _fmt_seconds(r.get("for_seconds")),
        "enabled": tr("yes") if r.get("enabled", True) else tr("no"),
        "sync": r.get("sync_status"),
        "action_groups": len(r.get("action_group_ids") or []),
    }


def _show_rule(r: dict[str, Any], *, title: str) -> None:
    render_one(r, title=title)
    if _structured():
        return
    if r.get("sync_status") == "error" and r.get("sync_error"):
        rprint("[red]" + tr("Synchronization failed: {error}").format(
            error=escape(str(r["sync_error"]))) + "[/red]")
    elif r.get("sync_status") == "pending":
        rprint("[dim]" + tr("Synchronization in progress (a few seconds): run "
                            "`cetic monitor alert rule get` again to read sync_status.")
               + "[/dim]")


def _action_group_ids(ws_path: str, refs: list[str]) -> list[str]:
    return [_resolve_in(f"{ws_path}/action-groups", ref, tr("action group"))
            for ref in refs]


@rule_app.command(name="list", help=tr("List the alert rules of the workspace."))
def list_rules(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    try:
        items = _items(client.get(f"{_ws_path(workspace)}/alert-rules"))
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [_rule_row(r) for r in items]
    render_list(rows, title=tr("Alert rules ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("signal", "Signal"),
                         ("severity", tr("Severity")), ("expression", "Condition"),
                         ("for", tr("Duration")), ("enabled", tr("Enabled")),
                         ("sync", tr("Sync")), ("action_groups", tr("Groups"))])


@rule_app.command(name="get", help=tr("Details of a rule (including sync_status and sync_error)."))
def get_rule(
    rule: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    ws = _ws_path(workspace)
    rid = _resolve_in(f"{ws}/alert-rules", rule, tr("rule"))
    try:
        r = client.get(f"{ws}/alert-rules/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    _show_rule(r, title=tr("Rule {name}").format(name=r.get("name", rid)))


_OPT_DESCRIPTION = typer.Option(None, "--description", "-d", help=tr("≤ 1000 characters"))
_OPT_QUERY = typer.Option(None, "--query", "-q",
                          help=tr("PromQL (metrics) or LogQL (logs) query, ≤ 4096 characters"))
_OPT_OPERATOR = typer.Option(None, "--operator",
                             help=tr("> >= < <= == != (or gt ge lt le eq ne); put it in quotes"))
_OPT_THRESHOLD = typer.Option(None, "--threshold", help=tr("Threshold (finite number)"))
_OPT_FOR = typer.Option(None, "--for",
                        help=tr("How long the condition must hold: seconds, "
                                "30s, 5m, 1h (0..24h, default 5m)"))
_OPT_INTERVAL = typer.Option(None, "--interval",
                             help=tr("Evaluation interval: 60s..1h (default 1m)"))
_OPT_SEVERITY = typer.Option(None, "--severity",
                             help=tr("critical | warning | info (default warning)"))
_OPT_LABEL = typer.Option([], "--label", "-l",
                          help=tr("key=value label added to the alerts (repeatable, ≤ 10; "
                                  "never ccp_*, alertname, severity)"))
_OPT_AG = typer.Option([], "--action-group", "-a",
                       help=tr("Action group to notify, UUID or name (repeatable, ≤ 5)"))
_OPT_ENABLED = typer.Option(None, "--enabled/--disabled",
                            help=tr("Rule enabled, or kept but removed from evaluation"))
_OPT_TEMPLATE = typer.Option(None, "--template", help=tr("Source template (informative)"))


_NAME_HELP = tr("1..100 characters, unique in the workspace")
_DESCRIPTION_HELP = tr("Description")


def _rule_body(
    *,
    ws: str,
    name: str | None,
    description: str | None,
    query: str | None,
    operator: str | None,
    threshold: float | None,
    for_: str | None,
    interval: str | None,
    severity: str | None,
    labels: list[str],
    action_groups: list[str],
    enabled: bool | None,
    template: str | None,
) -> dict[str, Any]:
    """Champs communs à create et update : seuls ceux donnés sont envoyés."""
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if description is not None:
        body["description"] = description
    if query is not None:
        body["query"] = query
    if operator is not None:
        body["operator"] = _parse_operator(operator)
    if threshold is not None:
        body["threshold"] = _parse_threshold(threshold)
    if for_ is not None:
        body["for_seconds"] = _parse_duration(for_, "--for", 0, 86400)
    if interval is not None:
        body["evaluation_interval_seconds"] = _parse_duration(interval, "--interval", 60, 3600)
    if severity is not None:
        body["severity"] = _parse_choice(severity, "--severity", SEVERITIES)
    if labels:
        body["labels"] = _parse_labels(labels)
    if enabled is not None:
        body["enabled"] = enabled
    if template is not None:
        body["template"] = template
    if action_groups:
        body["action_group_ids"] = _action_group_ids(ws, action_groups)
    return body


@rule_app.command(name="create", help=tr(
    "Create an alert rule. The query syntax is checked at synchronization."))
def create_rule(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help=_NAME_HELP),
    from_template: str | None = typer.Option(
        None, "--from-template",
        help=tr("Prefill signal, query, operator, threshold, duration and severity from a "
                "template (`cetic monitor alert templates`); the other options win"),
    ),
    signal: str | None = typer.Option(None, "--signal",
                                      help=tr("metrics (PromQL) | logs (LogQL); immutable")),
    description: str | None = _OPT_DESCRIPTION,
    query: str | None = _OPT_QUERY,
    operator: str | None = _OPT_OPERATOR,
    threshold: float | None = _OPT_THRESHOLD,
    for_: str | None = _OPT_FOR,
    interval: str | None = _OPT_INTERVAL,
    severity: str | None = _OPT_SEVERITY,
    labels: list[str] = _OPT_LABEL,
    action_groups: list[str] = _OPT_AG,
    enabled: bool | None = _OPT_ENABLED,
    template: str | None = _OPT_TEMPLATE,
) -> None:
    ws = _ws_path(workspace)
    body: dict[str, Any] = {}
    if from_template:
        modeles = _fetch_templates(ws)
        modele = next((t for t in modeles if t.get("id") == from_template), None)
        if modele is None:
            ids = ", ".join(str(t.get("id")) for t in modeles) or tr("none")
            raise _fail(tr("Unknown template: {template} (available: {ids}).").format(
                template=from_template, ids=ids))
        body = {k: modele[k] for k in _TEMPLATE_FIELDS if modele.get(k) is not None}
        body["template"] = from_template
    if signal is not None:
        body["signal"] = _parse_choice(signal, "--signal", SIGNALS)
    body.update(_rule_body(
        ws=ws, name=name, description=description, query=query, operator=operator,
        threshold=threshold, for_=for_, interval=interval, severity=severity,
        labels=labels, action_groups=action_groups, enabled=enabled, template=template,
    ))
    manquants = [opt for champ, opt in (("signal", "--signal"), ("query", "--query"),
                                        ("operator", "--operator"),
                                        ("threshold", "--threshold"))
                 if champ not in body]
    if manquants:
        raise _fail(tr("Missing options: {options} (or --from-template).").format(
            options=", ".join(manquants)))
    try:
        r = client.post(f"{ws}/alert-rules", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Rule created: {name} ({id})").format(
            name=f"[bold]{escape(str(r.get('name')))}[/bold]", id=r.get("id")))
    _show_rule(r, title=tr("Rule {name}").format(name=r.get("name")))


@rule_app.command(name="update", help=tr(
    "Modify a rule (only the given options change; the signal is immutable)."))
def update_rule(
    rule: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    description: str | None = _OPT_DESCRIPTION,
    query: str | None = _OPT_QUERY,
    operator: str | None = _OPT_OPERATOR,
    threshold: float | None = _OPT_THRESHOLD,
    for_: str | None = _OPT_FOR,
    interval: str | None = _OPT_INTERVAL,
    severity: str | None = _OPT_SEVERITY,
    labels: list[str] = typer.Option(
        [], "--label", "-l",
        help=tr("key=value label (repeatable): REPLACES all the labels of the rule"),
    ),
    clear_labels: bool = typer.Option(False, "--clear-labels", help=tr("Remove all the labels")),
    action_groups: list[str] = typer.Option(
        [], "--action-group", "-a",
        help=tr("Action group, UUID or name (repeatable): REPLACES the list of the rule"),
    ),
    clear_action_groups: bool = typer.Option(
        False, "--clear-action-groups", help=tr("Remove all the action groups of the rule"),
    ),
    enabled: bool | None = _OPT_ENABLED,
    template: str | None = _OPT_TEMPLATE,
) -> None:
    if labels and clear_labels:
        raise _fail(tr("--label or --clear-labels, not both."))
    if action_groups and clear_action_groups:
        raise _fail(tr("--action-group or --clear-action-groups, not both."))
    ws = _ws_path(workspace)
    rid = _resolve_in(f"{ws}/alert-rules", rule, tr("rule"))
    body = _rule_body(
        ws=ws, name=name, description=description, query=query, operator=operator,
        threshold=threshold, for_=for_, interval=interval, severity=severity,
        labels=labels, action_groups=action_groups, enabled=enabled, template=template,
    )
    if clear_labels:
        body["labels"] = {}
    if clear_action_groups:
        body["action_group_ids"] = []
    if not body:
        raise _fail(tr("Nothing to modify: give at least one option."))
    try:
        r = client.patch(f"{ws}/alert-rules/{rid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Rule modified: {name}").format(
            name=f"[bold]{escape(str(r.get('name')))}[/bold]"))
    _show_rule(r, title=tr("Rule {name}").format(name=r.get("name")))


@rule_app.command(name="delete", help=tr("Delete a rule (the history of its alerts is kept)."))
def delete_rule(
    rule: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws = _ws_path(workspace)
    rid = _resolve_in(f"{ws}/alert-rules", rule, tr("rule"))
    if not yes and not typer.confirm(tr("Delete the alert rule {rule}?").format(rule=rule)):
        raise typer.Abort()
    try:
        client.delete(f"{ws}/alert-rules/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Rule deleted."))


# ---------------------------------------------------------------------------
# Groupes d'actions
# ---------------------------------------------------------------------------


def _fmt_receiver(rc: dict[str, Any]) -> str:
    cible = rc.get("address") or rc.get("url_hint") or "-"
    return f"{rc.get('type')} {cible}"


def _ag_display(ag: dict[str, Any]) -> dict[str, Any]:
    """Groupe d'actions lisible en table : récepteurs aplatis, jamais le secret."""
    out = {k: v for k, v in ag.items() if k != "signing_secret"}
    out["receivers"] = " ; ".join(_fmt_receiver(rc) for rc in ag.get("receivers") or []) or "-"
    return out


def _receivers(emails: list[str], webhooks: list[str], slacks: list[str],
               teams: list[str]) -> list[dict[str, str]]:
    return ([{"type": "email", "address": a} for a in emails]
            + [{"type": "webhook", "url": u} for u in webhooks]
            + [{"type": "slack", "url": u} for u in slacks]
            + [{"type": "teams", "url": u} for u in teams])


def _reveal_secret(ag: dict[str, Any]) -> None:
    """Affiche `signing_secret`, rendu UNE SEULE FOIS par l'API."""
    secret = ag.get("signing_secret")
    if not secret:
        return
    if _structured():
        # La sortie machine porte déjà le secret : avertir sur stderr seulement.
        _err.print("[yellow]⚠ " + tr("signing_secret is returned only once: keep it now.")
                   + "[/yellow]")
        return
    rprint("\n[bold yellow]" + tr("Webhook signing secret (copy it now, it will never be "
                                  "shown again):") + "[/bold yellow]")
    # `print` nu : Rich replierait une valeur plus longue que le terminal, et la
    # copie emporterait un saut de ligne.
    print(secret)
    rprint("[dim]" + tr("Check X-CCP-Signature (v1=HMAC-SHA256 of \"<X-CCP-Timestamp>.<raw "
                        "body>\") with this secret. Lost: `cetic monitor alert action-group "
                        "rotate-secret`.") + "[/dim]")


def _show_ag(ag: dict[str, Any], *, title: str) -> None:
    if _structured():
        render_one(ag, title=title)
        return
    render_one(_ag_display(ag), title=title)


_OPT_EMAIL = typer.Option([], "--email",
                          help=tr("Email address of an organization member (repeatable)"))
_OPT_WEBHOOK = typer.Option([], "--webhook",
                            help=tr("https URL of a signed webhook, port 443 or 8443 (repeatable)"))
_OPT_SLACK = typer.Option([], "--slack",
                          help=tr("Slack incoming webhook URL (hooks.slack.com, repeatable)"))
_OPT_TEAMS = typer.Option([], "--teams",
                          help=tr("Teams or Workflows webhook URL (repeatable)"))


@ag_app.command(name="list", help=tr("List the action groups of the workspace."))
def list_action_groups(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    try:
        items = _items(client.get(f"{_ws_path(workspace)}/action-groups"))
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [_ag_display(ag) for ag in items]
    render_list(rows, title=tr("Action groups ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("receivers", tr("Receivers")),
                         ("rule_count", tr("Rules"))])


@ag_app.command(name="get", help=tr(
    "Details of an action group (the URLs are never returned: url_hint)."))
def get_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, tr("action group"))
    try:
        ag = client.get(f"{ws}/action-groups/{agid}")
    except client.APIError as e:
        raise _bail(e) from e
    _show_ag(ag, title=tr("Action group {name}").format(name=ag.get("name", agid)))


@ag_app.command(name="create", help=tr(
    "Create an action group (1 to 10 receivers).\n\n"
    "The webhook signing secret is shown ONLY ONCE."))
def create_action_group(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help=_NAME_HELP),
    description: str | None = typer.Option(None, "--description", "-d", help=_DESCRIPTION_HELP),
    emails: list[str] = _OPT_EMAIL,
    webhooks: list[str] = _OPT_WEBHOOK,
    slacks: list[str] = _OPT_SLACK,
    teams: list[str] = _OPT_TEAMS,
) -> None:
    receivers = _receivers(emails, webhooks, slacks, teams)
    if not receivers:
        raise _fail(tr("At least one receiver: --email, --webhook, --slack or --teams."))
    body: dict[str, Any] = {"name": name, "receivers": receivers}
    if description is not None:
        body["description"] = description
    try:
        ag = client.post(f"{_ws_path(workspace)}/action-groups", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Action group created: {name} ({id})").format(
            name=f"[bold]{escape(str(ag.get('name')))}[/bold]", id=ag.get("id")))
    _show_ag(ag, title=tr("Action group {name}").format(name=ag.get("name")))
    _reveal_secret(ag)


@ag_app.command(name="update", help=tr(
    "Modify an action group.\n\n"
    "A receiver option REPLACES the whole list: give again all the receivers "
    "to keep, URLs included (the API never returns them)."))
def update_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    description: str | None = typer.Option(None, "--description", "-d", help=_DESCRIPTION_HELP),
    emails: list[str] = _OPT_EMAIL,
    webhooks: list[str] = _OPT_WEBHOOK,
    slacks: list[str] = _OPT_SLACK,
    teams: list[str] = _OPT_TEAMS,
) -> None:
    receivers = _receivers(emails, webhooks, slacks, teams)
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if description is not None:
        body["description"] = description
    if receivers:
        body["receivers"] = receivers
    if not body:
        raise _fail(tr("Nothing to modify: give at least one option."))
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, tr("action group"))
    try:
        ag = client.patch(f"{ws}/action-groups/{agid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Action group modified: {name}").format(
            name=f"[bold]{escape(str(ag.get('name')))}[/bold]"))
        if receivers:
            rprint("[dim]" + tr("Receivers replaced: {count} now.").format(count=len(receivers))
                   + "[/dim]")
    _show_ag(ag, title=tr("Action group {name}").format(name=ag.get("name")))


@ag_app.command(name="delete", help=tr(
    "Delete an action group (refused while a rule still uses it)."))
def delete_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, tr("action group"))
    if not yes and not typer.confirm(
            tr("Delete the action group {name}?").format(name=action_group)):
        raise typer.Abort()
    try:
        client.delete(f"{ws}/action-groups/{agid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Action group deleted."))


@ag_app.command(name="rotate-secret", help=tr(
    "Regenerate the webhook signing secret (the old one stops signing at once)."))
def rotate_action_group_secret(
    action_group: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, tr("action group"))
    if not yes and not typer.confirm(
        tr("Regenerate the secret of {name}? The webhooks that check the old one will "
           "refuse the notifications until they are updated.").format(name=action_group)
    ):
        raise typer.Abort()
    try:
        ag = client.post(f"{ws}/action-groups/{agid}/rotate-secret")
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_one(ag, title="")
    else:
        rprint("[green]✓[/green] " + tr("Secret regenerated for {name}.").format(
            name=f"[bold]{escape(str(ag.get('name', agid)))}[/bold]"))
    _reveal_secret(ag)


@ag_app.command(name="test", help=tr(
    "Request a test notification to all the receivers (counts in the hourly limit).\n\n"
    "The API answers 202: the notification is queued, its result per receiver "
    "is then read in the history."))
def test_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, tr("action group"))
    try:
        res = client.post(f"{ws}/action-groups/{agid}/test") or {}
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_one(res, title="")
        return
    rprint("[green]✓[/green] " + tr("Test notification requested (event {event}).").format(
        event=res.get("event_id")))
    rprint("[dim]" + tr("Result per receiver: {command}").format(
        command=f"cetic monitor alert history -w {escape(workspace)}") + "[/dim]")


# ---------------------------------------------------------------------------
# Historique
# ---------------------------------------------------------------------------


def _fmt_deliveries(deliveries: list[dict[str, Any]] | None) -> str:
    if not deliveries:
        return "-"
    return " ; ".join(f"{d.get('type')} {d.get('target')} : {d.get('status')}"
                      + (f" ({d['error']})" if d.get("error") else "")
                      for d in deliveries)


@alert_app.command(name="history", help=tr(
    "History of the alerts and tests (90 days, most recent first)."))
def history(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    rule: str | None = typer.Option(None, "--rule", "-r", help=tr("Rule (UUID or name)")),
    limit: int = typer.Option(50, "--limit", min=1, max=200, help=tr("1..200 (default 50)")),
    before: str | None = typer.Option(
        None, "--before", help=tr("Events received before this ISO 8601 instant (next page)"),
    ),
) -> None:
    ws = _ws_path(workspace)
    params: dict[str, Any] = {"limit": limit}
    if before:
        params["before"] = before
    if rule:
        params["rule_id"] = _resolve_in(f"{ws}/alert-rules", rule, tr("rule"))
    try:
        data = client.get(f"{ws}/alert-events", params=params)
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_one(data if isinstance(data, dict) else {"items": data}, title="")
        return
    items = _items(data)
    rows = []
    for ev in items:
        # Notifications non envoyées regroupées par heure (cetic-cloud-platform
        # #2227) : `occurrences` les compte, `last_received_at` date la
        # dernière ; leur nombre d'alertes est un maximum par notification.
        occurrences = int(ev.get("occurrences") or 1)
        alertes = len(ev.get("alerts") or []) + int(ev.get("truncated_alerts") or 0)
        rows.append({
            "received_at": ev.get("received_at"),
            "last_received_at": ev.get("last_received_at") or "-",
            "kind": ev.get("kind"),
            "rule": ev.get("rule_name") or "-",
            "status": ev.get("status"),
            "severity": ev.get("severity"),
            "alerts": f"≤ {alertes}" if occurrences > 1 else alertes,
            "occurrences": f"×{occurrences}",
            "notification": ev.get("notification_status"),
            "deliveries": _fmt_deliveries(ev.get("deliveries")),
        })
    render_list(rows, title=tr("Alert history ({count})").format(count=len(rows)),
                columns=[("received_at", tr("Received")), ("last_received_at", tr("Last")),
                         ("kind", "Type"), ("rule", tr("Rule")),
                         ("status", tr("State")), ("severity", tr("Severity")),
                         ("alerts", tr("Alerts")), ("occurrences", "Notifications"),
                         ("notification", "Notification"), ("deliveries", tr("Deliveries"))])
    next_before = data.get("next_before") if isinstance(data, dict) else None
    if next_before:
        rprint("[dim]" + tr("Next page: {option}").format(
            option=f"--before {escape(str(next_before))}") + "[/dim]")


# ---------------------------------------------------------------------------
# Adresses surveillées (#2224 publiques, #2291 privées)
# ---------------------------------------------------------------------------

PROBE_KINDS = ("http", "tcp")
PROBE_SCOPES = ("public", "private")
_PROBE_INTERVALS = (60, 300)

_PROBE_ERRORS = {
    "dns": tr("name not found"),
    "timeout": tr("no response"),
    "connection": tr("connection failed"),
    "certificate": tr("invalid certificate"),
    "tls": tr("secure connection failed"),
    "http_status": tr("the site answers with an error"),
    "invalid_response": tr("invalid HTTP response"),
    "outside_vpc": tr("address outside the VPC"),
    "no_private_dns": tr("no private DNS left in the VPC"),
    "tester_unavailable": tr("test impossible"),
}


def _probe_bail(e: client.APIError) -> typer.Exit:
    """Message de l'API tel quel (refus, plafonds, droits)."""
    if e.status_code == 401:
        message = NON_AUTHENTIFIE
    elif e.status_code >= 500 and e.body is None:
        message = tr("Server error ({status}). Try again later.").format(status=e.status_code)
    else:
        message = e.detail or tr("HTTP error {status}").format(status=e.status_code)
    rprint("[red]" + tr("Error: {message}").format(message=escape(message)) + "[/red]")
    # 402 (carte, plafond) : où agir. L'API rend l'URL à côté du message.
    if url := (e.body or {}).get("action_url"):
        rprint(f"[yellow]→ {escape(str(url))}[/yellow]")
    return typer.Exit(1)


def _probes(ws_path: str) -> list[dict[str, Any]]:
    try:
        return _items(client.get(f"{ws_path}/probes"))
    except client.APIError as e:
        raise _probe_bail(e) from e


def _find_probe(ws_path: str, id_or_name: str) -> dict[str, Any]:
    """L'API ne rend pas une adresse seule : on la cherche dans la liste."""
    cle = "id" if looks_like_uuid(id_or_name) else "name"
    voulu = id_or_name.lower() if cle == "id" else id_or_name
    for p in _probes(ws_path):
        if p.get(cle) == voulu:
            return p
    rprint("[red]" + tr("No monitored address '{name}' in this workspace.").format(
        name=escape(id_or_name)) + "[/red]")
    raise typer.Exit(1)


def _probe_id(ws_path: str, id_or_name: str) -> str:
    if looks_like_uuid(id_or_name):
        return id_or_name
    return _find_probe(ws_path, id_or_name)["id"]


def _probe_state(p: dict[str, Any]) -> str:
    if not p.get("enabled", True):
        return tr("paused")
    erreur = p.get("last_error")
    if erreur == "tester_unavailable":
        return tr("unknown")
    if p.get("last_ok") is None:
        return tr("pending")
    if p["last_ok"]:
        return tr("online")
    if erreur:
        return tr("offline ({reason})").format(reason=_PROBE_ERRORS.get(erreur, erreur))
    return tr("offline")


def _probe_scope(p: dict[str, Any]) -> str:
    return tr("private") if p.get("scope") == "private" else tr("public")


def _parse_probe_interval(value: str) -> int:
    secondes = _parse_duration(value, "--interval", 60, 300)
    if secondes not in _PROBE_INTERVALS:
        raise _fail(tr("Invalid --interval: {value} (expected 1m or 5m).").format(value=repr(value)))
    return secondes


def _show_probe(p: dict[str, Any], *, title: str) -> None:
    if _structured():
        render_one(p, title=title)
        return
    champs = {
        "id": p.get("id"),
        "name": escape(str(p.get("name"))),
        "target": escape(str(p.get("target"))),
        "kind": p.get("kind"),
        "scope": _probe_scope(p),
        "interval": _fmt_seconds(p.get("interval_seconds")),
        tr("state"): _probe_state(p),
        tr("since"): p.get("state_since"),
        tr("last test"): p.get("last_run_at"),
        tr("duration (ms)"): p.get("last_duration_ms"),
        tr("HTTP code"): p.get("last_status_code"),
        tr("certificate valid until"): p.get("last_cert_expires_at"),
    }
    if p.get("scope") == "private":
        champs |= {
            "vpc_id": p.get("vpc_id"),
            "tester_status": p.get("tester_status"),
            "tester_ips": p.get("tester_ips") or [],
        }
    render_one(champs, title=escape(title))
    if p.get("scope") != "private":
        return
    if p.get("tester_status") == "error":
        rprint("[yellow]" + tr("VPC tester in error: the private addresses of this VPC are not "
                               "tested. If it lasts, contact support.") + "[/yellow]")
    elif p.get("tester_status") == "stopped":
        rprint("[yellow]" + tr("VPC tester stopped: the private addresses of this VPC are not "
                               "tested.") + "[/yellow]")
    elif p.get("tester_ips"):
        rprint("[dim]" + tr("The test comes from: {ips}. Allow these addresses in your "
                            "firewall.").format(ips=", ".join(p["tester_ips"])) + "[/dim]")
    elif p.get("tester_status") == "creating":
        rprint("[dim]" + tr("VPC tester being created: run `cetic monitor probe get` again "
                            "to read its IP addresses, to allow in your firewall.") + "[/dim]")


@probe_app.command(name="list", help=tr("List the monitored addresses of the workspace and their state."))
def list_probes(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    items = _probes(_ws_path(workspace))
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [
        {
            "id": p.get("id"),
            "name": escape(str(p.get("name"))),
            "target": escape(str(p.get("target"))),
            "scope": _probe_scope(p),
            "vpc": p.get("vpc_id"),
            "interval": _fmt_seconds(p.get("interval_seconds")),
            "state": _probe_state(p),
            "since": p.get("state_since"),
            "tester": ", ".join(p.get("tester_ips") or []) or p.get("tester_status"),
        }
        for p in items
    ]
    columns = [("id", "ID"), ("name", tr("Name")), ("target", tr("Address")),
               ("scope", tr("Scope")), ("interval", tr("Frequency")), ("state", tr("State")),
               ("since", tr("Since"))]
    if any(p.get("scope") == "private" for p in items):
        columns += [("vpc", "VPC"), ("tester", tr("Tester"))]
    render_list(rows, title=tr("Monitored addresses ({count})").format(count=len(rows)),
                columns=columns)


@probe_app.command(name="get", help=tr("Details of a monitored address: last test, VPC tester."))
def get_probe(
    probe: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    p = _find_probe(_ws_path(workspace), probe)
    _show_probe(p, title=tr("Monitored address {name}").format(name=p.get("name")))


@probe_app.command(name="create", help=tr(
    "Monitor an address, public or private.\n\n"
    "A private address (`--vpc`) is tested from inside the VPC, by a tester "
    "created with the first address. Each private address is charged: the "
    "first one of a VPC, tester included, then each of the next ones. The right "
    "to read the VPC is required."))
def create_probe(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help=_NAME_HELP),
    target: str = typer.Option(
        ..., "--target", "-t", help=tr("https://… or http://… (kind http), host:port (kind tcp)")),
    kind: str = typer.Option("http", "--kind", "-k", help=tr("http | tcp; immutable")),
    interval: str | None = typer.Option(None, "--interval", help=tr("1m (default) or 5m")),
    scope: str | None = typer.Option(
        None, "--scope",
        help=tr("public (default, from the Internet) | private (from a VPC); immutable")),
    vpc: str | None = typer.Option(
        None, "--vpc", help=tr("VPC from which to test a private address, UUID or name; implies "
                               "--scope private; immutable")),
) -> None:
    body: dict[str, Any] = {"name": name, "target": target,
                            "kind": _parse_choice(kind, "--kind", PROBE_KINDS)}
    if interval is not None:
        body["interval_seconds"] = _parse_probe_interval(interval)
    if scope is not None:
        scope = _parse_choice(scope, "--scope", PROBE_SCOPES)
    if scope == "private" and vpc is None:
        raise _fail(tr("--scope private needs a VPC: add --vpc."))
    if scope == "public" and vpc is not None:
        raise _fail(tr("--vpc only applies to a private address (--scope private)."))
    ws = _ws_path(workspace)
    if vpc is not None:
        body |= {"scope": "private", "vpc_id": resolve_id("/v1/vpcs", vpc)}
    try:
        p = client.post(f"{ws}/probes", json=body)
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Monitored address: {name} ({id})").format(
            name=f"[bold]{escape(str(p.get('name')))}[/bold]", id=p.get("id")))
    _show_probe(p, title=tr("Monitored address {name}").format(name=p.get("name")))


@probe_app.command(name="update", help=tr(
    "Modify a monitored address, pause it or resume it.\n\n"
    "The kind, the scope and the VPC do not change: delete then create again."))
def update_probe(
    probe: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str | None = typer.Option(None, "--name", "-n", help=tr("New name")),
    target: str | None = typer.Option(None, "--target", "-t",
                                      help=tr("New address (clears the last result)")),
    interval: str | None = typer.Option(None, "--interval", help=tr("1m or 5m")),
    enabled: bool | None = typer.Option(
        None, "--enabled/--disabled",
        help=tr("Resume, or pause (a paused private address is still charged)")),
) -> None:
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if target is not None:
        body["target"] = target
    if interval is not None:
        body["interval_seconds"] = _parse_probe_interval(interval)
    if enabled is not None:
        body["enabled"] = enabled
    if not body:
        raise _fail(tr("Nothing to modify: give at least one option."))
    ws = _ws_path(workspace)
    pid = _probe_id(ws, probe)
    try:
        p = client.patch(f"{ws}/probes/{pid}", json=body)
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Monitored address modified: {name}").format(
            name=f"[bold]{escape(str(p.get('name')))}[/bold]"))
    _show_probe(p, title=tr("Monitored address {name}").format(name=p.get("name")))


@probe_app.command(name="delete", help=tr(
    "Stop monitoring an address (the measures already written stay)."))
def delete_probe(
    probe: str = typer.Argument(..., metavar="ID|NAME"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws = _ws_path(workspace)
    pid = _probe_id(ws, probe)
    if not yes and not typer.confirm(tr("Stop monitoring {probe}?").format(probe=probe)):
        raise typer.Abort()
    try:
        client.delete(f"{ws}/probes/{pid}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    rprint("[green]✓[/green] " + tr("Address deleted: {probe}").format(probe=escape(probe)))


# ---------------------------------------------------------------------------
# Espaces (#2223)
# ---------------------------------------------------------------------------


def _resolve(items: list[dict[str, Any]], name: str, what: str) -> str:
    """UUID de la seule ressource de `items` qui porte ce nom."""
    matches = [it for it in items if it.get("name") == name]
    if len(matches) != 1:
        if matches:
            message = tr("{what} '{name}': several have this name, use the UUID.")
        else:
            message = tr("{what} '{name}': name not found.")
        rprint("[red]" + message.format(what=what, name=escape(name)) + "[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]


def _workspace_path(id_or_name: str) -> str:
    """Comme `_ws_path`, avec les messages de l'API (droits, connexion)."""
    if looks_like_uuid(id_or_name):
        return f"{WORKSPACES_PATH}/{id_or_name}"
    try:
        items = _items(client.get(WORKSPACES_PATH))
    except client.APIError as e:
        raise _probe_bail(e) from e
    return f"{WORKSPACES_PATH}/{_resolve(items, id_or_name, tr('Monitor workspace'))}"


def _confirm(question: str) -> None:
    """Question sur stderr, rien sur stdout : `typer.confirm(err=True)` y écrit
    une espace, qui rend le YAML illisible."""
    typer.echo(f"{question} [y/N]: ", err=True, nl=False)
    if sys.stdin.readline().strip().lower() not in ("y", "yes", "o", "oui"):
        raise typer.Abort()


def _printable_stdout() -> None:
    """Avant d'obtenir un jeton : un caractère que la sortie ne sait pas écrire
    (« ✓ », Windows en cp1252) ferait planter l'affichage, et perdre le jeton."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(errors="replace")


def _escaped(value: Any) -> Any:
    return escape(value) if isinstance(value, str) else value


def _show_workspace(w: dict[str, Any]) -> None:
    if _structured():
        render_one(w, title="")
        return
    champs = {
        "id": w.get("id"),
        tr("name"): w.get("name"),
        "description": w.get("description"),
        tr("region"): w.get("region"),
        tr("status"): w.get("status"),
    }
    if w.get("error_message"):
        champs[tr("error")] = w.get("error_message")
    champs |= {
        tr("OTLP endpoint"): w.get("otlp_endpoint"),
        tr("metrics retention (d)"): w.get("metrics_retention_days"),
        tr("logs retention (d)"): w.get("logs_retention_days"),
        tr("traces retention (d)"): w.get("traces_retention_days"),
        tr("created at"): w.get("created_at"),
    }
    if (plafond := w.get("daily_cap_cents")) is not None:
        champs[tr("daily cap")] = f"{plafond / 100:.2f} €"
        champs[tr("cap alert (%)")] = w.get("daily_cap_alert_pct")
    render_one({k: _escaped(v) for k, v in champs.items()},
               title=tr("Monitor workspace {name}").format(name=escape(str(w.get("name")))))
    if w.get("daily_cap_reached"):
        rprint("[yellow]" + tr("Daily cap reached: the data sent is refused until "
                               "midnight UTC.") + "[/yellow]")
    if w.get("status") == "deleting":
        rprint("[dim]" + tr("Deletion in progress: it takes several hours.") + "[/dim]")


@workspace_app.command(name="list", help=tr("List the Monitor workspaces of the organization."))
def list_workspaces() -> None:
    try:
        items = _items(client.get(WORKSPACES_PATH))
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [{k: _escaped(v) for k, v in w.items()} for w in items]
    render_list(rows, title=tr("Monitor workspaces ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         ("status", tr("Status")), ("created_at", tr("Created at"))])


@workspace_app.command(name="get", help=tr(
    "Details of a workspace: status, OTLP endpoint, retentions, cap."))
def get_workspace(workspace: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    try:
        w = client.get(_workspace_path(workspace))
    except client.APIError as e:
        raise _probe_bail(e) from e
    _show_workspace(w)


@workspace_app.command(name="create", help=tr(
    "Create a Monitor workspace. The data sent is charged.\n\n"
    "The workspace is ready when its status becomes `active`: the keys are "
    "created afterwards (`cetic monitor key create`)."))
def create_workspace(
    name: str = typer.Option(..., "--name", "-n",
                             help=tr("1..100 characters, unique in the organization")),
    region: str = typer.Option(..., "--region", "-r", help=tr("Region of the workspace, e.g. RNN")),
    description: str | None = _OPT_DESCRIPTION,
    metrics_retention: int | None = typer.Option(
        None, "--metrics-retention",
        help=tr("Retention of the metrics, in days (1..400, default 30)")),
    logs_retention: int | None = typer.Option(
        None, "--logs-retention", help=tr("Retention of the logs, in days (1..400, default 30)")),
    traces_retention: int | None = typer.Option(
        None, "--traces-retention",
        help=tr("Retention of the traces, in days (1..400, default 30)")),
    daily_cap: float | None = typer.Option(
        None, "--daily-cap",
        help=tr("Daily spending cap, from 1 to 100000 euros (default: none); once reached, the "
                "data sent is refused until midnight UTC")),
    daily_cap_alert: int | None = typer.Option(
        None, "--daily-cap-alert", help=tr("Alert email at this % of the cap (default 80)")),
) -> None:
    body: dict[str, Any] = {"name": name, "region": region}
    if daily_cap is not None:
        if not math.isfinite(daily_cap):
            raise _fail(tr("--daily-cap must be an amount in euros."))
        body["daily_cap_cents"] = round(daily_cap * 100)
    for champ, valeur in (("description", description),
                          ("metrics_retention_days", metrics_retention),
                          ("logs_retention_days", logs_retention),
                          ("traces_retention_days", traces_retention),
                          ("daily_cap_alert_pct", daily_cap_alert)):
        if valeur is not None:
            body[champ] = valeur
    try:
        w = client.post(WORKSPACES_PATH, json=body)
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Workspace being created: {name} ({id})").format(
            name=f"[bold]{escape(str(w.get('name')))}[/bold]", id=w.get("id")))
    _show_workspace(w)
    if not _structured() and w.get("status") != "active":
        rprint("[dim]" + tr("Follow the status: {command}").format(
            command=f"cetic monitor workspace get {w.get('id')}") + "[/dim]")


@workspace_app.command(name="delete", help=tr(
    "Delete a workspace and all its data. The deletion takes several hours.\n\n"
    "Its keys are revoked and its resources disconnected at once."))
def delete_workspace(
    workspace: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    chemin = _workspace_path(workspace)
    if not yes:
        _confirm(tr("Delete the Monitor workspace {workspace} and all its data? "
                    "Its keys will be revoked at once.").format(workspace=workspace))
    try:
        res = client.delete(chemin) or {}
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_one(res, title="")
        return
    rprint("[green]✓[/green] " + tr("Deletion started: {workspace}").format(
        workspace=escape(workspace)))
    rprint("[dim]" + tr("It takes several hours. Until then, the workspace stays listed with "
                        "the deleting status and its name stays taken.") + "[/dim]")


# ---------------------------------------------------------------------------
# Clés d'un espace (#2223, #2225)
# ---------------------------------------------------------------------------

KEY_SIGNALS = ("metrics", "logs", "traces")
KEY_KINDS = ("ingest", "read")
_KEY_KIND_LABELS = {"ingest": tr("ingestion"), "read": tr("read")}
_KEY_ARG = typer.Argument(..., metavar="ID|NAME")


def _parse_key_signals(specs: list[str]) -> list[str]:
    """`--signals metrics,logs`, répétable, sans doublon."""
    valeurs = [v for spec in specs for v in spec.split(",")]
    return list(dict.fromkeys(_parse_choice(v, "--signals", KEY_SIGNALS) for v in valeurs))


def _key_lookup(ws_path: str, id_or_name: str, *, revoked: bool = False
                ) -> tuple[str, dict[str, Any] | None]:
    """Le nom d'une clé n'est pas unique, et l'API liste aussi les clés
    révoquées : le nom désigne d'abord une clé active (une révoquée avec
    `revoked=True`). Rend l'ID et la clé trouvée (None si un UUID est donné)."""
    if looks_like_uuid(id_or_name):
        return id_or_name, None
    try:
        cles = _items(client.get(f"{ws_path}/keys"))
    except client.APIError as e:
        raise _probe_bail(e) from e
    homonymes = [k for k in cles if k.get("name") == id_or_name]
    preferees = [k for k in homonymes if bool(k.get("revoked_at")) is revoked]
    key_id = _resolve(preferees or homonymes, id_or_name, tr("Key"))
    return key_id, next((k for k in homonymes if k.get("id") == key_id), None)


def _key_path(ws_path: str, id_or_name: str) -> str:
    return f"{ws_path}/keys/{_key_lookup(ws_path, id_or_name)[0]}"


def _key_display(k: dict[str, Any]) -> dict[str, Any]:
    """Clé lisible en table, jamais le jeton."""
    kind = str(k.get("kind") or "ingest")
    if k.get("revoked_at"):
        statut = tr("revoked on {date}").format(date=k["revoked_at"])
    else:
        statut = tr("active")
    return {
        "id": k.get("id"),
        "name": escape(str(k.get("name"))),
        "type": escape(_KEY_KIND_LABELS.get(kind, kind)),
        "signals": ", ".join(k.get("signals") or []),
        "prefix": escape(str(k.get("prefix"))),
        "managed_by": "CCP" if k.get("managed_by_ccp") else tr("you"),
        "status": statut,
        "created_at": k.get("created_at"),
        "rotated_at": k.get("rotated_at"),
        "last_used_at": k.get("last_used_at"),
    }


def _key_labels() -> dict[str, str]:
    """Libellés des champs de `_key_display`, dans la langue de la CLI."""
    return {"id": "id", "name": tr("name"), "type": "type", "signals": tr("signals"),
            "prefix": tr("prefix"), "managed_by": tr("managed by"), "status": tr("status"),
            "created_at": tr("created at"), "rotated_at": tr("rotated at"),
            "last_used_at": tr("last used")}


def _show_key(k: dict[str, Any]) -> None:
    """Fiche d'une clé, puis son jeton s'il est rendu : UNE SEULE FOIS."""
    token = k.get("token")
    if _structured():
        render_one(k, title="")
        if token:
            _err.print("[yellow]⚠ " + tr("token is returned only once: keep it now.")
                       + "[/yellow]")
        return
    labels = _key_labels()
    render_one({labels[c]: v for c, v in _key_display(k).items()},
               title=tr("Key {name}").format(name=escape(str(k.get("name")))))
    if token:
        rprint("\n[bold yellow]" + tr("Key token (copy it now, it will never be shown "
                                      "again):") + "[/bold yellow]")
        # `print` nu : Rich replierait le jeton sur un terminal étroit.
        print(token)
        rprint("[dim]" + tr("Lost: `cetic monitor key rotate`.") + "[/dim]")


@key_app.command(name="list", help=tr(
    "List the keys of the workspace, the last revoked ones included."))
def list_keys(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    kind: str | None = typer.Option(None, "--kind", "-k",
                                    help=tr("ingest (send) | read (read); default: all")),
) -> None:
    params = {"kind": _parse_choice(kind, "--kind", KEY_KINDS)} if kind is not None else None
    try:
        items = _items(client.get(f"{_workspace_path(workspace)}/keys", params=params))
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [_key_display(k) for k in items]
    render_list(rows, title=tr("Keys ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("type", "Type"),
                         ("signals", tr("Signals")), ("prefix", tr("Prefix")),
                         ("managed_by", tr("Managed by")), ("status", tr("Status")),
                         ("last_used_at", tr("Last used"))])


@key_app.command(name="create", help=tr(
    "Create a key on an active workspace. Its token is shown ONLY ONCE.\n\n"
    "A read key needs the right to read each of its signals."))
def create_key(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help=tr("1..100 characters")),
    signals: list[str] = typer.Option(
        ..., "--signals", "-s", help=tr("metrics, logs, traces: separated by commas")),
    kind: str = typer.Option(
        "ingest", "--kind", "-k",
        help=tr("ingest (send data) | read (read it, for example from Grafana)")),
) -> None:
    body = {"name": name, "signals": _parse_key_signals(signals),
            "kind": _parse_choice(kind, "--kind", KEY_KINDS)}
    _printable_stdout()
    try:
        k = client.post(f"{_workspace_path(workspace)}/keys", json=body)
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Key created: {name} ({id})").format(
            name=f"[bold]{escape(str(k.get('name')))}[/bold]", id=k.get("id")))
    _show_key(k)


@key_app.command(name="rotate", help=tr(
    "Rotate a key: new token shown ONLY ONCE, the old one is refused.\n\n"
    "For the logs key managed by CCP, no token is shown: CCP updates it "
    "itself in your machines."))
def rotate_key(
    key: str = _KEY_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    chemin = _key_path(_workspace_path(workspace), key)
    if not yes:
        _confirm(tr("Rotate the key {key}? The old token will stop working.").format(key=key))
    _printable_stdout()
    try:
        k = client.post(f"{chemin}/rotate")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint("[green]✓[/green] " + tr("Key rotated: {name}").format(
            name=f"[bold]{escape(str(k.get('name')))}[/bold]"))
    _show_key(k)
    # Clé gérée par CCP : 202 sans `token`.
    if not _structured() and not k.get("token"):
        rprint("[dim]" + tr("Key managed by CCP: nothing to copy, CCP updates your machines. "
                            "Some logs may be missing during this update.") + "[/dim]")


@key_app.command(name="revoke", help=tr(
    "Revoke a key, for good: its token is refused within 30 seconds."))
def revoke_key(
    key: str = _KEY_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws_path = _workspace_path(workspace)
    key_id, trouvee = _key_lookup(ws_path, key)
    if trouvee is None:  # UUID donné : la liste dit si elle est déjà révoquée
        try:
            trouvee = next((k for k in _items(client.get(f"{ws_path}/keys"))
                            if k.get("id") == key_id), None)
        except client.APIError:
            trouvee = None  # sans droit de lister : l'API décide, sans rien affirmer de plus
    if trouvee and trouvee.get("revoked_at"):  # révocation idempotente : rien à faire
        if not _structured():
            rprint("[yellow]⚠ " + tr("Key already revoked on {date}: {key}").format(
                date=escape(str(trouvee["revoked_at"])), key=escape(key)) + "[/yellow]")
        return
    if not yes:
        _confirm(tr("Revoke the key {key}? Its token will stop working.").format(key=key))
    try:
        client.delete(f"{ws_path}/keys/{key_id}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():  # 204 : aucun JSON à rendre
        rprint("[green]✓[/green] " + tr("Key revoked: {key}").format(key=escape(key)))


@key_app.command(name="delete", help=tr(
    "Delete for good a REVOKED key, which disappears from the list.\n\n"
    "An active key is refused: revoke it first (`cetic monitor key revoke`). "
    "Without this command, a revoked key is removed after 30 days."))
def delete_key(
    key: str = _KEY_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws_path = _workspace_path(workspace)
    key_id, _ = _key_lookup(ws_path, key, revoked=True)
    if not yes:
        _confirm(tr("Delete for good the revoked key {key}?").format(key=key))
    try:
        client.delete(f"{ws_path}/keys/revoked/{key_id}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():  # 204 : aucun JSON à rendre
        rprint("[green]✓[/green] " + tr("Key deleted: {key}").format(key=escape(key)))


# ---------------------------------------------------------------------------
# Ressources connectées (#2223, #2226, #2307 à #2310)
# ---------------------------------------------------------------------------

source_app = typer.Typer(
    help=tr("CCP resources connected to a workspace: metrics collected without an agent"),
    no_args_is_help=True,
)
app.add_typer(source_app, name="source")

#: Libellés des types de ressource, ceux de la console. Affichage seul : les
#: types connectables sont ceux que rend l'API (`GET …/sources`), un type
#: inconnu de cette table s'affiche tel quel. `ccks_cluster`, `probe` et
#: `application` ne sont pas des sources : ils servent aux modèles d'alerte.
_TYPE_LABELS = {
    "vm": "VM",
    "vm_scale_set": "VM Scale Set",
    "container": "Container",
    "container_scale_set": "Container Scale Set",
    "database": tr("Database"),
    "vpn_gateway": tr("VPN gateway"),
    "registry": "Registry",
    "load_balancer": "Load balancer",
    "application_gateway": "Application Gateway",
    "bastion": "Bastion",
    "ccks_cluster": tr("CCKS cluster"),
    "probe": tr("Monitored address"),
    "application": "Application",
}
#: Raccourcis acceptés par `--type`.
_TYPE_ALIASES = {
    "vmss": "vm_scale_set", "css": "container_scale_set", "db": "database",
    "vpn": "vpn_gateway", "ccr": "registry", "lb": "load_balancer",
    "appgw": "application_gateway", "ccks": "ccks_cluster",
}
#: Pourquoi une ressource n'a pas de logs par agent (`logs_available` faux) :
#: la console dit la même chose. Un type absent de la table et refusé par
#: l'API est une plateforme où les logs par agent ne sont pas encore ouverts.
_LOGS_SANS_AGENT = {
    "database": tr("No logs agent is installed in a database."),
    "vpn_gateway": tr("No agent: the connections, disconnections and peer changes "
                      "go to the logs of the workspace as soon as it is connected."),
    "registry": tr("The registry log (push, pull, access failures, cleanups) is "
                   "included as soon as it is connected, without an agent."),
    "load_balancer": tr("Logs are not offered yet for load balancers."),
    "application_gateway": tr("Logs are not offered yet for Application Gateways."),
    "bastion": tr("The audit log of the bastion is exported with its metrics: no logs "
                  "agent is needed."),
}
#: Types dont le journal part avec la connexion (colonne Logs : « inclus »).
_LOGS_INCLUS = ("vpn_gateway", "registry", "bastion")

_SOURCE_STATUS = {"activating": tr("activating…"), "active": tr("connected"), "error": tr("error")}
_LOGS_STATUS = {"off": tr("off"), "installing": tr("installing…"), "active": tr("on"),
                "error": tr("error"), "removing": tr("removing…")}
_REASONS = {
    "other_region": tr("other region ({region}) than the workspace"),
    "not_running": tr("being created or in error"),
    "connected_elsewhere": tr("connected to another Monitor workspace of the organization"),
}
_STALE = {
    "workspace_inactive": tr("inactive workspace: collection suspended"),
    "no_recent_collection": tr("pending: no collection for 5 min"),
}
SOURCES_PAR_REQUETE_MAX = 50
_TYPE_HELP = tr("Type, if the name is ambiguous")
_SOURCE_ARG_HELP = tr("Name or UUID of the resource (or UUID of its source)")
_SOURCES_ARG = typer.Argument(..., metavar="NAME|ID...", help=_SOURCE_ARG_HELP)


def _type_label(type_: Any) -> str:
    return _TYPE_LABELS.get(str(type_), str(type_))


#: Libellé affiché (« Load balancer », « Passerelle VPN ») → valeur de l'API :
#: `--type` accepte aussi ce que montrent les tableaux.
_TYPE_PAR_LIBELLE = {libelle.lower(): type_ for type_, libelle in _TYPE_LABELS.items()}
# Libellés français acceptés quelle que soit la langue : les scripts écrits
# quand la CLI était en français continuent de marcher.
_TYPE_PAR_LIBELLE |= {
    "base de données": "database",  # i18n: keep
    "passerelle vpn": "vpn_gateway",
    "cluster ccks": "ccks_cluster",
    "adresse surveillée": "probe",  # i18n: keep
    "database": "database",
    "vpn gateway": "vpn_gateway",
    "ccks cluster": "ccks_cluster",
    "monitored address": "probe",
}


def _norm_type(value: str | None) -> str | None:
    """`--type` : valeur de l'API (`load_balancer`), tiret accepté, raccourci,
    ou libellé affiché par les tableaux (`"Load balancer"`)."""
    if value is None:
        return None
    brut = " ".join(value.strip().lower().split())
    if brut in _TYPE_PAR_LIBELLE:
        return _TYPE_PAR_LIBELLE[brut]
    v = brut.replace("-", "_").replace(" ", "_")
    return _TYPE_ALIASES.get(v, v)


def _erreur(message: str) -> typer.Exit:
    """Refus de la CLI, sur stderr : stdout reste réservé à la sortie
    (`-o json` reste lisible par un script). Code 1."""
    _err.print(f"[red]{message}[/red]")
    return typer.Exit(1)


def _candidates(ws_path: str) -> list[dict[str, Any]]:
    try:
        return _items(client.get(f"{ws_path}/sources"))
    except client.APIError as e:
        raise _probe_bail(e) from e


#: Types connectables connus de cette version (`SourceType` de l'API).
_SOURCE_TYPES = ("vm", "vm_scale_set", "container", "container_scale_set", "database",
                 "vpn_gateway", "registry", "load_balancer", "application_gateway", "bastion")


def _filter_type(cands: list[dict[str, Any]], type_: str | None) -> list[dict[str, Any]]:
    """Filtre par type. Un type connu (de cette version ou rendu par l'API)
    sans ressource rend une liste vide ; un type inconnu (faute de frappe)
    est refusé (code 2) avec la liste des types valides."""
    if type_ is None:
        return cands
    connus = set(_SOURCE_TYPES) | {str(c.get("type")) for c in cands}
    if type_ not in connus:
        raise _fail(tr("Unknown --type: {value} (types: {types}).").format(
            value=repr(type_), types=", ".join(sorted(connus))))
    return [c for c in cands if c.get("type") == type_]


def _find_candidate(cands: list[dict[str, Any]], ref: str, type_: str | None) -> dict[str, Any]:
    """Ressource désignée par son UUID, l'UUID de sa source ou son nom ; un nom
    porté par deux ressources (une VM et un container…) exige `--type`."""
    pool = _filter_type(cands, type_)
    if looks_like_uuid(ref):
        voulu = ref.lower()
        trouves = [c for c in pool if str(c.get("id")).lower() == voulu
                   or str((c.get("source") or {}).get("id")).lower() == voulu]
    else:
        trouves = [c for c in pool if c.get("name") == ref]
    if len(trouves) == 1:
        return trouves[0]
    if not trouves:
        if type_:
            message = tr("No connectable resource '{ref}' of type {type} in this "
                         "workspace (`cetic monitor source list`).")
        else:
            message = tr("No connectable resource '{ref}' in this workspace "
                         "(`cetic monitor source list`).")
        raise _erreur(message.format(ref=escape(ref), type=escape(str(type_))))
    types = sorted({str(c.get("type")) for c in trouves})
    if len(types) > 1:
        raise _erreur(tr("Several resources are named '{ref}' ({types}): give --type or "
                         "the UUID.").format(ref=escape(ref), types=escape(", ".join(types))))
    # Même type, même nom : --type n'y change rien, seul l'UUID désigne.
    ids = ", ".join(str(c.get("id")) for c in trouves)
    raise _erreur(tr("Several {type} resources are named '{ref}': give the UUID "
                     "({ids}).").format(type=escape(_type_label(types[0])), ref=escape(ref),
                                        ids=escape(ids)))


def _reason(c: dict[str, Any]) -> str:
    raison = c.get("reason")
    modele = _REASONS.get(str(raison))
    if modele is None:
        return str(raison) if raison else tr("not eligible")
    return modele.format(region=c.get("region"))


def _logs_cell(c: dict[str, Any]) -> str:
    s = c.get("source")
    if s is None:
        return "-"
    if c.get("type") in _LOGS_INCLUS:
        return tr("included")
    logs = s.get("logs") or {}
    if not s.get("logs_enabled") and logs.get("status") in (None, "off"):
        return tr("off") if c.get("logs_available") else "-"
    statut = str(logs.get("status") or "installing")
    texte = _LOGS_STATUS.get(statut, statut)
    total = logs.get("machines_total")
    if c.get("type") in ("vm_scale_set", "container_scale_set") and total:
        texte += f" ({logs.get('machines_active', 0)}/{total})"
    if statut == "error" and logs.get("error_code"):
        texte += f" : {logs['error_code']}"
    return texte


def _supervision(c: dict[str, Any]) -> str:
    s = c.get("source")
    if s is None:
        if c.get("eligible"):
            return tr("connectable")
        return tr("not connectable: {reason}").format(reason=_reason(c))
    statut = str(s.get("status"))
    texte = _SOURCE_STATUS.get(statut, statut)
    if s.get("stale") and s.get("stale_reason"):
        texte += f" ({_STALE.get(str(s['stale_reason']), s['stale_reason'])})"
    return texte


def _candidate_row(c: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": _type_label(c.get("type")),
        "name": escape(str(c.get("name"))),
        "id": c.get("id"),
        "region": c.get("region"),
        "instances": c.get("instance_count"),
        "supervision": escape(_supervision(c)),
        "logs": escape(_logs_cell(c)),
        "source": (c.get("source") or {}).get("id"),
    }


@source_app.command(name="list", help=tr(
    "Resources of the organization connectable to the workspace, and their state.\n\n"
    "Only the families you can read are listed, plus the ones already connected "
    "to the workspace."))
def list_sources(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(
        None, "--type", "-t",
        help=tr("vm, vm_scale_set, container, container_scale_set, database, vpn_gateway, "
                "registry, load_balancer, application_gateway, bastion (or vmss, css, db, vpn, "
                "lb, appgw)")),
    connected: bool = typer.Option(False, "--connected",
                                   help=tr("Only the resources connected to the workspace")),
) -> None:
    cands = _filter_type(_candidates(_workspace_path(workspace)), _norm_type(type_))
    if connected:
        cands = [c for c in cands if c.get("source") is not None]
    if _structured():
        render_list(cands, title="", columns=[])
        return
    rows = [_candidate_row(c) for c in cands]
    columns = [("type", "Type"), ("name", tr("Name")), ("id", "ID"), ("region", tr("Region"))]
    if any(c.get("instance_count") is not None for c in cands):
        columns.append(("instances", "Instances"))
    columns += [("supervision", tr("Monitoring")), ("logs", "Logs")]
    if connected:
        titre = tr("Connected resources ({count})")
    else:
        titre = tr("Connectable resources ({count})")
    render_list(rows, title=titre.format(count=len(rows)), columns=columns)


@source_app.command(name="get", help=tr("State of a resource: eligibility, collection, logs."))
def get_source(
    resource: str = typer.Argument(..., metavar="NAME|ID", help=_SOURCE_ARG_HELP),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(None, "--type", "-t", help=_TYPE_HELP),
) -> None:
    c = _find_candidate(_candidates(_workspace_path(workspace)), resource, _norm_type(type_))
    if _structured():
        render_one(c, title="")
        return
    s = c.get("source") or {}
    logs = s.get("logs") or {}
    champs: dict[str, Any] = {
        "type": _type_label(c.get("type")),
        tr("name"): c.get("name"),
        "id": c.get("id"),
        tr("region"): c.get("region"),
        "plan": c.get("plan"),
        "instances": c.get("instance_count"),
        tr("resource status"): c.get("status"),
        tr("monitoring"): _supervision(c),
        tr("samples per minute (estimated)"): c.get("estimated_samples_per_min"),
    }
    if s:
        champs |= {
            "source": s.get("id"),
            tr("connected at"): s.get("created_at"),
            tr("last collection"): s.get("last_collected_at"),
            tr("collection error"): (f"{s.get('error_code')}: {s.get('error_message')}"
                                     if s.get("error_code") else s.get("error_message")),
            "logs": _logs_cell(c),
            tr("logs error"): logs.get("error_message"),
        }
    render_one({k: _escaped(v) for k, v in champs.items() if v is not None},
               title=f"{_type_label(c.get('type'))} {escape(str(c.get('name')))}")
    if not c.get("logs_available") and c.get("type") in _LOGS_SANS_AGENT:
        rprint(f"[dim]{escape(_LOGS_SANS_AGENT[str(c['type'])])}[/dim]")


@source_app.command(name="connect", help=tr(
    "Connect 1 to 50 resources to an active workspace, all or nothing.\n\n"
    "The collection of the metrics starts within a minute, without an agent. "
    "The resources must be in the region of the workspace and feed no other "
    "workspace. The data sent is charged (ingestion)."))
def connect_sources(
    resources: list[str] = _SOURCES_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(
        None, "--type", "-t",
        help=tr("Type, if a name is ambiguous (applies to all the named resources)")),
) -> None:
    ws_path = _workspace_path(workspace)
    cands = _candidates(ws_path)
    voulus: dict[tuple[str, str], dict[str, Any]] = {}
    for ref in resources:
        c = _find_candidate(cands, ref, _norm_type(type_))
        voulus[(str(c.get("type")), str(c.get("id")))] = c
    deja = [c for c in voulus.values() if c.get("source") is not None]
    a_connecter = [c for c in voulus.values() if c.get("source") is None]
    refusees = [c for c in a_connecter if not c.get("eligible")]
    if refusees:
        for c in refusees:
            _err.print("[red]" + tr("{type} '{name}' not connectable: {reason}.").format(
                type=escape(_type_label(c.get("type"))), name=escape(str(c.get("name"))),
                reason=escape(_reason(c))) + "[/red]")
        raise typer.Exit(1)
    if len(a_connecter) > SOURCES_PAR_REQUETE_MAX:
        raise _fail(tr("At most {max} resources per command ({count} requested).").format(
            max=SOURCES_PAR_REQUETE_MAX, count=len(a_connecter)))
    if not _structured():
        for c in deja:
            rprint("[yellow]" + tr("Already connected to the workspace: {type} '{name}'").format(
                type=escape(_type_label(c.get("type"))), name=escape(str(c.get("name"))))
                   + "[/yellow]")
    if not a_connecter:
        if _structured():
            render_list([], title="", columns=[])
        return
    body = {"resources": [{"type": c.get("type"), "id": c.get("id")} for c in a_connecter]}
    try:
        creees = _items(client.post(f"{ws_path}/sources", json=body))
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_list(creees, title="", columns=[])
        return
    for c in a_connecter:
        rprint("[green]✓[/green] " + tr("Connected: {type} {name}").format(
            type=escape(_type_label(c.get("type"))),
            name=f"[bold]{escape(str(c.get('name')))}[/bold]"))
    rprint("[dim]" + tr("Collection within a minute at most (status activating…, then "
                        "connected): cetic monitor source list --connected") + "[/dim]")
    if any(c.get("logs_available") for c in a_connecter):
        rprint("[dim]" + tr("Agent logs (VM, containers): cetic monitor source logs NAME "
                            "--enable") + "[/dim]")


@source_app.command(name="disconnect", help=tr(
    "Disconnect a resource: the collection stops, the data received stays in "
    "the workspace until the end of its retention. Also turns off its logs."))
def disconnect_source(
    resource: str = typer.Argument(..., metavar="NAME|ID", help=_SOURCE_ARG_HELP),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(None, "--type", "-t", help=_TYPE_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws_path = _workspace_path(workspace)
    c = _find_candidate(_candidates(ws_path), resource, _norm_type(type_))
    s = c.get("source")
    libelle = f"{_type_label(c.get('type'))} '{c.get('name')}'"
    if s is None:
        raise _erreur(tr("{resource} is not connected to this workspace.").format(
            resource=escape(libelle)))
    if not yes:
        if s.get("logs_enabled"):
            question = tr("Disconnect {resource} from the workspace? Its agent logs will be "
                          "turned off and the agent removed.")
        else:
            question = tr("Disconnect {resource} from the workspace?")
        _confirm(question.format(resource=libelle))
    try:
        client.delete(f"{ws_path}/sources/{s.get('id')}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():  # 204 : aucun JSON à rendre
        rprint("[green]✓[/green] " + tr("Disconnected: {resource}").format(
            resource=escape(libelle)))


@source_app.command(name="logs", help=tr(
    "Turn on or off the agent logs of a connected resource.\n\n"
    "Only for VMs, containers and their scale sets: CCP installs an agent in "
    "each machine (Linux with systemd). The ingested logs are charged. The "
    "metrics go on in all cases."))
def source_logs(
    resource: str = typer.Argument(..., metavar="NAME|ID", help=_SOURCE_ARG_HELP),
    enable: bool = typer.Option(..., "--enable/--disable",
                                help=tr("Install the logs agent, or remove it")),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(None, "--type", "-t", help=_TYPE_HELP),
    yes: bool = typer.Option(False, "--yes", "-y", help=_YES_HELP),
) -> None:
    ws_path = _workspace_path(workspace)
    c = _find_candidate(_candidates(ws_path), resource, _norm_type(type_))
    s = c.get("source")
    libelle = f"{_type_label(c.get('type'))} '{c.get('name')}'"
    if s is None:
        raise _erreur(tr("{resource} is not connected to this workspace: "
                         "`cetic monitor source connect` first.").format(resource=escape(libelle)))
    if enable and not c.get("logs_available"):
        # Même refus que l'API (409 `monitor_logs_non_disponibles` ou
        # `monitor_logs_indisponible`), sans l'appeler.
        motif = _LOGS_SANS_AGENT.get(str(c.get("type")),
                                     tr("Agent logs are not available yet."))
        raise _erreur(tr("Agent logs not offered for {resource}. {reason}").format(
            resource=escape(libelle), reason=escape(motif)))
    if not enable and not s.get("logs_enabled"):
        if _structured():
            render_one(s, title="")
        else:
            rprint("[yellow]" + tr("Logs already off: {resource}").format(
                resource=escape(libelle)) + "[/yellow]")
        return
    if enable and not yes and not s.get("logs_enabled"):
        estimation = c.get("estimated_logs_gb_per_month")
        prix = c.get("logs_price_cents_per_gb")
        cout = ""
        if estimation and prix is not None:
            cout = " " + tr("Estimate: {volume} GB/month, about {cost} € per month.").format(
                volume=f"{estimation:g}", cost=f"{estimation * prix / 100:.2f}")
        _confirm(tr("Install the logs agent in {resource}?").format(resource=libelle) + cout)
    try:
        r = client.put(f"{ws_path}/sources/{s.get('id')}/logs", json={"enabled": enable})
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_one(r, title="")
        return
    etat = _logs_cell({**c, "source": r})
    message = tr("Logs on: {resource} ({state})") if enable else tr("Logs off: {resource} ({state})")
    rprint("[green]✓[/green] " + message.format(resource=escape(libelle), state=escape(etat)))
