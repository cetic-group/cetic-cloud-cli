"""Tests de `cetic monitor alert` — règles, modèles, groupes d'actions, historique
(contrat cetic-cloud-platform#2227)."""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from cetic.main import app


WS_ID = "aaaaaaaa-1111-2222-3333-444444444444"
RULE_ID = "bbbbbbbb-1111-2222-3333-444444444444"
AG_ID = "cccccccc-1111-2222-3333-444444444444"
AG_ID2 = "dddddddd-1111-2222-3333-444444444444"
EVENT_ID = "eeeeeeee-1111-2222-3333-444444444444"
BASE = f"/v1/monitor/workspaces/{WS_ID}"
SECRET = "ccpwh_SECRET_A_NE_MONTRER_QU_UNE_FOIS"


def _rule(**kw: Any) -> dict[str, Any]:
    r = {
        "id": RULE_ID, "workspace_id": WS_ID, "name": "CPU des VM", "description": None,
        "signal": "metrics", "query": "max(ccp_resource_cpu_utilization)",
        "operator": ">", "threshold": 0.9, "for_seconds": 300,
        "evaluation_interval_seconds": 60, "severity": "warning", "labels": {},
        "enabled": True, "action_group_ids": [AG_ID], "template": None,
        "expression": "(max(ccp_resource_cpu_utilization)) > 0.9",
        "sync_status": "synced", "sync_error": None, "synced_at": "2026-12-09T10:00:00Z",
        "created_at": "2026-12-09T10:00:00Z", "updated_at": "2026-12-09T10:00:00Z",
    }
    r.update(kw)
    return r


def _ag(secret: str | None = None, **kw: Any) -> dict[str, Any]:
    ag = {
        "id": AG_ID, "workspace_id": WS_ID, "name": "astreinte", "description": None,
        "receivers": [{"type": "email", "address": "ops@exemple.fr"},
                      {"type": "webhook", "url_hint": "https://hooks.exemple.fr/…"}],
        "rule_count": 1, "created_at": "2026-12-09T10:00:00Z",
        "updated_at": "2026-12-09T10:00:00Z",
    }
    if secret:
        ag["signing_secret"] = secret
    ag.update(kw)
    return ag


TEMPLATES = [
    {"id": "vm_cpu_high", "resource_type": "vm", "signal": "metrics",
     "query": "max by (ccp_resource_name) (ccp_resource_cpu_utilization)",
     "operator": ">", "threshold": 0.9, "for_seconds": 600, "severity": "warning"},
    {"id": "app_error_logs", "resource_type": "application", "signal": "logs",
     "query": 'sum(count_over_time({ccp_resource_type="application"} |= "error" [5m]))',
     "operator": ">", "threshold": 10, "for_seconds": 0, "severity": "info"},
]


def _body(route: Any) -> dict[str, Any]:
    return json.loads(route.calls.last.request.content)


@pytest.fixture
def ws_by_name(mock_api):
    """L'espace désigné par son nom est résolu par la liste des espaces."""
    mock_api.get("/v1/monitor/workspaces").mock(
        return_value=httpx.Response(200, json=[{"id": WS_ID, "name": "prod"}])
    )
    return mock_api


# ---------------------------------------------------------------------------
# Modèles
# ---------------------------------------------------------------------------


def test_templates_par_nom_d_espace(runner, ws_by_name):
    ws_by_name.get(f"{BASE}/alert-templates").mock(
        return_value=httpx.Response(200, json=TEMPLATES))
    result = runner.invoke(app, ["monitor", "alert", "templates", "-w", "prod"])
    assert result.exit_code == 0, result.stdout
    assert "vm_cpu_high" in result.stdout
    assert "app_error_logs" in result.stdout
    assert "Alert templates (2)" in result.stdout


def test_templates_json_brut(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"{BASE}/alert-templates").mock(
        return_value=httpx.Response(200, json=TEMPLATES))
    result = runner.invoke(app, ["monitor", "alert", "templates", "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == TEMPLATES


# ---------------------------------------------------------------------------
# Règles
# ---------------------------------------------------------------------------


def test_rule_list(runner, mock_api):
    mock_api.get(f"{BASE}/alert-rules").mock(
        return_value=httpx.Response(200, json=[_rule(), _rule(id=AG_ID2, name="autre")]))
    result = runner.invoke(app, ["monitor", "alert", "rule", "list", "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert "Alert rules (2)" in result.stdout
    assert "CPU des VM" in result.stdout and "autre" in result.stdout


def test_rule_get_par_nom_affiche_sync_error(runner, mock_api):
    mock_api.get(f"{BASE}/alert-rules").mock(return_value=httpx.Response(200, json=[_rule()]))
    mock_api.get(f"{BASE}/alert-rules/{RULE_ID}").mock(return_value=httpx.Response(
        200, json=_rule(sync_status="error", sync_error="parse error at char 4")))
    result = runner.invoke(app, ["monitor", "alert", "rule", "get", "CPU des VM", "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert "Synchronization failed: parse error at char 4" in result.stdout


def test_rule_create_tous_les_champs(runner, mock_api):
    mock_api.get(f"{BASE}/action-groups").mock(
        return_value=httpx.Response(200, json=[_ag(), _ag(id=AG_ID2, name="slack")]))
    route = mock_api.post(f"{BASE}/alert-rules").mock(
        return_value=httpx.Response(201, json=_rule(sync_status="pending")))
    result = runner.invoke(app, [
        "monitor", "alert", "rule", "create", "-w", WS_ID, "--name", "CPU des VM",
        "--signal", "metrics", "--query", "max(x)", "--operator", "ge", "--threshold", "-0.5",
        "--for", "5m", "--interval", "2m", "--severity", "critical",
        "--label", "equipe=infra", "--label", "env=prod",
        "--action-group", "astreinte", "--action-group", AG_ID2,
        "--disabled", "--template", "perso", "--description", "desc",
    ])
    assert result.exit_code == 0, result.stdout
    assert _body(route) == {
        "name": "CPU des VM", "signal": "metrics", "query": "max(x)", "operator": ">=",
        "threshold": -0.5, "for_seconds": 300, "evaluation_interval_seconds": 120,
        "severity": "critical", "labels": {"equipe": "infra", "env": "prod"},
        "enabled": False, "template": "perso", "description": "desc",
        "action_group_ids": [AG_ID, AG_ID2],
    }
    assert "Rule created" in result.stdout
    assert "Synchronization in progress" in result.stdout


def test_rule_create_depuis_modele_avec_surcharge(runner, mock_api):
    mock_api.get(f"{BASE}/alert-templates").mock(
        return_value=httpx.Response(200, json=TEMPLATES))
    route = mock_api.post(f"{BASE}/alert-rules").mock(
        return_value=httpx.Response(201, json=_rule()))
    result = runner.invoke(app, [
        "monitor", "alert", "rule", "create", "-w", WS_ID, "--name", "cpu",
        "--from-template", "vm_cpu_high", "--threshold", "0.8",
    ])
    assert result.exit_code == 0, result.stdout
    t = TEMPLATES[0]
    assert _body(route) == {
        "name": "cpu", "signal": "metrics", "query": t["query"], "operator": ">",
        "threshold": 0.8, "for_seconds": 600, "severity": "warning",
        "template": "vm_cpu_high",
    }


def test_rule_create_modele_inconnu(runner, mock_api):
    mock_api.get(f"{BASE}/alert-templates").mock(
        return_value=httpx.Response(200, json=TEMPLATES))
    route = mock_api.post(f"{BASE}/alert-rules")
    result = runner.invoke(app, ["monitor", "alert", "rule", "create", "-w", WS_ID,
                                 "--name", "x", "--from-template", "nope"])
    assert result.exit_code == 2
    assert "Unknown template" in result.stderr and "vm_cpu_high" in result.stderr
    assert not route.called


@pytest.mark.parametrize("args, attendu", [
    ([], "--signal, --query, --operator, --threshold"),
    (["--signal", "traces", "--query", "q", "--operator", ">", "--threshold", "1"],
     "Invalid --signal"),
    (["--signal", "logs", "--query", "q", "--operator", "=>", "--threshold", "1"],
     "Invalid --operator"),
    (["--signal", "logs", "--query", "q", "--operator", ">", "--threshold", "nan"],
     "finite number"),
    (["--signal", "logs", "--query", "q", "--operator", ">", "--threshold", "1",
      "--for", "25h"], "--for out of range"),
    (["--signal", "logs", "--query", "q", "--operator", ">", "--threshold", "1",
      "--interval", "30s"], "--interval out of range"),
    (["--signal", "logs", "--query", "q", "--operator", ">", "--threshold", "1",
      "--for", "5 minutes"], "Invalid --for"),
    (["--signal", "logs", "--query", "q", "--operator", ">", "--threshold", "1",
      "--label", "sansegal"], "Invalid --label"),
    (["--signal", "logs", "--query", "q", "--operator", ">", "--threshold", "1",
      "--label", "a=1", "--label", "a=2"], "given twice"),
    (["--signal", "logs", "--query", "q", "--operator", ">", "--threshold", "1",
      "--severity", "fatal"], "Invalid --severity"),
])
def test_rule_create_refus_local(runner, mock_api, args, attendu):
    route = mock_api.post(f"{BASE}/alert-rules")
    result = runner.invoke(app, ["monitor", "alert", "rule", "create", "-w", WS_ID,
                                 "--name", "x", *args])
    assert result.exit_code == 2, result.stdout
    assert attendu in result.stderr
    assert not route.called


@pytest.mark.parametrize("code, status, attendu", [
    ("monitor_alert_rules_quota", 409, "100 alert rules"),
    ("monitor_alerting_unavailable", 503, "not available yet"),
])
def test_rule_create_erreurs_structurees(runner, mock_api, code, status, attendu):
    mock_api.post(f"{BASE}/alert-rules").mock(return_value=httpx.Response(
        status, json={"detail": {"code": code, "message": "brut"}}))
    result = runner.invoke(app, ["monitor", "alert", "rule", "create", "-w", WS_ID,
                                 "--name", "x", "--signal", "metrics", "--query", "up",
                                 "--operator", "<", "--threshold", "1"])
    assert result.exit_code == 1
    assert attendu in result.stdout


def test_rule_create_groupe_d_actions_inconnu(runner, mock_api):
    mock_api.get(f"{BASE}/action-groups").mock(return_value=httpx.Response(200, json=[_ag()]))
    route = mock_api.post(f"{BASE}/alert-rules")
    result = runner.invoke(app, ["monitor", "alert", "rule", "create", "-w", WS_ID,
                                 "--name", "x", "--signal", "metrics", "--query", "up",
                                 "--operator", "<", "--threshold", "1",
                                 "--action-group", "fantome"])
    assert result.exit_code == 1
    assert "fantome" in result.stdout
    assert not route.called


def test_rule_update_partiel(runner, mock_api):
    route = mock_api.patch(f"{BASE}/alert-rules/{RULE_ID}").mock(
        return_value=httpx.Response(200, json=_rule(enabled=False)))
    result = runner.invoke(app, ["monitor", "alert", "rule", "update", RULE_ID, "-w", WS_ID,
                                 "--disabled", "--threshold", "0.95", "--clear-labels",
                                 "--clear-action-groups"])
    assert result.exit_code == 0, result.stdout
    assert _body(route) == {"enabled": False, "threshold": 0.95, "labels": {},
                            "action_group_ids": []}
    assert "Rule modified" in result.stdout


def test_rule_update_sans_signal(runner):
    """Le signal est immuable (contrat) : pas d'option --signal à la modification."""
    result = runner.invoke(app, ["monitor", "alert", "rule", "update", RULE_ID, "-w", WS_ID,
                                 "--signal", "logs"])
    assert result.exit_code == 2


def test_rule_update_rien(runner, mock_api):
    result = runner.invoke(app, ["monitor", "alert", "rule", "update", RULE_ID, "-w", WS_ID])
    assert result.exit_code == 2
    assert "Nothing to modify" in result.stderr


@pytest.mark.parametrize("args, option", [
    (["--label", "a=b", "--clear-labels"], "--clear-labels"),
    (["--action-group", AG_ID, "--clear-action-groups"], "--clear-action-groups"),
])
def test_rule_update_options_exclusives(runner, mock_api, args, option):
    route = mock_api.patch(f"{BASE}/alert-rules/{RULE_ID}")
    result = runner.invoke(app, ["monitor", "alert", "rule", "update", RULE_ID, "-w", WS_ID,
                                 *args])
    assert result.exit_code == 2
    assert "not both" in result.stderr and option in result.stderr
    assert not route.called


def test_rule_create_depuis_modele_garde_un_for_seconds_nul(runner, mock_api):
    """Revue #2269 n°3, NB2 : `for_seconds: 0` du modèle est copié (0 est une
    valeur, pas une absence)."""
    mock_api.get(f"{BASE}/alert-templates").mock(
        return_value=httpx.Response(200, json=TEMPLATES))
    route = mock_api.post(f"{BASE}/alert-rules").mock(
        return_value=httpx.Response(201, json=_rule()))
    result = runner.invoke(app, ["monitor", "alert", "rule", "create", "-w", WS_ID,
                                 "--name", "erreurs", "--from-template", "app_error_logs"])
    assert result.exit_code == 0, result.stdout
    body = _body(route)
    assert body["for_seconds"] == 0
    assert body["threshold"] == 10 and body["template"] == "app_error_logs"


def test_rule_create_depuis_le_modele_database_down(runner, mock_api):
    """Revue #2269 n°6, point 3 : modèle des bases DBaaS connectées ; la
    condition (requête, `<`, 1, 5 min, critical) est copiée telle quelle."""
    modele = {"id": "database_down", "resource_type": "database", "signal": "metrics",
              "query": 'max by (ccp_resource_id, ccp_resource_name) (ccp_resource_up{ccp_resource_type="database"})',
              "operator": "<", "threshold": 1, "for_seconds": 300, "severity": "critical"}
    mock_api.get(f"{BASE}/alert-templates").mock(
        return_value=httpx.Response(200, json=[*TEMPLATES, modele]))
    route = mock_api.post(f"{BASE}/alert-rules").mock(
        return_value=httpx.Response(201, json=_rule()))
    result = runner.invoke(app, ["monitor", "alert", "rule", "create", "-w", WS_ID,
                                 "--name", "base arrêtée", "--from-template", "database_down"])
    assert result.exit_code == 0, result.stdout
    body = _body(route)
    assert body["template"] == "database_down" and body["query"] == modele["query"]
    assert (body["operator"], body["threshold"], body["for_seconds"], body["severity"]) == ("<", 1, 300, "critical")


def test_rule_delete(runner, mock_api):
    route = mock_api.delete(f"{BASE}/alert-rules/{RULE_ID}").mock(
        return_value=httpx.Response(204))
    result = runner.invoke(app, ["monitor", "alert", "rule", "delete", RULE_ID, "-w", WS_ID,
                                 "--yes"])
    assert result.exit_code == 0, result.stdout
    assert route.called
    assert "Rule deleted" in result.stdout


def test_rule_delete_annule(runner, mock_api):
    route = mock_api.delete(f"{BASE}/alert-rules/{RULE_ID}")
    result = runner.invoke(app, ["monitor", "alert", "rule", "delete", RULE_ID, "-w", WS_ID],
                           input="n\n")
    assert result.exit_code != 0
    assert not route.called


# ---------------------------------------------------------------------------
# Groupes d'actions
# ---------------------------------------------------------------------------


def test_ag_list(runner, mock_api):
    mock_api.get(f"{BASE}/action-groups").mock(return_value=httpx.Response(200, json=[_ag()]))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "list", "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert "email ops@exemple.fr" in result.stdout
    assert "webhook https://hooks.exemple.fr/…" in result.stdout


def test_ag_get_par_nom(runner, mock_api):
    mock_api.get(f"{BASE}/action-groups").mock(return_value=httpx.Response(200, json=[_ag()]))
    mock_api.get(f"{BASE}/action-groups/{AG_ID}").mock(
        return_value=httpx.Response(200, json=_ag()))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "get", "astreinte",
                                 "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert "ops@exemple.fr" in result.stdout


def test_ag_create_affiche_le_secret_une_fois(runner, mock_api):
    route = mock_api.post(f"{BASE}/action-groups").mock(
        return_value=httpx.Response(201, json=_ag(secret=SECRET)))
    result = runner.invoke(app, [
        "monitor", "alert", "action-group", "create", "-w", WS_ID, "--name", "astreinte",
        "--email", "ops@exemple.fr", "--webhook", "https://hooks.exemple.fr/ccp",
        "--slack", "https://hooks.slack.com/services/T/B/x",
        "--teams", "https://x.webhook.office.com/webhookb2/y", "--description", "d",
    ])
    assert result.exit_code == 0, result.stdout
    assert _body(route) == {
        "name": "astreinte", "description": "d",
        "receivers": [
            {"type": "email", "address": "ops@exemple.fr"},
            {"type": "webhook", "url": "https://hooks.exemple.fr/ccp"},
            {"type": "slack", "url": "https://hooks.slack.com/services/T/B/x"},
            {"type": "teams", "url": "https://x.webhook.office.com/webhookb2/y"},
        ],
    }
    # Le secret paraît une seule fois, dans le bloc d'avertissement, pas dans la table.
    assert result.stdout.count(SECRET) == 1
    assert "will never be shown again" in " ".join(result.stdout.split())
    assert f"\n{SECRET}\n" in result.stdout


def test_ag_create_json_porte_le_secret_et_avertit(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.post(f"{BASE}/action-groups").mock(
        return_value=httpx.Response(201, json=_ag(secret=SECRET)))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "create", "-w", WS_ID,
                                 "--name", "a", "--email", "ops@exemple.fr"])
    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout)["signing_secret"] == SECRET
    assert "only once" in result.stderr


def test_ag_create_sans_recepteur(runner, mock_api):
    route = mock_api.post(f"{BASE}/action-groups")
    result = runner.invoke(app, ["monitor", "alert", "action-group", "create", "-w", WS_ID,
                                 "--name", "a"])
    assert result.exit_code == 2
    assert "At least one receiver" in result.stderr
    assert not route.called


def test_ag_create_quota(runner, mock_api):
    mock_api.post(f"{BASE}/action-groups").mock(return_value=httpx.Response(
        409, json={"detail": {"code": "monitor_action_groups_quota", "message": "x"}}))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "create", "-w", WS_ID,
                                 "--name", "a", "--email", "ops@exemple.fr"])
    assert result.exit_code == 1
    assert "20 action groups" in result.stdout


def test_ag_update_remplace_les_recepteurs(runner, mock_api):
    route = mock_api.patch(f"{BASE}/action-groups/{AG_ID}").mock(
        return_value=httpx.Response(200, json=_ag()))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "update", AG_ID,
                                 "-w", WS_ID, "--name", "n", "--teams",
                                 "https://x.logic.azure.com/w"])
    assert result.exit_code == 0, result.stdout
    assert _body(route) == {"name": "n", "receivers": [
        {"type": "teams", "url": "https://x.logic.azure.com/w"}]}
    assert "Receivers replaced: 1" in result.stdout


def test_ag_update_nom_seul_ne_touche_pas_les_recepteurs(runner, mock_api):
    route = mock_api.patch(f"{BASE}/action-groups/{AG_ID}").mock(
        return_value=httpx.Response(200, json=_ag()))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "update", AG_ID,
                                 "-w", WS_ID, "--description", "x"])
    assert result.exit_code == 0, result.stdout
    assert _body(route) == {"description": "x"}


def test_ag_update_rien(runner, mock_api):
    result = runner.invoke(app, ["monitor", "alert", "action-group", "update", AG_ID,
                                 "-w", WS_ID])
    assert result.exit_code == 2


def test_ag_delete_en_usage(runner, mock_api):
    mock_api.delete(f"{BASE}/action-groups/{AG_ID}").mock(return_value=httpx.Response(
        409, json={"detail": {"code": "monitor_action_group_in_use", "message": "x"}}))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "delete", AG_ID,
                                 "-w", WS_ID, "-y"])
    assert result.exit_code == 1
    assert "used by at least one rule" in result.stdout


def test_ag_delete(runner, mock_api):
    route = mock_api.delete(f"{BASE}/action-groups/{AG_ID}").mock(
        return_value=httpx.Response(204))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "delete", AG_ID,
                                 "-w", WS_ID, "-y"])
    assert result.exit_code == 0, result.stdout
    assert route.called


def test_ag_rotate_secret(runner, mock_api):
    route = mock_api.post(f"{BASE}/action-groups/{AG_ID}/rotate-secret").mock(
        return_value=httpx.Response(200, json=_ag(secret=SECRET)))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "rotate-secret", AG_ID,
                                 "-w", WS_ID, "--yes"])
    assert result.exit_code == 0, result.stdout
    assert route.called
    assert result.stdout.count(SECRET) == 1
    assert "will never be shown again" in " ".join(result.stdout.split())
    assert f"\n{SECRET}\n" in result.stdout


def test_ag_rotate_secret_demande_confirmation(runner, mock_api):
    route = mock_api.post(f"{BASE}/action-groups/{AG_ID}/rotate-secret")
    result = runner.invoke(app, ["monitor", "alert", "action-group", "rotate-secret", AG_ID,
                                 "-w", WS_ID], input="n\n")
    assert result.exit_code != 0
    assert not route.called


def test_ag_test(runner, mock_api):
    route = mock_api.post(f"{BASE}/action-groups/{AG_ID}/test").mock(
        return_value=httpx.Response(202, json={"event_id": EVENT_ID}))
    result = runner.invoke(app, ["monitor", "alert", "action-group", "test", AG_ID,
                                 "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert route.called
    assert EVENT_ID in result.stdout
    # 202 = mise en file, pas un envoi constaté (revue #2269, nit 5).
    assert "requested" in result.stdout and "sent" not in result.stdout


# ---------------------------------------------------------------------------
# Historique
# ---------------------------------------------------------------------------


_EVENT = {
    "id": EVENT_ID, "rule_id": RULE_ID, "rule_name": "CPU des VM", "kind": "alert",
    "status": "firing", "severity": "warning",
    "alerts": [{"status": "firing", "labels": {}, "annotations": {},
                "starts_at": "2026-12-09T10:00:00Z", "ends_at": None, "fingerprint": "f"}],
    "truncated_alerts": 2, "notification_status": "partial",
    "deliveries": [
        {"type": "email", "target": "ops@exemple.fr", "status": "sent", "error": None,
         "at": "2026-12-09T10:00:01Z"},
        {"type": "webhook", "target": "https://hooks.exemple.fr/…", "status": "refused",
         "error": "adresse non globale", "at": "2026-12-09T10:00:01Z"},
    ],
    "received_at": "2026-12-09T10:00:00Z",
}


def test_history_filtres_et_page_suivante(runner, mock_api):
    mock_api.get(f"{BASE}/alert-rules").mock(return_value=httpx.Response(200, json=[_rule()]))
    route = mock_api.get(f"{BASE}/alert-events").mock(return_value=httpx.Response(
        200, json={"items": [_EVENT], "next_before": "2026-12-09T09:00:00Z"}))
    result = runner.invoke(app, ["monitor", "alert", "history", "-w", WS_ID,
                                 "--rule", "CPU des VM", "--limit", "10",
                                 "--before", "2026-12-09T11:00:00Z"])
    assert result.exit_code == 0, result.stdout
    params = route.calls.last.request.url.params
    assert params["rule_id"] == RULE_ID
    assert params["limit"] == "10"
    assert params["before"] == "2026-12-09T11:00:00Z"
    assert "partial" in result.stdout
    # La cellule des envois peut tenir sur deux lignes du tableau.
    assert "adresse non globale" in " ".join(result.stdout.replace("│", " ").split())
    assert "--before 2026-12-09T09:00:00Z" in result.stdout


def test_history_notifications_regroupees(runner, mock_api, monkeypatch):
    """Notifications non envoyées regroupées par heure (cetic-cloud-platform
    #2227, revue n°4, nit 4) : ×N, date de la dernière, maximum d'alertes."""
    monkeypatch.setenv("COLUMNS", "250")
    regroupe = {**_EVENT, "id": "g1", "alerts": [], "truncated_alerts": 25,
                "notification_status": "throttled", "deliveries": [], "occurrences": 42,
                "last_received_at": "2026-12-09T10:59:00Z"}
    seul = {k: v for k, v in _EVENT.items() if k not in ("occurrences", "last_received_at")}
    mock_api.get(f"{BASE}/alert-events").mock(return_value=httpx.Response(
        200, json={"items": [regroupe, seul], "next_before": None}))
    result = runner.invoke(app, ["monitor", "alert", "history", "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert "Notifications" in result.stdout and "Last" in result.stdout
    assert "×42" in result.stdout and "≤ 25" in result.stdout
    assert "2026-12-09T10:59:00Z" in result.stdout
    # Événement ordinaire (ou API antérieure sans le champ) : ×1, compte exact.
    assert "×1" in result.stdout and "≤ 3" not in result.stdout


def test_history_json_brut(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    payload = {"items": [_EVENT], "next_before": None}
    mock_api.get(f"{BASE}/alert-events").mock(return_value=httpx.Response(200, json=payload))
    result = runner.invoke(app, ["monitor", "alert", "history", "-w", WS_ID])
    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == payload


def test_history_limit_borne(runner, mock_api):
    result = runner.invoke(app, ["monitor", "alert", "history", "-w", WS_ID,
                                 "--limit", "500"])
    assert result.exit_code == 2


def test_espace_inconnu(runner, ws_by_name):
    result = runner.invoke(app, ["monitor", "alert", "rule", "list", "-w", "absent"])
    assert result.exit_code == 1
    assert "absent" in result.stdout
