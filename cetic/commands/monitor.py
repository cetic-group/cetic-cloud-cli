"""cetic monitor — CCP Monitor : alertes et groupes d'actions.

Une **règle d'alerte** évalue une requête PromQL (signal `metrics`) ou LogQL
(signal `logs`) d'un espace Monitor et la compare à un seuil. Quand la
condition reste vraie pendant `--for`, l'alerte se déclenche et CCP notifie
les **groupes d'actions** de la règle (e-mail aux membres de l'organisation,
webhook signé, Slack, Teams). La règle est synchronisée de façon asynchrone :
une requête invalide donne `sync_status = error` et un `sync_error` lisible
(`cetic monitor alert rule get`).

Sous-commandes (`--workspace` accepte l'UUID ou le nom de l'espace) :
    cetic monitor alert templates --workspace WS
    cetic monitor alert rule list|get|create|update|delete --workspace WS
    cetic monitor alert action-group list|get|create|update|delete --workspace WS
    cetic monitor alert action-group rotate-secret|test ID|NOM --workspace WS
    cetic monitor alert history --workspace WS [--rule ID|NOM] [--limit N] [--before ISO]

Exemples :
    cetic monitor alert action-group create -w prod --name astreinte \\
        --email ops@exemple.fr --slack https://hooks.slack.com/services/T…/B…/…
    cetic monitor alert rule create -w prod --name "CPU des VM" \\
        --from-template vm_cpu_high --threshold 0.8 --action-group astreinte
    cetic monitor alert rule create -w prod --name erreurs --signal logs \\
        --query 'sum(count_over_time({app="api"} |= "ERROR" [5m]))' \\
        --operator '>' --threshold 10 --for 0 --severity critical
"""

from __future__ import annotations

import math
import re
from typing import Any

import typer
from rich import print as rprint
from rich.console import Console
from rich.markup import escape

from cetic import client, config
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic._resolve import looks_like_uuid, resolve_id
from cetic.commands._render import render_list, render_one

_err = Console(stderr=True)

WORKSPACES_PATH = "/v1/monitor/workspaces"

app = typer.Typer(help="CCP Monitor — alertes et groupes d'actions", no_args_is_help=True)
alert_app = typer.Typer(
    help="Alertes d'un espace Monitor : règles, groupes d'actions, historique",
    no_args_is_help=True,
)
rule_app = typer.Typer(help="Règles d'alerte (PromQL ou LogQL comparé à un seuil)",
                       no_args_is_help=True)
ag_app = typer.Typer(
    help="Groupes d'actions : qui notifier (e-mail, webhook signé, Slack, Teams)",
    no_args_is_help=True,
)
app.add_typer(alert_app, name="alert")
alert_app.add_typer(rule_app, name="rule")
alert_app.add_typer(ag_app, name="action-group")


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

_WS_OPTION_HELP = "Espace Monitor (UUID ou nom)"

# Messages par code d'erreur structuré de l'API.
_CODE_MESSAGES = {
    "monitor_alert_rules_quota": "Plafond atteint : 100 règles d'alerte par espace.",
    "monitor_action_groups_quota": "Plafond atteint : 20 groupes d'actions par espace.",
    "monitor_action_group_in_use": (
        "Ce groupe d'actions est utilisé par au moins une règle : retirez-le des règles "
        "(`cetic monitor alert rule update … --action-group …` ou `--clear-action-groups`) "
        "avant de le supprimer."
    ),
    "monitor_alerting_unavailable": (
        "Les alertes ne sont pas encore disponibles dans la région de cet espace "
        "(pile Monitor de la région pas encore à jour). Réessayez plus tard."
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
        return "Accès refusé — droits insuffisants (scope write requis pour modifier)."
    if e.status_code == 404:
        return "Introuvable (espace, règle ou groupe d'actions absent de l'organisation)."
    if e.status_code == 409:
        return f"Conflit : {e.detail}"
    if e.status_code == 422:
        return f"Données invalides : {e.detail}"
    if e.status_code >= 500:
        return f"Erreur serveur ({e.status_code}). Réessayez plus tard."
    return e.detail or f"Erreur HTTP {e.status_code}"


def _bail(e: client.APIError) -> typer.Exit:
    rprint(f"[red]Erreur : {escape(_format_api_error(e))}[/red]")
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
        rprint(f"[red]Aucun(e) {what} nommé(e) '{escape(id_or_name)}' dans cet espace.[/red]")
        raise typer.Exit(1)
    if len(matches) > 1:
        rprint(f"[red]Plusieurs {what}s nommé(e)s '{escape(id_or_name)}'. "
               "Utilisez l'UUID.[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]


def _parse_duration(value: str, option: str, lo: int, hi: int) -> int:
    """`300`, `300s`, `5m`, `1h` → secondes, bornées par le contrat."""
    m = _DURATION_RE.match(value)
    if not m:
        raise _fail(f"{option} invalide : {value!r} (attendu un nombre de secondes, "
                    "ou 30s, 5m, 1h).")
    secondes = int(m.group(1)) * _DURATION_UNITS[m.group(2).lower()]
    if not lo <= secondes <= hi:
        raise _fail(f"{option} hors bornes : {secondes} s (attendu {lo}..{hi} s).")
    return secondes


def _parse_operator(value: str) -> str:
    op = _OPERATOR_ALIASES.get(value.strip().lower(), value.strip())
    if op not in OPERATORS:
        raise _fail(f"--operator invalide : {value!r} (attendu {' '.join(OPERATORS)}, "
                    "ou gt ge lt le eq ne).")
    return op


def _parse_choice(value: str, option: str, choices: tuple[str, ...]) -> str:
    v = value.strip().lower()
    if v not in choices:
        raise _fail(f"{option} invalide : {value!r} (attendu {' | '.join(choices)}).")
    return v


def _parse_threshold(value: float) -> float:
    if not math.isfinite(value):
        raise _fail("--threshold doit être un nombre fini.")
    return value


def _parse_labels(specs: list[str]) -> dict[str, str]:
    """`--label k=v` répétable → dict. Les règles de clé sont vérifiées par l'API."""
    labels: dict[str, str] = {}
    for spec in specs:
        key, sep, val = spec.partition("=")
        key = key.strip()
        if not sep or not key:
            raise _fail(f"--label invalide : {spec!r} (attendu cle=valeur).")
        if key in labels:
            raise _fail(f"--label {key} donné deux fois.")
        labels[key] = val
    return labels


def _fmt_seconds(value: Any) -> str:
    if not isinstance(value, int):
        return "—" if value is None else str(value)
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


@alert_app.command(name="templates")
def list_templates(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Modèles de règles prêts à l'emploi (`rule create --from-template ID`)."""
    items = _fetch_templates(_ws_path(workspace))
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [
        {
            "id": t.get("id"),
            "resource_type": t.get("resource_type"),
            "signal": t.get("signal"),
            "condition": f"({t.get('query')}) {t.get('operator')} {t.get('threshold')}",
            "for": _fmt_seconds(t.get("for_seconds")),
            "severity": t.get("severity"),
        }
        for t in items
    ]
    render_list(rows, title=f"Modèles d'alerte ({len(rows)})",
                columns=[("id", "ID"), ("resource_type", "Ressource"), ("signal", "Signal"),
                         ("condition", "Condition"), ("for", "Durée"),
                         ("severity", "Sévérité")])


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
        "enabled": "oui" if r.get("enabled", True) else "non",
        "sync": r.get("sync_status"),
        "action_groups": len(r.get("action_group_ids") or []),
    }


def _show_rule(r: dict[str, Any], *, title: str) -> None:
    render_one(r, title=title)
    if _structured():
        return
    if r.get("sync_status") == "error" and r.get("sync_error"):
        rprint(f"[red]Synchronisation en erreur : {escape(str(r['sync_error']))}[/red]")
    elif r.get("sync_status") == "pending":
        rprint("[dim]Synchronisation en cours (quelques secondes) : relancez "
               "`cetic monitor alert rule get` pour lire sync_status.[/dim]")


def _action_group_ids(ws_path: str, refs: list[str]) -> list[str]:
    return [_resolve_in(f"{ws_path}/action-groups", ref, "groupe d'actions") for ref in refs]


@rule_app.command(name="list")
def list_rules(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Liste les règles d'alerte de l'espace."""
    try:
        items = _items(client.get(f"{_ws_path(workspace)}/alert-rules"))
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [_rule_row(r) for r in items]
    render_list(rows, title=f"Règles d'alerte ({len(rows)})",
                columns=[("id", "ID"), ("name", "Nom"), ("signal", "Signal"),
                         ("severity", "Sévérité"), ("expression", "Condition"),
                         ("for", "Durée"), ("enabled", "Active"), ("sync", "Synchro"),
                         ("action_groups", "Groupes")])


@rule_app.command(name="get")
def get_rule(
    rule: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Détails d'une règle (dont sync_status et sync_error)."""
    ws = _ws_path(workspace)
    rid = _resolve_in(f"{ws}/alert-rules", rule, "règle")
    try:
        r = client.get(f"{ws}/alert-rules/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    _show_rule(r, title=f"Règle {r.get('name', rid)}")


_OPT_DESCRIPTION = typer.Option(None, "--description", "-d", help="≤ 1000 caractères")
_OPT_QUERY = typer.Option(None, "--query", "-q",
                          help="Requête PromQL (metrics) ou LogQL (logs), ≤ 4096 caractères")
_OPT_OPERATOR = typer.Option(None, "--operator",
                             help="> >= < <= == != (ou gt ge lt le eq ne) ; mettre entre "
                                  "guillemets")
_OPT_THRESHOLD = typer.Option(None, "--threshold", help="Seuil (nombre fini)")
_OPT_FOR = typer.Option(None, "--for",
                        help="Durée pendant laquelle la condition doit tenir : secondes, "
                             "30s, 5m, 1h (0..24h, défaut 5m)")
_OPT_INTERVAL = typer.Option(None, "--interval",
                             help="Intervalle d'évaluation : 60s..1h (défaut 1m)")
_OPT_SEVERITY = typer.Option(None, "--severity", help="critical | warning | info (défaut warning)")
_OPT_LABEL = typer.Option([], "--label", "-l",
                          help="Label cle=valeur ajouté aux alertes (répétable, ≤ 10 ; "
                               "jamais ccp_*, alertname, severity)")
_OPT_AG = typer.Option([], "--action-group", "-a",
                       help="Groupe d'actions à notifier, UUID ou nom (répétable, ≤ 5)")
_OPT_ENABLED = typer.Option(None, "--enabled/--disabled",
                            help="Règle active, ou gardée mais retirée de l'évaluation")
_OPT_TEMPLATE = typer.Option(None, "--template", help="Modèle d'origine (informatif)")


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


@rule_app.command(name="create")
def create_rule(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help="1..100 caractères, unique dans l'espace"),
    from_template: str | None = typer.Option(
        None, "--from-template",
        help="Préremplit signal, requête, opérateur, seuil, durée et sévérité depuis un modèle "
             "(`cetic monitor alert templates`) ; les autres options l'emportent",
    ),
    signal: str | None = typer.Option(None, "--signal",
                                      help="metrics (PromQL) | logs (LogQL) ; immuable"),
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
    """Crée une règle d'alerte. La syntaxe de la requête est vérifiée à la synchronisation."""
    ws = _ws_path(workspace)
    body: dict[str, Any] = {}
    if from_template:
        modeles = _fetch_templates(ws)
        modele = next((t for t in modeles if t.get("id") == from_template), None)
        if modele is None:
            ids = ", ".join(str(t.get("id")) for t in modeles) or "aucun"
            raise _fail(f"Modèle inconnu : {from_template} (disponibles : {ids}).")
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
        raise _fail(f"Options manquantes : {', '.join(manquants)} (ou --from-template).")
    try:
        r = client.post(f"{ws}/alert-rules", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Règle créée : [bold]{escape(str(r.get('name')))}[/bold] "
               f"({r.get('id')})")
    _show_rule(r, title=f"Règle {r.get('name')}")


@rule_app.command(name="update")
def update_rule(
    rule: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str | None = typer.Option(None, "--name", "-n", help="Nouveau nom"),
    description: str | None = _OPT_DESCRIPTION,
    query: str | None = _OPT_QUERY,
    operator: str | None = _OPT_OPERATOR,
    threshold: float | None = _OPT_THRESHOLD,
    for_: str | None = _OPT_FOR,
    interval: str | None = _OPT_INTERVAL,
    severity: str | None = _OPT_SEVERITY,
    labels: list[str] = typer.Option(
        [], "--label", "-l",
        help="Label cle=valeur (répétable) : REMPLACE tous les labels de la règle",
    ),
    clear_labels: bool = typer.Option(False, "--clear-labels", help="Retire tous les labels"),
    action_groups: list[str] = typer.Option(
        [], "--action-group", "-a",
        help="Groupe d'actions, UUID ou nom (répétable) : REMPLACE la liste de la règle",
    ),
    clear_action_groups: bool = typer.Option(
        False, "--clear-action-groups", help="Retire tous les groupes d'actions de la règle",
    ),
    enabled: bool | None = _OPT_ENABLED,
    template: str | None = _OPT_TEMPLATE,
) -> None:
    """Modifie une règle (seules les options données changent ; le signal est immuable)."""
    if labels and clear_labels:
        raise _fail("--label ou --clear-labels, pas les deux.")
    if action_groups and clear_action_groups:
        raise _fail("--action-group ou --clear-action-groups, pas les deux.")
    ws = _ws_path(workspace)
    rid = _resolve_in(f"{ws}/alert-rules", rule, "règle")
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
        raise _fail("Rien à modifier : précisez au moins une option.")
    try:
        r = client.patch(f"{ws}/alert-rules/{rid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Règle modifiée : [bold]{escape(str(r.get('name')))}[/bold]")
    _show_rule(r, title=f"Règle {r.get('name')}")


@rule_app.command(name="delete")
def delete_rule(
    rule: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime une règle (l'historique de ses alertes est conservé)."""
    ws = _ws_path(workspace)
    rid = _resolve_in(f"{ws}/alert-rules", rule, "règle")
    if not yes and not typer.confirm(f"Supprimer la règle d'alerte {rule} ?"):
        raise typer.Abort()
    try:
        client.delete(f"{ws}/alert-rules/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] Règle supprimée.")


# ---------------------------------------------------------------------------
# Groupes d'actions
# ---------------------------------------------------------------------------


def _fmt_receiver(rc: dict[str, Any]) -> str:
    cible = rc.get("address") or rc.get("url_hint") or "—"
    return f"{rc.get('type')} {cible}"


def _ag_display(ag: dict[str, Any]) -> dict[str, Any]:
    """Groupe d'actions lisible en table : récepteurs aplatis, jamais le secret."""
    out = {k: v for k, v in ag.items() if k != "signing_secret"}
    out["receivers"] = " ; ".join(_fmt_receiver(rc) for rc in ag.get("receivers") or []) or "—"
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
        _err.print("[yellow]⚠ signing_secret n'est rendu qu'une seule fois : "
                   "conservez-le maintenant.[/yellow]")
        return
    rprint("\n[bold yellow]Secret de signature des webhooks (à copier maintenant — "
           "ne sera plus jamais affiché) :[/bold yellow]")
    # `print` nu : Rich replierait une valeur plus longue que le terminal, et la
    # copie emporterait un saut de ligne.
    print(secret)
    rprint("[dim]Vérifiez X-CCP-Signature (v1=HMAC-SHA256 de « <X-CCP-Timestamp>.<corps "
           "brut> ») avec ce secret. Perdu : `cetic monitor alert action-group "
           "rotate-secret`.[/dim]")


def _show_ag(ag: dict[str, Any], *, title: str) -> None:
    if _structured():
        render_one(ag, title=title)
        return
    render_one(_ag_display(ag), title=title)


_OPT_EMAIL = typer.Option([], "--email",
                          help="Adresse e-mail d'un membre de l'organisation (répétable)")
_OPT_WEBHOOK = typer.Option([], "--webhook",
                            help="URL https d'un webhook signé, port 443 ou 8443 (répétable)")
_OPT_SLACK = typer.Option([], "--slack",
                          help="URL de webhook entrant Slack (hooks.slack.com, répétable)")
_OPT_TEAMS = typer.Option([], "--teams",
                          help="URL de webhook Teams ou Workflows (répétable)")


@ag_app.command(name="list")
def list_action_groups(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Liste les groupes d'actions de l'espace."""
    try:
        items = _items(client.get(f"{_ws_path(workspace)}/action-groups"))
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [_ag_display(ag) for ag in items]
    render_list(rows, title=f"Groupes d'actions ({len(rows)})",
                columns=[("id", "ID"), ("name", "Nom"), ("receivers", "Récepteurs"),
                         ("rule_count", "Règles")])


@ag_app.command(name="get")
def get_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Détails d'un groupe d'actions (les URL ne sont jamais rendues : url_hint)."""
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, "groupe d'actions")
    try:
        ag = client.get(f"{ws}/action-groups/{agid}")
    except client.APIError as e:
        raise _bail(e) from e
    _show_ag(ag, title=f"Groupe d'actions {ag.get('name', agid)}")


@ag_app.command(name="create")
def create_action_group(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help="1..100 caractères, unique dans l'espace"),
    description: str | None = typer.Option(None, "--description", "-d"),
    emails: list[str] = _OPT_EMAIL,
    webhooks: list[str] = _OPT_WEBHOOK,
    slacks: list[str] = _OPT_SLACK,
    teams: list[str] = _OPT_TEAMS,
) -> None:
    """Crée un groupe d'actions (1 à 10 récepteurs).

    Le secret de signature des webhooks est affiché UNE SEULE FOIS.
    """
    receivers = _receivers(emails, webhooks, slacks, teams)
    if not receivers:
        raise _fail("Au moins un récepteur : --email, --webhook, --slack ou --teams.")
    body: dict[str, Any] = {"name": name, "receivers": receivers}
    if description is not None:
        body["description"] = description
    try:
        ag = client.post(f"{_ws_path(workspace)}/action-groups", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Groupe d'actions créé : "
               f"[bold]{escape(str(ag.get('name')))}[/bold] ({ag.get('id')})")
    _show_ag(ag, title=f"Groupe d'actions {ag.get('name')}")
    _reveal_secret(ag)


@ag_app.command(name="update")
def update_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str | None = typer.Option(None, "--name", "-n", help="Nouveau nom"),
    description: str | None = typer.Option(None, "--description", "-d"),
    emails: list[str] = _OPT_EMAIL,
    webhooks: list[str] = _OPT_WEBHOOK,
    slacks: list[str] = _OPT_SLACK,
    teams: list[str] = _OPT_TEAMS,
) -> None:
    """Modifie un groupe d'actions.

    Une option de récepteur REMPLACE la liste entière : redonnez tous les
    récepteurs à garder, URL comprises (l'API ne les rend jamais).
    """
    receivers = _receivers(emails, webhooks, slacks, teams)
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = name
    if description is not None:
        body["description"] = description
    if receivers:
        body["receivers"] = receivers
    if not body:
        raise _fail("Rien à modifier : précisez au moins une option.")
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, "groupe d'actions")
    try:
        ag = client.patch(f"{ws}/action-groups/{agid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Groupe d'actions modifié : "
               f"[bold]{escape(str(ag.get('name')))}[/bold]")
        if receivers:
            rprint(f"[dim]Récepteurs remplacés : {len(receivers)} désormais.[/dim]")
    _show_ag(ag, title=f"Groupe d'actions {ag.get('name')}")


@ag_app.command(name="delete")
def delete_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime un groupe d'actions (refusé s'il est encore utilisé par une règle)."""
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, "groupe d'actions")
    if not yes and not typer.confirm(f"Supprimer le groupe d'actions {action_group} ?"):
        raise typer.Abort()
    try:
        client.delete(f"{ws}/action-groups/{agid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] Groupe d'actions supprimé.")


@ag_app.command(name="rotate-secret")
def rotate_action_group_secret(
    action_group: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Régénère le secret de signature des webhooks (l'ancien cesse de signer aussitôt)."""
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, "groupe d'actions")
    if not yes and not typer.confirm(
        f"Régénérer le secret de {action_group} ? Les webhooks qui vérifient l'ancien "
        "refuseront les notifications jusqu'à leur mise à jour."
    ):
        raise typer.Abort()
    try:
        ag = client.post(f"{ws}/action-groups/{agid}/rotate-secret")
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_one(ag, title="")
    else:
        rprint(f"[green]✓[/green] Secret régénéré pour "
               f"[bold]{escape(str(ag.get('name', agid)))}[/bold].")
    _reveal_secret(ag)


@ag_app.command(name="test")
def test_action_group(
    action_group: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Demande une notification de test vers tous les récepteurs (compte dans le plafond horaire).

    L'API répond 202 : la notification est mise en file, son résultat par
    récepteur se lit ensuite dans l'historique."""
    ws = _ws_path(workspace)
    agid = _resolve_in(f"{ws}/action-groups", action_group, "groupe d'actions")
    try:
        res = client.post(f"{ws}/action-groups/{agid}/test") or {}
    except client.APIError as e:
        raise _bail(e) from e
    if _structured():
        render_one(res, title="")
        return
    rprint(f"[green]✓[/green] Notification de test demandée (événement {res.get('event_id')}).")
    rprint(f"[dim]Résultat par récepteur : cetic monitor alert history -w {escape(workspace)}"
           "[/dim]")


# ---------------------------------------------------------------------------
# Historique
# ---------------------------------------------------------------------------


def _fmt_deliveries(deliveries: list[dict[str, Any]] | None) -> str:
    if not deliveries:
        return "—"
    return " ; ".join(f"{d.get('type')} {d.get('target')} : {d.get('status')}"
                      + (f" ({d['error']})" if d.get("error") else "")
                      for d in deliveries)


@alert_app.command(name="history")
def history(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    rule: str | None = typer.Option(None, "--rule", "-r", help="Règle (UUID ou nom)"),
    limit: int = typer.Option(50, "--limit", min=1, max=200, help="1..200 (défaut 50)"),
    before: str | None = typer.Option(
        None, "--before", help="Événements reçus avant cet instant ISO 8601 (page suivante)",
    ),
) -> None:
    """Historique des alertes et des tests (90 jours, du plus récent au plus ancien)."""
    ws = _ws_path(workspace)
    params: dict[str, Any] = {"limit": limit}
    if before:
        params["before"] = before
    if rule:
        params["rule_id"] = _resolve_in(f"{ws}/alert-rules", rule, "règle")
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
            "last_received_at": ev.get("last_received_at") or "—",
            "kind": ev.get("kind"),
            "rule": ev.get("rule_name") or "—",
            "status": ev.get("status"),
            "severity": ev.get("severity"),
            "alerts": f"≤ {alertes}" if occurrences > 1 else alertes,
            "occurrences": f"×{occurrences}",
            "notification": ev.get("notification_status"),
            "deliveries": _fmt_deliveries(ev.get("deliveries")),
        })
    render_list(rows, title=f"Historique des alertes ({len(rows)})",
                columns=[("received_at", "Reçu"), ("last_received_at", "Dernière"),
                         ("kind", "Type"), ("rule", "Règle"),
                         ("status", "État"), ("severity", "Sévérité"),
                         ("alerts", "Alertes"), ("occurrences", "Notifications"),
                         ("notification", "Notification"), ("deliveries", "Envois")])
    next_before = data.get("next_before") if isinstance(data, dict) else None
    if next_before:
        rprint(f"[dim]Suite : --before {escape(str(next_before))}[/dim]")
