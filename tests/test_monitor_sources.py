"""Tests de `cetic monitor source` — ressources connectées à un espace
(contrat cetic-cloud-platform#2223, #2226, #2307 à #2310), et du filtre par
type de `cetic monitor alert templates`."""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from cetic.main import app

WS_ID = "aaaaaaaa-1111-2222-3333-444444444444"
WS = f"/v1/monitor/workspaces/{WS_ID}"
SOURCES = f"{WS}/sources"

NOUVEAUX_TYPES = ("bastion", "vpn_gateway", "registry", "load_balancer", "application_gateway")
LIBELLES = {
    "vm": "VM", "vm_scale_set": "VM Scale Set", "container": "Container",
    "container_scale_set": "Container Scale Set", "database": "Base de données",
    "bastion": "Bastion", "vpn_gateway": "Passerelle VPN", "registry": "Registry",
    "load_balancer": "Load balancer", "application_gateway": "Application Gateway",
}
_N = iter(range(1, 10_000))


def _uuid() -> str:
    return f"dddddddd-0000-0000-0000-{next(_N):012d}"


def _source(type_: str, **kw: Any) -> dict[str, Any]:
    return {
        "id": _uuid(), "resource_type": type_, "resource_id": _uuid(), "status": "active",
        "error_message": None, "error_code": None, "last_collected_at": "2026-12-12T08:00:00Z",
        "created_at": "2026-12-12T07:00:00Z", "stale": False, "stale_reason": None,
        "logs_enabled": False, "logs": None,
    } | kw


def _cand(type_: str, name: str, *, source: dict[str, Any] | None = None,
          **kw: Any) -> dict[str, Any]:
    """Candidat tel que le rend `GET …/sources` : `logs_available` vrai pour
    les machines seules, comme l'API."""
    machine = type_ in ("vm", "vm_scale_set", "container", "container_scale_set")
    rid = _uuid()
    if source is not None:
        source = source | {"resource_id": rid}
    return {
        "type": type_, "id": rid, "name": name, "region": "RNN", "plan": None,
        "template": None, "instance_count": 2 if type_.endswith("scale_set") else None,
        "status": "active", "eligible": True, "reason": None, "source": source,
        "estimated_samples_per_min": 12,
        "estimated_logs_gb_per_month": 0.5 if machine else 0.0,
        "logs_price_cents_per_gb": 50.0, "logs_available": machine,
    } | kw


def _monitor(runner: CliRunner, *args: str, **kw: Any):
    return runner.invoke(app, ["monitor", *args], **kw)


def _src(runner: CliRunner, *args: str, **kw: Any):
    return _monitor(runner, "source", *args, "-w", WS_ID, **kw)


def _plat(r: Any) -> str:
    return " ".join(r.output.split())


def _body(route: Any) -> dict[str, Any]:
    return json.loads(route.calls.last.request.content)


# --- list -------------------------------------------------------------------


def test_list_tous_les_types_avec_libelles(runner, mock_api):
    cands = [_cand(t, f"r-{t}") for t in LIBELLES]
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=cands))
    r = _src(runner, "list")
    assert r.exit_code == 0, r.output
    for t, libelle in LIBELLES.items():
        assert f"r-{t}" in r.output
        assert libelle in r.output
    assert "Ressources connectables (10)" in r.output
    assert "LXC" not in r.output.upper()


@pytest.mark.parametrize("type_,logs", [
    ("registry", "inclus"), ("vpn_gateway", "inclus"), ("bastion", "inclus"),
    ("load_balancer", "—"), ("application_gateway", "—"), ("database", "—"),
    ("vm", "coupés"),
])
def test_list_colonne_logs_par_type(runner, mock_api, type_, logs):
    mock_api.get(SOURCES).mock(return_value=httpx.Response(
        200, json=[_cand(type_, "x", source=_source(type_))]))
    r = _src(runner, "list", "--connected")
    assert r.exit_code == 0, r.output
    ligne = next(line for line in r.output.splitlines() if " x " in line)
    assert "connectée" in ligne
    assert logs in ligne


@pytest.mark.parametrize("option,attendu", [
    ("load_balancer", "load_balancer"), ("lb", "load_balancer"),
    ("application-gateway", "application_gateway"), ("appgw", "application_gateway"),
    ("vpn", "vpn_gateway"), ("bastion", "bastion"), ("registry", "registry"),
])
def test_list_filtre_type(runner, mock_api, monkeypatch, option, attendu):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    cands = [_cand(t, f"r-{t}") for t in LIBELLES]
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=cands))
    r = _src(runner, "list", "--type", option)
    assert r.exit_code == 0, r.output
    assert [c["type"] for c in json.loads(r.output)] == [attendu]


def test_list_type_inconnu_refuse_sur_stderr(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(
        200, json=[_cand("vm", "a"), _cand("bastion", "b"), _cand("nouveau_type", "n")]))
    r = _src(runner, "list", "--type", "nat_gateway")
    assert r.exit_code == 2
    assert r.stdout == ""  # rien sur stdout : `-o json` reste lisible
    assert "--type inconnu" in " ".join(r.stderr.split())
    assert "nouveau_type" in r.stderr  # type rendu par l'API, inconnu de la CLI


@pytest.mark.parametrize("type_", ["bastion", "lb"])
def test_list_type_connu_sans_ressource_rend_une_liste_vide(runner, mock_api, monkeypatch, type_):
    """Un type valide sans ressource n'est pas une erreur : `[]`, code 0."""
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("vm", "a")]))
    r = _src(runner, "list", "--type", type_)
    assert r.exit_code == 0, r.output
    assert json.loads(r.stdout) == []


def test_list_type_rendu_par_l_api_inconnu_de_la_cli(runner, mock_api, monkeypatch):
    """Un type ajouté côté API après cette version reste filtrable."""
    monkeypatch.setenv("CCP_OUTPUT", "json")
    cands = [_cand("vm", "a"), _cand("nouveau_type", "n")]
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=cands))
    r = _src(runner, "list", "--type", "nouveau_type")
    assert r.exit_code == 0, r.output
    assert [c["name"] for c in json.loads(r.stdout)] == ["n"]


def test_list_type_par_libelle(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    cands = [_cand(t, f"r-{t}") for t in LIBELLES]
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=cands))
    r = _src(runner, "list", "--type", "Passerelle VPN")
    assert r.exit_code == 0, r.output
    assert [c["type"] for c in json.loads(r.stdout)] == ["vpn_gateway"]


def test_list_raisons_et_etats(runner, mock_api):
    cands = [
        _cand("registry", "loin", eligible=False, reason="other_region", region="PAR"),
        _cand("load_balancer", "neuf", eligible=False, reason="not_running"),
        _cand("bastion", "ailleurs", eligible=False, reason="connected_elsewhere"),
        _cand("vpn_gateway", "vieux", source=_source(
            "vpn_gateway", stale=True, stale_reason="no_recent_collection")),
        _cand("application_gateway", "cassé", source=_source("application_gateway", status="error")),
    ]
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=cands))
    r = _src(runner, "list")
    sortie = _plat(r)
    assert r.exit_code == 0, r.output
    assert "autre région (PAR)" in sortie
    assert "en création ou en erreur" in sortie
    assert "connectée à un autre espace" in sortie
    assert "aucune collecte depuis 5 min" in sortie
    ligne = next(line for line in r.output.splitlines() if "cassé" in line)
    assert "erreur" in ligne and "connectée" not in ligne


def test_list_refus_403_dit_par_l_api(runner, mock_api):
    mock_api.get(SOURCES).mock(return_value=httpx.Response(403, json={"detail": {
        "code": "monitor_source_non_autorisee",
        "message": "Connecter une ressource exige aussi le droit de la consulter."}}))
    r = _src(runner, "list")
    assert r.exit_code == 1
    assert "exige aussi le droit de la consulter" in _plat(r)


# --- connect ----------------------------------------------------------------


@pytest.mark.parametrize("type_", NOUVEAUX_TYPES)
def test_connect_nouveaux_types(runner, mock_api, type_):
    c = _cand(type_, "res")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[c]))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(
        201, json=[_source(type_, status="activating", resource_id=c["id"])]))
    r = _src(runner, "connect", "res")
    assert r.exit_code == 0, r.output
    assert _body(post) == {"resources": [{"type": type_, "id": c["id"]}]}
    assert f"Connectée : {LIBELLES[type_]} res" in _plat(r)
    # Pas d'agent de logs à proposer pour ces types.
    assert "source logs" not in r.output


def test_connect_plusieurs_par_nom_et_uuid_tout_ou_rien(runner, mock_api):
    a, b, c = _cand("vm", "web"), _cand("registry", "ccr"), _cand("bastion", "bas")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[a, b, c]))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[]))
    r = _src(runner, "connect", "web", b["id"], "bas", "web")
    assert r.exit_code == 0, r.output
    assert _body(post)["resources"] == [
        {"type": "vm", "id": a["id"]}, {"type": "registry", "id": b["id"]},
        {"type": "bastion", "id": c["id"]}]
    assert "source logs NOM --enable" in r.output  # la VM peut avoir des logs


def test_connect_ref_inconnue_tout_ou_rien(runner, mock_api, monkeypatch):
    """Une seule référence introuvable : rien n'est connecté, rien sur stdout."""
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(
        200, json=[_cand("vm", "web"), _cand("registry", "ccr")]))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[]))
    r = _src(runner, "connect", "web", "absente", "ccr")
    assert r.exit_code == 1
    assert not post.called
    assert r.stdout == ""
    assert "Aucune ressource connectable 'absente'" in " ".join(r.stderr.split())


def test_connect_json_rend_les_sources_creees(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    c = _cand("bastion", "bas")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[c]))
    creee = _source("bastion", status="activating", resource_id=c["id"])
    mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[creee]))
    r = _src(runner, "connect", "bas")
    assert r.exit_code == 0, r.output
    assert json.loads(r.stdout) == [creee]


def test_connect_meme_nom_meme_type_exige_l_uuid(runner, mock_api):
    a, b = _cand("vm", "web"), _cand("vm", "web")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[a, b]))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[]))
    r = _src(runner, "connect", "web", "--type", "vm")
    assert r.exit_code == 1
    sortie = _plat(r)
    assert "donnez l'UUID" in sortie and a["id"] in sortie and b["id"] in sortie
    assert "précisez --type" not in sortie
    assert not post.called


def test_connect_nom_ambigu_exige_type(runner, mock_api):
    vm, lb = _cand("vm", "front"), _cand("load_balancer", "front")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[vm, lb]))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[]))
    r = _src(runner, "connect", "front")
    assert r.exit_code == 1
    assert "précisez --type" in _plat(r)
    assert not post.called
    r = _src(runner, "connect", "front", "--type", "lb")
    assert r.exit_code == 0, r.output
    assert _body(post) == {"resources": [{"type": "load_balancer", "id": lb["id"]}]}


def test_connect_non_eligible_refuse_avant_tout_appel(runner, mock_api):
    ok = _cand("vm", "ok")
    loin = _cand("application_gateway", "gw", eligible=False, reason="other_region", region="PAR")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[ok, loin]))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[]))
    r = _src(runner, "connect", "ok", "gw")
    assert r.exit_code == 1
    assert "Application Gateway 'gw' non connectable : autre région (PAR)" in _plat(r)
    assert not post.called


def test_connect_deja_connectee_ignoree(runner, mock_api):
    deja = _cand("vpn_gateway", "vpn", source=_source("vpn_gateway"))
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[deja]))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[]))
    r = _src(runner, "connect", "vpn")
    assert r.exit_code == 0, r.output
    assert "Déjà connectée à l'espace : Passerelle VPN 'vpn'" in _plat(r)
    assert not post.called


def test_connect_plus_de_50_refuse(runner, mock_api):
    cands = [_cand("container", f"c{i}") for i in range(51)]
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=cands))
    post = mock_api.post(SOURCES).mock(return_value=httpx.Response(201, json=[]))
    r = _src(runner, "connect", *[f"c{i}" for i in range(51)])
    assert r.exit_code == 2
    assert not post.called


def test_connect_erreur_api(runner, mock_api):
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("registry", "r")]))
    mock_api.post(SOURCES).mock(return_value=httpx.Response(409, json={"detail": {
        "code": "monitor_espace_inactif",
        "message": "Les ressources se connectent à un espace actif."}}))
    r = _src(runner, "connect", "r")
    assert r.exit_code == 1
    assert "espace actif" in _plat(r)


# --- disconnect ---------------------------------------------------------------


@pytest.mark.parametrize("type_", NOUVEAUX_TYPES)
def test_disconnect_par_nom(runner, mock_api, type_):
    s = _source(type_)
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand(type_, "res", source=s)]))
    rm = mock_api.delete(f"{SOURCES}/{s['id']}").mock(return_value=httpx.Response(204))
    r = _src(runner, "disconnect", "res", "--yes")
    assert r.exit_code == 0, r.output
    assert rm.called
    assert f"Déconnectée : {LIBELLES[type_]} 'res'" in _plat(r)


def test_disconnect_par_uuid_de_source_avec_confirmation(runner, mock_api):
    s = _source("vm", logs_enabled=True)
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("vm", "web", source=s)]))
    rm = mock_api.delete(f"{SOURCES}/{s['id']}").mock(return_value=httpx.Response(204))
    r = _src(runner, "disconnect", s["id"], input="n\n")
    assert r.exit_code != 0
    assert not rm.called
    r = _src(runner, "disconnect", s["id"], input="o\n")
    assert r.exit_code == 0, r.output
    assert rm.called


def test_disconnect_non_connectee(runner, mock_api):
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("bastion", "b")]))
    r = _src(runner, "disconnect", "b", "--yes")
    assert r.exit_code == 1
    assert "n'est pas connectée" in _plat(r)


# --- logs -------------------------------------------------------------------


@pytest.mark.parametrize("type_,motif", [
    ("database", "base de données"),
    ("registry", "journal de la registry"),
    ("vpn_gateway", "changements de peers"),
    ("bastion", "journal d'audit du bastion"),
    ("load_balancer", "pas encore proposés"),
    ("application_gateway", "pas encore proposés"),
])
def test_logs_refuses_sur_un_type_sans_agent(runner, mock_api, type_, motif):
    s = _source(type_)
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand(type_, "x", source=s)]))
    put = mock_api.put(f"{SOURCES}/{s['id']}/logs").mock(return_value=httpx.Response(200, json=s))
    r = _src(runner, "logs", "x", "--enable", "--yes")
    assert r.exit_code == 1
    assert "Logs par agent non proposés" in _plat(r)
    assert motif in _plat(r)
    assert not put.called


def test_logs_plateforme_fermee(runner, mock_api):
    s = _source("vm")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(
        200, json=[_cand("vm", "web", source=s, logs_available=False)]))
    r = _src(runner, "logs", "web", "--enable", "--yes")
    assert r.exit_code == 1
    assert "pas encore disponibles" in _plat(r)


def test_logs_enable_machine(runner, mock_api):
    s = _source("vm_scale_set")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(
        200, json=[_cand("vm_scale_set", "pool", source=s)]))
    rep = s | {"logs_enabled": True, "logs": {"status": "installing", "machines_active": 0,
                                               "machines_total": 2}}
    put = mock_api.put(f"{SOURCES}/{s['id']}/logs").mock(return_value=httpx.Response(200, json=rep))
    r = _src(runner, "logs", "pool", "--enable", input="o\n")
    assert r.exit_code == 0, r.output
    assert _body(put) == {"enabled": True}
    assert "0.5 Go/mois, soit environ 0.25 € par mois" in _plat(r)  # estimation de l'API
    assert "installation… (0/2)" in _plat(r)


def test_logs_enable_confirmation_refusee(runner, mock_api):
    s = _source("vm")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("vm", "web", source=s)]))
    put = mock_api.put(f"{SOURCES}/{s['id']}/logs").mock(return_value=httpx.Response(200, json=s))
    r = _src(runner, "logs", "web", "--enable", input="n\n")
    assert r.exit_code != 0
    assert not put.called


def test_logs_enable_deja_actifs_sans_confirmation(runner, mock_api):
    """Réactiver relance les machines en échec (API idempotente) : pas de
    nouvelle question, l'agent est déjà payé."""
    s = _source("vm", logs_enabled=True,
                logs={"status": "error", "machines_active": 0, "machines_total": 1})
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("vm", "web", source=s)]))
    put = mock_api.put(f"{SOURCES}/{s['id']}/logs").mock(return_value=httpx.Response(200, json=s))
    r = _src(runner, "logs", "web", "--enable")
    assert r.exit_code == 0, r.output
    assert _body(put) == {"enabled": True}


def test_logs_refus_json_rien_sur_stdout(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    s = _source("database")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("database", "db", source=s)]))
    r = _src(runner, "logs", "db", "--enable", "--yes")
    assert r.exit_code == 1
    assert r.stdout == ""
    assert "Logs par agent non proposés" in r.stderr


def test_logs_disable(runner, mock_api):
    s = _source("container", logs_enabled=True,
                logs={"status": "active", "machines_active": 1, "machines_total": 1})
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("container", "c", source=s)]))
    rep = s | {"logs_enabled": False, "logs": {"status": "removing", "machines_active": 0,
                                                "machines_total": 1}}
    put = mock_api.put(f"{SOURCES}/{s['id']}/logs").mock(return_value=httpx.Response(200, json=rep))
    r = _src(runner, "logs", "c", "--disable")
    assert r.exit_code == 0, r.output
    assert _body(put) == {"enabled": False}
    assert "retrait…" in r.output


def test_logs_disable_deja_coupes_sans_appel(runner, mock_api):
    s = _source("registry")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("registry", "r", source=s)]))
    put = mock_api.put(f"{SOURCES}/{s['id']}/logs").mock(return_value=httpx.Response(200, json=s))
    r = _src(runner, "logs", "r", "--disable")
    assert r.exit_code == 0, r.output
    assert "déjà coupés" in r.output
    assert not put.called


def test_logs_refus_api_relaye(runner, mock_api):
    s = _source("vm")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("vm", "web", source=s)]))
    mock_api.put(f"{SOURCES}/{s['id']}/logs").mock(return_value=httpx.Response(403, json={"detail": {
        "code": "monitor_logs_non_autorise",
        "message": "Activer les logs installe un agent dans la machine."}}))
    r = _src(runner, "logs", "web", "--enable", "--yes")
    assert r.exit_code == 1
    assert "installe un agent" in _plat(r)


# --- get --------------------------------------------------------------------


def test_get_bastion(runner, mock_api):
    s = _source("bastion", error_code="read_failed", error_message="lecture impossible",
                status="error")
    mock_api.get(SOURCES).mock(return_value=httpx.Response(200, json=[_cand("bastion", "bas", source=s)]))
    r = _src(runner, "get", "bas")
    sortie = _plat(r)
    assert r.exit_code == 0, r.output
    assert "Bastion bas" in sortie
    assert "read_failed : lecture impossible" in sortie
    assert "journal d'audit du bastion" in sortie


# --- modèles d'alerte -------------------------------------------------------


def _modele(id_: str, type_: str) -> dict[str, Any]:
    return {"id": id_, "resource_type": type_, "signal": "metrics", "query": "up",
            "operator": "<", "threshold": 1, "for_seconds": 300, "severity": "critical"}


def test_templates_libelles_et_filtre(runner, mock_api):
    modeles = [_modele("vm_down", "vm"), _modele("lb_members", "load_balancer"),
               _modele("bastion_refus", "bastion"), _modele("ccks_x", "ccks_cluster")]
    mock_api.get(f"{WS}/alert-templates").mock(return_value=httpx.Response(200, json=modeles))
    r = _monitor(runner, "alert", "templates", "-w", WS_ID)
    assert r.exit_code == 0, r.output
    for libelle in ("Load balancer", "Bastion", "Cluster CCKS", "VM"):
        assert libelle in r.output
    r = _monitor(runner, "alert", "templates", "-w", WS_ID, "--type", "lb")
    assert r.exit_code == 0, r.output
    assert "lb_members" in r.output and "vm_down" not in r.output
    r = _monitor(runner, "alert", "templates", "-w", WS_ID, "--type", "nat_gateway")
    assert r.exit_code == 2
    assert "--type inconnu" in r.stderr
    # Type connu sans modèle dans la réponse : liste vide, pas une erreur.
    r = _monitor(runner, "alert", "templates", "-w", WS_ID, "--type", "registry")
    assert r.exit_code == 0, r.output
    assert "vm_down" not in r.output and "lb_members" not in r.output
    # Le libellé affiché par le tableau est accepté.
    r = _monitor(runner, "alert", "templates", "-w", WS_ID, "--type", "Load balancer")
    assert r.exit_code == 0, r.output
    assert "lb_members" in r.output and "vm_down" not in r.output
