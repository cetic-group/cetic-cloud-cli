"""cetic monitor — CCP Monitor : espaces, clés, ressources connectées, alertes et adresses surveillées.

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
from cetic.commands._render import render_list, render_one

_err = Console(stderr=True)

WORKSPACES_PATH = "/v1/monitor/workspaces"

app = typer.Typer(help="CCP Monitor — espaces, clés, ressources connectées, alertes et adresses surveillées",
                  no_args_is_help=True)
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
probe_app = typer.Typer(
    help="Adresses surveillées d'un espace Monitor, publiques ou dans un VPC",
    no_args_is_help=True,
)
app.add_typer(probe_app, name="probe")
workspace_app = typer.Typer(help="Espaces Monitor : où arrivent vos métriques, logs et traces",
                            no_args_is_help=True)
app.add_typer(workspace_app, name="workspace")
key_app = typer.Typer(help="Clés d'un espace Monitor, pour envoyer ou lire des données",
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
    type_: str | None = typer.Option(
        None, "--type", "-t",
        help="Seulement les modèles de ce type de ressource (ex. vm, database, bastion, "
             "load_balancer)"),
) -> None:
    """Modèles de règles prêts à l'emploi (`rule create --from-template ID`)."""
    items = _fetch_templates(_ws_path(workspace))
    if (voulu := _norm_type(type_)) is not None:
        connus = {str(t.get("resource_type")) for t in items}
        if voulu not in connus | set(_TYPE_LABELS):
            # Type inconnu (faute de frappe) : refusé. Un type connu sans
            # modèle rend une liste vide (code 0), pas une erreur.
            raise _fail(f"--type inconnu : {type_!r} (types des modèles : "
                        f"{', '.join(sorted(connus))}).")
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


# ---------------------------------------------------------------------------
# Adresses surveillées (#2224 publiques, #2291 privées)
# ---------------------------------------------------------------------------

PROBE_KINDS = ("http", "tcp")
PROBE_SCOPES = ("public", "private")
_PROBE_INTERVALS = (60, 300)

_PROBE_ERRORS = {
    "dns": "nom introuvable",
    "timeout": "pas de réponse",
    "connection": "connexion impossible",
    "certificate": "certificat invalide",
    "tls": "connexion sécurisée en échec",
    "http_status": "le site répond par une erreur",
    "invalid_response": "réponse HTTP invalide",
    "outside_vpc": "adresse hors du VPC",
    "no_private_dns": "plus de DNS privé dans le VPC",
    "tester_unavailable": "test impossible",
}


def _probe_bail(e: client.APIError) -> typer.Exit:
    """Message de l'API tel quel (refus, plafonds, droits)."""
    if e.status_code == 401:
        message = NON_AUTHENTIFIE
    elif e.status_code >= 500 and e.body is None:
        message = f"Erreur serveur ({e.status_code}). Réessayez plus tard."
    else:
        message = e.detail or f"Erreur HTTP {e.status_code}"
    rprint(f"[red]Erreur : {escape(message)}[/red]")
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
    rprint(f"[red]Aucune adresse surveillée '{escape(id_or_name)}' dans cet espace.[/red]")
    raise typer.Exit(1)


def _probe_id(ws_path: str, id_or_name: str) -> str:
    if looks_like_uuid(id_or_name):
        return id_or_name
    return _find_probe(ws_path, id_or_name)["id"]


def _probe_state(p: dict[str, Any]) -> str:
    if not p.get("enabled", True):
        return "en pause"
    erreur = p.get("last_error")
    if erreur == "tester_unavailable":
        return "inconnu"
    if p.get("last_ok") is None:
        return "en attente"
    if p["last_ok"]:
        return "en ligne"
    return f"hors ligne ({_PROBE_ERRORS.get(erreur, erreur)})" if erreur else "hors ligne"


def _probe_scope(p: dict[str, Any]) -> str:
    return "privée" if p.get("scope") == "private" else "publique"


def _parse_probe_interval(value: str) -> int:
    secondes = _parse_duration(value, "--interval", 60, 300)
    if secondes not in _PROBE_INTERVALS:
        raise _fail(f"--interval invalide : {value!r} (attendu 1m ou 5m).")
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
        "état": _probe_state(p),
        "depuis": p.get("state_since"),
        "dernier test": p.get("last_run_at"),
        "durée (ms)": p.get("last_duration_ms"),
        "code HTTP": p.get("last_status_code"),
        "certificat jusqu'au": p.get("last_cert_expires_at"),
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
        rprint("[yellow]Testeur du VPC en erreur : les adresses privées de ce VPC ne sont pas "
               "testées. Si cela dure, contactez le support.[/yellow]")
    elif p.get("tester_status") == "stopped":
        rprint("[yellow]Testeur du VPC arrêté : les adresses privées de ce VPC ne sont pas "
               "testées.[/yellow]")
    elif p.get("tester_ips"):
        rprint("[dim]Le test part de : " + ", ".join(p["tester_ips"])
               + ". Autorisez ces adresses dans votre pare-feu.[/dim]")
    elif p.get("tester_status") == "creating":
        rprint("[dim]Testeur du VPC en cours de création : relancez `cetic monitor probe get` "
               "pour lire ses adresses IP, à autoriser dans votre pare-feu.[/dim]")


@probe_app.command(name="list")
def list_probes(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Liste les adresses surveillées de l'espace et leur état."""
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
    columns = [("id", "ID"), ("name", "Nom"), ("target", "Adresse"), ("scope", "Portée"),
               ("interval", "Fréquence"), ("state", "État"), ("since", "Depuis")]
    if any(p.get("scope") == "private" for p in items):
        columns += [("vpc", "VPC"), ("tester", "Testeur")]
    render_list(rows, title=f"Adresses surveillées ({len(rows)})", columns=columns)


@probe_app.command(name="get")
def get_probe(
    probe: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
) -> None:
    """Détails d'une adresse surveillée : dernier test, testeur du VPC."""
    p = _find_probe(_ws_path(workspace), probe)
    _show_probe(p, title=f"Adresse surveillée {p.get('name')}")


@probe_app.command(name="create")
def create_probe(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help="1..100 caractères, unique dans l'espace"),
    target: str = typer.Option(
        ..., "--target", "-t", help="https://… ou http://… (kind http), hôte:port (kind tcp)"),
    kind: str = typer.Option("http", "--kind", "-k", help="http | tcp ; immuable"),
    interval: str | None = typer.Option(None, "--interval", help="1m (défaut) ou 5m"),
    scope: str | None = typer.Option(
        None, "--scope", help="public (défaut, depuis Internet) | private (depuis un VPC) ; immuable"),
    vpc: str | None = typer.Option(
        None, "--vpc", help="VPC d'où tester une adresse privée, UUID ou nom ; implique "
                            "--scope private ; immuable"),
) -> None:
    """Surveille une adresse, publique ou privée.

    Une adresse privée (`--vpc`) est testée depuis l'intérieur du VPC, par un
    testeur créé avec la première adresse. Chaque adresse privée est payante :
    la première d'un VPC, testeur compris, puis chacune des suivantes. Droit
    de consulter le VPC requis.
    """
    body: dict[str, Any] = {"name": name, "target": target,
                            "kind": _parse_choice(kind, "--kind", PROBE_KINDS)}
    if interval is not None:
        body["interval_seconds"] = _parse_probe_interval(interval)
    if scope is not None:
        scope = _parse_choice(scope, "--scope", PROBE_SCOPES)
    if scope == "private" and vpc is None:
        raise _fail("--scope private demande un VPC : ajoutez --vpc.")
    if scope == "public" and vpc is not None:
        raise _fail("--vpc ne vaut que pour une adresse privée (--scope private).")
    ws = _ws_path(workspace)
    if vpc is not None:
        body |= {"scope": "private", "vpc_id": resolve_id("/v1/vpcs", vpc)}
    try:
        p = client.post(f"{ws}/probes", json=body)
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Adresse surveillée : "
               f"[bold]{escape(str(p.get('name')))}[/bold] ({p.get('id')})")
    _show_probe(p, title=f"Adresse surveillée {p.get('name')}")


@probe_app.command(name="update")
def update_probe(
    probe: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str | None = typer.Option(None, "--name", "-n", help="Nouveau nom"),
    target: str | None = typer.Option(None, "--target", "-t",
                                      help="Nouvelle adresse (efface le dernier résultat)"),
    interval: str | None = typer.Option(None, "--interval", help="1m ou 5m"),
    enabled: bool | None = typer.Option(
        None, "--enabled/--disabled",
        help="Reprendre, ou mettre en pause (une adresse privée en pause reste facturée)"),
) -> None:
    """Modifie une adresse surveillée, la met en pause ou la reprend.

    Le type, la portée et le VPC ne changent pas : supprimez puis recréez.
    """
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
        raise _fail("Rien à modifier : précisez au moins une option.")
    ws = _ws_path(workspace)
    pid = _probe_id(ws, probe)
    try:
        p = client.patch(f"{ws}/probes/{pid}", json=body)
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Adresse surveillée modifiée : "
               f"[bold]{escape(str(p.get('name')))}[/bold]")
    _show_probe(p, title=f"Adresse surveillée {p.get('name')}")


@probe_app.command(name="delete")
def delete_probe(
    probe: str = typer.Argument(..., metavar="ID|NOM"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Arrête de surveiller une adresse (les mesures déjà écrites restent)."""
    ws = _ws_path(workspace)
    pid = _probe_id(ws, probe)
    if not yes and not typer.confirm(f"Ne plus surveiller {probe} ?"):
        raise typer.Abort()
    try:
        client.delete(f"{ws}/probes/{pid}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    rprint(f"[green]✓[/green] Adresse supprimée : {escape(probe)}")


# ---------------------------------------------------------------------------
# Espaces (#2223)
# ---------------------------------------------------------------------------


def _resolve(items: list[dict[str, Any]], name: str, what: str) -> str:
    """UUID de la seule ressource de `items` qui porte ce nom."""
    matches = [it for it in items if it.get("name") == name]
    if len(matches) != 1:
        trop = " : plusieurs portent ce nom, utilisez l'UUID" if matches else " : nom introuvable"
        rprint(f"[red]{what} '{escape(name)}'{trop}.[/red]")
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
    return f"{WORKSPACES_PATH}/{_resolve(items, id_or_name, 'Espace Monitor')}"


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
        "nom": w.get("name"),
        "description": w.get("description"),
        "région": w.get("region"),
        "statut": w.get("status"),
        "erreur": w.get("error_message"),
        "point d'envoi OTLP": w.get("otlp_endpoint"),
        "rétention métriques (j)": w.get("metrics_retention_days"),
        "rétention logs (j)": w.get("logs_retention_days"),
        "rétention traces (j)": w.get("traces_retention_days"),
        "créé le": w.get("created_at"),
    }
    if (plafond := w.get("daily_cap_cents")) is not None:
        champs["plafond par jour"] = f"{plafond / 100:.2f} €"
        champs["alerte du plafond (%)"] = w.get("daily_cap_alert_pct")
    if not champs["erreur"]:
        del champs["erreur"]
    render_one({k: _escaped(v) for k, v in champs.items()},
               title=f"Espace Monitor {escape(str(w.get('name')))}")
    if w.get("daily_cap_reached"):
        rprint("[yellow]Plafond du jour atteint : les données envoyées sont refusées jusqu'à "
               "minuit UTC.[/yellow]")
    if w.get("status") == "deleting":
        rprint("[dim]Suppression en cours : elle prend plusieurs heures.[/dim]")


@workspace_app.command(name="list")
def list_workspaces() -> None:
    """Liste les espaces Monitor de l'organisation."""
    try:
        items = _items(client.get(WORKSPACES_PATH))
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [{k: _escaped(v) for k, v in w.items()} for w in items]
    render_list(rows, title=f"Espaces Monitor ({len(rows)})",
                columns=[("id", "ID"), ("name", "Nom"), ("region", "Région"),
                         ("status", "Statut"), ("created_at", "Créé le")])


@workspace_app.command(name="get")
def get_workspace(workspace: str = typer.Argument(..., metavar="ID|NOM")) -> None:
    """Détails d'un espace : statut, point d'envoi OTLP, rétentions, plafond."""
    try:
        w = client.get(_workspace_path(workspace))
    except client.APIError as e:
        raise _probe_bail(e) from e
    _show_workspace(w)


@workspace_app.command(name="create")
def create_workspace(
    name: str = typer.Option(..., "--name", "-n",
                             help="1..100 caractères, unique dans l'organisation"),
    region: str = typer.Option(..., "--region", "-r", help="Région de l'espace, ex. RNN"),
    description: str | None = _OPT_DESCRIPTION,
    metrics_retention: int | None = typer.Option(
        None, "--metrics-retention", help="Rétention des métriques, en jours (1..400, défaut 30)"),
    logs_retention: int | None = typer.Option(
        None, "--logs-retention", help="Rétention des logs, en jours (1..400, défaut 30)"),
    traces_retention: int | None = typer.Option(
        None, "--traces-retention", help="Rétention des traces, en jours (1..400, défaut 30)"),
    daily_cap: float | None = typer.Option(
        None, "--daily-cap",
        help="Plafond de dépense par jour, de 1 à 100000 euros (défaut : aucun) ; une fois atteint, les "
             "données envoyées sont refusées jusqu'à minuit UTC"),
    daily_cap_alert: int | None = typer.Option(
        None, "--daily-cap-alert", help="E-mail d'alerte à ce % du plafond (défaut 80)"),
) -> None:
    """Crée un espace Monitor. Les données envoyées sont payantes.

    L'espace est prêt quand son statut passe à `active` : les clés se créent
    ensuite (`cetic monitor key create`).
    """
    body: dict[str, Any] = {"name": name, "region": region}
    if daily_cap is not None:
        if not math.isfinite(daily_cap):
            raise _fail("--daily-cap doit être un montant en euros.")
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
        rprint(f"[green]✓[/green] Espace en cours de création : "
               f"[bold]{escape(str(w.get('name')))}[/bold] ({w.get('id')})")
    _show_workspace(w)
    if not _structured() and w.get("status") != "active":
        rprint(f"[dim]Suivre le statut : cetic monitor workspace get {w.get('id')}[/dim]")


@workspace_app.command(name="delete")
def delete_workspace(
    workspace: str = typer.Argument(..., metavar="ID|NOM"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime un espace et toutes ses données. La suppression prend plusieurs heures.

    Ses clés sont révoquées et ses ressources déconnectées aussitôt.
    """
    chemin = _workspace_path(workspace)
    if not yes:
        _confirm(f"Supprimer l'espace Monitor {workspace} et toutes ses données ? "
                 "Ses clés seront révoquées aussitôt.")
    try:
        res = client.delete(chemin) or {}
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_one(res, title="")
        return
    rprint(f"[green]✓[/green] Suppression lancée : {escape(workspace)}")
    rprint("[dim]Elle prend plusieurs heures. D'ici là, l'espace reste listé au statut "
           "deleting et son nom reste pris.[/dim]")


# ---------------------------------------------------------------------------
# Clés d'un espace (#2223, #2225)
# ---------------------------------------------------------------------------

KEY_SIGNALS = ("metrics", "logs", "traces")
KEY_KINDS = ("ingest", "read")
_KEY_KIND_LABELS = {"ingest": "ingestion", "read": "lecture"}
_KEY_ARG = typer.Argument(..., metavar="ID|NOM")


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
    key_id = _resolve(preferees or homonymes, id_or_name, "Clé")
    return key_id, next((k for k in homonymes if k.get("id") == key_id), None)


def _key_path(ws_path: str, id_or_name: str) -> str:
    return f"{ws_path}/keys/{_key_lookup(ws_path, id_or_name)[0]}"


def _key_display(k: dict[str, Any]) -> dict[str, Any]:
    """Clé lisible en table, jamais le jeton."""
    kind = str(k.get("kind") or "ingest")
    return {
        "id": k.get("id"),
        "nom": escape(str(k.get("name"))),
        "type": escape(_KEY_KIND_LABELS.get(kind, kind)),
        "signaux": ", ".join(k.get("signals") or []),
        "préfixe": escape(str(k.get("prefix"))),
        "gérée par": "CCP" if k.get("managed_by_ccp") else "vous",
        "statut": f"révoquée le {k['revoked_at']}" if k.get("revoked_at") else "active",
        "créée le": k.get("created_at"),
        "renouvelée le": k.get("rotated_at"),
        "dernier usage": k.get("last_used_at"),
    }


def _show_key(k: dict[str, Any]) -> None:
    """Fiche d'une clé, puis son jeton s'il est rendu : UNE SEULE FOIS."""
    token = k.get("token")
    if _structured():
        render_one(k, title="")
        if token:
            _err.print("[yellow]⚠ token n'est rendu qu'une seule fois : "
                       "conservez-le maintenant.[/yellow]")
        return
    render_one(_key_display(k), title=f"Clé {escape(str(k.get('name')))}")
    if token:
        rprint("\n[bold yellow]Jeton de la clé (à copier maintenant — ne sera plus jamais "
               "affiché) :[/bold yellow]")
        # `print` nu : Rich replierait le jeton sur un terminal étroit.
        print(token)
        rprint("[dim]Perdu : `cetic monitor key rotate`.[/dim]")


@key_app.command(name="list")
def list_keys(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    kind: str | None = typer.Option(None, "--kind", "-k",
                                    help="ingest (envoi) | read (lecture) ; défaut : toutes"),
) -> None:
    """Liste les clés de l'espace, les dernières révoquées comprises."""
    params = {"kind": _parse_choice(kind, "--kind", KEY_KINDS)} if kind is not None else None
    try:
        items = _items(client.get(f"{_workspace_path(workspace)}/keys", params=params))
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_list(items, title="", columns=[])
        return
    rows = [_key_display(k) for k in items]
    render_list(rows, title=f"Clés ({len(rows)})",
                columns=[("id", "ID"), ("nom", "Nom"), ("type", "Type"), ("signaux", "Signaux"),
                         ("préfixe", "Préfixe"), ("gérée par", "Gérée par"),
                         ("statut", "Statut"), ("dernier usage", "Dernier usage")])


@key_app.command(name="create")
def create_key(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    name: str = typer.Option(..., "--name", "-n", help="1..100 caractères"),
    signals: list[str] = typer.Option(
        ..., "--signals", "-s", help="metrics, logs, traces : séparés par des virgules"),
    kind: str = typer.Option(
        "ingest", "--kind", "-k",
        help="ingest (envoyer des données) | read (les lire, par exemple depuis Grafana)"),
) -> None:
    """Crée une clé sur un espace actif. Son jeton est affiché UNE SEULE FOIS.

    Une clé de lecture demande le droit de lire chacun de ses signaux.
    """
    body = {"name": name, "signals": _parse_key_signals(signals),
            "kind": _parse_choice(kind, "--kind", KEY_KINDS)}
    _printable_stdout()
    try:
        k = client.post(f"{_workspace_path(workspace)}/keys", json=body)
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Clé créée : [bold]{escape(str(k.get('name')))}[/bold] "
               f"({k.get('id')})")
    _show_key(k)


@key_app.command(name="rotate")
def rotate_key(
    key: str = _KEY_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Renouvelle une clé : nouveau jeton affiché UNE SEULE FOIS, l'ancien est refusé.

    Pour la clé des logs gérée par CCP, aucun jeton n'est affiché : CCP le
    met à jour lui-même dans vos machines.
    """
    chemin = _key_path(_workspace_path(workspace), key)
    if not yes:
        _confirm(f"Renouveler la clé {key} ? L'ancien jeton ne marchera plus.")
    _printable_stdout()
    try:
        k = client.post(f"{chemin}/rotate")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():
        rprint(f"[green]✓[/green] Clé renouvelée : [bold]{escape(str(k.get('name')))}[/bold]")
    _show_key(k)
    # Clé gérée par CCP : 202 sans `token`.
    if not _structured() and not k.get("token"):
        rprint("[dim]Clé gérée par CCP : rien à copier, CCP met à jour vos machines. Des logs "
               "peuvent manquer le temps de cette mise à jour.[/dim]")


@key_app.command(name="revoke")
def revoke_key(
    key: str = _KEY_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Révoque une clé, définitivement : son jeton est refusé en 30 secondes au plus."""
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
            rprint(f"[yellow]⚠ Clé déjà révoquée le {escape(str(trouvee['revoked_at']))} : "
                   f"{escape(key)}[/yellow]")
        return
    if not yes:
        _confirm(f"Révoquer la clé {key} ? Son jeton ne marchera plus.")
    try:
        client.delete(f"{ws_path}/keys/{key_id}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():  # 204 : aucun JSON à rendre
        rprint(f"[green]✓[/green] Clé révoquée : {escape(key)}")


@key_app.command(name="delete")
def delete_key(
    key: str = _KEY_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime définitivement une clé RÉVOQUÉE, qui disparaît de la liste.

    Une clé active est refusée : révoquez-la d'abord (`cetic monitor key revoke`).
    Sans cette commande, une clé révoquée est retirée au bout de 30 jours.
    """
    ws_path = _workspace_path(workspace)
    key_id, _ = _key_lookup(ws_path, key, revoked=True)
    if not yes:
        _confirm(f"Supprimer définitivement la clé révoquée {key} ?")
    try:
        client.delete(f"{ws_path}/keys/revoked/{key_id}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():  # 204 : aucun JSON à rendre
        rprint(f"[green]✓[/green] Clé supprimée : {escape(key)}")


# ---------------------------------------------------------------------------
# Ressources connectées (#2223, #2226, #2307 à #2310)
# ---------------------------------------------------------------------------

source_app = typer.Typer(
    help="Ressources CCP connectées à un espace : métriques collectées sans agent",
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
    "database": "Base de données",
    "vpn_gateway": "Passerelle VPN",
    "registry": "Registry",
    "load_balancer": "Load balancer",
    "application_gateway": "Application Gateway",
    "bastion": "Bastion",
    "ccks_cluster": "Cluster CCKS",
    "probe": "Adresse surveillée",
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
    "database": "Aucun agent de logs n'est installé dans une base de données.",
    "vpn_gateway": ("Pas d'agent : les connexions, déconnexions et changements de peers "
                    "partent dans les logs de l'espace dès la connexion."),
    "registry": ("Le journal de la registry (push, pull, échecs d'accès, nettoyages) est "
                 "inclus dès la connexion, sans agent."),
    "load_balancer": "Les logs ne sont pas encore proposés pour les load balancers.",
    "application_gateway": "Les logs ne sont pas encore proposés pour les Application Gateways.",
    "bastion": ("Le journal d'audit du bastion est exporté avec ses métriques : aucun agent "
                "de logs n'est nécessaire."),
}
#: Types dont le journal part avec la connexion (colonne Logs : « inclus »).
_LOGS_INCLUS = ("vpn_gateway", "registry", "bastion")

_SOURCE_STATUS = {"activating": "activation…", "active": "connectée", "error": "erreur"}
_LOGS_STATUS = {"off": "coupés", "installing": "installation…", "active": "actifs",
                "error": "erreur", "removing": "retrait…"}
_REASONS = {
    "other_region": "autre région ({region}) que l'espace",
    "not_running": "en création ou en erreur",
    "connected_elsewhere": "connectée à un autre espace Monitor de l'organisation",
}
_STALE = {
    "workspace_inactive": "espace inactif : collecte suspendue",
    "no_recent_collection": "en attente : aucune collecte depuis 5 min",
}
SOURCES_PAR_REQUETE_MAX = 50
_SOURCE_ARG_HELP = "Nom ou UUID de la ressource (ou UUID de sa source)"
_SOURCES_ARG = typer.Argument(..., metavar="NOM|ID...", help=_SOURCE_ARG_HELP)


def _type_label(type_: Any) -> str:
    return _TYPE_LABELS.get(str(type_), str(type_))


#: Libellé affiché (« Load balancer », « Passerelle VPN ») → valeur de l'API :
#: `--type` accepte aussi ce que montrent les tableaux.
_TYPE_PAR_LIBELLE = {libelle.lower(): type_ for type_, libelle in _TYPE_LABELS.items()}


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
        raise _fail(f"--type inconnu : {type_!r} (types : {', '.join(sorted(connus))}).")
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
        de_type = f" de type {type_}" if type_ else ""
        raise _erreur(f"Aucune ressource connectable '{escape(ref)}'{escape(de_type)} dans cet "
                      "espace (`cetic monitor source list`).")
    types = sorted({str(c.get("type")) for c in trouves})
    if len(types) > 1:
        raise _erreur(f"Plusieurs ressources s'appellent '{escape(ref)}' "
                      f"({escape(', '.join(types))}) : précisez --type ou donnez l'UUID.")
    # Même type, même nom : --type n'y change rien, seul l'UUID désigne.
    ids = ", ".join(str(c.get("id")) for c in trouves)
    raise _erreur(f"Plusieurs ressources {escape(_type_label(types[0]))} s'appellent "
                  f"'{escape(ref)}' : donnez l'UUID ({escape(ids)}).")


def _reason(c: dict[str, Any]) -> str:
    raison = c.get("reason")
    modele = _REASONS.get(str(raison))
    if modele is None:
        return str(raison) if raison else "non éligible"
    return modele.format(region=c.get("region"))


def _logs_cell(c: dict[str, Any]) -> str:
    s = c.get("source")
    if s is None:
        return "—"
    if c.get("type") in _LOGS_INCLUS:
        return "inclus"
    logs = s.get("logs") or {}
    if not s.get("logs_enabled") and logs.get("status") in (None, "off"):
        return "coupés" if c.get("logs_available") else "—"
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
        return "connectable" if c.get("eligible") else f"non connectable : {_reason(c)}"
    statut = str(s.get("status"))
    texte = _SOURCE_STATUS.get(statut, statut)
    if s.get("stale") and s.get("stale_reason"):
        texte += f" ({_STALE.get(str(s['stale_reason']), s['stale_reason'])})"
    return texte


def _candidate_row(c: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": _type_label(c.get("type")),
        "nom": escape(str(c.get("name"))),
        "id": c.get("id"),
        "région": c.get("region"),
        "instances": c.get("instance_count"),
        "supervision": escape(_supervision(c)),
        "logs": escape(_logs_cell(c)),
        "source": (c.get("source") or {}).get("id"),
    }


@source_app.command(name="list")
def list_sources(
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(
        None, "--type", "-t",
        help="vm, vm_scale_set, container, container_scale_set, database, vpn_gateway, "
             "registry, load_balancer, application_gateway, bastion (ou vmss, css, db, vpn, "
             "lb, appgw)"),
    connected: bool = typer.Option(False, "--connected", help="Seulement les ressources "
                                   "connectées à l'espace"),
) -> None:
    """Ressources de l'organisation connectables à l'espace, et leur état.

    Seules les familles que vous pouvez consulter sont listées, plus celles
    déjà connectées à l'espace.
    """
    cands = _filter_type(_candidates(_workspace_path(workspace)), _norm_type(type_))
    if connected:
        cands = [c for c in cands if c.get("source") is not None]
    if _structured():
        render_list(cands, title="", columns=[])
        return
    rows = [_candidate_row(c) for c in cands]
    columns = [("type", "Type"), ("nom", "Nom"), ("id", "ID"), ("région", "Région")]
    if any(c.get("instance_count") is not None for c in cands):
        columns.append(("instances", "Instances"))
    columns += [("supervision", "Supervision"), ("logs", "Logs")]
    titre = "Ressources connectées" if connected else "Ressources connectables"
    render_list(rows, title=f"{titre} ({len(rows)})", columns=columns)


@source_app.command(name="get")
def get_source(
    resource: str = typer.Argument(..., metavar="NOM|ID", help=_SOURCE_ARG_HELP),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(None, "--type", "-t", help="Type, si le nom est ambigu"),
) -> None:
    """État d'une ressource : éligibilité, collecte, logs."""
    c = _find_candidate(_candidates(_workspace_path(workspace)), resource, _norm_type(type_))
    if _structured():
        render_one(c, title="")
        return
    s = c.get("source") or {}
    logs = s.get("logs") or {}
    champs: dict[str, Any] = {
        "type": _type_label(c.get("type")),
        "nom": c.get("name"),
        "id": c.get("id"),
        "région": c.get("region"),
        "plan": c.get("plan"),
        "instances": c.get("instance_count"),
        "statut de la ressource": c.get("status"),
        "supervision": _supervision(c),
        "échantillons par minute (estimés)": c.get("estimated_samples_per_min"),
    }
    if s:
        champs |= {
            "source": s.get("id"),
            "connectée le": s.get("created_at"),
            "dernière collecte": s.get("last_collected_at"),
            "erreur de collecte": (f"{s.get('error_code')} : {s.get('error_message')}"
                                   if s.get("error_code") else s.get("error_message")),
            "logs": _logs_cell(c),
            "erreur des logs": logs.get("error_message"),
        }
    render_one({k: _escaped(v) for k, v in champs.items() if v is not None},
               title=f"{_type_label(c.get('type'))} {escape(str(c.get('name')))}")
    if not c.get("logs_available") and c.get("type") in _LOGS_SANS_AGENT:
        rprint(f"[dim]{escape(_LOGS_SANS_AGENT[str(c['type'])])}[/dim]")


@source_app.command(name="connect")
def connect_sources(
    resources: list[str] = _SOURCES_ARG,
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(
        None, "--type", "-t",
        help="Type, si un nom est ambigu (s'applique à toutes les ressources nommées)"),
) -> None:
    """Connecte 1 à 50 ressources à un espace actif, tout ou rien.

    La collecte des métriques démarre dans la minute, sans agent. Les
    ressources doivent être dans la région de l'espace et n'alimenter aucun
    autre espace. Les données envoyées sont payantes (ingestion).
    """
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
            _err.print(f"[red]{escape(_type_label(c.get('type')))} '{escape(str(c.get('name')))}' "
                       f"non connectable : {escape(_reason(c))}.[/red]")
        raise typer.Exit(1)
    if len(a_connecter) > SOURCES_PAR_REQUETE_MAX:
        raise _fail(f"Au plus {SOURCES_PAR_REQUETE_MAX} ressources par commande "
                    f"({len(a_connecter)} demandées).")
    if not _structured():
        for c in deja:
            rprint(f"[yellow]Déjà connectée à l'espace : {escape(_type_label(c.get('type')))} "
                   f"'{escape(str(c.get('name')))}'[/yellow]")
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
        rprint(f"[green]✓[/green] Connectée : {escape(_type_label(c.get('type')))} "
               f"[bold]{escape(str(c.get('name')))}[/bold]")
    rprint("[dim]Collecte au plus tard dans la minute (statut activation…, puis connectée) : "
           "cetic monitor source list --connected[/dim]")
    if any(c.get("logs_available") for c in a_connecter):
        rprint("[dim]Logs par agent (VM, containers) : cetic monitor source logs NOM --enable[/dim]")


@source_app.command(name="disconnect")
def disconnect_source(
    resource: str = typer.Argument(..., metavar="NOM|ID", help=_SOURCE_ARG_HELP),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(None, "--type", "-t", help="Type, si le nom est ambigu"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Déconnecte une ressource : la collecte s'arrête, les données reçues restent
    dans l'espace jusqu'à la fin de leur rétention. Coupe aussi ses logs."""
    ws_path = _workspace_path(workspace)
    c = _find_candidate(_candidates(ws_path), resource, _norm_type(type_))
    s = c.get("source")
    libelle = f"{_type_label(c.get('type'))} '{c.get('name')}'"
    if s is None:
        raise _erreur(f"{escape(libelle)} n'est pas connectée à cet espace.")
    if not yes:
        suite = " Ses logs par agent seront coupés et l'agent retiré." if s.get("logs_enabled") else ""
        _confirm(f"Déconnecter {libelle} de l'espace ?{suite}")
    try:
        client.delete(f"{ws_path}/sources/{s.get('id')}")
    except client.APIError as e:
        raise _probe_bail(e) from e
    if not _structured():  # 204 : aucun JSON à rendre
        rprint(f"[green]✓[/green] Déconnectée : {escape(libelle)}")


@source_app.command(name="logs")
def source_logs(
    resource: str = typer.Argument(..., metavar="NOM|ID", help=_SOURCE_ARG_HELP),
    enable: bool = typer.Option(..., "--enable/--disable",
                                help="Installer l'agent de logs, ou le retirer"),
    workspace: str = typer.Option(..., "--workspace", "-w", help=_WS_OPTION_HELP),
    type_: str | None = typer.Option(None, "--type", "-t", help="Type, si le nom est ambigu"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Active ou coupe les logs par agent d'une ressource connectée.

    Réservé aux VM, containers et leurs scale sets : CCP installe un agent
    dans chaque machine (Linux avec systemd). Les logs ingérés sont payants.
    Les métriques continuent dans tous les cas.
    """
    ws_path = _workspace_path(workspace)
    c = _find_candidate(_candidates(ws_path), resource, _norm_type(type_))
    s = c.get("source")
    libelle = f"{_type_label(c.get('type'))} '{c.get('name')}'"
    if s is None:
        raise _erreur(f"{escape(libelle)} n'est pas connectée à cet espace : "
                      "`cetic monitor source connect` d'abord.")
    if enable and not c.get("logs_available"):
        # Même refus que l'API (409 `monitor_logs_non_disponibles` ou
        # `monitor_logs_indisponible`), sans l'appeler.
        motif = _LOGS_SANS_AGENT.get(str(c.get("type")),
                                     "Les logs par agent ne sont pas encore disponibles.")
        raise _erreur(f"Logs par agent non proposés pour {escape(libelle)}. {escape(motif)}")
    if not enable and not s.get("logs_enabled"):
        if _structured():
            render_one(s, title="")
        else:
            rprint(f"[yellow]Logs déjà coupés : {escape(libelle)}[/yellow]")
        return
    if enable and not yes and not s.get("logs_enabled"):
        estimation = c.get("estimated_logs_gb_per_month")
        prix = c.get("logs_price_cents_per_gb")
        cout = ""
        if estimation and prix is not None:
            cout = (f" Estimation : {estimation:g} Go/mois, soit environ "
                    f"{estimation * prix / 100:.2f} € par mois.")
        _confirm(f"Installer l'agent de logs dans {libelle} ?{cout}")
    try:
        r = client.put(f"{ws_path}/sources/{s.get('id')}/logs", json={"enabled": enable})
    except client.APIError as e:
        raise _probe_bail(e) from e
    if _structured():
        render_one(r, title="")
        return
    etat = _logs_cell({**c, "source": r})
    rprint(f"[green]✓[/green] Logs {'activés' if enable else 'coupés'} : {escape(libelle)} "
           f"({escape(etat)})")
