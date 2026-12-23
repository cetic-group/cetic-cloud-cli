"""Tests pour `cetic appgw` — couvre les 16 commandes + erreurs API.

Couverture :
- 16 commandes (list/get/create/delete/attach-ip/detach-ip/health
  + listener add/list/delete/renew-cert
  + tg create/list/delete + tg member add/remove
  + route create/list/delete)
- Happy path + 1 cas erreur par commande (404, 422, validation locale)
- Outputs : table / json / yaml
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from cetic.main import app


# ---------------------------------------------------------------------------
# Fixtures de payloads
# ---------------------------------------------------------------------------

GW_ID = "11111111-2222-3333-4444-555555555555"
GW2_ID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
LISTENER_ID = "22222222-3333-4444-5555-666666666666"
TG_ID = "33333333-4444-5555-6666-777777777777"
MEMBER_ID = "44444444-5555-6666-7777-888888888888"
ROUTE_ID = "55555555-6666-7777-8888-999999999999"
PUBLIC_IP_ID = "66666666-7777-8888-9999-aaaaaaaaaaaa"
VPC_ID = "77777777-8888-9999-aaaa-bbbbbbbbbbbb"
VNET_ID = "88888888-9999-aaaa-bbbb-cccccccccccc"
CONTAINER_ID = "99999999-aaaa-bbbb-cccc-dddddddddddd"
VM_ID = "abcdef00-1111-2222-3333-444444444444"


def _gw_payload(gid: str = GW_ID, name: str = "web-edge", **overrides: Any) -> dict[str, Any]:
    base = {
        "id": gid,
        "name": name,
        "region": "RNN",
        "plan": "small",
        "vpc_id": VPC_ID,
        "vnet_id": VNET_ID,
        "status": "active",
        "public_ip_address": "203.0.113.10",
        "vip_address": "10.0.0.10",
        "listener_count": 2,
        "route_count": 3,
        "force_https": True,
        "hsts_enabled": False,
        "tags": [],
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Top-level CRUD
# ---------------------------------------------------------------------------


def test_list_happy_path(runner, mock_api):
    mock_api.get("/v1/app-gateways").mock(
        return_value=httpx.Response(
            200,
            json=[_gw_payload(), _gw_payload(GW2_ID, "api-gw", plan="medium")],
        )
    )
    result = runner.invoke(app, ["appgw", "list"])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert "web-edge" in result.stdout
    assert "api-gw" in result.stdout
    assert "Application Gateways (2)" in result.stdout


def test_list_filters_by_region(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json=[_gw_payload()])

    mock_api.get("/v1/app-gateways").mock(side_effect=_capture)
    result = runner.invoke(app, ["appgw", "list", "--region", "PAR"])
    assert result.exit_code == 0, result.stdout
    assert captured["params"] == {"region": "PAR"}


def test_list_json_format(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get("/v1/app-gateways").mock(
        return_value=httpx.Response(200, json=[_gw_payload()])
    )
    result = runner.invoke(app, ["appgw", "list"])
    assert result.exit_code == 0
    parsed = json.loads(result.stdout)
    assert parsed[0]["name"] == "web-edge"


def test_list_yaml_format(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "yaml")
    mock_api.get("/v1/app-gateways").mock(
        return_value=httpx.Response(200, json=[_gw_payload()])
    )
    result = runner.invoke(app, ["appgw", "list"])
    assert result.exit_code == 0
    assert "name: web-edge" in result.stdout


def test_list_500_error(runner, mock_api):
    mock_api.get("/v1/app-gateways").mock(
        return_value=httpx.Response(500, json={"detail": "boom"})
    )
    result = runner.invoke(app, ["appgw", "list"])
    assert result.exit_code == 1
    assert "Server error" in result.stdout


def test_get_by_uuid(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(200, json=_gw_payload())
    )
    result = runner.invoke(app, ["appgw", "get", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "web-edge" in result.stdout


def test_get_by_name_resolves(runner, mock_api):
    # Le resolve_id va lister la collection pour trouver le name
    mock_api.get("/v1/app-gateways").mock(
        return_value=httpx.Response(200, json=[_gw_payload()])
    )
    mock_api.get(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(200, json=_gw_payload())
    )
    result = runner.invoke(app, ["appgw", "get", "web-edge"])
    assert result.exit_code == 0, result.stdout
    assert "web-edge" in result.stdout


def test_get_404_french(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    result = runner.invoke(app, ["appgw", "get", GW_ID])
    assert result.exit_code == 1
    assert "not found" in result.stdout


def test_create_happy_path(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_gw_payload(status="creating"))

    mock_api.post("/v1/app-gateways").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "create",
            "--name", "web-edge",
            "--region", "RNN",
            "--plan", "small",
            "--vpc", VPC_ID,
            "--vnet", VNET_ID,
        ],
    )
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["name"] == "web-edge"
    assert captured["body"]["region"] == "RNN"
    assert captured["body"]["plan"] == "small"
    # L'API déduit le VPC du VNet : `vpc_id` n'est plus envoyé.
    assert "vpc_id" not in captured["body"]
    assert captured["body"]["vnet_id"] == VNET_ID
    assert "public_ip_id" not in captured["body"]


def test_create_with_public_ip(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_gw_payload())

    mock_api.post("/v1/app-gateways").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "create",
            "-n", "api-gw", "-r", "PAR", "-p", "medium",
            "--vpc", VPC_ID, "--vnet", VNET_ID,
            "--public-ip", PUBLIC_IP_ID,
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["public_ip_id"] == PUBLIC_IP_ID


def test_create_quota_409_french(runner, mock_api):
    mock_api.post("/v1/app-gateways").mock(
        return_value=httpx.Response(
            409, json={"detail": "max_app_gateways=2 limit reached"}
        )
    )
    result = runner.invoke(
        app,
        [
            "appgw", "create",
            "-n", "x", "-r", "RNN",
            "--vpc", VPC_ID, "--vnet", VNET_ID,
        ],
    )
    assert result.exit_code == 1
    assert "Quota reached" in result.stdout


def test_delete_with_yes_flag(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(204)
    )
    result = runner.invoke(app, ["appgw", "delete", GW_ID, "--yes"])
    assert result.exit_code == 0, result.stdout
    assert "deleted" in result.stdout


def test_delete_aborted_when_no(runner, mock_api):
    result = runner.invoke(app, ["appgw", "delete", GW_ID], input="n\n")
    assert result.exit_code != 0  # Abort
    assert not any(call.request.method == "DELETE" for call in mock_api.calls)


def test_delete_404(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    result = runner.invoke(app, ["appgw", "delete", GW_ID, "--yes"])
    assert result.exit_code == 1
    assert "not found" in result.stdout


def test_attach_ip_happy(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(202, json={})

    mock_api.post(f"/v1/app-gateways/{GW_ID}/attach-ip").mock(side_effect=_capture)
    result = runner.invoke(
        app, ["appgw", "attach-ip", GW_ID, "--public-ip-id", PUBLIC_IP_ID]
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"public_ip_id": PUBLIC_IP_ID}
    assert "attachment requested" in result.stdout


def test_attach_ip_404(runner, mock_api):
    mock_api.post(f"/v1/app-gateways/{GW_ID}/attach-ip").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    result = runner.invoke(
        app, ["appgw", "attach-ip", GW_ID, "--public-ip-id", PUBLIC_IP_ID]
    )
    assert result.exit_code == 1
    assert "not found" in result.stdout


def test_detach_ip_happy(runner, mock_api):
    mock_api.post(f"/v1/app-gateways/{GW_ID}/detach-ip").mock(
        return_value=httpx.Response(202, json={})
    )
    result = runner.invoke(app, ["appgw", "detach-ip", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "detachment requested" in result.stdout


def test_detach_ip_409(runner, mock_api):
    mock_api.post(f"/v1/app-gateways/{GW_ID}/detach-ip").mock(
        return_value=httpx.Response(409, json={"detail": "no ip attached"})
    )
    result = runner.invoke(app, ["appgw", "detach-ip", GW_ID])
    assert result.exit_code == 1
    assert "Conflict" in result.stdout


def test_health_with_real_backend_contract(runner, mock_api):
    """GET /health expose backends[], sans IP ni date de dernière sonde."""
    mock_api.get(f"/v1/app-gateways/{GW_ID}/health").mock(
        return_value=httpx.Response(
            200,
            json={
                "appgw_id": GW_ID,
                "state": "available",
                "replicas": [{
                    "role": "primary", "available": True,
                    "observed_at": "2026-11-22T10:00:00Z",
                }],
                "backends": [
                    {"member_id": MEMBER_ID, "target_group_id": TG_ID, "status": "UP",
                     "replica_role": "primary", "instance_key": None,
                     "last_check": None, "weight": 100},
                    {"member_id": "11" * 16, "target_group_id": TG_ID, "status": "DOWN",
                     "replica_role": "primary", "instance_key": "abcd1234",
                     "last_check": None, "weight": 100},
                ]
            },
        )
    )
    result = runner.invoke(app, ["appgw", "health", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert TG_ID in result.stdout
    assert MEMBER_ID in result.stdout
    assert "Healthy" in result.stdout
    assert "Down (DOWN)" in result.stdout
    assert "UP" in result.stdout
    assert "DOWN" in result.stdout
    assert "abcd1234" in result.stdout
    assert "-:-" not in result.stdout
    assert "Last check" not in result.stdout


def test_health_partial_distinguishes_unmonitored_and_unavailable(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/health").mock(
        return_value=httpx.Response(200, json={
            "appgw_id": GW_ID, "state": "partial",
            "replicas": [
                {"role": "primary", "available": True},
                {"role": "secondary", "available": False},
            ],
            "backends": [
                {"member_id": MEMBER_ID, "target_group_id": TG_ID, "status": "no_check",
                 "replica_role": "primary", "last_check": None, "weight": 100},
                {"member_id": MEMBER_ID, "target_group_id": TG_ID, "status": "unknown",
                 "replica_role": "secondary", "last_check": None, "weight": 100},
            ],
        }))
    result = runner.invoke(app, ["appgw", "health", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "Partial measure" in result.stdout
    assert "1/2 replicas" in result.stdout
    assert "Not monitored" in result.stdout
    assert "State unavailable" in result.stdout
    assert "Healthy" not in result.stdout


def test_health_without_measure_is_never_reported_healthy(runner, mock_api):
    # Contrat pré-#2059 : backends=[] sans state ni replicas.
    mock_api.get(f"/v1/app-gateways/{GW_ID}/health").mock(
        return_value=httpx.Response(200, json={"appgw_id": GW_ID, "backends": []})
    )
    result = runner.invoke(app, ["appgw", "health", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "Measure unavailable" in result.stdout
    assert "No member state measured" in result.stdout
    assert "Healthy" not in result.stdout


def test_health_french_labels(runner, mock_api, monkeypatch):
    from cetic import i18n

    mock_api.get(f"/v1/app-gateways/{GW_ID}/health").mock(
        return_value=httpx.Response(200, json={
            "appgw_id": GW_ID, "state": "partial",
            "replicas": [
                {"role": "primary", "available": True},
                {"role": "secondary", "available": False},
            ],
            "backends": [
                {"member_id": MEMBER_ID, "target_group_id": TG_ID, "status": "UP",
                 "replica_role": "secondary", "last_check": None, "weight": 100},
            ],
        }))
    monkeypatch.setenv("CCP_LANG", "fr")
    i18n.reset()
    try:
        result = runner.invoke(app, ["appgw", "health", GW_ID])
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
    assert result.exit_code == 0, result.stdout
    assert "Mesure partielle (1/2 répliques)" in result.stdout
    assert "Sain (UP)" in result.stdout
    assert "Secondaire" in result.stdout


def test_health_json_preserves_full_api_response(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    payload = {"appgw_id": GW_ID, "state": "unavailable", "replicas": [], "backends": []}
    mock_api.get(f"/v1/app-gateways/{GW_ID}/health").mock(
        return_value=httpx.Response(200, json=payload)
    )
    result = runner.invoke(app, ["appgw", "health", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == payload


def test_health_404(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/health").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    result = runner.invoke(app, ["appgw", "health", GW_ID])
    assert result.exit_code == 1
    assert "not found" in result.stdout


# ---------------------------------------------------------------------------
# Sub-app : listener
# ---------------------------------------------------------------------------


def test_listener_add_without_acme_warns(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                "id": LISTENER_ID,
                "hostname": "web-edge-abc.app.cloud.cetic-group.com",
                "acme_status": "none",
            },
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "web-edge-abc.app.cloud.cetic-group.com",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"hostname": "web-edge-abc.app.cloud.cetic-group.com"}
    assert "acme_challenge" not in captured["body"]
    assert "no certificate will be issued" in result.stdout


def test_listener_add_http01(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                "id": LISTENER_ID,
                "hostname": "api.example.com",
                "acme_challenge": "http01",
                "acme_status": "pending",
            },
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
            "--acme-challenge", "http01",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["hostname"] == "api.example.com"
    assert captured["body"]["acme_challenge"] == "http01"
    assert "acme_dns_provider" not in captured["body"]
    assert "acme_dns_credentials" not in captured["body"]
    assert "certificate issuance in progress" in result.stdout


def test_listener_add_dns01_with_provider_and_credentials(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                "id": LISTENER_ID,
                "hostname": "api.example.com",
                "acme_challenge": "dns01",
                "acme_status": "pending",
            },
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
            "--acme-challenge", "dns01",
            "--acme-dns-provider", "cloudflare",
            "--acme-dns-credential", "api_token=xxx",
            "--acme-dns-credential", "zone_id=z1",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["acme_challenge"] == "dns01"
    assert captured["body"]["acme_dns_provider"] == "cloudflare"
    assert captured["body"]["acme_dns_credentials"] == {
        "api_token": "xxx",
        "zone_id": "z1",
    }


def test_listener_add_dns01_without_provider_fails(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
            "--acme-challenge", "dns01",
            "--acme-dns-credential", "api_token=xxx",
        ],
    )
    assert result.exit_code != 0
    assert "dns01" in result.stdout
    assert "--acme-dns-provider" in result.stdout


def test_listener_add_dns01_without_credential_fails(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
            "--acme-challenge", "dns01",
            "--acme-dns-provider", "cloudflare",
        ],
    )
    assert result.exit_code != 0
    assert "--acme-dns-credential" in result.stdout


def test_listener_add_invalid_acme_challenge_fails(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
            "--acme-challenge", "tls01",
        ],
    )
    assert result.exit_code != 0
    assert "--acme-challenge" in result.stdout


def test_listener_add_credential_missing_equals_fails(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
            "--acme-challenge", "dns01",
            "--acme-dns-provider", "cloudflare",
            "--acme-dns-credential", "noequals",
        ],
    )
    assert result.exit_code != 0
    assert "KEY=VALUE" in result.stdout


def test_listener_add_custom_domain_flag_removed(runner, mock_api):
    """Le flag --custom-domain a été retiré (no-op) → doit échouer."""
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
            "--custom-domain",
        ],
    )
    assert result.exit_code != 0


def test_listener_add_422_error(runner, mock_api):
    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(
            422, json={"detail": "hostname already exists on another gateway"}
        )
    )
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "add", GW_ID,
            "--hostname", "api.example.com",
        ],
    )
    assert result.exit_code == 1
    assert "Invalid parameters" in result.stdout


def test_listener_list(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": LISTENER_ID,
                    "hostname": "api.example.com",
                    "acme_status": "issued",
                    "custom_domain": True,
                    "acme_last_renewal_at": "2026-05-01T10:00:00Z",
                },
                {
                    "id": "22" * 16,
                    "hostname": "admin.example.com",
                    "acme_status": "pending",
                    "custom_domain": True,
                },
            ],
        )
    )
    result = runner.invoke(app, ["appgw", "listener", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "api.example.com" in result.stdout
    assert "admin.example.com" in result.stdout


def test_listener_list_empty(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[])
    )
    result = runner.invoke(app, ["appgw", "listener", "list", GW_ID])
    assert result.exit_code == 0
    assert "Listeners (0)" in result.stdout


def test_listener_delete_with_yes(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}").mock(
        return_value=httpx.Response(204)
    )
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "delete", GW_ID,
            "--listener-id", LISTENER_ID,
            "--yes",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert "deleted" in result.stdout


def test_listener_delete_404(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "delete", GW_ID,
            "--listener-id", LISTENER_ID,
            "--yes",
        ],
    )
    assert result.exit_code == 1
    assert "not found" in result.stdout


def test_listener_renew_cert(runner, mock_api):
    mock_api.post(
        f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/renew-cert"
    ).mock(return_value=httpx.Response(202, json={}))
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "renew-cert", GW_ID,
            "--listener-id", LISTENER_ID,
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert "renewal triggered" in result.stdout


def test_listener_renew_cert_404(runner, mock_api):
    mock_api.post(
        f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/renew-cert"
    ).mock(return_value=httpx.Response(404, json={"detail": "not found"}))
    result = runner.invoke(
        app,
        [
            "appgw", "listener", "renew-cert", GW_ID,
            "--listener-id", LISTENER_ID,
        ],
    )
    assert result.exit_code == 1
    assert "not found" in result.stdout


# ---------------------------------------------------------------------------
# Sub-app : tg (target groups)
# ---------------------------------------------------------------------------


def test_tg_create_default_algorithm(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201, json={"id": TG_ID, "name": "api-pool", "algorithm": "roundrobin"}
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/target-groups").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        ["appgw", "tg", "create", GW_ID, "--name", "api-pool"],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"name": "api-pool", "algorithm": "roundrobin"}


def test_tg_create_leastconn(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201, json={"id": TG_ID, "name": "web-pool", "algorithm": "leastconn"}
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/target-groups").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "create", GW_ID,
            "--name", "web-pool", "--algorithm", "leastconn",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["algorithm"] == "leastconn"


def test_tg_create_explicitly_disables_health_check(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json={"id": TG_ID, "hc_enabled": False})

    mock_api.post(f"/v1/app-gateways/{GW_ID}/target-groups").mock(side_effect=_capture)
    result = runner.invoke(
        app, ["appgw", "tg", "create", GW_ID, "--name", "api-pool", "--no-hc-enabled"]
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {
        "name": "api-pool", "algorithm": "roundrobin", "hc_enabled": False,
    }


def test_tg_create_refuses_unconfirmed_health_state(runner, mock_api):
    mock_api.post(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(201, json={"id": TG_ID, "name": "api-pool"})
    )
    result = runner.invoke(
        app, ["appgw", "tg", "create", GW_ID, "--name", "api-pool", "--no-hc-enabled"]
    )
    assert result.exit_code == 1
    assert TG_ID in result.stdout
    assert "did not confirm" in result.stdout


def test_tg_create_422(runner, mock_api):
    mock_api.post(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(422, json={"detail": "name already exists"})
    )
    result = runner.invoke(
        app,
        ["appgw", "tg", "create", GW_ID, "--name", "dup"],
    )
    assert result.exit_code == 1
    assert "Invalid parameters" in result.stdout


def test_tg_list(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": TG_ID,
                    "name": "api-pool",
                    "algorithm": "roundrobin",
                    "hc_path": "/health",
                    "member_count": 3,
                }
            ],
        )
    )
    result = runner.invoke(app, ["appgw", "tg", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "api-pool" in result.stdout


def test_tg_list_shows_disabled_health_check(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(200, json=[{
            "id": TG_ID, "name": "api-pool", "algorithm": "roundrobin",
            "hc_enabled": False, "hc_path": "/healthz", "members": [],
        }])
    )
    result = runner.invoke(app, ["appgw", "tg", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "Disabled" in result.stdout
    assert "/healthz" not in result.stdout


def test_tg_list_json_health_check_is_language_free(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(200, json=[{
            "id": TG_ID, "name": "api-pool", "algorithm": "roundrobin",
            "hc_enabled": False, "hc_path": "/healthz", "members": [],
        }])
    )
    result = runner.invoke(app, ["appgw", "tg", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    row = json.loads(result.stdout)[0]
    assert row["health_check"] is False
    assert row["hc_path"] == "/healthz"


def test_tg_delete_with_yes(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        return_value=httpx.Response(204)
    )
    result = runner.invoke(
        app,
        ["appgw", "tg", "delete", GW_ID, "--tg-id", TG_ID, "--yes"],
    )
    assert result.exit_code == 0, result.stdout
    assert "deleted" in result.stdout


def test_tg_delete_409_used_by_route(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        return_value=httpx.Response(
            409, json={"detail": "target group is referenced by 2 routes"}
        )
    )
    result = runner.invoke(
        app,
        ["appgw", "tg", "delete", GW_ID, "--tg-id", TG_ID, "--yes"],
    )
    assert result.exit_code == 1
    assert "Conflict" in result.stdout


# ---------------------------------------------------------------------------
# Sub-app : tg member
# ---------------------------------------------------------------------------


def test_tg_member_add_container(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={"id": MEMBER_ID, "container_id": CONTAINER_ID, "port": 8080},
        )

    mock_api.post(
        f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}/members"
    ).mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "add", GW_ID,
            "--tg-id", TG_ID,
            "--container", CONTAINER_ID,
            "--port", "8080",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["container_id"] == CONTAINER_ID
    assert captured["body"]["port"] == 8080
    assert captured["body"]["weight"] == 100
    assert "vm_instance_id" not in captured["body"]
    assert "target_ip" not in captured["body"]


def test_tg_member_add_vm(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json={"id": MEMBER_ID})

    mock_api.post(
        f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}/members"
    ).mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "add", GW_ID,
            "--tg-id", TG_ID,
            "--vm", VM_ID,
            "--port", "3000",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["vm_instance_id"] == VM_ID
    assert "container_id" not in captured["body"]


def test_tg_member_add_target_ip(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json={"id": MEMBER_ID})

    mock_api.post(
        f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}/members"
    ).mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "add", GW_ID,
            "--tg-id", TG_ID,
            "--target-ip", "10.0.0.5",
            "--port", "8080",
            "--weight", "200",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["target_ip"] == "10.0.0.5"
    assert captured["body"]["weight"] == 200


def test_tg_member_add_no_target_fails(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "add", GW_ID,
            "--tg-id", TG_ID,
            "--port", "8080",
        ],
    )
    assert result.exit_code == 1
    assert "exactly one" in result.stdout


def test_tg_member_add_two_targets_fails(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "add", GW_ID,
            "--tg-id", TG_ID,
            "--container", CONTAINER_ID,
            "--vm", VM_ID,
            "--port", "8080",
        ],
    )
    assert result.exit_code == 1
    assert "exactly one" in result.stdout


def test_tg_member_add_invalid_port(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "add", GW_ID,
            "--tg-id", TG_ID,
            "--target-ip", "10.0.0.5",
            "--port", "70000",
        ],
    )
    assert result.exit_code == 1
    assert "port" in result.stdout.lower()


def test_tg_member_add_invalid_weight(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "add", GW_ID,
            "--tg-id", TG_ID,
            "--target-ip", "10.0.0.5",
            "--port", "8080",
            "--weight", "5000",
        ],
    )
    assert result.exit_code == 1
    assert "weight" in result.stdout.lower()


def test_tg_member_remove_with_yes(runner, mock_api):
    mock_api.delete(
        f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}/members/{MEMBER_ID}"
    ).mock(return_value=httpx.Response(204))
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "remove", GW_ID,
            "--tg-id", TG_ID,
            "--member-id", MEMBER_ID,
            "--yes",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert "removed" in result.stdout


def test_tg_member_remove_404(runner, mock_api):
    mock_api.delete(
        f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}/members/{MEMBER_ID}"
    ).mock(return_value=httpx.Response(404, json={"detail": "not found"}))
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "member", "remove", GW_ID,
            "--tg-id", TG_ID,
            "--member-id", MEMBER_ID,
            "--yes",
        ],
    )
    assert result.exit_code == 1
    assert "not found" in result.stdout


# ---------------------------------------------------------------------------
# Sub-app : route
# ---------------------------------------------------------------------------


def test_route_create_minimal(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                "id": ROUTE_ID,
                "listener_id": LISTENER_ID,
                "target_group_id": TG_ID,
                "priority": 100,
                "waf_preset": "off",
            },
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/routes").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["listener_id"] == LISTENER_ID
    assert captured["body"]["target_group_id"] == TG_ID
    assert captured["body"]["priority"] == 100
    assert captured["body"]["waf_preset"] == "off"
    # strip_prefix is always sent (defaults to False on create).
    assert captured["body"]["strip_prefix"] is False
    assert "path_match" not in captured["body"]
    assert "rate_limit_per_sec" not in captured["body"]


def test_route_create_full_policies(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={"id": ROUTE_ID, "priority": 50, "waf_preset": "strict"},
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/routes").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
            "--path", "/api",
            "--priority", "50",
            "--rate-limit", "100",
            "--allow-cidr", "10.0.0.0/8",
            "--allow-cidr", "192.168.1.0/24",
            "--deny-cidr", "172.16.0.0/12",
            "--waf-preset", "strict",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["path_match"] == "/api"
    assert captured["body"]["priority"] == 50
    assert captured["body"]["rate_limit_per_sec"] == 100
    assert captured["body"]["allow_cidrs"] == ["10.0.0.0/8", "192.168.1.0/24"]
    assert captured["body"]["deny_cidrs"] == ["172.16.0.0/12"]
    assert captured["body"]["waf_preset"] == "strict"


def test_route_create_invalid_waf_preset(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
            "--waf-preset", "ultra",
        ],
    )
    assert result.exit_code == 1
    assert "Invalid WAF preset" in result.stdout


def test_route_create_422(runner, mock_api):
    mock_api.post(f"/v1/app-gateways/{GW_ID}/routes").mock(
        return_value=httpx.Response(
            422, json={"detail": "listener_id does not belong to this gateway"}
        )
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
        ],
    )
    assert result.exit_code == 1
    assert "Invalid parameters" in result.stdout


def test_route_list_sorted_by_priority(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/routes").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": "33" * 16,
                    "priority": 200,
                    "listener_id": LISTENER_ID,
                    "path_match": "/v2",
                    "target_group_id": TG_ID,
                    "waf_preset": "off",
                },
                {
                    "id": ROUTE_ID,
                    "priority": 50,
                    "listener_id": LISTENER_ID,
                    "path_match": "/api",
                    "target_group_id": TG_ID,
                    "rate_limit_per_sec": 100,
                    "waf_preset": "strict",
                },
            ],
        )
    )
    result = runner.invoke(app, ["appgw", "route", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    # Le tri par priority asc affiche /api (50) avant /v2 (200).
    api_pos = result.stdout.find("/api")
    v2_pos = result.stdout.find("/v2")
    assert api_pos != -1 and v2_pos != -1
    assert api_pos < v2_pos


def test_route_list_empty(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/routes").mock(
        return_value=httpx.Response(200, json=[])
    )
    result = runner.invoke(app, ["appgw", "route", "list", GW_ID])
    assert result.exit_code == 0
    assert "Routes (0)" in result.stdout


def test_route_delete_with_yes(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        return_value=httpx.Response(204)
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "delete", GW_ID,
            "--route-id", ROUTE_ID,
            "--yes",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert "deleted" in result.stdout


def test_route_delete_404(runner, mock_api):
    mock_api.delete(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "delete", GW_ID,
            "--route-id", ROUTE_ID,
            "--yes",
        ],
    )
    assert result.exit_code == 1
    assert "not found" in result.stdout


# ---------------------------------------------------------------------------
# Sub-app : tg update (v0.12.0)
# ---------------------------------------------------------------------------


def test_tg_update_renames(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"id": TG_ID, "name": "api-pool-v2", "algorithm": "leastconn"},
        )

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "update", GW_ID,
            "--tg-id", TG_ID,
            "--name", "api-pool-v2",
            "--algorithm", "leastconn",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"name": "api-pool-v2", "algorithm": "leastconn"}


def test_tg_update_health_check_fields(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": TG_ID})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "update", GW_ID,
            "--tg-id", TG_ID,
            "--hc-protocol", "https",
            "--hc-method", "get",
            "--hc-path", "/health",
            "--hc-expect-status", "204",
            "--hc-interval-sec", "10",
            "--hc-timeout-sec", "5",
            "--hc-healthy-threshold", "3",
            "--hc-unhealthy-threshold", "5",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {
        "hc_protocol": "https",
        "hc_method": "GET",
        "hc_path": "/health",
        "hc_expect_status": 204,
        "hc_interval_sec": 10,
        "hc_timeout_sec": 5,
        "hc_healthy_threshold": 3,
        "hc_unhealthy_threshold": 5,
    }


def test_tg_update_explicitly_disables_health_check(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": TG_ID, "hc_enabled": False})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app, ["appgw", "tg", "update", GW_ID, "--tg-id", TG_ID, "--no-hc-enabled"]
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"hc_enabled": False}


def test_tg_update_refuses_hc_enabled_on_bucket_target_group(runner, mock_api):
    """L'API force hc_enabled=false sur un groupe bucket : rien n'est envoyé."""
    mock_api.get(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(200, json=[{
            "id": TG_ID, "name": "assets", "kind": "bucket", "hc_enabled": False,
        }])
    )
    patch = mock_api.patch(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        return_value=httpx.Response(200, json={"id": TG_ID, "hc_enabled": False})
    )
    result = runner.invoke(
        app, ["appgw", "tg", "update", GW_ID, "--tg-id", TG_ID, "--hc-enabled"]
    )
    assert result.exit_code == 1
    assert "bucket" in result.stdout
    assert not patch.called


def test_tg_update_hc_enabled_unknown_target_group_sends_nothing(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(200, json=[{
            "id": "22" * 16, "name": "other", "kind": "upstream", "hc_enabled": True,
        }])
    )
    patch = mock_api.patch(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        return_value=httpx.Response(200, json={"id": TG_ID, "hc_enabled": True})
    )
    result = runner.invoke(
        app, ["appgw", "tg", "update", GW_ID, "--tg-id", TG_ID, "--hc-enabled"]
    )
    assert result.exit_code == 1
    assert "no target group" in result.stdout
    assert not patch.called


def test_tg_update_enables_health_check_on_upstream(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": TG_ID, "hc_enabled": True})

    mock_api.get(f"/v1/app-gateways/{GW_ID}/target-groups").mock(
        return_value=httpx.Response(200, json=[{
            "id": TG_ID, "name": "api", "kind": "upstream", "hc_enabled": False,
        }])
    )
    mock_api.patch(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app, ["appgw", "tg", "update", GW_ID, "--tg-id", TG_ID, "--hc-enabled"]
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"hc_enabled": True}


def test_tg_update_refuses_unconfirmed_health_state(runner, mock_api):
    mock_api.patch(f"/v1/app-gateways/{GW_ID}/target-groups/{TG_ID}").mock(
        return_value=httpx.Response(200, json={"id": TG_ID, "hc_enabled": True})
    )
    result = runner.invoke(
        app, ["appgw", "tg", "update", GW_ID, "--tg-id", TG_ID, "--no-hc-enabled"]
    )
    assert result.exit_code == 1
    assert "did not confirm" in result.stdout


def test_tg_update_no_fields_fails(runner, mock_api):
    result = runner.invoke(
        app,
        ["appgw", "tg", "update", GW_ID, "--tg-id", TG_ID],
    )
    assert result.exit_code == 1
    assert "nothing to change" in result.stdout.lower()


def test_tg_update_invalid_algorithm_fails(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "tg", "update", GW_ID,
            "--tg-id", TG_ID,
            "--algorithm", "bogus",
        ],
    )
    assert result.exit_code == 1
    assert "Invalid algorithm" in result.stdout


# ---------------------------------------------------------------------------
# Sub-app : listener get (v0.12.0)
# ---------------------------------------------------------------------------


def test_listener_get_found(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": LISTENER_ID,
                    "hostname": "api.example.com",
                    "acme_status": "issued",
                    "custom_domain": True,
                },
                {
                    "id": "22" * 16,
                    "hostname": "admin.example.com",
                    "acme_status": "pending",
                },
            ],
        )
    )
    result = runner.invoke(
        app,
        ["appgw", "listener", "get", GW_ID, "--listener-id", LISTENER_ID],
    )
    assert result.exit_code == 0, result.stdout
    assert "api.example.com" in result.stdout


def test_listener_get_not_found(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[])
    )
    result = runner.invoke(
        app,
        ["appgw", "listener", "get", GW_ID, "--listener-id", LISTENER_ID],
    )
    assert result.exit_code == 1
    assert "no listener" in result.stdout.lower()


def test_listener_cache_historical_null_is_distinct_from_disabled(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{
            "id": LISTENER_ID, "hostname": "api.example.com", "cache_enabled": None,
        }])
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID, "--listener-id", LISTENER_ID]
    )
    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["cache_enabled"] is None
    assert payload["supported"] is True
    assert payload["configuration"] == "unset"


def test_listener_cache_old_api_reports_unavailable(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{"id": LISTENER_ID}])
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID, "--listener-id", LISTENER_ID]
    )
    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["supported"] is False
    assert payload["cache_enabled"] is None
    assert payload["configuration"] == "unsupported"


def test_listener_cache_disable_uses_exact_id_and_confirms_response(runner, mock_api):
    captured: dict[str, Any] = {}
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{
            "id": LISTENER_ID, "hostname": "api.example.com", "cache_enabled": True,
        }])
    )

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "id": LISTENER_ID, "hostname": "api.example.com", "cache_enabled": False,
        })

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/cache").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID,
              "--listener-id", LISTENER_ID[:8], "--disable"]
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"cache_enabled": False}
    assert "Disabled" in result.stdout


def test_listener_cache_rejects_mutation_on_old_api(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{"id": LISTENER_ID}])
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID,
              "--listener-id", LISTENER_ID, "--enable"]
    )
    assert result.exit_code == 1
    assert "does not provide the per-domain cache" in result.stdout


def test_listener_cache_enable_confirmed(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{
            "id": LISTENER_ID, "cache_enabled": None,
        }])
    )
    mock_api.patch(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/cache").mock(
        return_value=httpx.Response(200, json={"id": LISTENER_ID, "cache_enabled": True})
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID,
              "--listener-id", LISTENER_ID, "--enable"]
    )
    assert result.exit_code == 0, result.stdout
    assert "Enabled" in result.stdout


def test_listener_cache_gateway_off_keeps_domain_unchanged(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{
            "id": LISTENER_ID, "cache_enabled": False,
        }])
    )
    mock_api.patch(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/cache").mock(
        return_value=httpx.Response(409, json={"detail": "gateway cache must be enabled"})
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID,
              "--listener-id", LISTENER_ID, "--enable"]
    )
    assert result.exit_code == 1
    assert "Conflict" in result.stdout


def test_listener_cache_rejects_unconfirmed_response(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{
            "id": LISTENER_ID, "cache_enabled": False,
        }])
    )
    mock_api.patch(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/cache").mock(
        return_value=httpx.Response(200, json={"id": LISTENER_ID, "cache_enabled": False})
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID,
              "--listener-id", LISTENER_ID, "--enable"]
    )
    assert result.exit_code == 1
    assert "did not confirm" in result.stdout


def test_listener_cache_enable_on_mtls_domain_is_stored_with_warning(runner, mock_api):
    """L'API enregistre le choix sans servir de cache tant que le mTLS est actif (#2481)."""
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{
            "id": LISTENER_ID, "cache_enabled": False,
            "mtls": {"mode": "required", "forward_client_cert": False, "ca_fingerprint": "ab"},
        }])
    )
    patch = mock_api.patch(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/cache").mock(
        return_value=httpx.Response(200, json={
            "id": LISTENER_ID, "cache_enabled": True,
            "mtls": {"mode": "required", "forward_client_cert": False, "ca_fingerprint": "ab"},
        })
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID,
              "--listener-id", LISTENER_ID, "--enable"]
    )
    assert result.exit_code == 0, result.stdout
    assert patch.called
    assert json.loads(patch.calls[0].request.content) == {"cache_enabled": True}
    assert "no cache is served while mTLS is active" in result.stdout
    assert "Disabled (mTLS domain)" in result.stdout


def test_listener_cache_mtls_domain_reads_disabled(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{
            "id": LISTENER_ID, "cache_enabled": True,
            "mtls": {"mode": "optional", "forward_client_cert": True, "ca_fingerprint": "ab"},
        }])
    )
    result = runner.invoke(
        app, ["appgw", "listener", "cache", GW_ID, "--listener-id", LISTENER_ID]
    )
    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout)["configuration"] == "disabled_mtls"


def test_listener_cache_french_label(runner, mock_api, monkeypatch):
    from cetic import i18n

    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[{"id": LISTENER_ID, "cache_enabled": None}])
    )
    monkeypatch.setenv("CCP_LANG", "fr")
    i18n.reset()
    try:
        result = runner.invoke(
            app, ["appgw", "listener", "cache", GW_ID, "--listener-id", LISTENER_ID]
        )
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
    assert result.exit_code == 0, result.stdout
    assert "Non défini (domaine historique)" in result.stdout


def _validation_listener_payload(**overrides: Any) -> dict[str, Any]:
    payload = {
        "id": LISTENER_ID,
        "hostname": "api.example.com",
        "acme_status": "issued",
        "acme_challenge": "dns01",
        "acme_dns_provider": "cloudflare",
        "cert_path": "/etc/haproxy/certs/current.pem",
        "certificate_revision": "a" * 64,
        "pending_validation": None,
    }
    payload.update(overrides)
    return payload


def test_listener_validation_change_http01_uses_current_revision(runner, mock_api):
    before = _validation_listener_payload()
    captured: dict[str, Any] = {}
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[before])
    )

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(202, json=_validation_listener_payload(pending_validation={
            "id": "request-1", "status": "pending", "acme_challenge": "http01",
            "acme_dns_provider": None,
        }))

    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        side_effect=_capture
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-change", GW_ID,
        "--listener-id", LISTENER_ID, "--acme-challenge", "http01",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {
        "acme_challenge": "http01", "expected_certificate_revision": "a" * 64,
    }
    assert "request-1" in result.stdout


def test_listener_validation_change_dns_credentials_file_not_logged(
    runner, mock_api, tmp_path, monkeypatch,
):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    secret = "private-token-123"
    path = tmp_path / "dns.json"
    path.write_text(json.dumps({"application_key": "key", "application_secret": secret}))
    captured: dict[str, Any] = {}
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload()])
    )

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(202, json=_validation_listener_payload(pending_validation={
            "id": "request-2", "status": "pending", "acme_challenge": "dns01",
            "acme_dns_provider": "ovh",
        }))

    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        side_effect=_capture
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-change", GW_ID,
        "--listener-id", LISTENER_ID, "--acme-challenge", "dns01",
        "--dns-provider", "ovh", "--dns-credentials-file", str(path),
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["acme_dns_credentials"]["application_secret"] == secret
    assert secret not in result.stdout
    assert json.loads(result.stdout)["pending_request_id"] == "request-2"


def test_listener_validation_change_requires_api_revision(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload(
            certificate_revision=None,
        )])
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-change", GW_ID,
        "--listener-id", LISTENER_ID, "--acme-challenge", "http01",
    ])
    assert result.exit_code == 1
    assert "no certificate revision" in result.stdout


def test_listener_validation_change_rejects_unconfirmed_response(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload()])
    )
    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        return_value=httpx.Response(202, json=_validation_listener_payload())
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-change", GW_ID,
        "--listener-id", LISTENER_ID, "--acme-challenge", "http01",
    ])
    assert result.exit_code == 1
    assert "did not confirm" in result.stdout


def test_listener_validation_change_409_does_not_echo_secret(
    runner, mock_api, tmp_path,
):
    secret = "private-token-456"
    path = tmp_path / "dns.json"
    path.write_text(json.dumps({"api_token": secret}))
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload()])
    )
    mock_api.get(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(200, json=_gw_payload())
    )
    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        return_value=httpx.Response(409, json={"detail": f"conflict {secret}"})
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-change", GW_ID,
        "--listener-id", LISTENER_ID, "--acme-challenge", "dns01",
        "--dns-provider", "cloudflare", "--dns-credentials-file", str(path),
    ])
    assert result.exit_code == 1
    assert "conflict" in result.stdout.lower()
    assert secret not in result.stdout


def test_listener_validation_retry_reuses_pending_id(runner, mock_api):
    pending = {"id": "request-3", "status": "failed", "acme_challenge": "dns01",
               "acme_dns_provider": "cloudflare"}
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload(
            pending_validation=pending,
        )])
    )
    mock_api.post(
        f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change/retry"
    ).mock(return_value=httpx.Response(202, json=_validation_listener_payload(
        pending_validation={**pending, "status": "pending"},
    )))
    result = runner.invoke(app, [
        "appgw", "listener", "validation-retry", GW_ID, "--listener-id", LISTENER_ID,
    ])
    assert result.exit_code == 0, result.stdout
    assert "request-3" in result.stdout


def test_listener_validation_retry_sends_expected_request_id(runner, mock_api):
    pending = {"id": "request-4", "status": "failed", "acme_challenge": "http01",
               "acme_dns_provider": None}
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload(
            pending_validation=pending,
        )])
    )
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["params"] = dict(request.url.params)
        return httpx.Response(202, json=_validation_listener_payload(
            pending_validation={**pending, "status": "pending"},
        ))

    mock_api.post(
        f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change/retry"
    ).mock(side_effect=_capture)
    result = runner.invoke(app, [
        "appgw", "listener", "validation-retry", GW_ID, "--listener-id", LISTENER_ID,
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["params"] == {"expected_request_id": "request-4"}


def test_listener_validation_change_already_promoted_json_is_language_free(
    runner, mock_api, monkeypatch,
):
    from cetic import i18n

    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload()])
    )
    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        return_value=httpx.Response(202, json=_validation_listener_payload(
            acme_challenge="http01", acme_dns_provider=None, certificate_revision="b" * 64,
        ))
    )
    monkeypatch.setenv("CCP_LANG", "fr")
    i18n.reset()
    try:
        result = runner.invoke(app, [
            "appgw", "listener", "validation-change", GW_ID,
            "--listener-id", LISTENER_ID, "--acme-challenge", "http01",
        ])
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout)["validation"] == "completed"


@pytest.mark.parametrize(
    ("gateway", "after", "expected", "expected_fr"),
    [
        ({"status": "active"},
         {"pending_validation": {"id": "other", "status": "issuing",
                                 "acme_challenge": "http01", "acme_dns_provider": None}},
         "A validation is already in progress on this domain.",
         "Une validation est déjà en cours sur ce domaine."),
        ({"status": "active"}, {"certificate_revision": "c" * 64},
         "The certificate revision changed.",
         "La révision du certificat a changé."),
        ({"status": "active"}, {"acme_status": "failed"},
         "No certificate is in service on this domain.",
         "Aucun certificat n’est en service sur ce domaine."),
        ({"status": "error"}, {},
         "The gateway is not active.",
         "La passerelle n’est pas active."),
        ({"status": "active"}, {},
         "Conflict: the gateway or the domain changed.",
         "Conflit : la passerelle ou le domaine a changé."),
    ],
    ids=["in-progress", "revision-changed", "no-certificate", "gateway-not-active", "generic"],
)
def test_listener_validation_change_409_cause_from_structured_state(
    runner, mock_api, monkeypatch, gateway, after, expected, expected_fr,
):
    """La cause vient de l'état relu, jamais du texte (français) de l'API."""
    from cetic import i18n

    mock_api.get(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(200, json=_gw_payload(**gateway))
    )
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(side_effect=[
        httpx.Response(200, json=[_validation_listener_payload()]),
        httpx.Response(200, json=[_validation_listener_payload(**after)]),
        httpx.Response(200, json=[_validation_listener_payload()]),
        httpx.Response(200, json=[_validation_listener_payload(**after)]),
    ])
    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        return_value=httpx.Response(409, json={"detail": "texte libre sans valeur"})
    )
    args = ["appgw", "listener", "validation-change", GW_ID,
            "--listener-id", LISTENER_ID, "--acme-challenge", "http01"]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert expected in result.stdout
    assert "texte libre" not in result.stdout
    monkeypatch.setenv("CCP_LANG", "fr")
    i18n.reset()
    try:
        result = runner.invoke(app, args)
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
    assert result.exit_code == 1
    assert expected_fr in result.stdout


def test_listener_validation_change_409_generic_when_reread_fails(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}").mock(
        return_value=httpx.Response(503, json={"detail": "unavailable"})
    )
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload()])
    )
    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        return_value=httpx.Response(409, json={"detail": "x"})
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-change", GW_ID,
        "--listener-id", LISTENER_ID, "--acme-challenge", "http01",
    ])
    assert result.exit_code == 1
    assert "Conflict: the gateway or the domain changed." in result.stdout


def test_listener_validation_change_400_fixed_message(runner, mock_api, tmp_path):
    secret = "private-token-789"
    path = tmp_path / "dns.json"
    path.write_text(json.dumps({"api_token": secret}))
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload()])
    )
    mock_api.post(f"/v1/app-gateways/{GW_ID}/listeners/{LISTENER_ID}/validation-change").mock(
        return_value=httpx.Response(400, json={"detail": f"bad {secret}"})
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-change", GW_ID,
        "--listener-id", LISTENER_ID, "--acme-challenge", "dns01",
        "--dns-provider", "nope", "--dns-credentials-file", str(path),
    ])
    assert result.exit_code == 1
    assert "The API rejected the request: check the challenge type and DNS provider." in result.stdout
    assert secret not in result.stdout


def test_listener_validation_retry_requires_pending_request(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/listeners").mock(
        return_value=httpx.Response(200, json=[_validation_listener_payload()])
    )
    result = runner.invoke(app, [
        "appgw", "listener", "validation-retry", GW_ID, "--listener-id", LISTENER_ID,
    ])
    assert result.exit_code == 1
    assert "no pending validation" in result.stdout.lower()


# ---------------------------------------------------------------------------
# Sub-app : route create avec basic auth (v0.12.0)
# ---------------------------------------------------------------------------


def test_route_create_with_basic_auth(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                "id": ROUTE_ID,
                "basic_auth_secret_ref": "secret/appgw/route-xyz",
            },
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/routes").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
            "--basic-auth-user", "alice:s3cret",
            "--basic-auth-user", "bob:hunter2",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["basic_auth_users"] == [
        {"user": "alice", "password": "s3cret"},
        {"user": "bob", "password": "hunter2"},
    ]


def test_route_create_basic_auth_password_with_colon(runner, mock_api):
    """Le séparateur est le PREMIER `:` — pwd peut contenir des `:`."""
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json={"id": ROUTE_ID})

    mock_api.post(f"/v1/app-gateways/{GW_ID}/routes").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
            "--basic-auth-user", "alice:p4ss:w:rd",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["basic_auth_users"] == [
        {"user": "alice", "password": "p4ss:w:rd"},
    ]


def test_route_create_basic_auth_invalid_format(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
            "--basic-auth-user", "noseparator",
        ],
    )
    assert result.exit_code == 1
    assert "user:password" in result.stdout


def test_route_create_basic_auth_duplicate_user(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
            "--basic-auth-user", "alice:x",
            "--basic-auth-user", "alice:y",
        ],
    )
    assert result.exit_code == 1
    assert "duplicated" in result.stdout.lower()


# ---------------------------------------------------------------------------
# Sub-app : route get + update (v0.12.0)
# ---------------------------------------------------------------------------


def test_route_get_masks_basic_auth_when_configured(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/routes").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": ROUTE_ID,
                    "priority": 100,
                    "path_match": "/admin",
                    "basic_auth_secret_ref": "secret/appgw/admin",
                    "waf_preset": "strict",
                }
            ],
        )
    )
    result = runner.invoke(
        app,
        ["appgw", "route", "get", GW_ID, "--route-id", ROUTE_ID],
    )
    assert result.exit_code == 0, result.stdout
    assert "configured" in result.stdout
    # Le secret_ref brut ne doit pas être affiché.
    assert "secret/appgw/admin" not in result.stdout


def test_route_get_basic_auth_disabled(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/routes").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": ROUTE_ID,
                    "priority": 100,
                    "path_match": "/api",
                    "basic_auth_secret_ref": None,
                    "waf_preset": "off",
                }
            ],
        )
    )
    result = runner.invoke(
        app,
        ["appgw", "route", "get", GW_ID, "--route-id", ROUTE_ID],
    )
    assert result.exit_code == 0, result.stdout
    assert "disabled" in result.stdout


def test_route_get_not_found(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/routes").mock(
        return_value=httpx.Response(200, json=[])
    )
    result = runner.invoke(
        app,
        ["appgw", "route", "get", GW_ID, "--route-id", ROUTE_ID],
    )
    assert result.exit_code == 1
    assert "no route" in result.stdout.lower()


def test_route_update_priority_only(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": ROUTE_ID, "priority": 200})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "update", GW_ID,
            "--route-id", ROUTE_ID,
            "--priority", "200",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"priority": 200}


def test_route_update_basic_auth_enable(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": ROUTE_ID})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "update", GW_ID,
            "--route-id", ROUTE_ID,
            "--basic-auth-user", "alice:newpwd",
            "--basic-auth-user", "bob:newpwd",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["basic_auth_users"] == [
        {"user": "alice", "password": "newpwd"},
        {"user": "bob", "password": "newpwd"},
    ]
    # En mode enable on n'envoie PAS basic_auth_secret_ref.
    assert "basic_auth_secret_ref" not in captured["body"]


def test_route_update_basic_auth_disable(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": ROUTE_ID})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "update", GW_ID,
            "--route-id", ROUTE_ID,
            "--no-basic-auth",
        ],
    )
    assert result.exit_code == 0, result.stdout
    # L'API désactive sur une liste vide ; `basic_auth_secret_ref: null`
    # était ignoré.
    assert captured["body"] == {"basic_auth_users": []}


def test_route_create_with_strip_prefix(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json={
                "id": ROUTE_ID,
                "path_match": "/web-app",
                "strip_prefix": True,
            },
        )

    mock_api.post(f"/v1/app-gateways/{GW_ID}/routes").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "appgw", "route", "create", GW_ID,
            "--listener-id", LISTENER_ID,
            "--target-group-id", TG_ID,
            "--path", "/web-app",
            "--strip-prefix",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["strip_prefix"] is True
    assert captured["body"]["path_match"] == "/web-app"


def test_route_update_strip_prefix_enable(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": ROUTE_ID, "strip_prefix": True})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "update", GW_ID,
            "--route-id", ROUTE_ID,
            "--strip-prefix",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"strip_prefix": True}


def test_route_update_strip_prefix_disable(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": ROUTE_ID, "strip_prefix": False})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "update", GW_ID,
            "--route-id", ROUTE_ID,
            "--no-strip-prefix",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"strip_prefix": False}


def test_route_update_strip_prefix_omitted_preserved(runner, mock_api):
    """Omettre --strip-prefix/--no-strip-prefix ne touche pas au champ."""
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": ROUTE_ID})

    mock_api.patch(f"/v1/app-gateways/{GW_ID}/routes/{ROUTE_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(
        app,
        [
            "appgw", "route", "update", GW_ID,
            "--route-id", ROUTE_ID,
            "--priority", "200",
        ],
    )
    assert result.exit_code == 0, result.stdout
    # Only --priority was passed → no strip_prefix in body.
    assert "strip_prefix" not in captured["body"]


def test_route_list_shows_strip_prefix(runner, mock_api):
    mock_api.get(f"/v1/app-gateways/{GW_ID}/routes").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": ROUTE_ID,
                    "priority": 10,
                    "listener_id": LISTENER_ID,
                    "path_match": "/web-app",
                    "strip_prefix": True,
                    "target_group_id": TG_ID,
                    "waf_preset": "off",
                },
            ],
        )
    )
    result = runner.invoke(app, ["appgw", "route", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    # The Strip prefix column should show "yes" when strip_prefix=True.
    assert "Strip prefix" in result.stdout
    assert "yes" in result.stdout


def test_route_update_basic_auth_conflicting_flags(runner, mock_api):
    result = runner.invoke(
        app,
        [
            "appgw", "route", "update", GW_ID,
            "--route-id", ROUTE_ID,
            "--basic-auth-user", "alice:x",
            "--no-basic-auth",
        ],
    )
    assert result.exit_code == 1
    assert "incompatible" in result.stdout


def test_route_update_no_fields_fails(runner, mock_api):
    result = runner.invoke(
        app,
        ["appgw", "route", "update", GW_ID, "--route-id", ROUTE_ID],
    )
    assert result.exit_code == 1
    assert "nothing to change" in result.stdout.lower()


# ---------------------------------------------------------------------------
# acme-providers (v0.12.0)
# ---------------------------------------------------------------------------


def test_acme_providers_forme_de_l_api(runner, mock_api):
    """Forme réelle de l'API (`{clé: {label, fields}}`, catalogue partagé avec
    le LB). Les anciens tests utilisaient une liste et une enveloppe
    `{"providers": [...]}` que l'API ne rend pas : la commande affichait une
    liste vide en vrai."""
    mock_api.get("/v1/app-gateways/acme/dns-providers").mock(
        return_value=httpx.Response(
            200,
            json={
                "cloudflare": {"label": "Cloudflare", "fields": ["api_token"]},
                "route53": {"label": "AWS Route53",
                            "fields": ["aws_access_key_id", "aws_secret_access_key"]},
            },
        )
    )
    result = runner.invoke(app, ["appgw", "acme-providers"])
    assert result.exit_code == 0, result.stdout
    assert "cloudflare" in result.stdout
    assert "AWS Route53" in result.stdout
    assert "aws_access_key_id" in result.stdout
    assert "Available DNS-01 providers (2)" in result.stdout


def test_acme_providers_500(runner, mock_api):
    mock_api.get("/v1/app-gateways/acme/dns-providers").mock(
        return_value=httpx.Response(500, json={"detail": "boom"})
    )
    result = runner.invoke(app, ["appgw", "acme-providers"])
    assert result.exit_code == 1
    assert "Server error" in result.stdout


# ---------------------------------------------------------------------------
# Garde-fous : branding + structure
# ---------------------------------------------------------------------------


def test_no_legacy_brand_terminology():
    """Garde-fou : aucune référence à l'ancien branding (cloud-lake / cl-*)."""
    import pathlib

    f = pathlib.Path(__file__).parent.parent / "cetic" / "commands" / "appgw.py"
    text = f.read_text(encoding="utf-8").lower()
    for token in ("cloud-lake", "cloudlake", "cloud_lake"):
        assert token not in text, f"{f} contient interdit : {token}"
    # `cl-*` historique : on ne doit pas voir cl-appgw / cl-lb dans le code.
    assert "cl-appgw" not in text
    assert "cl-lb" not in text


def test_appgw_app_command_count():
    """L'inventaire CLI inclut le cache domaine et la validation différée du certificat.

    Typer stocke `c.name=None` quand `@app.command()` est utilisé sans
    paramètre `name=...`. Dans ce cas le nom CLI dérive de la fonction.
    """
    from cetic.commands import appgw

    def _names(commands: list[Any]) -> set[str]:
        return {c.name or c.callback.__name__.replace("_", "-") for c in commands}

    top_level = _names(appgw.app.registered_commands)
    # list, get, create, update, delete, attach-ip, detach-ip, health,
    # acme-providers, plans — `update` (#53 : page d'indisponibilité)
    assert len(top_level) == 10, top_level
    for expected in (
        "list", "get", "create", "update", "delete",
        "attach-ip", "detach-ip", "health", "acme-providers", "plans",
    ):
        assert expected in top_level, f"{expected} manquant dans {top_level}"

    listener_cmds = _names(appgw.listener_app.registered_commands)
    # add, get, list, cache, delete, renew-cert, rotate-cert (#53 : certificat client), update,
    # validation-change, validation-retry
    assert len(listener_cmds) == 10, listener_cmds
    for expected in (
        "add", "get", "list", "cache", "delete", "renew-cert", "rotate-cert", "update",
        "validation-change", "validation-retry",
    ):
        assert expected in listener_cmds, f"listener {expected} manquant"

    tg_cmds = _names(appgw.tg_app.registered_commands)
    assert len(tg_cmds) == 4, tg_cmds  # create, list, update, delete
    for expected in ("create", "list", "update", "delete"):
        assert expected in tg_cmds, f"tg {expected} manquant"

    tg_member_cmds = _names(appgw.tg_member_app.registered_commands)
    assert len(tg_member_cmds) == 3, tg_member_cmds  # add, list (#53), remove

    route_cmds = _names(appgw.route_app.registered_commands)
    assert len(route_cmds) == 5, route_cmds  # create, get, list, update, delete
    for expected in ("create", "get", "list", "update", "delete"):
        assert expected in route_cmds, f"route {expected} manquant"

    cache_cmds = _names(appgw.cache_app.registered_commands)
    assert cache_cmds == {"show", "purge"}
    total = (
        len(top_level)
        + len(listener_cmds)
        + len(tg_cmds)
        + len(tg_member_cmds)
        + len(route_cmds)
        + len(cache_cmds)
    )
    assert total == 34  # #1828 : listener update, politiques d’accès ; cache par domaine ; validation différée


def test_format_api_error_messages():
    from cetic import client as client_mod
    from cetic.commands.appgw import _format_api_error

    assert "Not authenticated" in _format_api_error(client_mod.APIError(401, "x"))
    assert "Access denied" in _format_api_error(client_mod.APIError(403, "x"))
    assert "not found" in _format_api_error(client_mod.APIError(404, "x"))
    assert "Quota reached" in _format_api_error(
        client_mod.APIError(409, "max_app_gateways=2 reached")
    )
    assert "Conflict" in _format_api_error(client_mod.APIError(409, "duplicate name"))
    assert "Invalid parameters" in _format_api_error(client_mod.APIError(422, "x"))
    assert "Server error" in _format_api_error(client_mod.APIError(503, "x"))


def test_status_color_helper():
    from cetic.commands.appgw import _status_color

    assert _status_color("UP") == "green"
    assert _status_color("active") == "green"
    assert _status_color("issued") == "green"
    assert _status_color("DOWN") == "red"
    assert _status_color("error") == "red"
    assert _status_color("creating") == "yellow"
    assert _status_color("pending") == "yellow"
    assert _status_color("") == "white"
