"""`--output json` ne dépend pas de la langue (cetic-cloud-platform#2540).

Les libellés calculés par la CLI qui partent aussi en json/yaml (sortie d'un
VPC, durée d'un code promo, état d'un engagement, valeur absente…) gardent
exactement leur valeur d'avant la traduction, en anglais comme en français :
des scripts les lisent. Seul le rendu table est traduit. Aucun tiret
cadratin, JSON compris : un champ absent vaut « - ».
"""
from __future__ import annotations

import json

import httpx
import pytest

from cetic import i18n
from cetic.commands import billing, vnet_peering, vpc, vpc_peering

MISSING = "-"  # champ absent, sans tiret cadratin (#2540)
EM_DASH = "\u2014"


@pytest.fixture(params=["en", "fr"])
def lang(request, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CCP_LANG", request.param)
    monkeypatch.setenv("CCP_OUTPUT", "json")
    i18n.reset()
    yield request.param
    monkeypatch.setenv("CCP_LANG", "en")
    i18n.reset()


def _json(runner, app, args):
    res = runner.invoke(app, args)
    assert res.exit_code == 0, res.output
    return json.loads(res.output)


def test_vpc_list_json(lang, runner, mock_api) -> None:
    mock_api.get("/v1/vpcs").mock(return_value=httpx.Response(200, json=[
        {"id": "v1", "name": "a", "region": "RNN"},
        {"id": "v2", "name": "b", "region": "RNN", "cidr": "10.0.0.0/16", "status": "ready",
         "dedicated_egress_ip": True},
        {"id": "v3", "name": "c", "region": "RNN", "dedicated_egress_ip": True,
         "egress_ip": "1.2.3.4", "egress_ip_status": "attached"},
        {"id": "v4", "name": "d", "region": "RNN", "egress_ip": "1.2.3.4",
         "egress_ip_status": "detaching"},
    ]))
    rows = _json(runner, vpc.app, ["list"])
    assert rows[0]["cidr"] == MISSING and rows[0]["status"] == MISSING
    assert [r["egress"] for r in rows] == [
        "Partagée",
        "Dédiée : IP en attente d'attribution",
        "Dédiée 1.2.3.4 (en service)",
        "Partagée (IP 1.2.3.4 : retour au pool en cours)",
    ]


def test_vnet_list_json(lang, runner, mock_api) -> None:
    mock_api.get("/v1/vpcs/v1/vnets").mock(return_value=httpx.Response(200, json=[
        {"id": "n1", "name": "a", "cidr": "10.0.0.0/24", "snat": True},
        {"id": "n2", "name": "b", "cidr": "10.0.1.0/24", "snat": False},
    ]))
    rows = _json(runner, vpc.app, ["vnet", "list", "v1"])
    assert [r["egress"] for r in rows] == ["Sortie internet", "Réseau isolé"]


def test_vpc_firewall_and_reservations_json(lang, runner, mock_api) -> None:
    mock_api.get("/v1/vnets/n1/firewall/rules").mock(
        return_value=httpx.Response(200, json=[{"id": "r1"}]))
    mock_api.get("/v1/vnets/n1/ip-reservations").mock(
        return_value=httpx.Response(200, json=[{"id": "i1", "name": "x", "ip": "10.0.0.5"}]))
    rule = _json(runner, vpc.app, ["vnet", "firewall", "list", "n1"])[0]
    assert (rule["dir"], rule["action"], rule["pos"]) == (MISSING, MISSING, MISSING)
    resv = _json(runner, vpc.app, ["vnet", "ip-reservation", "list", "n1"])[0]
    assert (resv["range_end"], resv["kind"], resv["count"]) == (MISSING, MISSING, MISSING)


@pytest.mark.parametrize("module,path", [(vpc_peering, "/v1/vpc-peerings"),
                                         (vnet_peering, "/v1/vnet-peerings")])
def test_peering_list_json(lang, runner, mock_api, module, path) -> None:
    mock_api.get(path).mock(return_value=httpx.Response(200, json=[{"id": "p1"}]))
    row = _json(runner, module.app, ["list"])[0]
    assert row["name"] == MISSING and row["status"] == MISSING
    assert row["created_at"] == MISSING


def test_billing_json(lang, runner, mock_api) -> None:
    mock_api.get("/v1/billing/commits").mock(return_value=httpx.Response(200, json=[
        {"id": "c1", "commit_type": "three_years", "discount_pct": 30,
         "start_at": "2026-08-20T00:00:00Z", "end_at": "2029-08-20T00:00:00Z",
         "canceled_at": None},
        {"id": "c2", "commit_type": "monthly", "discount_pct": 10,
         "start_at": "2026-08-20T00:00:00Z", "end_at": "2026-09-20T00:00:00Z",
         "canceled_at": "2026-08-21T00:00:00Z"},
    ]))
    rows = _json(runner, billing.app, ["commit", "list"])
    assert [(r["type"], r["etat"]) for r in rows] == [
        ("3 ans (-30%)", "Actif"), ("Mensuel (-10%)", "Annulé")]

    mock_api.get("/v1/billing/promo-codes/available").mock(return_value=httpx.Response(
        200, json=[{"code": "X", "discount_pct": 10, "duration_months": 3}]))
    promo = _json(runner, billing.app, ["promo", "available"])[0]
    assert promo["duree"] == "3 mois" and promo["description"] == MISSING

    mock_api.get("/v1/billing/pricing-v2").mock(return_value=httpx.Response(200, json=[
        {"resource_type": "vm", "is_free": True, "hourly_price_cents": 0},
        {"resource_type": "egress", "hourly_price_cents": 1, "monthly_price_eur": None,
         "yearly_price_eur": None},
    ]))
    free, unit = _json(runner, billing.app, ["pricing", "--v2"])
    assert free["horaire"] == "Gratuit" and free["mensuel"] == MISSING
    assert free["plan"] == MISSING and free["stopped_disk"] == MISSING
    assert unit["mensuel"] == "0.01 € / unité"

    mock_api.get("/v1/billing/budgets").mock(return_value=httpx.Response(200, json=[
        {"id": "b1", "monthly_budget_cents": 100, "alert_thresholds_pct": [50]}]))
    budget = _json(runner, billing.app, ["budget", "list"])[0]
    assert (budget["hard_stop"], budget["dernier_alert"], budget["actif"]) == (
        MISSING, MISSING, MISSING)


def test_table_is_translated(runner, mock_api, monkeypatch: pytest.MonkeyPatch) -> None:
    """Contre-épreuve : en table, le libellé suit la langue."""
    mock_api.get("/v1/vpcs/v1/vnets").mock(return_value=httpx.Response(200, json=[
        {"id": "n1", "name": "a", "cidr": "10.0.0.0/24", "snat": False}]))
    res = runner.invoke(vpc.app, ["vnet", "list", "v1"])
    assert "Isolated network" in res.output and EM_DASH not in res.output
    monkeypatch.setenv("CCP_LANG", "fr")
    i18n.reset()
    try:
        res = runner.invoke(vpc.app, ["vnet", "list", "v1"])
        assert "Réseau isolé" in res.output
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
