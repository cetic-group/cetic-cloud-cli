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
    assert isinstance(r.exception, SystemExit)  # sortie voulue, pas un plantage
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


# ---------------------------------------------------------------------------
# Revue du lot 4 : chaque test ci-dessous tue une mutation qui survivait
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("reponse", "code", "supprimee"), [("y\n", 0, True), ("n\n", 1, False), ("\n", 1, False)])
def test_delete_demande_confirmation(runner, mock_api, reponse, code, supprimee):
    route = mock_api.delete(f"{BASE}/{PROBE_ID}").mock(return_value=httpx.Response(204))
    r = runner.invoke(app, ["monitor", "probe", "delete", PROBE_ID, "-w", WS_ID], input=reponse)
    assert r.exit_code == code
    assert "Ne plus surveiller" in r.output
    assert route.called is supprimee
    assert ("✓" in r.output) is supprimee


def test_delete_refuse_par_l_api(runner, mock_api):
    mock_api.delete(f"{BASE}/{PROBE_ID}").mock(
        return_value=httpx.Response(404, json={"detail": "Adresse surveillée introuvable."}))
    r = _run(runner, "delete", PROBE_ID, "-y")
    assert r.exit_code == 1
    assert isinstance(r.exception, SystemExit)  # sortie voulue, pas un plantage
    assert "Adresse surveillée introuvable." in r.output
    assert "✓" not in r.output


@pytest.mark.parametrize(("args", "corps"), [
    (["--name", "pg"], {"name": "pg"}),
    (["--target", "10.0.1.13:5432"], {"target": "10.0.1.13:5432"}),
    (["--interval", "5m"], {"interval_seconds": 300}),
    (["--enabled"], {"enabled": True}),
    (["-n", "pg", "-t", "10.0.1.13:5432", "--interval", "60"],
     {"name": "pg", "target": "10.0.1.13:5432", "interval_seconds": 60}),
])
def test_update_envoie_chaque_option(runner, mock_api, args, corps):
    route = mock_api.patch(f"{BASE}/{PROBE_ID}").mock(return_value=httpx.Response(200, json=_privee()))
    r = _run(runner, "update", PROBE_ID, *args)
    assert r.exit_code == 0, r.output
    assert _body(route) == corps
    assert "modifiée" in r.output


def test_update_refuse_par_l_api(runner, mock_api):
    mock_api.patch(f"{BASE}/{PROBE_ID}").mock(return_value=httpx.Response(409, json={"detail": {
        "code": "monitor_probe_nom_pris", "message": "Une adresse surveillée porte déjà ce nom."}}))
    r = _run(runner, "update", PROBE_ID, "--name", "pris")
    assert r.exit_code == 1 and "porte déjà ce nom" in r.output and "✓" not in r.output


def test_json_toujours_valide(runner, mock_api, monkeypatch):
    """La sortie entière est le JSON de l'API : ni « ✓ », ni phrase, ni table."""
    monkeypatch.setenv("CCP_OUTPUT", "json")
    p = _privee(tester_status="creating", tester_ips=[])
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[p]))
    mock_api.post(BASE).mock(return_value=httpx.Response(201, json=p))
    mock_api.patch(f"{BASE}/{PROBE_ID}").mock(return_value=httpx.Response(200, json=p))
    for attendu, args in [([p], ["list"]), (p, ["get", "base"]),
                          (p, ["create", "-n", "base", "-t", "10.0.1.12:5432", "--vpc", VPC_ID]),
                          (p, ["update", PROBE_ID, "--disabled"])]:
        r = _run(runner, *args)
        assert r.exit_code == 0, r.output
        assert json.loads(r.stdout) == attendu, args


@pytest.mark.parametrize(("vpcs", "message"), [
    ([], "Aucune ressource nommée 'prod'"),
    ([{"id": VPC_ID, "name": "prod"}, {"id": PROBE_ID, "name": "prod"}], "Plusieurs ressources"),
])
def test_vpc_absent_ou_ambigu_ne_cree_rien(runner, mock_api, vpcs, message):
    mock_api.get("/v1/vpcs").mock(return_value=httpx.Response(200, json=vpcs))
    route = mock_api.post(BASE).mock(return_value=httpx.Response(201, json=_privee()))
    r = _run(runner, "create", "-n", "x", "-t", "10.0.0.1:80", "-k", "tcp", "--vpc", "prod")
    assert r.exit_code == 1 and message in r.output
    assert not route.called


@pytest.mark.parametrize("url", ["https://console.exemple.fr/billing#add-card", None])
def test_402_affiche_le_lien(runner, mock_api, url):
    detail = {"code": "payment_method_required", "message": "Ajoutez une carte bancaire."}
    if url:
        detail["action_url"] = url
    mock_api.post(BASE).mock(return_value=httpx.Response(402, json={"detail": detail}))
    r = _run(runner, "create", "-n", "x", "-t", "10.0.0.1:80", "-k", "tcp", "--vpc", VPC_ID)
    assert r.exit_code == 1 and "Ajoutez une carte bancaire." in r.output
    assert (url in r.output) if url else ("→" not in r.output)


@pytest.mark.parametrize(("code", "corps", "attendu"), [
    (401, {"detail": "Token invalide"}, "cetic auth login"),
    (502, {"detail": "<html>trace interne</html>"}, "Erreur serveur (502)"),
    (503, {"detail": {"code": "x", "message": "Région indisponible."}}, "Région indisponible."),
])
def test_401_et_5xx(runner, mock_api, code, corps, attendu):
    mock_api.get(BASE).mock(return_value=httpx.Response(code, json=corps))
    r = _run(runner, "list")
    assert r.exit_code == 1 and attendu in r.output
    assert isinstance(r.exception, SystemExit)  # sortie voulue, pas un plantage
    assert "trace interne" not in r.output


@pytest.mark.parametrize(("statut", "phrase"), [
    ("error", "Testeur du VPC en erreur"), ("stopped", "Testeur du VPC arrêté"),
    ("creating", "en cours de création"), ("active", "Autorisez ces adresses")])
def test_phrase_du_testeur(runner, mock_api, statut, phrase):
    ips = [] if statut == "creating" else ["10.0.1.250"]
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[
        _privee(tester_status=statut, tester_ips=ips)]))
    r = _run(runner, "get", "base")
    assert phrase in " ".join(r.output.split())
    assert ("Autorisez ces adresses" in " ".join(r.output.split())) is (statut == "active")


def test_nom_balise_rendu_tel_quel(runner, mock_api):
    """Un nom qui ressemble à une balise de mise en forme s'affiche entier."""
    p = _privee(name="[red]db[/red]", tester_status="creating", tester_ips=[])
    mock_api.get(BASE).mock(return_value=httpx.Response(200, json=[p]))
    mock_api.patch(f"{BASE}/{PROBE_ID}").mock(return_value=httpx.Response(200, json=p))
    for args in (["list"], ["get", PROBE_ID], ["update", PROBE_ID, "--disabled"]):
        r = _run(runner, *args)
        # Titre de la fiche et ligne du nom, plus la confirmation d'`update`.
        fois = {"list": 1, "get": 2, "update": 3}[args[0]]
        assert r.output.count("[red]db[/red]") == fois, args
        if args == ["list"]:
            assert "creating" in r.output  # colonne Testeur sans adresse IP


def test_aide_de_create_annonce_le_prix(runner):
    r = runner.invoke(app, ["monitor", "probe", "create", "--help"])
    assert "Chaque adresse privée est payante" in " ".join(r.output.replace("│", " ").split())
