"""Tests pour `cetic vpn` (gateway/peer/config/rotate/policy).

Couvre les deux modèles de clé :
    - souverain (défaut) : la CLI génère la paire localement, n'envoie que la
      clé publique, et substitue la clé privée dans le placeholder du .conf
    - géré (--managed) : la plateforme renvoie un .conf complet, écrit tel quel
"""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from cetic.main import app

GW_ID = "11111111-2222-3333-4444-555555555555"
PEER_ID = "99999999-8888-7777-6666-555555555555"
VPC_ID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

PLACEHOLDER = "__INJECT_LOCAL_PRIVATE_KEY__"


def _gw(
    gid: str = GW_ID,
    name: str = "vpn-prod",
    region: str = "PAR",
    status: str = "active",
    endpoint_host: str = "vpn.par.cloud.cetic-group.com",
) -> dict[str, Any]:
    return {
        "id": gid,
        "name": name,
        "region": region,
        "plan": "small",
        "vpc_id": VPC_ID,
        "vpc_ids": [VPC_ID],
        "status": status,
        "endpoint_host": endpoint_host,
        "endpoint_port": 51820,
        "peer_pool_cidr": "10.80.0.0/24",
        "created_at": "2026-06-10T10:00:00Z",
    }


def _config_with_placeholder() -> str:
    return (
        "[Interface]\n"
        f"PrivateKey = {PLACEHOLDER}\n"
        "Address = 10.80.0.5/32\n"
        "\n"
        "[Peer]\n"
        "PublicKey = GWPUBKEYBASE64==\n"
        "Endpoint = vpn.par.cloud.cetic-group.com:51820\n"
        "AllowedIPs = 10.0.0.0/16\n"
        "PersistentKeepalive = 25\n"
    )


def _config_managed() -> str:
    return (
        "[Interface]\n"
        "PrivateKey = MANAGEDPRIVATEKEYBASE64==\n"
        "Address = 10.80.0.6/32\n"
        "\n"
        "[Peer]\n"
        "PublicKey = GWPUBKEYBASE64==\n"
        "Endpoint = vpn.par.cloud.cetic-group.com:51820\n"
        "AllowedIPs = 10.0.0.0/16\n"
        "PersistentKeepalive = 25\n"
    )


def _peer(
    model: str = "A",
    config: str | None = None,
    peer_type: str = "client",
) -> dict[str, Any]:
    return {
        "id": PEER_ID,
        "gateway_id": GW_ID,
        "name": "alice-laptop",
        "ip": "10.80.0.5",
        "public_key": "PEERPUBKEYBASE64==",
        "model": model,
        "peer_type": peer_type,
        "one_time": False,
        "store_private_key": model == "B",
        "revealed": False,
        "last_handshake_at": None,
        "created_at": "2026-06-10T10:00:00Z",
        "config": config,
    }


# ---------------------------------------------------------------------------
# Enregistrement de la sous-app
# ---------------------------------------------------------------------------


def test_vpn_subapp_registered():
    names = [g.name for g in app.registered_groups]
    assert "vpn" in names


# ---------------------------------------------------------------------------
# gateway list / get / delete
# ---------------------------------------------------------------------------


def test_gateway_list_table(runner, mock_api):
    mock_api.get("/v1/vpn/gateways").mock(
        return_value=httpx.Response(200, json=[_gw(), _gw(name="vpn-dev")])
    )
    result = runner.invoke(app, ["vpn", "gateway", "list"])
    assert result.exit_code == 0, result.stdout
    assert "vpn-prod" in result.stdout
    assert "PAR" in result.stdout
    assert "vpn.par.cloud.cetic-group.com" in result.stdout


def test_gateway_get(runner, mock_api):
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}").mock(
        return_value=httpx.Response(200, json=_gw())
    )
    result = runner.invoke(app, ["vpn", "gateway", "get", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "vpn-prod" in result.stdout


def test_gateway_get_404(runner, mock_api):
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}").mock(
        return_value=httpx.Response(404, json={"detail": "not found"})
    )
    result = runner.invoke(app, ["vpn", "gateway", "get", GW_ID])
    assert result.exit_code == 1
    assert "not found" in result.stdout


def test_gateway_create_sends_correct_body(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_gw(region="RNN"))

    mock_api.post("/v1/vpn/gateways").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "vpn", "gateway", "create",
            "--name", "vpn-prod", "--region", "RNN",
            "--vpc", VPC_ID,
            "--dns", "10.0.0.2",
            "--pool-cidr", "10.80.0.0/24",
            "--tags", "prod",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {
        "name": "vpn-prod",
        "region": "RNN",
        "vpc_ids": [VPC_ID],
        "plan": "small",
        "dns": "10.0.0.2",
        "peer_pool_cidr": "10.80.0.0/24",
        "tags": ["prod"],
    }
    assert "VPN gateway created" in result.stdout


def test_gateway_create_multi_vpc(runner, mock_api):
    captured: dict[str, Any] = {}
    vpc2 = "bbbbbbbb-cccc-dddd-eeee-ffffffffffff"

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_gw())

    mock_api.post("/v1/vpn/gateways").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        ["vpn", "gateway", "create", "--name", "g", "--region", "PAR",
         "--vpc", VPC_ID, "--vpc", vpc2],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["vpc_ids"] == [VPC_ID, vpc2]


def test_gateway_delete_success(runner, mock_api):
    mock_api.delete(f"/v1/vpn/gateways/{GW_ID}").mock(
        return_value=httpx.Response(204)
    )
    result = runner.invoke(app, ["vpn", "gateway", "delete", GW_ID, "--yes"])
    assert result.exit_code == 0, result.stdout
    assert "deleted" in result.stdout


def test_gateway_delete_aborted_without_yes(runner, mock_api):
    result = runner.invoke(app, ["vpn", "gateway", "delete", GW_ID], input="n\n")
    assert result.exit_code != 0
    assert not any(call.request.method == "DELETE" for call in mock_api.calls)


# ---------------------------------------------------------------------------
# peer add — Model A (souverain, défaut)
# ---------------------------------------------------------------------------


def test_peer_add_sovereign_generates_local_key(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_peer(model="A", config=_config_with_placeholder()))

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=_capture)
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "alice-laptop"])
    assert result.exit_code == 0, result.stdout

    # Le body ne contient QUE la clé publique (la privée ne quitte pas le poste).
    assert "public_key" in captured["body"]
    assert "store_private_key" not in captured["body"]
    pub = captured["body"]["public_key"]
    # Clé publique Curve25519 : 32 octets en base64.
    assert len(base64.b64decode(pub)) == 32

    # Le .conf est écrit, placeholder substitué par une vraie clé locale.
    conf = Path(tmp_path / "alice-laptop.conf")
    assert conf.is_file()
    content = conf.read_text(encoding="utf-8")
    assert PLACEHOLDER not in content
    assert "PrivateKey = " in content
    # Mode 0600.
    assert (conf.stat().st_mode & 0o777) == 0o600

    # Message d'utilisation côté client : importer dans l'app WireGuard.
    assert "WireGuard" in result.stdout
    assert "wireguard.com/install" in result.stdout
    # Body sans peer_type/site_cidrs pour un peer client.
    assert "peer_type" not in captured["body"]
    assert "site_cidrs" not in captured["body"]


def test_peer_add_sovereign_rejects_managed_subflags(runner, mock_api):
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "alice", "--no-store"])
    assert result.exit_code == 1
    assert "--managed" in result.stdout
    assert not any(call.request.method == "POST" for call in mock_api.calls)


# ---------------------------------------------------------------------------
# peer add — site-à-site (--site)
# ---------------------------------------------------------------------------


def test_peer_add_site_sends_peer_type_and_cidrs(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json=_peer(
                model="A", config=_config_with_placeholder(), peer_type="site"
            ),
        )

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "vpn", "peer", "add", GW_ID, "datacenter-paris",
            "--site", "192.168.10.0/24,192.168.20.0/24",
        ],
    )
    assert result.exit_code == 0, result.stdout

    # peer_type=site + site_cidrs aplaties depuis la liste séparée par virgule.
    assert captured["body"]["peer_type"] == "site"
    assert captured["body"]["site_cidrs"] == ["192.168.10.0/24", "192.168.20.0/24"]
    # Model A par défaut (pas de --managed) → seule la clé publique envoyée.
    assert "public_key" in captured["body"]
    assert "store_private_key" not in captured["body"]

    conf = Path(tmp_path / "datacenter-paris.conf")
    assert conf.is_file()

    # Message d'utilisation côté site : routeur/pare-feu distant + IP forwarding.
    assert "Site-to-site" in result.stdout
    assert "router" in result.stdout
    assert "IP routing" in result.stdout


def test_peer_add_site_repeated_flag(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201,
            json=_peer(model="A", config=_config_with_placeholder(), peer_type="site"),
        )

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        [
            "vpn", "peer", "add", GW_ID, "site-b",
            "--site", "10.10.0.0/16", "--site", "10.20.0.0/16",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["site_cidrs"] == ["10.10.0.0/16", "10.20.0.0/16"]


def test_peer_add_site_managed(runner, mock_api, tmp_path, monkeypatch):
    """--site + --managed : la plateforme génère la clé, peer_type reste site."""
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            201, json=_peer(model="B", config=_config_managed(), peer_type="site")
        )

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        ["vpn", "peer", "add", GW_ID, "site-c", "--site", "172.16.0.0/24", "--managed"],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["peer_type"] == "site"
    assert captured["body"]["site_cidrs"] == ["172.16.0.0/24"]
    # Mode géré : pas de clé publique envoyée.
    assert "public_key" not in captured["body"]
    assert captured["body"]["store_private_key"] is True


# ---------------------------------------------------------------------------
# peer add — Model B (--managed)
# ---------------------------------------------------------------------------


def test_peer_add_managed_writes_config_as_is(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_peer(model="B", config=_config_managed()))

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=_capture)
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob-laptop", "--managed"])
    assert result.exit_code == 0, result.stdout

    # Pas de clé publique envoyée en mode géré.
    assert "public_key" not in captured["body"]
    assert captured["body"]["store_private_key"] is True
    assert captured["body"]["one_time"] is False

    conf = Path(tmp_path / "bob-laptop.conf")
    assert conf.is_file()
    content = conf.read_text(encoding="utf-8")
    assert "MANAGEDPRIVATEKEYBASE64==" in content
    assert (conf.stat().st_mode & 0o777) == 0o600


def test_peer_add_managed_no_store_one_time(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_peer(model="B", config=_config_managed()))

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=_capture)
    result = runner.invoke(
        app,
        ["vpn", "peer", "add", GW_ID, "bob", "--managed", "--no-store", "--one-time"],
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["store_private_key"] is False
    assert captured["body"]["one_time"] is True


# ---------------------------------------------------------------------------
# peer list / rm
# ---------------------------------------------------------------------------


def test_peer_list(runner, mock_api):
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(200, json=[_peer(model="A")])
    )
    result = runner.invoke(app, ["vpn", "peer", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "alice-laptop" in result.stdout
    assert "10.80.0.5" in result.stdout


def test_peer_rm_success(runner, mock_api):
    mock_api.delete(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}").mock(
        return_value=httpx.Response(204)
    )
    result = runner.invoke(app, ["vpn", "peer", "rm", GW_ID, PEER_ID, "--yes"])
    assert result.exit_code == 0, result.stdout
    assert "removed" in result.stdout


# ---------------------------------------------------------------------------
# config (re-download)
# ---------------------------------------------------------------------------


def test_config_download_managed(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": _config_managed()})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "bob"])
    assert result.exit_code == 0, result.stdout
    conf = Path(tmp_path / "bob.conf")
    assert conf.is_file()
    assert (conf.stat().st_mode & 0o777) == 0o600
    # Sans peer_type → message client par défaut.
    assert "WireGuard" in result.stdout


def test_config_download_site_hint(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(
            200, json={"config": _config_managed(), "peer_type": "site"}
        )
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "site-a"])
    assert result.exit_code == 0, result.stdout
    assert "Site-to-site" in result.stdout
    assert "router" in result.stdout


def test_config_download_409_sovereign(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(409, json={"detail": "Clé inconnue du serveur — rotation requise."})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "Conflict" in result.stdout


def test_config_download_410_one_time(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(410, json={"detail": "Config déjà récupérée."})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "Unavailable" in result.stdout


def test_config_download_uses_post(runner, mock_api, tmp_path, monkeypatch):
    """Plateforme #2575 : la révélation passe par POST, le GET n'est pas appelé."""
    monkeypatch.chdir(tmp_path)
    route_post = mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": _config_managed()})
    )
    route_get = mock_api.get(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": _config_managed()})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "bob"])
    assert result.exit_code == 0, result.stdout
    assert route_post.call_count == 1
    assert route_get.call_count == 0


def test_config_download_falls_back_to_get_on_old_platform(runner, mock_api, tmp_path, monkeypatch):
    """Plateforme antérieure à #2575 : POST inconnu (405), repli sur le GET."""
    monkeypatch.chdir(tmp_path)
    route_post = mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(405, json={"detail": "Method Not Allowed"})
    )
    route_get = mock_api.get(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": _config_managed()})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "bob"])
    assert result.exit_code == 0, result.stdout
    assert route_post.call_count == 1
    assert route_get.call_count == 1
    assert Path(tmp_path / "bob.conf").is_file()


def test_config_download_403_explains_the_permission(runner, mock_api):
    route_get = mock_api.get(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": "ne doit pas servir"})
    )
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(403, json={"detail": "Forbidden"})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    # Détail du serveur conservé, et le refus est expliqué (clés write comprises).
    assert "Forbidden" in result.stdout
    assert "write" in result.stdout
    # Un refus n'est jamais contourné par l'ancienne route.
    assert route_get.call_count == 0


def test_config_download_fallback_get_refusal_is_reported(runner, mock_api):
    """405 puis 410 sur le GET de repli : le refus du GET est rendu tel quel."""
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(405, json={"detail": "Method Not Allowed"})
    )
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(410, json={"detail": "Config déjà récupérée."})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "Config déjà récupérée." in result.stdout


def test_config_download_network_error_explains_one_time(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        side_effect=httpx.ReadTimeout("timeout")
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "ReadTimeout" in result.stdout
    assert "cetic vpn rotate" in result.stdout


# ---------------------------------------------------------------------------
# rotate
# ---------------------------------------------------------------------------


def test_rotate_sovereign_regen_local(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200, json={"config": _config_with_placeholder(), "public_key": "NEWPUB=="}
        )

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/rotate").mock(side_effect=_capture)
    result = runner.invoke(app, ["vpn", "rotate", GW_ID, PEER_ID, "--name", "alice"])
    assert result.exit_code == 0, result.stdout

    # Nouvelle clé publique envoyée.
    assert "public_key" in captured["body"]
    assert len(base64.b64decode(captured["body"]["public_key"])) == 32

    conf = Path(tmp_path / "alice.conf")
    content = conf.read_text(encoding="utf-8")
    assert PLACEHOLDER not in content
    assert (conf.stat().st_mode & 0o777) == 0o600


def test_rotate_managed_server_regen(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"config": _config_managed(), "public_key": "NEWPUB=="})

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/rotate").mock(side_effect=_capture)
    result = runner.invoke(app, ["vpn", "rotate", GW_ID, PEER_ID, "--managed", "--name", "bob"])
    assert result.exit_code == 0, result.stdout
    # Pas de clé publique envoyée : la plateforme régénère.
    assert "public_key" not in captured["body"]
    conf = Path(tmp_path / "bob.conf")
    assert "MANAGEDPRIVATEKEYBASE64==" in conf.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# policy get / set
# ---------------------------------------------------------------------------


def test_policy_get(runner, mock_api):
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}/policy").mock(
        return_value=httpx.Response(
            200, json={"groups": {"admins": ["alice"]}, "rules": [{"allow": "10.0.0.0/16"}]}
        )
    )
    result = runner.invoke(app, ["vpn", "policy", "get", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "admins" in result.stdout
    assert "10.0.0.0/16" in result.stdout


def test_policy_set_from_file(runner, mock_api, tmp_path):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"groups": {}, "rules": [{"allow": "10.0.0.0/16"}]})

    mock_api.put(f"/v1/vpn/gateways/{GW_ID}/policy").mock(side_effect=_capture)

    pfile = tmp_path / "policy.json"
    pfile.write_text(
        json.dumps({"groups": {"admins": ["alice"]}, "rules": [{"allow": "10.0.0.0/16"}]}),
        encoding="utf-8",
    )
    result = runner.invoke(app, ["vpn", "policy", "set", GW_ID, "--file", str(pfile)])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["groups"] == {"admins": ["alice"]}
    assert captured["body"]["rules"] == [{"allow": "10.0.0.0/16"}]
    assert "updated" in result.stdout


def test_policy_set_from_stdin(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"groups": {}, "rules": []})

    mock_api.put(f"/v1/vpn/gateways/{GW_ID}/policy").mock(side_effect=_capture)
    result = runner.invoke(
        app, ["vpn", "policy", "set", GW_ID], input='{"groups": {}, "rules": []}'
    )
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"groups": {}, "rules": []}


def test_policy_set_invalid_json(runner, mock_api):
    result = runner.invoke(app, ["vpn", "policy", "set", GW_ID], input="{not json")
    assert result.exit_code == 1
    assert "Invalid JSON" in result.stdout
    assert not any(call.request.method == "PUT" for call in mock_api.calls)


# ---------------------------------------------------------------------------
# Anti-leak : aucun jargon infra dans l'aide
# ---------------------------------------------------------------------------


def test_help_no_infra_jargon(runner):
    result = runner.invoke(app, ["vpn", "--help"])
    assert result.exit_code == 0
    for term in ("WireGuard", "LXC", "FRR", "nftables", "Proxmox"):
        assert term not in result.stdout


# ---------------------------------------------------------------------------
# gateway vpc list / add / rm (hot-plug)
# ---------------------------------------------------------------------------


def test_gateway_vpc_list(runner, mock_api):
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}/vpcs").mock(
        return_value=httpx.Response(
            200,
            json=[
                {"id": VPC_ID, "name": "prod", "vnet_name": "egress",
                 "vnet_cidr": "10.0.0.0/24", "vnet_snat": True},
            ],
        )
    )
    result = runner.invoke(app, ["vpn", "gateway", "vpc", "list", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "prod" in result.stdout
    assert "10.0.0.0/24" in result.stdout


def test_gateway_vpc_add_sends_body(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json={"id": VPC_ID, "name": "prod"})

    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/vpcs").mock(side_effect=_capture)
    result = runner.invoke(app, ["vpn", "gateway", "vpc", "add", GW_ID, VPC_ID])
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"vpc_id": VPC_ID}
    assert "added" in result.stdout


def test_gateway_vpc_rm(runner, mock_api):
    mock_api.delete(f"/v1/vpn/gateways/{GW_ID}/vpcs/{VPC_ID}").mock(
        return_value=httpx.Response(204)
    )
    result = runner.invoke(app, ["vpn", "gateway", "vpc", "rm", GW_ID, VPC_ID, "--yes"])
    assert result.exit_code == 0, result.stdout
    assert "removed" in result.stdout


# ---------------------------------------------------------------------------
# gateway attach-ip / detach-ip
# ---------------------------------------------------------------------------


def test_gateway_attach_ip(runner, mock_api):
    gw = _gw()
    gw["public_ip_address"] = "203.0.113.2"
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/attach-ip").mock(
        return_value=httpx.Response(200, json=gw)
    )
    result = runner.invoke(app, ["vpn", "gateway", "attach-ip", GW_ID])
    assert result.exit_code == 0, result.stdout
    assert "203.0.113.2" in result.stdout


def test_gateway_detach_ip(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/detach-ip").mock(
        return_value=httpx.Response(200, json=_gw())
    )
    result = runner.invoke(app, ["vpn", "gateway", "detach-ip", GW_ID, "--yes"])
    assert result.exit_code == 0, result.stdout
    assert "detached" in result.stdout


# ---------------------------------------------------------------------------
# config : robustesse une fois la révélation consommée (revue PR #107)
# ---------------------------------------------------------------------------


def test_config_download_connect_error_does_not_suggest_rotation(runner, mock_api):
    """La requête n'est jamais partie : rien n'est consommé, pas de rotation."""
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        side_effect=httpx.ConnectError("refused")
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "ConnectError" in result.stdout
    assert "cetic vpn rotate" not in result.stdout


def test_config_download_unreadable_body_explains_one_time(runner, mock_api):
    """200 au corps non JSON (proxy, WAF) : la révélation a pu être consommée."""
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, text="<html>proxy</html>")
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "cetic vpn rotate" in result.stdout
    assert "Traceback" not in result.stdout


def _secours(monkeypatch, tmp_path) -> Path:
    import tempfile

    dossier = tmp_path / "secours"
    dossier.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(dossier))
    return dossier


def test_config_download_write_failure_saves_a_fallback_file(runner, mock_api, tmp_path, monkeypatch):
    """Fichier impossible à écrire : la config part dans un fichier 0600 du
    dossier temporaire, jamais sur une sortie qui n'est pas un terminal."""
    monkeypatch.chdir(tmp_path)
    dossier = _secours(monkeypatch, tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": _config_managed()})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "absent/bob"])
    assert result.exit_code == 1
    assert "absent/bob.conf" in result.output
    fichiers = list(dossier.glob("cetic-vpn-*.conf"))
    assert len(fichiers) == 1
    assert (fichiers[0].stat().st_mode & 0o777) == 0o600
    assert fichiers[0].read_text(encoding="utf-8") == _config_managed()
    assert "PrivateKey" not in result.output


def test_config_download_no_fallback_and_no_tty_does_not_leak_the_key(
    runner, mock_api, tmp_path, monkeypatch,
):
    monkeypatch.chdir(tmp_path)
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "inexistant"))
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": _config_managed()})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "absent/bob"])
    assert result.exit_code == 1
    assert "PrivateKey" not in result.output
    assert "cetic vpn rotate" in result.output


def test_write_conf_restricts_rights_before_writing(tmp_path, monkeypatch):
    """Un .conf existant en 0644 passe en 0600 AVANT que la clé n'y soit écrite."""
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    conf = tmp_path / "bob.conf"
    conf.write_text("ANCIENNE", encoding="utf-8")
    conf.chmod(0o644)
    vu: dict[str, int] = {}
    vraie_write = _os.write

    def write_espion(fd, data):
        vu.setdefault("mode", _os.fstat(fd).st_mode & 0o777)
        return vraie_write(fd, data)

    monkeypatch.setattr(_os, "write", write_espion)
    vpn_cmd._write_conf("bob", "PrivateKey = X")
    assert vu["mode"] == 0o600
    assert (conf.stat().st_mode & 0o777) == 0o600


def test_write_conf_keeps_the_inode(tmp_path, monkeypatch):
    """Écriture en place : un fichier monté seul dans un conteneur voit la nouvelle clé."""
    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    conf = tmp_path / "wg0.conf"
    conf.write_text("ANCIENNE", encoding="utf-8")
    inode = conf.stat().st_ino
    vpn_cmd._write_conf("wg0", "NOUVELLE")
    assert conf.stat().st_ino == inode
    assert conf.read_text(encoding="utf-8") == "NOUVELLE"


def test_rotate_write_failure_saves_a_fallback_file(runner, mock_api, tmp_path, monkeypatch):
    """La clé est déjà renouvelée côté serveur : la config n'est pas perdue."""
    monkeypatch.chdir(tmp_path)
    dossier = _secours(monkeypatch, tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/rotate").mock(
        return_value=httpx.Response(200, json={"config": _config_managed(), "public_key": "N=="})
    )
    result = runner.invoke(app, ["vpn", "rotate", GW_ID, PEER_ID, "--managed", "--name", "absent/x"])
    assert result.exit_code == 1
    assert len(list(dossier.glob("cetic-vpn-*.conf"))) == 1


def test_config_download_non_object_json_explains_one_time(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json=["inattendu"])
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "cetic vpn rotate" in result.stdout
    assert "Traceback" not in result.output


def test_config_download_proxy_error_does_not_suggest_rotation(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        side_effect=httpx.ProxyError("proxy")
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "ProxyError" in result.stdout
    assert "cetic vpn rotate" not in result.stdout


def test_config_download_markup_in_file_name_is_escaped(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": _config_managed()})
    )
    _secours(monkeypatch, tmp_path)
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "x[red]"])
    assert result.exit_code == 0, result.output
    # Sans échappement, `[red]` serait lu comme une balise et disparaîtrait.
    assert "x[red].conf" in result.stdout
    assert (tmp_path / "x[red].conf").is_file()


def test_config_download_403_detail_is_not_rich_markup(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(403, json={"detail": "Deny by role [viewer] [/red]"})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "[viewer]" in result.stdout
    assert "Traceback" not in result.stdout


def test_config_download_410_detail_is_not_rich_markup(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(410, json={"detail": "déjà lue [/red]"})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "déjà lue [/red]" in result.stdout


def test_config_download_403_on_fallback_get_has_no_role_explanation(runner, mock_api):
    """Plateforme d'avant #2575 : son 403 ne vient pas du refus de lecture seule."""
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(405, json={"detail": "Method Not Allowed"})
    )
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(403, json={"detail": "Forbidden"})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "Forbidden" in result.stdout
    assert "read-only" not in result.stdout


# ---------------------------------------------------------------------------
# Écriture du .conf : comportements d'avant gardés (revue PR #107, 3e tour)
# ---------------------------------------------------------------------------


def test_write_conf_writes_through_a_symlink(tmp_path, monkeypatch):
    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    reel = tmp_path / "etc"
    reel.mkdir()
    (reel / "wg0.conf").write_text("ANCIENNE", encoding="utf-8")
    (tmp_path / "wg0.conf").symlink_to(reel / "wg0.conf")
    vpn_cmd._write_conf("wg0", "NOUVELLE")
    assert (tmp_path / "wg0.conf").is_symlink()
    assert (reel / "wg0.conf").read_text(encoding="utf-8") == "NOUVELLE"


def test_write_conf_keeps_hard_links(tmp_path, monkeypatch):
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    (tmp_path / "wg0.conf").write_text("ANCIENNE", encoding="utf-8")
    _os.link(tmp_path / "wg0.conf", tmp_path / "copie.conf")
    vpn_cmd._write_conf("wg0", "NOUVELLE")
    assert (tmp_path / "copie.conf").read_text(encoding="utf-8") == "NOUVELLE"


def test_write_conf_accepts_a_long_name(tmp_path, monkeypatch):
    """Un nom proche de NAME_MAX est écrit en place (aucun fichier temporaire allongé)."""
    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    nom = "n" * 240
    vpn_cmd._write_conf(nom, "X")
    assert (tmp_path / f"{nom}.conf").read_text(encoding="utf-8") == "X"


def test_write_conf_in_place_when_the_directory_is_not_writable(tmp_path, monkeypatch):
    """Fichier délégué dans un dossier non inscriptible : écrit en place."""
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    if _os.geteuid() == 0:
        pytest.skip("root ignore les droits du dossier")
    dossier = tmp_path / "etc"
    dossier.mkdir()
    (dossier / "wg0.conf").write_text("ANCIENNE", encoding="utf-8")
    dossier.chmod(0o500)
    try:
        monkeypatch.chdir(dossier)
        vpn_cmd._write_conf("wg0", "NOUVELLE")
        assert (dossier / "wg0.conf").read_text(encoding="utf-8") == "NOUVELLE"
    finally:
        dossier.chmod(0o700)


def test_peer_add_write_failure_still_shows_the_peer_id(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _secours(monkeypatch, tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(201, json=_peer(model="B", config=_config_managed()))
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "absent/bob", "--managed"])
    assert result.exit_code == 1
    assert PEER_ID in result.stdout


def test_peer_add_lost_response_says_the_peer_may_exist(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=httpx.ReadTimeout("t"))
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob", "--managed"])
    assert result.exit_code == 1
    assert "cetic vpn peer list" in result.stdout
    assert "Traceback" not in result.output


def test_rotate_lost_response_says_to_rotate_again(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/rotate").mock(
        side_effect=httpx.ReadTimeout("t")
    )
    result = runner.invoke(app, ["vpn", "rotate", GW_ID, PEER_ID, "--managed"])
    assert result.exit_code == 1
    assert "cetic vpn rotate" in result.stdout
    assert "Traceback" not in result.output


def test_config_download_non_string_config_is_unexpected(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": {"x": 1}})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "no configuration returned" in result.stdout
    # La révélation a pu être consommée : la consigne est donnée.
    assert "cetic vpn rotate" in result.stdout
    assert "Traceback" not in result.output


def test_secret_never_printed_in_ci_even_with_a_tty(monkeypatch):
    import sys as _sys

    from cetic.commands import vpn as vpn_cmd

    for m in vpn_cmd._MARQUEURS_CI:
        monkeypatch.delenv(m, raising=False)

    monkeypatch.setattr(_sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(_sys.stdout, "isatty", lambda: True, raising=False)
    monkeypatch.setenv("CI", "true")
    assert vpn_cmd._peut_afficher_un_secret() is False
    monkeypatch.delenv("CI")
    assert vpn_cmd._peut_afficher_un_secret() is True


def test_partial_fallback_file_is_removed(tmp_path, monkeypatch):
    """Le fichier de secours échoue après sa création : il ne reste pas."""
    import os as _os

    import typer as _typer

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    dossier = _secours(monkeypatch, tmp_path)
    vrai_chmod = _os.chmod

    def chmod_qui_casse(chemin, mode, *a, **k):
        if str(chemin).startswith(str(dossier)):
            raise OSError(28, "No space left on device")
        return vrai_chmod(chemin, mode, *a, **k)

    monkeypatch.setattr(_os, "chmod", chmod_qui_casse)
    monkeypatch.setattr(vpn_cmd, "_peut_afficher_un_secret", lambda: False)
    with pytest.raises(_typer.Exit):
        vpn_cmd._save_conf("absent/bob", "PrivateKey = X", "consigne")
    assert list(dossier.iterdir()) == []



def test_config_download_410_suggests_rotation(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(410, json={"detail": "Config déjà récupérée."})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "Config déjà récupérée." in result.stdout
    assert f"cetic vpn rotate {GW_ID} {PEER_ID}" in " ".join(result.stdout.split())


def test_rotate_empty_config_says_to_rotate_again(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/rotate").mock(
        return_value=httpx.Response(200, json={"config": ""})
    )
    result = runner.invoke(app, ["vpn", "rotate", GW_ID, PEER_ID, "--managed"])
    assert result.exit_code == 1
    assert "cetic vpn rotate" in result.stdout


def test_peer_add_sovereign_lost_response_explains_the_lost_key(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=httpx.ReadTimeout("t"))
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob"])
    assert result.exit_code == 1
    assert f"cetic vpn rotate {GW_ID} PEER_ID" in " ".join(result.stdout.split())


def test_secret_not_printable_without_console(monkeypatch):
    import sys as _sys

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.setattr(_sys, "stdin", None)
    assert vpn_cmd._peut_afficher_un_secret() is False


def test_gateway_create_escapes_markup(runner, mock_api):
    for nom in ("gw[red]", "gw[/red]"):
        mock_api.post("/v1/vpn/gateways").mock(
            return_value=httpx.Response(201, json={"id": GW_ID, "name": nom, "status": "creating",
                                                   "endpoint_host": "h[/b]"})
        )
        result = runner.invoke(app, ["vpn", "gateway", "create", "--name", nom, "--vpc", VPC_ID,
                                     "--region", "RNN"])
        assert result.exit_code == 0, result.output
        assert nom in result.stdout
        assert "h[/b]" in result.stdout



def test_write_conf_without_fchmod_windows(tmp_path, monkeypatch):
    """Python 3.12 sous Windows n'a pas `os.fchmod` : repli sur `os.chmod`."""
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    monkeypatch.delattr(_os, "fchmod")
    vpn_cmd._write_conf("bob", "PrivateKey = X")
    assert (tmp_path / "bob.conf").read_text(encoding="utf-8") == "PrivateKey = X"
    assert ((tmp_path / "bob.conf").stat().st_mode & 0o777) == 0o600


def test_write_conf_world_readable_file_goes_to_the_fallback(tmp_path, monkeypatch, runner, mock_api):
    """Fichier resté lisible par tous (vfat, 0644 d'un autre propriétaire) :
    rien n'y est écrit, la config part dans le fichier de secours 0600."""
    import os as _os

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    import tempfile
    monkeypatch.setattr(tempfile, "tempdir", None)
    conf = tmp_path / "bob.conf"
    conf.write_text("ANCIENNE", encoding="utf-8")
    conf.chmod(0o644)

    def refus(*_a, **_k):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(_os, "fchmod", refus)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, json={"config": "PrivateKey = X", "peer_type": "client"})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID, "--name", "bob"])
    assert result.exit_code == 1, result.output
    assert conf.read_text(encoding="utf-8") == "ANCIENNE"
    secours = list((tmp_path / "tmp").glob("cetic-vpn-*.conf"))
    assert len(secours) == 1
    assert secours[0].read_text(encoding="utf-8") == "PrivateKey = X"
    assert (secours[0].stat().st_mode & 0o777) == 0o600


def test_peer_add_sovereign_without_config_says_the_key_is_lost(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(201, json={"id": PEER_ID, "name": "bob", "config": "   "})
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob"])
    assert result.exit_code == 1
    assert f"cetic vpn rotate {GW_ID} {PEER_ID}" in " ".join(result.stdout.split())


def test_peer_add_managed_blank_config_writes_nothing(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(201, json={"id": PEER_ID, "name": "bob", "config": "   "})
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob", "--managed"])
    assert result.exit_code == 0, result.output
    assert "no configuration returned" in " ".join(result.stdout.split())
    assert not list(tmp_path.glob("*.conf"))


def test_policy_set_non_utf8_file_is_a_clean_error(runner, mock_api, tmp_path):
    f = tmp_path / "policy.json"
    f.write_bytes('{"groups": {"équipe": []}}'.encode("latin-1"))
    result = runner.invoke(app, ["vpn", "policy", "set", GW_ID, "--file", str(f)])
    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Cannot read" in result.stdout


def test_table_trailing_backslash_is_shown_once(runner, mock_api):
    gw = {"id": GW_ID, "name": "gw\\", "tags": ["a\\"]}
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}").mock(return_value=httpx.Response(200, json=gw))
    result = runner.invoke(app, ["vpn", "gateway", "get", GW_ID])
    assert result.exit_code == 0, result.output
    assert "gw\\\\" not in result.stdout
    assert "gw\\" in result.stdout


def test_config_with_lone_surrogate_is_unexpected(runner, mock_api, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(200, content=b'{"config": "PrivateKey = \\ud800"}',
                                    headers={"content-type": "application/json"})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "unexpected response" in result.stdout
    assert "Traceback" not in result.output
    assert not list(tmp_path.glob("*.conf"))


@pytest.mark.parametrize("statut", [502, 504])
def test_gateway_error_gives_the_lost_response_advice(runner, mock_api, statut):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(statut, json={"detail": "upstream"})
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob", "--managed"])
    assert result.exit_code == 1
    assert "cetic vpn peer list" in " ".join(result.stdout.split())


def test_gateway_get_nested_markup_does_not_crash(runner, mock_api):
    gw = {"id": GW_ID, "name": "gw", "vpcs": [{"name": "x[/red]"}], "tags": ["t[red]"]}
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}").mock(return_value=httpx.Response(200, json=gw))
    result = runner.invoke(app, ["vpn", "gateway", "get", GW_ID])
    assert result.exit_code == 0, result.output
    assert "x[/red]" in result.stdout
    assert "t[red]" in result.stdout


def test_write_conf_failure_leaves_no_partial_key(tmp_path, monkeypatch):
    """Disque plein en cours d'écriture : le fichier est vidé, pas une clé partielle."""
    import errno
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    vraie_write = _os.write
    appels = {"n": 0}

    def write_partiel(fd, data):
        appels["n"] += 1
        if appels["n"] == 1:
            return vraie_write(fd, data[:10])
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(_os, "write", write_partiel)
    with pytest.raises(OSError):
        vpn_cmd._write_conf("bob", "[Interface]\nPrivateKey = SECRET\n")
    # Créé par l'appel : retiré, aucun `.conf` laissé derrière.
    assert not (tmp_path / "bob.conf").exists()

    # Existait déjà : vidé (même inode), jamais une clé partielle.
    (tmp_path / "bob.conf").write_text("ANCIENNE", encoding="utf-8")
    appels["n"] = 0
    with pytest.raises(OSError):
        vpn_cmd._write_conf("bob", "[Interface]\nPrivateKey = SECRET\n")
    assert (tmp_path / "bob.conf").read_bytes() == b""


def test_ci_false_is_not_ci(monkeypatch):
    from cetic.commands import vpn as vpn_cmd

    # Le job de CI lui-même pose ses marqueurs (`GITHUB_ACTIONS`…).
    for m in vpn_cmd._MARQUEURS_CI:
        monkeypatch.delenv(m, raising=False)

    for valeur, attendu in (("false", False), ("0", False), ("", False), ("true", True), ("1", True)):
        monkeypatch.setenv("CI", valeur)
        assert vpn_cmd._en_ci() is attendu


def test_unreachable_platform_shows_the_cause(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        side_effect=httpx.ConnectError("Name or service not known")
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 1
    assert "Name or service not known" in " ".join(result.stdout.split())


def test_gateway_get_and_list_escape_markup(runner, mock_api):
    gw = {"id": GW_ID, "name": "gw[/red]", "status": "active"}
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}").mock(return_value=httpx.Response(200, json=gw))
    mock_api.get("/v1/vpn/gateways").mock(return_value=httpx.Response(200, json=[gw]))
    for args in (["vpn", "gateway", "get", GW_ID], ["vpn", "gateway", "list"]):
        result = runner.invoke(app, args)
        assert result.exit_code == 0, result.output
        assert "gw[/red]" in result.stdout



def test_peer_add_managed_one_time_without_config_is_an_error(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(201, json={"id": PEER_ID, "name": "bob", "config": None})
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob", "--managed", "--one-time"])
    assert result.exit_code == 1
    assert f"cetic vpn rotate {GW_ID} {PEER_ID} --managed" in " ".join(result.stdout.split())


def test_peer_add_unexpected_config_gives_the_peer_id(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(201, json={"id": PEER_ID, "name": "bob", "config": {"x": 1}})
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob"])
    assert result.exit_code == 1
    assert f"cetic vpn rotate {GW_ID} {PEER_ID}" in " ".join(result.stdout.split())


def test_config_410_advises_managed_rotation(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/config").mock(
        return_value=httpx.Response(410, json={"detail": "déjà lue"})
    )
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert f"cetic vpn rotate {GW_ID} {PEER_ID} --managed" in " ".join(result.stdout.split())


def test_rotate_500_gives_the_lost_response_advice(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers/{PEER_ID}/rotate").mock(
        return_value=httpx.Response(500, json={"detail": "boom"})
    )
    result = runner.invoke(app, ["vpn", "rotate", GW_ID, PEER_ID, "--managed"])
    assert result.exit_code == 1
    assert f"cetic vpn rotate {GW_ID} {PEER_ID} --managed" in " ".join(result.stdout.split())


def test_ctrl_c_during_reveal_gives_the_advice(runner, mock_api, monkeypatch):
    from cetic.commands import vpn as vpn_cmd

    def interrompu(*_a, **_k):
        raise KeyboardInterrupt()

    monkeypatch.setattr(vpn_cmd.client, "post", interrompu)
    result = runner.invoke(app, ["vpn", "config", GW_ID, PEER_ID])
    assert result.exit_code == 130
    assert "410" in result.stdout


def test_policy_set_non_utf8_stdin_is_a_clean_error(runner, mock_api):
    result = runner.invoke(app, ["vpn", "policy", "set", GW_ID], input='{"g": "\xe9"}'.encode("latin-1"))
    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Cannot read" in result.stdout


def test_jenkins_without_ci_is_ci(monkeypatch):
    from cetic.commands import vpn as vpn_cmd

    monkeypatch.delenv("CI", raising=False)
    for m in vpn_cmd._MARQUEURS_CI:
        monkeypatch.delenv(m, raising=False)
    assert vpn_cmd._en_ci() is False
    monkeypatch.setenv("JENKINS_URL", "https://jenkins.example")
    assert vpn_cmd._en_ci() is True


def test_list_cell_with_markup_does_not_crash(runner, mock_api):
    mock_api.get("/v1/vpn/gateways").mock(return_value=httpx.Response(
        200, json=[{"id": GW_ID, "name": "gw", "status": "active", "region": "RNN",
                    "endpoint_host": ["a[/red]"]}]))
    result = runner.invoke(app, ["vpn", "gateway", "list"], terminal_width=250)
    assert result.exit_code == 0, result.output
    assert "a[/red]" in result.stdout



@pytest.mark.parametrize("mode", [0o660, 0o620, 0o602, 0o700])
def test_write_conf_only_into_a_private_file(tmp_path, monkeypatch, mode):
    """Clé privée écrite SEULEMENT dans un fichier 0600 de l'utilisateur :
    droits non modifiables (fichier d'un autre, vfat) = fichier intact, refus."""
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    if _os.name == "nt":
        pytest.skip("droits POSIX")
    monkeypatch.chdir(tmp_path)
    conf = tmp_path / "wg0.conf"
    conf.write_text("ANCIENNE", encoding="utf-8")
    conf.chmod(mode)
    monkeypatch.setattr(_os, "fchmod", lambda *_a: (_ for _ in ()).throw(PermissionError(1, "EPERM")))
    with pytest.raises(PermissionError):
        vpn_cmd._write_conf("wg0", "NOUVELLE")
    conf.chmod(0o600)
    assert conf.read_text(encoding="utf-8") == "ANCIENNE"


def test_write_conf_refuses_a_file_owned_by_someone_else(tmp_path, monkeypatch):
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    if _os.name == "nt":
        pytest.skip("droits POSIX")
    monkeypatch.chdir(tmp_path)
    conf = tmp_path / "wg0.conf"
    conf.write_text("ANCIENNE", encoding="utf-8")
    conf.chmod(0o600)
    monkeypatch.setattr(_os, "geteuid", lambda: _os.getuid() + 1)
    with pytest.raises(PermissionError):
        vpn_cmd._write_conf("wg0", "NOUVELLE")
    assert conf.read_text(encoding="utf-8") == "ANCIENNE"


def test_write_conf_ctrl_c_during_write_leaves_no_partial_key(tmp_path, monkeypatch):
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    (tmp_path / "bob.conf").write_text("ANCIENNE", encoding="utf-8")
    vraie_write = _os.write
    appels = {"n": 0}

    def write_puis_ctrl_c(fd, data):
        appels["n"] += 1
        if appels["n"] == 1:
            return vraie_write(fd, data[:10])
        raise KeyboardInterrupt()

    monkeypatch.setattr(_os, "write", write_puis_ctrl_c)
    with pytest.raises(KeyboardInterrupt):
        vpn_cmd._write_conf("bob", "[Interface]\nPrivateKey = SECRET\n")
    assert (tmp_path / "bob.conf").read_bytes() == b""


def test_write_conf_failure_keeps_a_dangling_symlink(tmp_path, monkeypatch):
    import errno
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    cible = tmp_path / "etc" / "wg0.conf"
    cible.parent.mkdir()
    (tmp_path / "wg0.conf").symlink_to(cible)
    monkeypatch.setattr(_os, "write", lambda *_a: (_ for _ in ()).throw(OSError(errno.ENOSPC, "plein")))
    with pytest.raises(OSError):
        vpn_cmd._write_conf("wg0", "PrivateKey = X")
    assert (tmp_path / "wg0.conf").is_symlink()
    assert not cible.exists()


def test_save_conf_last_resort_gives_the_full_command(tmp_path, monkeypatch, capsys):
    import tempfile

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(vpn_cmd, "_write_conf", lambda *_a: (_ for _ in ()).throw(OSError(13, "refus")))
    monkeypatch.setattr(tempfile, "mkstemp", lambda **_k: (_ for _ in ()).throw(OSError(13, "refus")))
    monkeypatch.setattr(vpn_cmd, "_peut_afficher_un_secret", lambda: False)
    with pytest.raises(vpn_cmd.typer.Exit):
        vpn_cmd._save_conf("bob", "PrivateKey = X", "Run `cetic vpn rotate GW P --managed`")
    assert "cetic vpn rotate GW P --managed" in " ".join(capsys.readouterr().err.split())


def test_5xx_on_peer_add_does_not_say_retry(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(502, json={"detail": "upstream"})
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob", "--managed"])
    assert result.exit_code == 1
    assert "Retry later" not in result.stdout
    assert "upstream" in result.stdout  # détail du serveur gardé


def test_peer_add_managed_no_store_lost_response_says_to_rotate(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(side_effect=httpx.ReadTimeout("t"))
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob", "--managed", "--no-store"])
    assert result.exit_code == 1
    texte = " ".join(result.stdout.split())
    assert "cetic vpn peer list" in texte
    assert f"cetic vpn rotate {GW_ID} PEER_ID --managed" in texte


def test_peer_add_unusable_without_config_has_no_green_check(runner, mock_api):
    mock_api.post(f"/v1/vpn/gateways/{GW_ID}/peers").mock(
        return_value=httpx.Response(201, json={"id": PEER_ID, "name": "bob", "config": ""})
    )
    result = runner.invoke(app, ["vpn", "peer", "add", GW_ID, "bob"])
    assert result.exit_code == 1
    assert "✓" not in result.stdout


def test_write_conf_root_accepts_a_file_of_another_user(tmp_path, monkeypatch):
    """root (sudo, conteneur) : fichier d'un autre propriétaire accepté en 0600."""
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    if _os.name == "nt":
        pytest.skip("droits POSIX")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "wg0.conf").write_text("ANCIENNE", encoding="utf-8")
    monkeypatch.setattr(vpn_cmd.os, "geteuid", lambda: 0)
    vpn_cmd._write_conf("wg0", "NOUVELLE")
    assert (tmp_path / "wg0.conf").read_text(encoding="utf-8") == "NOUVELLE"


def test_write_conf_other_owner_refused_before_chmod(tmp_path, monkeypatch):
    """Fichier d'un autre (non root) : refusé AVANT tout changement de droits."""
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    if _os.name == "nt":
        pytest.skip("droits POSIX")
    monkeypatch.chdir(tmp_path)
    conf = tmp_path / "wg0.conf"
    conf.write_text("ANCIENNE", encoding="utf-8")
    conf.chmod(0o644)
    vrai = _os.geteuid()
    monkeypatch.setattr(vpn_cmd.os, "geteuid", lambda: vrai + 4242)
    with pytest.raises(PermissionError):
        vpn_cmd._write_conf("wg0", "NOUVELLE")
    assert conf.stat().st_mode & 0o777 == 0o644
    assert conf.read_text(encoding="utf-8") == "ANCIENNE"


def test_write_conf_refuses_a_symlink_of_another_user(tmp_path, monkeypatch):
    import os as _os

    from cetic.commands import vpn as vpn_cmd

    if _os.name == "nt":
        pytest.skip("droits POSIX")
    monkeypatch.chdir(tmp_path)
    cible = tmp_path / "zshrc"
    cible.write_text("RC", encoding="utf-8")
    (tmp_path / "wg0.conf").symlink_to(cible)
    vrai = _os.geteuid()
    monkeypatch.setattr(vpn_cmd.os, "geteuid", lambda: vrai + 4242)
    with pytest.raises(PermissionError):
        vpn_cmd._write_conf("wg0", "NOUVELLE")
    assert cible.read_text(encoding="utf-8") == "RC"


def test_save_conf_ctrl_c_gives_the_advice_and_exits_130(tmp_path, monkeypatch, capsys):
    import typer as _typer

    from cetic.commands import vpn as vpn_cmd

    monkeypatch.chdir(tmp_path)

    def interrompu(*_a, **_k):
        raise KeyboardInterrupt

    monkeypatch.setattr(vpn_cmd, "_write_conf", interrompu)
    with pytest.raises(_typer.Exit) as exc:
        vpn_cmd._save_conf("wg0", "CONF", "CONSIGNE-ROTATE")
    assert exc.value.exit_code == 130
    assert "CONSIGNE-ROTATE" in capsys.readouterr().out


@pytest.mark.parametrize(("donnees", "attendu"), [
    ("{\"g\": \"équipe\"}".encode("utf-16"), "{\"g\": \"équipe\"}"),
    ("{\"g\": \"équipe\"}".encode("utf-8-sig"), "{\"g\": \"équipe\"}"),
    ("{\"g\": \"équipe\"}".encode("cp1252"), "{\"g\": \"équipe\"}"),
])
def test_decoder_bom_utf8_and_local(donnees, attendu):
    from cetic.commands import vpn as vpn_cmd

    assert vpn_cmd._decoder(donnees, "cp1252") == attendu


def test_decoder_damaged_utf8_is_never_read_as_cp1252():
    from cetic.commands import vpn as vpn_cmd

    abime = "{\"g\": \"équipe\"}".encode() + b"\xff"
    with pytest.raises(UnicodeDecodeError):
        vpn_cmd._decoder(abime, "cp1252")


def test_gateway_get_escapes_keys(runner, mock_api):
    gw = {"id": GW_ID, "name": "gw", "labels[/red]": "x"}
    mock_api.get(f"/v1/vpn/gateways/{GW_ID}").mock(return_value=httpx.Response(200, json=gw))
    result = runner.invoke(app, ["vpn", "gateway", "get", GW_ID])
    assert result.exit_code == 0, result.output
    assert "labels[/red]" in result.stdout


def test_policy_set_utf8_bom_file_is_accepted(runner, mock_api, tmp_path):
    f = tmp_path / "policy.json"
    f.write_bytes(b"\xef\xbb\xbf" + b'{"groups": {}, "rules": []}')
    mock_api.put(f"/v1/vpn/gateways/{GW_ID}/policy").mock(
        return_value=httpx.Response(200, json={"groups": {}, "rules": []})
    )
    result = runner.invoke(app, ["vpn", "policy", "set", GW_ID, "--file", str(f)])
    assert result.exit_code == 0, result.output
