"""Tests pour `cetic k8s` — create --plan/--tier, list (colonne Plan), kubeconfig --mode.

Cascade côté CLI v0.17.0 d'une feature CCKS HA livrée par CCP api v2.6.9 :
- POST /v1/k8s/clusters accepte body `tier: dev|prod`
- GET /v1/k8s/clusters expose `tier`, `proxy_secondary_*`, `proxy_vip_vnet`
- GET /v1/k8s/clusters/{id}/kubeconfig?mode=private|public
"""
from __future__ import annotations

import json
from typing import Any

import httpx

from cetic.main import app


CLUSTER_ID = "11111111-2222-3333-4444-555555555555"
VPC_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
VNET_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"


def _cluster(
    cid: str = CLUSTER_ID,
    name: str = "ccks-prod",
    tier: str = "dev",
    status: str = "Available",
    os_image: str = "flatcar",
) -> dict[str, Any]:
    return {
        "id": cid,
        "name": name,
        "region": "fr-par-1",
        "k8s_version": "v1.31.0",
        "status": status,
        "tier": tier,
        "os_image": os_image,
        "proxy_secondary_vmid": 1234 if tier == "prod" else None,
        "proxy_secondary_node": "node-b" if tier == "prod" else None,
        "proxy_vip_vnet": "10.42.0.10" if tier == "prod" else None,
    }


# ---------------------------------------------------------------------------
# create — flag --tier
# ---------------------------------------------------------------------------


def _create_args(*extra: str) -> list[str]:
    return [
        "k8s", "create",
        "--name", "ccks-prod",
        "--region", "fr-par-1",
        "--vpc", VPC_ID,
        "--vnet", VNET_ID,
        "--template", "clks-capi-debian-13",
        # Version explicite : sans elle, la CLI lit la dernière version
        # disponible.
        *([] if "--version" in extra else ["--version", "1.31.0"]),
        # OS explicite : avec --template et sans --os, la CLI lit l'OS du
        # template.
        *([] if "--os" in extra else ["--os", "flatcar"]),
        *extra,
    ]


def test_create_default_leaves_plan_to_server(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(tier="dev", status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args())
    assert result.exit_code == 0, result.stdout
    # Ni --plan ni --tier : le serveur applique son défaut (starter).
    assert "plan" not in captured["body"]
    assert "tier" not in captured["body"]
    assert "deprecated" not in result.output
    assert "plan: starter" in result.stdout


def test_create_tier_prod_maps_to_standard_with_warning(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(tier="prod", status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args("--tier", "prod"))
    assert result.exit_code == 0, result.stdout
    # `tier` transmis avec `plan` : une API antérieure à #2143 ignore `plan`.
    assert captured["body"]["plan"] == "standard"
    assert captured["body"]["tier"] == "prod"
    assert "Cluster created" in result.stdout
    # Avertissement de dépréciation sur stderr, pas dans stdout.
    assert "deprecated" in result.stderr
    assert "--plan standard" in result.stderr
    assert "deprecated" not in result.stdout


def test_create_tier_case_insensitive(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(tier="prod"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args("--tier", "PROD"))
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["plan"] == "standard"
    assert captured["body"]["tier"] == "prod"


def test_create_tier_invalid_rejected(runner, mock_api):
    result = runner.invoke(app, _create_args("--tier", "staging"))
    assert result.exit_code == 1
    assert "invalid" in result.stdout.lower()
    # Aucun POST n'a été émis.
    assert not any(call.request.method == "POST" for call in mock_api.calls)


# ---------------------------------------------------------------------------
# list — colonne Plan (le tier, déprécié, reste dans le JSON)
# ---------------------------------------------------------------------------


def test_list_table_shows_plan_column(runner, mock_api):
    pro = _cluster("22222222-3333-4444-5555-666666666666", "ccks-prod", tier="prod")
    pro["plan"] = "pro"
    mock_api.get("/v1/k8s/clusters").mock(
        return_value=httpx.Response(
            200,
            json=[_cluster(CLUSTER_ID, "ccks-dev", tier="dev"), pro],
        )
    )
    result = runner.invoke(app, ["k8s", "list"])
    assert result.exit_code == 0, result.stdout
    assert "Plan" in result.stdout
    # Sans champ `plan` (API antérieure), il est déduit du tier : dev → starter.
    assert "starter" in result.stdout
    assert "pro" in result.stdout
    assert "ccks-dev" in result.stdout
    assert "ccks-prod" in result.stdout


def test_list_json_exposes_tier(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    payload = [
        _cluster(CLUSTER_ID, "ccks-dev", tier="dev"),
        _cluster(
            "22222222-3333-4444-5555-666666666666",
            "ccks-prod",
            tier="prod",
        ),
    ]
    mock_api.get("/v1/k8s/clusters").mock(return_value=httpx.Response(200, json=payload))

    result = runner.invoke(app, ["k8s", "list"])
    assert result.exit_code == 0, result.stdout
    data = json.loads(result.stdout)
    assert isinstance(data, list)
    assert len(data) == 2
    # Le rendu JSON conserve les valeurs brutes (pas le markup Rich).
    assert {row["tier"] for row in data} == {"dev", "prod"}
    assert {row["plan"] for row in data} == {"starter", "standard"}


def test_list_legacy_payload_without_tier(runner, mock_api):
    """Backend ancien qui ne renvoie ni `plan` ni `tier` → fallback `—`."""
    legacy = {
        "id": CLUSTER_ID,
        "name": "old-ccks",
        "region": "fr-par-1",
        "k8s_version": "v1.30.0",
        "status": "Available",
    }
    mock_api.get("/v1/k8s/clusters").mock(return_value=httpx.Response(200, json=[legacy]))
    result = runner.invoke(app, ["k8s", "list"])
    assert result.exit_code == 0, result.stdout
    assert "Plan" in result.stdout
    assert "old-ccks" in result.stdout


# ---------------------------------------------------------------------------
# get — expose tier mais MASQUE les champs proxy_* (anti-leak : le proxy est
# un service interne, le client n'a aucune visibilité dessus)
# ---------------------------------------------------------------------------


def test_get_exposes_tier_and_hides_proxy_fields(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"/v1/k8s/clusters/{CLUSTER_ID}").mock(
        return_value=httpx.Response(200, json=_cluster(tier="prod")),
    )
    result = runner.invoke(app, ["k8s", "get", CLUSTER_ID])
    assert result.exit_code == 0, result.stdout
    data = json.loads(result.stdout)
    assert data["tier"] == "prod"
    # Aucun champ proxy_* ne doit fuiter (table comme JSON).
    assert not any(k.startswith("proxy_") for k in data), data
    assert "proxy_secondary_vmid" not in data
    assert "proxy_vip_vnet" not in data


# ---------------------------------------------------------------------------
# kubeconfig — flag --mode (private | public)
# ---------------------------------------------------------------------------


def test_kubeconfig_default_mode_is_private(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json={"kubeconfig": "apiVersion: v1\nkind: Config\n"})

    mock_api.get(f"/v1/k8s/clusters/{CLUSTER_ID}/kubeconfig").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "kubeconfig", CLUSTER_ID])
    assert result.exit_code == 0, result.stdout
    assert captured["params"].get("mode") == "private"
    assert "apiVersion: v1" in result.stdout


def test_kubeconfig_mode_public(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json={"kubeconfig": "apiVersion: v1\nkind: Config\n# public\n"})

    mock_api.get(f"/v1/k8s/clusters/{CLUSTER_ID}/kubeconfig").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "kubeconfig", CLUSTER_ID, "--mode", "public"])
    assert result.exit_code == 0, result.stdout
    assert captured["params"].get("mode") == "public"
    assert "# public" in result.stdout


def test_kubeconfig_mode_case_insensitive(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json={"kubeconfig": "kc"})

    mock_api.get(f"/v1/k8s/clusters/{CLUSTER_ID}/kubeconfig").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "kubeconfig", CLUSTER_ID, "--mode", "PUBLIC"])
    assert result.exit_code == 0, result.stdout
    assert captured["params"].get("mode") == "public"


def test_kubeconfig_mode_invalid_rejected(runner, mock_api):
    result = runner.invoke(app, ["k8s", "kubeconfig", CLUSTER_ID, "--mode", "internal"])
    assert result.exit_code == 1
    assert "invalid" in result.stdout.lower()
    # Aucun GET n'a été émis vers le sous-chemin kubeconfig.
    assert not any(
        "/kubeconfig" in str(call.request.url) for call in mock_api.calls
    )


# ---------------------------------------------------------------------------
# _parse_label_arg — unit tests (no HTTP)
# ---------------------------------------------------------------------------


def test_parse_label_valid_simple():
    from cetic.commands.k8s import _parse_label_arg

    key, value = _parse_label_arg("env=prod")
    assert key == "env"
    assert value == "prod"


def test_parse_label_value_with_equals():
    """Valeur qui contient un '=' → seul le premier '=' est le délimiteur."""
    from cetic.commands.k8s import _parse_label_arg

    key, value = _parse_label_arg("annotation=foo=bar")
    assert key == "annotation"
    assert value == "foo=bar"


def test_parse_label_empty_value_allowed():
    from cetic.commands.k8s import _parse_label_arg

    key, value = _parse_label_arg("tier=")
    assert key == "tier"
    assert value == ""


def test_parse_label_no_equals_raises():
    import pytest
    import typer
    from cetic.commands.k8s import _parse_label_arg

    with pytest.raises(typer.BadParameter, match="key=value"):
        _parse_label_arg("no-equals")


def test_parse_label_empty_key_raises():
    import pytest
    import typer
    from cetic.commands.k8s import _parse_label_arg

    with pytest.raises(typer.BadParameter, match="empty key"):
        _parse_label_arg("=value")


# ---------------------------------------------------------------------------
# _parse_taint_arg — unit tests (no HTTP)
# ---------------------------------------------------------------------------


def test_parse_taint_key_value_effect():
    from cetic.commands.k8s import _parse_taint_arg

    result = _parse_taint_arg("dedicated=gpu:NoSchedule")
    assert result == {"key": "dedicated", "value": "gpu", "effect": "NoSchedule"}


def test_parse_taint_key_only_effect():
    from cetic.commands.k8s import _parse_taint_arg

    result = _parse_taint_arg("spot:PreferNoSchedule")
    assert result == {"key": "spot", "value": None, "effect": "PreferNoSchedule"}


def test_parse_taint_noexecute():
    from cetic.commands.k8s import _parse_taint_arg

    result = _parse_taint_arg("maintenance=true:NoExecute")
    assert result["effect"] == "NoExecute"
    assert result["key"] == "maintenance"
    assert result["value"] == "true"


def test_parse_taint_no_colon_raises():
    import pytest
    import typer
    from cetic.commands.k8s import _parse_taint_arg

    with pytest.raises(typer.BadParameter, match="key=value:effect"):
        _parse_taint_arg("dedicated=gpu")


def test_parse_taint_invalid_effect_raises():
    import pytest
    import typer
    from cetic.commands.k8s import _parse_taint_arg

    with pytest.raises(typer.BadParameter, match="NoSchedule|PreferNoSchedule|NoExecute"):
        _parse_taint_arg("key=val:BadEffect")


def test_parse_taint_empty_key_raises():
    import pytest
    import typer
    from cetic.commands.k8s import _parse_taint_arg

    with pytest.raises(typer.BadParameter, match="empty key"):
        _parse_taint_arg(":NoSchedule")


# ---------------------------------------------------------------------------
# pool create — --label + --taint integration
# ---------------------------------------------------------------------------

POOL_ID = "cccccccc-dddd-eeee-ffff-000000000000"


def _pool(pid: str = POOL_ID, name: str = "gpu-pool") -> dict[str, Any]:
    return {"id": pid, "name": name, "plan": "small", "replicas": 1, "status": "Provisioning"}


def test_pool_create_labels_sent(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_pool())

    mock_api.post(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools").mock(side_effect=_capture)
    result = runner.invoke(app, [
        "k8s", "pool", "create", CLUSTER_ID,
        "--name", "gpu-pool",
        "--label", "env=prod",
        "--label", "zone=fr",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["labels"] == {"env": "prod", "zone": "fr"}
    assert "taints" not in captured["body"]


def test_pool_create_taints_sent(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_pool())

    mock_api.post(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools").mock(side_effect=_capture)
    result = runner.invoke(app, [
        "k8s", "pool", "create", CLUSTER_ID,
        "--name", "gpu-pool",
        "--taint", "dedicated=gpu:NoSchedule",
        "--taint", "spot:PreferNoSchedule",
    ])
    assert result.exit_code == 0, result.stdout
    taints = captured["body"]["taints"]
    assert len(taints) == 2
    assert taints[0] == {"key": "dedicated", "value": "gpu", "effect": "NoSchedule"}
    assert taints[1] == {"key": "spot", "value": None, "effect": "PreferNoSchedule"}
    assert "labels" not in captured["body"]


def test_pool_create_no_labels_taints_not_in_body(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_pool())

    mock_api.post(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools").mock(side_effect=_capture)
    result = runner.invoke(app, [
        "k8s", "pool", "create", CLUSTER_ID,
        "--name", "gpu-pool",
    ])
    assert result.exit_code == 0, result.stdout
    assert "labels" not in captured["body"]
    assert "taints" not in captured["body"]


def test_pool_create_invalid_label_rejected(runner, mock_api):
    result = runner.invoke(app, [
        "k8s", "pool", "create", CLUSTER_ID,
        "--name", "gpu-pool",
        "--label", "bad-no-equals",
    ])
    assert result.exit_code != 0


def test_pool_create_invalid_taint_effect_rejected(runner, mock_api):
    result = runner.invoke(app, [
        "k8s", "pool", "create", CLUSTER_ID,
        "--name", "gpu-pool",
        "--taint", "key=val:BadEffect",
    ])
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# pool update — --label + --taint + --labels-clear / --taints-clear
# ---------------------------------------------------------------------------


def test_pool_scale_uses_patch_with_replicas(runner, mock_api):
    """`pool scale` PATCH le node pool avec replicas (pas de route /scale → 404)."""
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_pool())

    # La route /scale n'existe pas côté backend : si la CLI la visait, respx
    # lèverait (route non mockée). On ne mocke QUE le PATCH du node pool.
    mock_api.patch(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools/{POOL_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(app, [
        "k8s", "pool", "scale", CLUSTER_ID, POOL_ID, "--replicas", "3",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"] == {"replicas": 3}


def test_pool_update_labels_sent(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_pool())

    mock_api.patch(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools/{POOL_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(app, [
        "k8s", "pool", "update", CLUSTER_ID, POOL_ID,
        "--label", "env=staging",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["labels"] == {"env": "staging"}


def test_pool_update_labels_clear_sends_empty_dict(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_pool())

    mock_api.patch(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools/{POOL_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(app, [
        "k8s", "pool", "update", CLUSTER_ID, POOL_ID,
        "--labels-clear",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["labels"] == {}


def test_pool_update_taints_clear_sends_empty_list(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_pool())

    mock_api.patch(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools/{POOL_ID}").mock(
        side_effect=_capture
    )
    result = runner.invoke(app, [
        "k8s", "pool", "update", CLUSTER_ID, POOL_ID,
        "--taints-clear",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["taints"] == []


def test_pool_update_label_and_labels_clear_conflict(runner, mock_api):
    result = runner.invoke(app, [
        "k8s", "pool", "update", CLUSTER_ID, POOL_ID,
        "--label", "env=prod",
        "--labels-clear",
    ])
    assert result.exit_code == 1
    assert "incompatible" in result.stdout


# ---------------------------------------------------------------------------
# Multi-OS — flag --os, résolution template, colonnes OS (issue #460)
# ---------------------------------------------------------------------------


def _template(
    os_slug: str = "flatcar",
    os_key: str = "kube-v1-31-0-flatcar",
    k8s_version: str = "v1.31.0",
    region: str = "fr-par-1",
) -> dict[str, Any]:
    return {
        "os": os_slug,
        "os_key": os_key,
        "os_label": {"flatcar": "Flatcar", "ubuntu": "Ubuntu", "rocky10": "Rocky Linux 10",
                     "rocky9": "Rocky Linux 9"}[os_slug],
        "display_name": f"Kubernetes {k8s_version} ({os_slug})",
        "k8s_version": k8s_version,
        "region": region,
        "built_at": "2026-06-18T00:00:00Z",
    }


def test_create_default_os_is_flatcar(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    # Ni --os ni --template : défaut flatcar, template résolu dans la liste.
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("ubuntu", "kube-v1-31-0-ubuntu", "1.31.0"),
        _template("flatcar", "kube-v1-31-0-flatcar", "1.31.0")]))
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--version", "1.31.0"])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["os_image"] == "flatcar"
    assert captured["body"]["os_template_key"] == "kube-v1-31-0-flatcar"


def test_create_os_explicit_sent(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(os_image="ubuntu", status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args("--os", "ubuntu"))
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["os_image"] == "ubuntu"


def test_create_os_case_insensitive(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(os_image="rocky10"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args("--os", "ROCKY10"))
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["os_image"] == "rocky10"


def test_create_os_invalid_rejected(runner, mock_api):
    result = runner.invoke(app, _create_args("--os", "windows"))
    assert result.exit_code == 1
    assert "invalid" in result.stderr.lower()
    assert not any(call.request.method == "POST" for call in mock_api.calls)


def test_create_os_rocky9_refused(runner, mock_api):
    """cetic-cloud-platform#2155 : Rocky Linux 9 retiré, refusé avec un message clair."""
    result = runner.invoke(app, _create_args("--os", "Rocky9"))
    assert result.exit_code == 1
    assert "Rocky Linux 9 is retired" in " ".join(result.stderr.split())
    assert not mock_api.calls


def test_create_resolves_template_from_os_and_version(runner, mock_api):
    """Sans --template : lookup /v1/k8s/templates puis envoi de l'os_key matché."""
    captured: dict[str, Any] = {}

    mock_api.get("/v1/k8s/templates").mock(
        return_value=httpx.Response(200, json=[
            _template("flatcar", "kube-v1-31-0-flatcar"),
            _template("ubuntu", "kube-v1-31-0-ubuntu"),
            _template("rocky10", "kube-v1-31-0-rocky10"),
        ])
    )

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(os_image="ubuntu"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    # Pas de --template.
    args = [
        "k8s", "create",
        "--name", "ccks-prod",
        "--region", "fr-par-1",
        "--vpc", VPC_ID,
        "--vnet", VNET_ID,
        "--os", "ubuntu",
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["os_image"] == "ubuntu"
    assert captured["body"]["os_template_key"] == "kube-v1-31-0-ubuntu"


def test_create_no_matching_template_errors(runner, mock_api):
    mock_api.get("/v1/k8s/templates").mock(
        return_value=httpx.Response(200, json=[_template("flatcar", "kube-v1-31-0-flatcar")])
    )
    args = [
        "k8s", "create",
        "--name", "ccks-prod",
        "--region", "fr-par-1",
        "--vpc", VPC_ID,
        "--vnet", VNET_ID,
        "--os", "rocky10",
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert "No Rocky Linux 10 template" in result.stdout
    assert not any(call.request.method == "POST" for call in mock_api.calls)


def test_resolve_os_template_key_unit():
    from cetic.commands.k8s import _resolve_os_template_key

    templates = [
        _template("flatcar", "k-flatcar"),
        _template("ubuntu", "k-ubuntu"),
    ]
    assert _resolve_os_template_key(
        templates, region="fr-par-1", k8s_version="v1.31.0", os_slug="ubuntu"
    ) == "k-ubuntu"
    # Mauvaise région → None.
    assert _resolve_os_template_key(
        templates, region="other", k8s_version="v1.31.0", os_slug="ubuntu"
    ) is None
    # OS absent → None.
    assert _resolve_os_template_key(
        templates, region="fr-par-1", k8s_version="v1.31.0", os_slug="rocky10"
    ) is None


def test_list_shows_os_column(runner, mock_api):
    # `rocky9` lu en base (retiré en écriture, #2155) : affiché tel quel.
    mock_api.get("/v1/k8s/clusters").mock(
        return_value=httpx.Response(200, json=[
            _cluster(CLUSTER_ID, "ccks-ubuntu", os_image="ubuntu"),
            _cluster("22222222-3333-4444-5555-666666666666", "ccks-rocky", os_image="rocky9"),
        ])
    )
    result = runner.invoke(app, ["k8s", "list"])
    assert result.exit_code == 0, result.stdout
    assert "OS" in result.stdout
    assert "Ubuntu" in result.stdout
    assert "Rocky Linux 9" in result.stdout


def test_get_exposes_os_image_json(runner, mock_api, monkeypatch):
    monkeypatch.setenv("CCP_OUTPUT", "json")
    mock_api.get(f"/v1/k8s/clusters/{CLUSTER_ID}").mock(
        return_value=httpx.Response(200, json=_cluster(os_image="ubuntu")),
    )
    result = runner.invoke(app, ["k8s", "get", CLUSTER_ID])
    assert result.exit_code == 0, result.stdout
    data = json.loads(result.stdout)
    # slug brut conservé + libellé dérivé.
    assert data["os_image"] == "ubuntu"
    assert data["os"] == "Ubuntu"


def test_templates_shows_os_slug(runner, mock_api):
    mock_api.get("/v1/k8s/templates").mock(
        return_value=httpx.Response(200, json=[_template("rocky9", "kube-v1-31-0-rocky9")])
    )
    result = runner.invoke(app, ["k8s", "templates"])
    assert result.exit_code == 0, result.stdout
    assert "rocky9" in result.stdout
    assert "Rocky Linux 9" in result.stdout


# ---------------------------------------------------------------------------
# Per-pool k8s version — --pool-version (create), --version (pool create/update),
# colonne Version (pool list) (issue #470)
# ---------------------------------------------------------------------------


def test_create_pool_version_sent_in_initial_pool(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args("--version", "v1.32.0", "--pool-version", "v1.31.0"))
    assert result.exit_code == 0, result.stdout
    # L'API refuse le « v » à la création du cluster : la CLI le retire ; les pools l'acceptent.
    assert captured["body"]["k8s_version"] == "1.32.0"
    assert captured["body"]["initial_pool"]["k8s_version"] == "v1.31.0"


def test_create_pool_version_omitted_inherits(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args())
    assert result.exit_code == 0, result.stdout
    assert "k8s_version" not in captured["body"]["initial_pool"]


def test_create_pool_version_invalid_rejected(runner, mock_api):
    result = runner.invoke(app, _create_args("--pool-version", "1.x"))
    assert result.exit_code != 0
    assert not any(call.request.method == "POST" for call in mock_api.calls)


def test_pool_create_version_sent(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_pool())

    mock_api.post(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools").mock(side_effect=_capture)
    result = runner.invoke(app, [
        "k8s", "pool", "create", CLUSTER_ID,
        "--name", "gpu-pool",
        "--version", "v1.31.0",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["k8s_version"] == "v1.31.0"


def test_pool_create_version_omitted_not_in_body(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_pool())

    mock_api.post(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "pool", "create", CLUSTER_ID, "--name", "gpu-pool"])
    assert result.exit_code == 0, result.stdout
    assert "k8s_version" not in captured["body"]


def test_pool_create_version_invalid_rejected(runner, mock_api):
    result = runner.invoke(app, [
        "k8s", "pool", "create", CLUSTER_ID,
        "--name", "gpu-pool",
        "--version", "nope",
    ])
    assert result.exit_code != 0
    assert not any(call.request.method == "POST" for call in mock_api.calls)


def test_pool_update_version_sent(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_pool())

    mock_api.patch(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools/{POOL_ID}").mock(side_effect=_capture)
    result = runner.invoke(app, [
        "k8s", "pool", "update", CLUSTER_ID, POOL_ID,
        "--version", "1.31.2",
    ])
    assert result.exit_code == 0, result.stdout
    assert captured["body"]["k8s_version"] == "1.31.2"


def test_pool_update_version_invalid_rejected(runner, mock_api):
    result = runner.invoke(app, [
        "k8s", "pool", "update", CLUSTER_ID, POOL_ID,
        "--version", "v1",
    ])
    assert result.exit_code != 0
    assert not any(call.request.method == "PATCH" for call in mock_api.calls)


def test_pool_list_shows_version_column(runner, mock_api):
    pools = [
        {"id": POOL_ID, "name": "pinned", "plan": "small", "replicas": 1,
         "k8s_version": "v1.31.0", "status": "Available"},
        {"id": "00000000-1111-2222-3333-444444444444", "name": "inherits",
         "plan": "small", "replicas": 2, "k8s_version": None, "status": "Available"},
    ]
    mock_api.get(f"/v1/k8s/clusters/{CLUSTER_ID}/node-pools").mock(
        return_value=httpx.Response(200, json=pools)
    )
    mock_api.get(f"/v1/k8s/clusters/{CLUSTER_ID}").mock(
        return_value=httpx.Response(200, json=_cluster())  # CP = v1.31.0
    )
    result = runner.invoke(app, ["k8s", "pool", "list", CLUSTER_ID])
    assert result.exit_code == 0, result.stdout
    assert "Version" in result.stdout
    assert "v1.31.0" in result.stdout
    assert "inherited" in result.stdout


# ---------------------------------------------------------------------------
# VNets isolés acceptés + rappel du mode de sortie (issue cetic-cloud-cli#48)
# ---------------------------------------------------------------------------


def _vnets(*, snat: bool) -> list[dict[str, Any]]:
    return [
        {"id": VNET_ID, "vpc_id": VPC_ID, "name": "isole",
         "cidr": "10.0.0.0/24", "snat": snat},
        {"id": "cccccccc-cccc-cccc-cccc-cccccccccccc", "vpc_id": VPC_ID,
         "name": "autre", "cidr": "10.0.1.0/24", "snat": not snat},
    ]


def test_vnet_egress_state_reads_the_right_vnet() -> None:
    from cetic.commands.k8s import vnet_egress_state

    assert vnet_egress_state(_vnets(snat=False), VNET_ID) is False
    assert vnet_egress_state(_vnets(snat=True), VNET_ID) is True
    # Réseau absent de la liste → inconnu, jamais « isolé ».
    assert vnet_egress_state(_vnets(snat=False), "dddddddd-dddd-dddd-dddd-dddddddddddd") is None


def test_create_on_isolated_vnet_warns_but_creates(runner, mock_api):
    captured: dict[str, Any] = {}

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.get(f"/v1/vpcs/{VPC_ID}/vnets").mock(
        return_value=httpx.Response(200, json=_vnets(snat=False))
    )
    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, _create_args())
    assert result.exit_code == 0, result.stdout
    # Le VNet isolé n'est ni écarté ni refusé : le POST part avec.
    assert captured["body"]["vnet_id"] == VNET_ID
    assert "isolated" in result.stdout
    assert "public IP" in result.stdout


def test_create_on_isolated_vnet_refuses_a_requested_public_ip(runner, mock_api):
    """`POST /v1/k8s/clusters` ne regarde PAS `snat` — il réserve l'IP quand même.

    L'unique garde `snat` de la plateforme est dans `attach_public_ip`. Créer
    avec `--ingress-ip` sur un réseau isolé passait donc : l'IP partait en
    `ALLOCATED`, facturée, sur un cluster incapable de la porter. Le CLI refuse
    plutôt que d'annoncer un refus qui n'aura pas lieu.
    """
    mock_api.get(f"/v1/vpcs/{VPC_ID}/vnets").mock(
        return_value=httpx.Response(200, json=_vnets(snat=False))
    )
    mock_api.post("/v1/k8s/clusters").mock(
        return_value=httpx.Response(201, json=_cluster(status="Provisioning"))
    )
    result = runner.invoke(app, _create_args("--ingress-ip", CLUSTER_ID))
    assert result.exit_code == 1
    assert "refused" in result.stdout
    # Rien n'est créé, donc aucune IP n'est réservée.
    assert not any(call.request.method == "POST" for call in mock_api.calls)


def test_create_on_connected_vnet_accepts_a_public_ip(runner, mock_api):
    """Le refus ne vaut QUE sur un réseau isolé constaté."""
    mock_api.get(f"/v1/vpcs/{VPC_ID}/vnets").mock(
        return_value=httpx.Response(200, json=_vnets(snat=True))
    )
    mock_api.post("/v1/k8s/clusters").mock(
        return_value=httpx.Response(201, json=_cluster(status="Provisioning"))
    )
    result = runner.invoke(app, _create_args("--ingress-ip", CLUSTER_ID))
    assert result.exit_code == 0, result.stdout


def test_create_with_public_ip_when_vnet_state_is_unknown_proceeds(runner, mock_api):
    """VNet illisible → aucun blocage : l'inconnu ne vaut pas « isolé »."""
    mock_api.get(f"/v1/vpcs/{VPC_ID}/vnets").mock(
        return_value=httpx.Response(403, json={"detail": "interdit"})
    )
    mock_api.post("/v1/k8s/clusters").mock(
        return_value=httpx.Response(201, json=_cluster(status="Provisioning"))
    )
    result = runner.invoke(app, _create_args("--ingress-ip", CLUSTER_ID))
    assert result.exit_code == 0, result.stdout


def test_create_on_connected_vnet_stays_silent(runner, mock_api):
    mock_api.get(f"/v1/vpcs/{VPC_ID}/vnets").mock(
        return_value=httpx.Response(200, json=_vnets(snat=True))
    )
    mock_api.post("/v1/k8s/clusters").mock(
        return_value=httpx.Response(201, json=_cluster(status="Provisioning"))
    )
    result = runner.invoke(app, _create_args())
    assert result.exit_code == 0, result.stdout
    assert "isolated" not in result.stdout


def test_create_survives_unreadable_vnet_list(runner, mock_api):
    """Le rappel est un confort : son échec ne doit jamais empêcher la création."""
    mock_api.get(f"/v1/vpcs/{VPC_ID}/vnets").mock(
        return_value=httpx.Response(403, json={"detail": "interdit"})
    )
    mock_api.post("/v1/k8s/clusters").mock(
        return_value=httpx.Response(201, json=_cluster(status="Provisioning"))
    )
    result = runner.invoke(app, _create_args())
    assert result.exit_code == 0, result.stdout
    assert "Cluster created" in result.stdout


def test_create_sans_version_prend_la_plus_recente_sans_v(runner, mock_api):
    """L'ancien défaut `v1.31.0` ne correspondait
    à aucun build, et l'API refuse le « v » à la création d'un cluster."""
    captured: dict[str, Any] = {}
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("flatcar", "kube-v1-33-2-flatcar", "1.33.2"),
        _template("flatcar", "kube-v1-34-8-flatcar", "1.34.8"),
        _template("ubuntu", "kube-v1-35-0-ubuntu", "1.35.0"),
    ]))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["k8s_version"] == "1.34.8"
    assert captured["body"]["os_template_key"] == "kube-v1-34-8-flatcar"


def test_create_version_avec_v_envoyee_sans_v(runner, mock_api):
    captured: dict[str, Any] = {}
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("flatcar", "kube-v1-34-8-flatcar", "1.34.8")]))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--version", "v1.34.8"])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["k8s_version"] == "1.34.8"
    assert captured["body"]["os_template_key"] == "kube-v1-34-8-flatcar"


def test_create_template_sans_version_prend_la_version_du_template(runner, mock_api):
    """Avec --template, la version est celle du template,
    pas la plus récente de la région (la casse de la région est couverte par
    `test_create_sans_version_region_insensible_a_la_casse`)."""
    captured: dict[str, Any] = {}
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("flatcar", "kube-v1-33-2", "1.33.2", region="FR-PAR-1"),
        _template("flatcar", "kube-v1-34-8", "1.34.8", region="FR-PAR-1"),
    ]))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "kube-v1-33-2"])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["k8s_version"] == "1.33.2"
    assert captured["body"]["os_template_key"] == "kube-v1-33-2"


def test_create_sans_version_region_insensible_a_la_casse(runner, mock_api):
    captured: dict[str, Any] = {}
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("flatcar", "kube-v1-34-8", "1.34.8", region="RNN")]))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "rnn",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["k8s_version"] == "1.34.8"


def test_create_template_inconnu_dans_la_region(runner, mock_api):
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("flatcar", "kube-v1-34-8", "1.34.8")]))
    post = mock_api.post("/v1/k8s/clusters").mock(return_value=httpx.Response(201, json={}))
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "kube-absent"])
    assert result.exit_code == 1
    assert "Unknown template" in result.stdout
    assert not post.called


def test_create_template_sans_os_prend_l_os_du_template(runner, mock_api):
    """`--template` d'un template ubuntu sans `--os` : `os_image` est celui du
    template (le défaut `flatcar` faisait dériver d'autres `matchTags`)."""
    captured: dict[str, Any] = {}
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("ubuntu", "kube-v1-34-8", "1.34.8")]))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "kube-v1-34-8",
                                 "--version", "1.34.8"])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["os_image"] == "ubuntu"


def test_create_template_et_os_incompatibles(runner, mock_api):
    """La clé n'existe qu'en Ubuntu dans la région : `--os flatcar` est refusé."""
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[
        _template("ubuntu", "kube-v1-34-8", "1.34.8")]))
    post = mock_api.post("/v1/k8s/clusters").mock(return_value=httpx.Response(201, json={}))
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "kube-v1-34-8",
                                 "--os", "flatcar"])
    assert result.exit_code == 1
    assert "does not exist in Flatcar" in result.stdout
    assert not post.called


def test_os_rocky9_retire_mais_lisible() -> None:
    """Rocky Linux 9 retiré des valeurs autorisées ; une valeur `rocky9` lue
    garde son libellé."""
    from cetic.commands import k8s as k8s_cmd

    assert k8s_cmd.VALID_OS == ("flatcar", "ubuntu", "rocky10")
    assert k8s_cmd._fmt_os("rocky10") == "Rocky Linux 10"
    assert k8s_cmd._fmt_os("rocky9") == "Rocky Linux 9"



def _multi_os() -> list[dict[str, Any]]:
    """Format réel de l'API : la même clé `kube-v1-34-8` pour chaque OS, liste
    triée par (région, version, OS)."""
    return [_template("flatcar", "kube-v1-34-8", "1.34.8"),
            _template("rocky10", "kube-v1-34-8", "1.34.8"),
            _template("ubuntu", "kube-v1-34-8", "1.34.8")]


def test_create_template_partage_et_os_ubuntu_sans_version(runner, mock_api):
    """`--template kube-v1-34-8 --os ubuntu` sans `--version` était
    refusé (la première entrée, Flatcar, était prise)."""
    captured: dict[str, Any] = {}
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=_multi_os()))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "kube-v1-34-8",
                                 "--os", "ubuntu"])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["os_image"] == "ubuntu"
    assert captured["body"]["os_template_key"] == "kube-v1-34-8"
    assert captured["body"]["k8s_version"] == "1.34.8"


def test_create_template_partage_sans_os_garde_flatcar(runner, mock_api):
    """Clé partagée par plusieurs OS, sans `--os` : défaut Flatcar (l'OS ne se
    déduit pas de la clé), jamais « le premier de la liste »."""
    captured: dict[str, Any] = {}
    liste = list(reversed(_multi_os()))  # ubuntu en premier : l'ordre ne doit pas compter
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=liste))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "kube-v1-34-8"])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["os_image"] == "flatcar"


def test_create_template_liste_vide_avec_version_passe(runner, mock_api):
    """Région sans prérequis CCKS (liste vide) ou liste illisible :
    `--template` + `--version` suffit, comme avant."""
    captured: dict[str, Any] = {}
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(403, json={"detail": "x"}))

    def _capture(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=_cluster(status="Provisioning"))

    mock_api.post("/v1/k8s/clusters").mock(side_effect=_capture)
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "ccks-capi-x",
                                 "--version", "1.34.8"])
    assert result.exit_code == 0, result.stdout + result.stderr
    assert captured["body"]["os_template_key"] == "ccks-capi-x"
    assert captured["body"]["os_image"] == "flatcar"


def test_create_template_liste_vide_sans_version_demande_version(runner, mock_api):
    mock_api.get("/v1/k8s/templates").mock(return_value=httpx.Response(200, json=[]))
    post = mock_api.post("/v1/k8s/clusters").mock(return_value=httpx.Response(201, json={}))
    result = runner.invoke(app, ["k8s", "create", "--name", "ccks-prod", "--region", "fr-par-1",
                                 "--vpc", VPC_ID, "--vnet", VNET_ID, "--template", "ccks-capi-x"])
    assert result.exit_code == 1
    assert "Pass --version" in result.stdout
    assert not post.called
