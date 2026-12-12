"""Tests de `cetic monitor workspace` et `cetic monitor key` — espaces et clés
(contrat cetic-cloud-platform#2223, #2225)."""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
import yaml
from typer.testing import CliRunner

from cetic.main import app

WS_ID = "aaaaaaaa-1111-2222-3333-444444444444"
KEY_ID = "bbbbbbbb-1111-2222-3333-444444444444"
KEY2_ID = "cccccccc-1111-2222-3333-444444444444"
WORKSPACES = "/v1/monitor/workspaces"
WS = f"{WORKSPACES}/{WS_ID}"
KEYS = f"{WS}/keys"
TOKEN = "ccp_mon_" + "x" * 43
_REVOQUEE = {"revoked_at": "2026-12-11T08:00:00Z"}


def _ws(**kw: Any) -> dict[str, Any]:
    return {
        "id": WS_ID, "name": "prod", "description": None, "region": "RNN", "status": "active",
        "error_message": None, "metrics_retention_days": 30, "logs_retention_days": 30,
        "traces_retention_days": 30, "daily_cap_cents": None, "daily_cap_alert_pct": 80,
        "daily_cap_reached_on": None, "created_at": "2026-12-10T08:00:00Z",
        "updated_at": "2026-12-10T08:00:00Z", "daily_cap_reached": False,
        "otlp_endpoint": "https://otlp.exemple.fr",
    } | kw


def _key(**kw: Any) -> dict[str, Any]:
    return {
        "id": KEY_ID, "workspace_id": WS_ID, "name": "api", "prefix": TOKEN[:16],
        "signals": ["logs", "metrics"], "created_at": "2026-12-10T08:00:00Z",
        "rotated_at": None, "revoked_at": None, "last_used_at": None,
        "managed_by_ccp": False, "kind": "ingest",
    } | kw


def _rep(code: int, corps: Any = None) -> httpx.Response:
    return httpx.Response(code) if corps is None else httpx.Response(code, json=corps)


def _body(route: Any) -> dict[str, Any]:
    return json.loads(route.calls.last.request.content)


def _monitor(runner, *args: str, **kw: Any):
    return runner.invoke(app, ["monitor", *args], **kw)


def _run(runner, *args: str, **kw: Any):
    return _monitor(runner, "key", *args, "-w", WS_ID, **kw)


def _plat(r: Any) -> str:
    return " ".join(r.output.split())


def _stderr(r: Any) -> str:
    try:
        return r.stderr
    except ValueError:  # click < 8.2 : flux mêlés
        return r.output


def _echec(r: Any, code: int = 1) -> None:
    assert r.exit_code == code, r.output
    assert isinstance(r.exception, SystemExit)  # sortie voulue, pas un plantage
    assert "✓" not in r.output


# --- Espaces ---------------------------------------------------------------


def test_workspace_create_minimal(runner, mock_api):
    route = mock_api.post(WORKSPACES).mock(return_value=_rep(202, _ws(status="creating")))
    r = _monitor(runner, "workspace", "create", "-n", "prod", "-r", "RNN")
    assert r.exit_code == 0, r.output
    assert _body(route) == {"name": "prod", "region": "RNN"}
    assert "en cours de création" in r.output and f"workspace get {WS_ID}" in _plat(r)


def test_workspace_create_toutes_options(runner, mock_api):
    route = mock_api.post(WORKSPACES).mock(return_value=_rep(202, _ws(daily_cap_cents=1999)))
    r = _monitor(runner, "workspace", "create", "-n", "prod", "-r", "RNN", "-d", "équipe",
                 "--metrics-retention", "10", "--logs-retention", "20",
                 "--traces-retention", "40", "--daily-cap", "19.99", "--daily-cap-alert", "50")
    assert r.exit_code == 0, r.output
    assert _body(route) == {
        "name": "prod", "region": "RNN", "description": "équipe", "metrics_retention_days": 10,
        "logs_retention_days": 20, "traces_retention_days": 40, "daily_cap_cents": 1999,
        "daily_cap_alert_pct": 50}
    assert "19.99 €" in r.output
    assert "Suivre le statut" not in r.output  # déjà actif


@pytest.mark.parametrize("args", [["-n", "prod"], ["-r", "RNN"],
                                  ["-n", "prod", "-r", "RNN", "--daily-cap", "nan"],
                                  ["-n", "prod", "-r", "RNN", "--daily-cap", "dix"]])
def test_workspace_create_refuse_avant_tout_appel(runner, mock_api, args):
    route = mock_api.post(WORKSPACES).mock(return_value=_rep(202, _ws()))
    _echec(_monitor(runner, "workspace", "create", *args), 2)
    assert not route.called


@pytest.mark.parametrize(("code", "detail", "attendu"), [
    (402, {"code": "payment_method_required", "message": "Ajoutez une carte.",
           "action_url": "https://console.exemple.fr/billing"},
     "Ajoutez une carte. → https://console.exemple.fr/billing"),
    (403, {"code": "x", "message": "Action refusée."}, "Action refusée."),
    (409, "Un espace porte déjà ce nom.", "Un espace porte déjà ce nom."),
    (422, [{"loc": ["body", "logs_retention_days"], "msg": "trop grand"}],
     "logs_retention_days : trop grand"),
    (429, {"code": "quota_exceeded", "message": "Quota atteint."}, "Quota atteint."),
    (503, {"code": "monitor_region_unavailable", "message": "Pas encore disponible."},
     "Pas encore disponible."),
    (401, "Token invalide", "cetic auth login"),
])
def test_workspace_create_erreurs(runner, mock_api, code, detail, attendu):
    mock_api.post(WORKSPACES).mock(return_value=_rep(code, {"detail": detail}))
    r = _monitor(runner, "workspace", "create", "-n", "prod", "-r", "RNN")
    _echec(r)
    assert attendu in _plat(r)


def test_workspace_list(runner, mock_api):
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, [
        _ws(), _ws(id=KEY_ID, name="vieux", status="deleting")]))
    r = _monitor(runner, "workspace", "list")
    assert r.exit_code == 0, r.output
    assert "Espaces Monitor (2)" in r.output
    for attendu in (WS_ID, "prod", "active", "vieux", "deleting"):
        assert attendu in r.output


@pytest.mark.parametrize("ref", ["prod", WS_ID])
def test_workspace_get(runner, mock_api, ref):
    liste = mock_api.get(WORKSPACES).mock(return_value=_rep(200, [_ws()]))
    mock_api.get(WS).mock(return_value=_rep(200, _ws()))
    r = _monitor(runner, "workspace", "get", ref)
    assert r.exit_code == 0, r.output
    assert "https://otlp.exemple.fr" in r.output
    assert "erreur" not in r.output and "plafond" not in r.output.lower()
    assert liste.called is (ref == "prod")


@pytest.mark.parametrize(("champs", "attendu"), [
    ({"status": "error", "error_message": "échec du démarrage"}, "échec du démarrage"),
    ({"status": "deleting"}, "plusieurs heures"),
    ({"daily_cap_cents": 500, "daily_cap_reached": True}, "refusées jusqu'à minuit UTC"),
])
def test_workspace_get_etats(runner, mock_api, champs, attendu):
    mock_api.get(WS).mock(return_value=_rep(200, _ws(**champs)))
    r = _monitor(runner, "workspace", "get", WS_ID)
    assert r.exit_code == 0 and attendu in _plat(r)


@pytest.mark.parametrize(("espaces", "attendu"), [
    ([], "nom introuvable"), ([_ws(), _ws(id=KEY_ID)], "utilisez l'UUID")])
@pytest.mark.parametrize("args", [
    ["workspace", "get", "prod"], ["workspace", "delete", "prod", "-y"],
    ["key", "list", "-w", "prod"], ["key", "create", "-w", "prod", "-n", "a", "-s", "logs"],
    ["key", "rotate", KEY_ID, "-y", "-w", "prod"], ["key", "revoke", KEY_ID, "-y", "-w", "prod"]])
def test_espace_absent_ou_ambigu(runner, mock_api, espaces, attendu, args):
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, espaces))
    r = _monitor(runner, *args)
    _echec(r)
    assert attendu in _plat(r)


def test_espace_absent_nom_balise(runner, mock_api):
    """Un nom qui ressemble à une balise fermante ne fait pas planter le CLI."""
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, []))
    r = _monitor(runner, "key", "list", "-w", "[/x]")
    _echec(r)
    assert "[/x]" in r.output


@pytest.mark.parametrize(("reponse", "supprime"), [("y\n", True), ("n\n", False), ("\n", False)])
def test_workspace_delete_confirme(runner, mock_api, reponse, supprime):
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, [_ws()]))
    route = mock_api.delete(WS).mock(return_value=_rep(202, {"id": WS_ID, "status": "deleting"}))
    r = _monitor(runner, "workspace", "delete", "prod", input=reponse)
    assert route.called is supprime
    if not supprime:
        _echec(r)
        return
    assert r.exit_code == 0, r.output
    assert "plusieurs heures" in _plat(r) and "deleting" in r.output


def test_workspace_delete_deja_en_cours(runner, mock_api):
    mock_api.delete(WS).mock(return_value=_rep(
        409, {"detail": "La suppression de cet espace est déjà en cours."}))
    r = _monitor(runner, "workspace", "delete", WS_ID, "-y")
    _echec(r)
    assert "déjà en cours" in r.output


# --- Clés ------------------------------------------------------------------


@pytest.mark.parametrize(("args", "corps"), [
    (["-s", "metrics,logs"], {"signals": ["metrics", "logs"], "kind": "ingest"}),
    (["--signals", "Logs, traces", "--signals", "logs", "--kind", "read"],
     {"signals": ["logs", "traces"], "kind": "read"}),
])
def test_key_create(runner, mock_api, monkeypatch, args, corps):
    monkeypatch.setenv("COLUMNS", "40")  # terminal plus étroit que le jeton
    route = mock_api.post(KEYS).mock(return_value=_rep(201, _key(token=TOKEN)))
    r = _run(runner, "create", "-n", "api", *args)
    assert r.exit_code == 0, r.output
    assert _body(route) == {"name": "api"} | corps
    # Le jeton : une fois, seul sur sa ligne, avec l'avertissement.
    assert r.output.count(TOKEN) == 1 and TOKEN in r.output.splitlines()
    assert "ne sera plus jamais affiché" in _plat(r)


@pytest.mark.parametrize("args", [
    [], ["-s", "profils"], ["-s", ""], ["-s", "logs,"], ["-s", "logs", "--kind", "admin"]])
def test_key_create_refuse_avant_tout_appel(runner, mock_api, args):
    route = mock_api.post(KEYS).mock(return_value=_rep(201, _key(token=TOKEN)))
    _echec(_run(runner, "create", "-n", "api", *args), 2)
    assert not route.called


@pytest.mark.parametrize(("code", "detail", "attendu"), [
    (409, "Les clés se créent sur un espace actif.", "Les clés se créent sur un espace actif."),
    (403, {"code": "monitor_cle_lecture_non_autorisee", "message": "Droit de lire requis."},
     "Droit de lire requis."),
    (404, "Espace introuvable.", "Espace introuvable."),
])
def test_key_create_erreurs(runner, mock_api, code, detail, attendu):
    mock_api.post(KEYS).mock(return_value=_rep(code, {"detail": detail}))
    r = _run(runner, "create", "-n", "api", "-s", "logs")
    _echec(r)
    assert f"Erreur : {attendu}" in _plat(r)


def test_key_list(runner, mock_api):
    mock_api.get(KEYS).mock(return_value=_rep(200, [
        _key(),
        _key(id=KEY2_ID, name="collecte", managed_by_ccp=True, kind="read"),
        _key(id=WS_ID, name="perdue", revoked_at="2026-12-11T08:00:00Z")]))
    r = _run(runner, "list")
    assert r.exit_code == 0, r.output
    lignes = {n: next(x for x in r.output.splitlines() if i in x)
              for n, i in (("api", KEY_ID), ("collecte", KEY2_ID), ("perdue", WS_ID))}
    assert all(x in lignes["api"] for x in ("ingestion", "vous", "active", "logs, metrics"))
    assert all(x in lignes["collecte"] for x in ("lecture", "CCP"))
    assert "révoquée le" in _plat(r) and "active" not in lignes["perdue"]


@pytest.mark.parametrize(("args", "query"), [([], ""), (["--kind", "read"], "kind=read")])
def test_key_list_filtre(runner, mock_api, args, query):
    route = mock_api.get(KEYS).mock(return_value=_rep(200, []))
    assert _run(runner, "list", *args).exit_code == 0
    assert route.calls.last.request.url.query.decode() == query
    _echec(_run(runner, "list", "--kind", "x"), 2)


def test_key_list_erreur(runner, mock_api):
    mock_api.get(KEYS).mock(return_value=_rep(502, {"detail": "<html>trace interne</html>"}))
    r = _run(runner, "list")
    _echec(r)
    assert "Erreur serveur (502)" in r.output and "trace interne" not in r.output


def test_key_rotate(runner, mock_api):
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key()]))
    route = mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(
        return_value=_rep(200, _key(token=TOKEN)))
    r = _run(runner, "rotate", "api", "-y")
    assert r.exit_code == 0 and route.called
    assert r.output.count(TOKEN) == 1 and TOKEN in r.output.splitlines()
    assert "gérée par CCP :" not in _plat(r)


def test_key_rotate_geree_logs_sans_jeton(runner, mock_api):
    """202 sans `token` : réussite, rien à copier."""
    mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(
        return_value=_rep(202, _key(managed_by_ccp=True, signals=["logs"])))
    r = _run(runner, "rotate", KEY_ID, "-y")
    assert r.exit_code == 0, r.output
    assert "rien à copier" in _plat(r) and "plus jamais" not in _plat(r)


def test_key_revoke(runner, mock_api):
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key()]))
    route = mock_api.delete(f"{KEYS}/{KEY_ID}").mock(return_value=_rep(204))
    r = _run(runner, "revoke", "api", "-y")
    assert r.exit_code == 0 and route.called and "Clé révoquée : api" in r.output


@pytest.mark.parametrize("ref", ["api", KEY_ID])
def test_key_revoke_deja_revoquee(runner, mock_api, ref):
    """Déjà révoquée (par nom ou par UUID) : rien à faire, ni confirmation, ni « ✓ »."""
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key(**_REVOQUEE)]))
    route = mock_api.delete(f"{KEYS}/{KEY_ID}").mock(return_value=_rep(204))
    r = _run(runner, "revoke", ref)  # sans -y : aucune question attendue
    assert r.exit_code == 0, r.output
    assert "déjà révoquée le 2026-12-11T08:00:00Z" in _plat(r) and "✓" not in r.output
    assert not route.called


def test_key_revoke_uuid_sans_droit_de_lister(runner, mock_api):
    mock_api.get(KEYS).mock(return_value=_rep(403, {"detail": "Action refusée."}))
    route = mock_api.delete(f"{KEYS}/{KEY_ID}").mock(return_value=_rep(204))
    r = _run(runner, "revoke", KEY_ID, "-y")
    assert r.exit_code == 0 and route.called and "Clé révoquée" in r.output


@pytest.mark.parametrize(("cles", "ref", "visee"), [
    # Par nom : la révoquée l'emporte sur l'active du même nom.
    ([_key(id=KEY2_ID), _key(**_REVOQUEE)], "api", KEY_ID),
    ([], KEY2_ID, KEY2_ID),
])
def test_key_delete(runner, mock_api, cles, ref, visee):
    mock_api.get(KEYS).mock(return_value=_rep(200, cles))
    routes = {i: mock_api.delete(f"{KEYS}/revoked/{i}").mock(return_value=_rep(204))
              for i in (KEY_ID, KEY2_ID)}
    r = _run(runner, "delete", ref, "-y")
    assert r.exit_code == 0, r.output
    assert [i for i, x in routes.items() if x.called] == [visee]
    assert f"Clé supprimée : {ref}" in r.output
    assert not any(c.request.method == "DELETE" and "/revoked/" not in c.request.url.path
                   for c in mock_api.calls)  # jamais la route de révocation


def test_key_delete_active_refusee_par_l_api(runner, mock_api):
    rep = _rep(409, {"detail": {"code": "monitor_cle_non_revoquee",
                                "message": "Révoquez la clé avant de la supprimer."}})
    route = mock_api.delete(f"{KEYS}/revoked/{KEY_ID}").mock(return_value=rep)
    r = _run(runner, "delete", KEY_ID, "-y")
    _echec(r)
    assert route.called and "Révoquez la clé avant de la supprimer." in _plat(r)


@pytest.mark.parametrize(("reponse", "fait"), [("y\n", True), ("n\n", False)])
def test_key_delete_confirmation(runner, mock_api, reponse, fait):
    route = mock_api.delete(f"{KEYS}/revoked/{KEY_ID}").mock(return_value=_rep(204))
    r = _run(runner, "delete", KEY_ID, input=reponse)
    assert route.called is fait
    if not fait:
        _echec(r)


@pytest.mark.parametrize("action", ["rotate", "revoke"])
def test_cle_geree_refusee_par_l_api(runner, mock_api, action):
    """Le CLI n'anticipe pas : l'API décide, son message est affiché."""
    rep = _rep(409, {"detail": {"code": "monitor_cle_geree", "message": "Gérée par CCP."}})
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key(managed_by_ccp=True)]))
    routes = [mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(return_value=rep),
              mock_api.delete(f"{KEYS}/{KEY_ID}").mock(return_value=rep)]
    r = _run(runner, action, KEY_ID, "-y")
    _echec(r)
    assert "Erreur : Gérée par CCP." in _plat(r)
    assert any(x.called for x in routes)


@pytest.mark.parametrize("action", ["rotate", "revoke"])
@pytest.mark.parametrize(("reponse", "fait"), [("y\n", True), ("n\n", False), ("\n", False)])
def test_cle_confirmation(runner, mock_api, action, reponse, fait):
    mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(return_value=_rep(200, _key(token=TOKEN)))
    mock_api.delete(f"{KEYS}/{KEY_ID}").mock(return_value=_rep(204))
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key()]))
    r = _run(runner, action, KEY_ID, input=reponse)
    assert any(c.request.method != "GET" for c in mock_api.calls) is fait
    if fait:
        assert r.exit_code == 0, r.output
    else:
        _echec(r)


@pytest.mark.parametrize(("cles", "visee", "message"), [
    ([], None, "nom introuvable"),
    ([_key(), _key(id=KEY2_ID)], None, "utilisez l'UUID"),
    # La clé active l'emporte sur l'ancienne, révoquée, du même nom.
    ([_key(**_REVOQUEE), _key(id=KEY2_ID)], KEY2_ID, None),
    # Seule une révoquée : l'API décide (rotate) ; revoke n'a rien à faire.
    ([_key(**_REVOQUEE)], KEY_ID, None),
])
@pytest.mark.parametrize("action", ["rotate", "revoke"])
def test_cle_par_nom(runner, mock_api, action, cles, visee, message):
    mock_api.get(KEYS).mock(return_value=_rep(200, cles))
    for i in (KEY_ID, KEY2_ID):
        mock_api.post(f"{KEYS}/{i}/rotate").mock(return_value=_rep(200, _key(token=TOKEN)))
        mock_api.delete(f"{KEYS}/{i}").mock(return_value=_rep(204))
    r = _run(runner, action, "api", "-y")
    ecrits = [c.request.url.path for c in mock_api.calls if c.request.method != "GET"]
    if action == "revoke" and cles and all(k.get("revoked_at") for k in cles):
        assert r.exit_code == 0 and not ecrits and "déjà révoquée" in _plat(r), r.output
        return
    if visee is None:
        _echec(r)
        assert message in _plat(r) and not ecrits
    else:
        assert r.exit_code == 0, r.output
        assert len(ecrits) == 1 and f"/keys/{visee}" in ecrits[0]


@pytest.mark.parametrize("action", ["rotate", "revoke"])
def test_cle_par_nom_liste_refusee(runner, mock_api, action):
    mock_api.get(KEYS).mock(return_value=_rep(403, {"detail": "Action refusée."}))
    r = _run(runner, action, "api", "-y")
    _echec(r)
    assert "Action refusée." in r.output


# --- Sorties ---------------------------------------------------------------


def test_json_toujours_valide(runner, mock_api, monkeypatch):
    """stdout est le JSON de l'API, rien d'autre ; l'avertissement va sur stderr."""
    monkeypatch.setenv("CCP_OUTPUT", "json")
    cle, geree, fin = _key(token=TOKEN), _key(id=KEY2_ID, managed_by_ccp=True), {
        "id": WS_ID, "status": "deleting"}
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, [_ws()]))
    mock_api.post(WORKSPACES).mock(return_value=_rep(202, _ws(status="creating")))
    mock_api.get(WS).mock(return_value=_rep(200, _ws()))
    mock_api.delete(WS).mock(return_value=_rep(202, fin))
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key()]))
    mock_api.post(KEYS).mock(return_value=_rep(201, cle))
    mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(return_value=_rep(200, cle))
    mock_api.post(f"{KEYS}/{KEY2_ID}/rotate").mock(return_value=_rep(202, geree))
    mock_api.delete(f"{KEYS}/{KEY_ID}").mock(return_value=_rep(204))
    w = ["-w", "prod"]
    for attendu, args in [
        ([_ws()], ["workspace", "list"]), (_ws(), ["workspace", "get", "prod"]),
        (_ws(status="creating"), ["workspace", "create", "-n", "prod", "-r", "RNN"]),
        (fin, ["workspace", "delete", "prod"]),
        ([_key()], ["key", "list", *w]),
        (cle, ["key", "create", "-n", "api", "-s", "logs", *w]),
        (cle, ["key", "rotate", "api", *w]), (geree, ["key", "rotate", KEY2_ID, *w]),
    ]:
        r = _monitor(runner, *args, input="y\n")
        assert r.exit_code == 0, r.output
        assert r.stdout.startswith(("{", "[")), args  # la question est sur stderr
        assert json.loads(r.stdout) == attendu, args
        assert ("une seule fois" in _stderr(r)) is (attendu == cle), args
    r = _monitor(runner, "key", "revoke", "api", *w, input="y\n")
    assert r.exit_code == 0 and r.stdout == ""


@pytest.mark.parametrize("nom", ["[red]db[/red]", "[/x]"])
def test_nom_balise_rendu_tel_quel(runner, mock_api, nom):
    """Surtout : un nom piégé ne fait pas planter l'affichage AVANT le jeton."""
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, [_ws(name=nom)]))
    mock_api.post(WORKSPACES).mock(return_value=_rep(202, _ws(name=nom)))
    mock_api.get(WS).mock(return_value=_rep(200, _ws(name=nom, description=nom)))
    mock_api.delete(WS).mock(return_value=_rep(202, {"id": WS_ID, "status": "deleting"}))
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key(name=nom)]))
    mock_api.post(KEYS).mock(return_value=_rep(201, _key(name=nom, token=TOKEN)))
    mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(
        return_value=_rep(200, _key(name=nom, token=TOKEN)))
    mock_api.delete(f"{KEYS}/{KEY_ID}").mock(return_value=_rep(204))
    w = ["-w", nom]
    # Fiche : titre et ligne du nom, plus la confirmation et la description.
    for fois, args in [
        (1, ["workspace", "list"]), (3, ["workspace", "get", nom]),
        (3, ["workspace", "create", "-n", nom, "-r", "RNN"]),
        (1, ["workspace", "delete", nom, "-y"]), (1, ["key", "list", *w]),
        (3, ["key", "create", "-n", nom, "-s", "logs", *w]),
        (3, ["key", "rotate", nom, "-y", *w]), (1, ["key", "revoke", nom, "-y", *w]),
    ]:
        r = _monitor(runner, *args)
        assert r.exit_code == 0, (args, r.output)
        assert r.output.count(nom) == fois, (args, r.output)
        assert (TOKEN in r.output) is (args[1] in ("create", "rotate") and args[0] == "key")


@pytest.mark.parametrize(("reponse", "code"), [("y\n", 0), ("oui\n", 0), ("n\n", 1), ("\n", 1), ("", 1)])
def test_yaml_valide_apres_confirmation(runner, mock_api, monkeypatch, reponse, code):
    monkeypatch.setenv("CCP_OUTPUT", "yaml")
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key()]))
    route = mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(return_value=_rep(200, _key(token=TOKEN)))
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, [_ws()]))
    r = _monitor(runner, "key", "rotate", "api", "-w", "prod", input=reponse)
    assert r.exit_code == code and route.called is (code == 0)
    if code:
        assert r.stdout == ""
    else:
        assert yaml.safe_load(r.stdout) == _key(token=TOKEN)


@pytest.mark.parametrize("args", [["key", "create", "-n", "api", "-s", "logs"], ["key", "rotate", "api", "-y"]])
def test_jeton_affiche_meme_si_la_sortie_ne_sait_pas_ecrire_un_caractere(mock_api, args):
    """Windows, sortie redirigée en cp1252 : « ✓ » ne doit pas perdre le jeton."""
    mock_api.get(WORKSPACES).mock(return_value=_rep(200, [_ws()]))
    mock_api.get(KEYS).mock(return_value=_rep(200, [_key()]))
    mock_api.post(KEYS).mock(return_value=_rep(201, _key(token=TOKEN)))
    mock_api.post(f"{KEYS}/{KEY_ID}/rotate").mock(return_value=_rep(200, _key(token=TOKEN)))
    r = _monitor(CliRunner(charset="ascii"), *args, "-w", "prod")
    assert r.exit_code == 0 and r.exception is None
    assert TOKEN in r.stdout
