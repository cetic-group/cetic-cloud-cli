"""Tests de `cetic monitor probe` — adresses surveillées publiques et privées
(contrat cetic-cloud-platform#2224, #2291)."""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from cetic.main import app

WS_ID = "aaaaaaaa-1111-2222-3333-444444444444"
PROBE_ID = "bbbbbbbb-1111-2222-3333-444444444444"
VPC_ID = "cccccccc-1111-2222-3333-444444444444"
BASE = f"/v1/monitor/workspaces/{WS_ID}/probes"


def _probe(**kw: Any) -> dict[str, Any]:
    return {
        "id": PROBE_ID, "name": "site", "kind": "http", "target": "https://www.exemple.fr/",
        "interval_seconds": 60, "enabled": True, "last_run_at": "2026-12-10T10:00:00Z",
        "last_ok": True, "last_error": None, "last_duration_ms": 42, "last_status_code": 200,
        "last_cert_expires_at": None, "state_since": "2026-12-10T09:00:00Z",
        "created_at": "2026-12-10T08:00:00Z", "scope": "public", "vpc_id": None,
        "tester_status": None, "tester_ips": [],
    } | kw


def _privee(**kw: Any) -> dict[str, Any]:
    return _probe(**({"name": "base", "kind": "tcp", "target": "10.0.1.12:5432", "scope": "private",
                      "vpc_id": VPC_ID, "tester_status": "active",
                      "tester_ips": ["10.0.1.250", "10.0.2.250"]} | kw))


def _body(route: Any) -> dict[str, Any]:
    return json.loads(route.calls.last.request.content)


def _run(runner, *args: str):
    return runner.invoke(app, ["monitor", "probe", *args, "-w", WS_ID])


def test_create_publique_n_envoie_ni_scope_ni_vpc(runner, mock_api):
    """Sans --vpc, la requête est celle d'avant #2291."""
    route = mock_api.post(BASE).mock(return_value=httpx.Response(201, json=_probe()))
    r = _run(runner, "create", "-n", "site", "-t", "https://www.exemple.fr")
    assert r.exit_code == 0, r.output
    assert _body(route) == {"name": "site", "kind": "http", "target": "https://www.exemple.fr"}
    assert "tester" not in r.output
    r = _run(runner, "create", "-n", "site", "-t", "https://www.exemple.fr", "--scope", "public")
    assert r.exit_code == 0 and "scope" not in _body(route)


@pytest.mark.parametrize("scope", [[], ["--scope", "private"]])
def test_create_privee_par_nom_de_vpc(runner, mock_api, scope):
    mock_api.get("/v1/vpcs").mock(return_value=httpx.Response(200, json=[{"id": VPC_ID, "name": "prod"}]))
    route = mock_api.post(BASE).mock(return_value=httpx.Response(
        201, json=_privee(last_ok=None, last_run_at=None, tester_status="creating", tester_ips=[])))
    r = _run(runner, "create", "-n", "base", "-t", "10.0.1.12:5432", "-k", "tcp",
             "--interval", "5m", "--vpc", "prod", *scope)
    assert r.exit_code == 0, r.output
    assert _body(route) == {"name": "base", "kind": "tcp", "target": "10.0.1.12:5432",
                            "interval_seconds": 300, "scope": "private", "vpc_id": VPC_ID}
    assert "en attente" in r.output and "cours de création" in r.output


@pytest.mark.parametrize("args", [
    ["--scope", "private"], ["--scope", "public", "--vpc", VPC_ID], ["--scope", "interne"],
    ["--kind", "icmp"], ["--interval", "2m"], ["--interval", "30s"],
])
def test_create_refuse_avant_tout_appel(runner, mock_api, args):
    route = mock_api.post(BASE).mock(return_value=httpx.Response(201, json=_probe()))
    r = _run(runner, "create", "-n", "x", "-t", "10.0.0.1:80", *args)
    assert r.exit_code == 2
    assert not route.called


@pytest.mark.parametrize(("code", "detail", "message"), [
    (404, "VPC introuvable.", "VPC introuvable."),
    (403, {"code": "x", "message": "Action vpc:GetVpc refusée."}, "Action vpc:GetVpc refusée."),
    (409, {"code": "monitor_private_no_dns",
           "message": "Ce VPC n'a pas de DNS privé actif. Saisissez une adresse IP et un port."},
     "Ce VPC n'a pas de DNS privé actif. Saisissez une adresse IP et un port."),
    (422, {"code": "monitor_private_outside_vpc",
           "message": "Cette adresse n'appartient à aucun VNet du VPC."},
     "Cette adresse n'appartient à aucun VNet du VPC."),
])
def test_message_de_l_api_tel_quel(runner, mock_api, code, detail, message):
    mock_api.post(BASE).mock(return_value=httpx.Response(code, json={"detail": detail}))
    r = _run(runner, "create", "-n", "x", "-t", "10.9.9.9:80", "-k", "tcp", "--vpc", VPC_ID)
    assert r.exit_code == 1
    assert f"Erreur : {message}" in " ".join(r.output.split())


def test_list_publiques_seules_sans_colonnes_de_vpc(runner, mock_api):
    # Réponse d'une API d'avant #2291 : aucun des champs privés.
    p = {k: v for k, v in _probe().items() if k not in ("scope", "vpc_id", "tester_status", "tester_ips")}
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[p]))
    r = _run(runner, "list")
    assert r.exit_code == 0, r.output
    assert "publique" in r.output and "Testeur" not in r.output


def test_list_mixte(runner, mock_api):
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[_probe(), _privee()]))
    r = _run(runner, "list")
    assert "privée" in r.output and "10.0.1.250" in r.output and "Testeur" in r.output


@pytest.mark.parametrize(("champs", "etat"), [
    ({"enabled": False}, "en pause"), ({"last_ok": None}, "en attente"), ({}, "en ligne"),
    ({"last_ok": False, "last_error": "outside_vpc"}, "hors ligne (adresse hors du VPC)"),
    ({"last_ok": None, "last_error": "tester_unavailable"}, "inconnu"),
    ({"last_ok": False, "last_error": "code_futur"}, "hors ligne (code_futur)"),
])
def test_etats(runner, mock_api, champs, etat):
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[_privee(**champs)]))
    r = _run(runner, "get", "base")
    assert r.exit_code == 0, r.output
    assert etat in r.output
    assert "Autorisez ces adresses" in r.output


def test_get_json_brut(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[_probe(), _privee(id=VPC_ID)]))
    r = _run(runner, "get", VPC_ID.upper())
    assert json.loads(r.stdout) == _privee(id=VPC_ID)


def test_update_n_envoie_que_le_demande(runner, mock_api):
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[_privee()]))
    route = mock_api.patch(f"{BASE}/{PROBE_ID}").mock(
        return_value=httpx.Response(200, json=_privee(enabled=False)))
    r = _run(runner, "update", "base", "--disabled")
    assert r.exit_code == 0, r.output
    assert _body(route) == {"enabled": False}
    assert _run(runner, "update", "base").exit_code == 2


@pytest.mark.parametrize("option", ["--scope", "--vpc", "--kind"])
def test_update_ne_propose_pas_l_immuable(runner, mock_api, option):
    assert _run(runner, "update", PROBE_ID, option, "x").exit_code == 2


def test_delete(runner, mock_api):
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[_probe()]))
    route = mock_api.delete(f"{BASE}/{PROBE_ID}").mock(return_value=httpx.Response(204))
    r = _run(runner, "delete", "site", "-y")
    assert r.exit_code == 0 and route.called
    assert _run(runner, "delete", "absente", "-y").exit_code == 1
