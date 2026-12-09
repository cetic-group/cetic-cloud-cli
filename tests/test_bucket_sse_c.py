"""Tests des buckets à clé fournie par le client (--encryption, présigné)."""
from __future__ import annotations

import json
from typing import Any

import httpx

from cetic.main import app

BID = "11111111-2222-3333-4444-555555555555"
PLACEHOLDER = "<à fournir par le client>"
KEY_MATERIAL = "c2VjcmV0LWtleS1tYXRlcmlhbA=="


def _capture(mock_api, reponse: dict[str, Any]) -> dict[str, Any]:
    cap: dict[str, Any] = {}

    def _h(req: httpx.Request) -> httpx.Response:
        cap.update(json.loads(req.content))
        return httpx.Response(201, json=reponse)

    mock_api.post("/v1/buckets").mock(side_effect=_h)
    return cap


def test_create_sse_c_envoie_encryption_mode(runner, mock_api) -> None:
    cap = _capture(mock_api, {"id": BID})
    r = runner.invoke(app, ["bucket", "create", "-n", "coffre", "-r", "RNN", "--encryption", "sse-c"])
    assert r.exit_code == 0, r.output
    assert cap == {"name": "coffre", "region": "RNN", "encryption_mode": "sse_c"}


def test_create_sans_option_charge_inchangee(runner, mock_api) -> None:
    cap = _capture(mock_api, {"id": BID})
    r = runner.invoke(app, ["bucket", "create", "-n", "coffre", "-r", "RNN"])
    assert r.exit_code == 0, r.output
    assert cap == {"name": "coffre", "region": "RNN"}


def test_create_refus_api_affiche_le_message(runner, mock_api) -> None:
    mock_api.post("/v1/buckets").mock(return_value=httpx.Response(
        422, json={"detail": "Le chiffrement à clé client n'est pas activé."}))
    r = runner.invoke(app, ["bucket", "create", "-n", "c", "-r", "RNN", "--encryption", "sse-c"])
    assert r.exit_code == 1
    assert "pas activé" in r.output


def _bucket(**kw: Any) -> dict[str, Any]:
    b = {"id": BID, "name": "coffre", "region": "RNN", "status": "active"}
    b.update(kw)
    return b


def test_get_affiche_le_libelle(runner, mock_api) -> None:
    mock_api.get(f"/v1/buckets/{BID}").mock(
        return_value=httpx.Response(200, json=_bucket(encryption_mode="sse_c")))
    r = runner.invoke(app, ["bucket", "get", BID])
    assert r.exit_code == 0, r.output
    assert "Chiffrement" in r.output and "clé client" in r.output


def test_get_mode_inconnu_et_absent(runner, mock_api) -> None:
    mock_api.get(f"/v1/buckets/{BID}").mock(
        return_value=httpx.Response(200, json=_bucket(encryption_mode="kms_futur")))
    r = runner.invoke(app, ["bucket", "get", BID])
    assert "kms_futur" in r.output
    mock_api.get(f"/v1/buckets/{BID}").mock(return_value=httpx.Response(200, json=_bucket()))
    r = runner.invoke(app, ["bucket", "get", BID])
    assert "aucun" in r.output


def test_list_affiche_la_colonne(runner, mock_api) -> None:
    mock_api.get("/v1/buckets").mock(return_value=httpx.Response(200, json=[
        _bucket(encryption_mode="sse_c"), _bucket(id="x2", name="b", encryption_mode="zzz"),
        _bucket(id="x3", name="c")]))
    r = runner.invoke(app, ["bucket", "list"])
    assert r.exit_code == 0, r.output
    assert "Chiffrement" in r.output and "clé client" in r.output
    assert "zzz" in r.output and "aucun" in r.output


def test_get_json_intact(runner, mock_api, monkeypatch) -> None:
    monkeypatch.setenv("CCP_OUTPUT", "json")
    src = _bucket(encryption_mode="sse_c", encryption={"client_key_required": True})
    mock_api.get(f"/v1/buckets/{BID}").mock(return_value=httpx.Response(200, json=src))
    r = runner.invoke(app, ["bucket", "get", BID])
    assert json.loads(r.output) == src


def _presign(mock_api, **kw: Any) -> None:
    rep = {"url": "https://s3.test/signed", "key": "k", "method": "PUT",
           "expires_at": "2026-11-01T10:00:00Z", "password_protected": False}
    rep.update(kw)
    mock_api.post(f"/v1/buckets/{BID}/presign").mock(return_value=httpx.Response(200, json=rep))


SSE_HEADERS = {
    "x-amz-server-side-encryption-customer-algorithm": "AES256",
    "x-amz-server-side-encryption-customer-key": PLACEHOLDER,
    "x-amz-server-side-encryption-customer-key-md5": PLACEHOLDER,
}


def test_presign_affiche_les_en_tetes(runner, mock_api) -> None:
    _presign(mock_api, required_headers=SSE_HEADERS)
    r = runner.invoke(app, ["bucket", "presign", BID, "k", "-m", "PUT"])
    assert r.exit_code == 0, r.output
    out = " ".join(r.output.split())
    assert "En-têtes à envoyer avec la requête" in out
    assert "AES256" in out
    assert "customer-key-md5" in out
    assert "<votre valeur>" in out
    assert PLACEHOLDER not in out
    assert "jamais envoyés à CETIC" in out


def test_presign_rendu_exact_des_en_tetes(runner, mock_api) -> None:
    """Placeholder reformulé reconnu ; valeur non-placeholder affichée telle que renvoyée."""
    _presign(mock_api, required_headers={
        "x-amz-server-side-encryption-customer-algorithm": "AES256",
        "x-amz-server-side-encryption-customer-key": "<autre formulation>",
        "x-amz-server-side-encryption-customer-key-md5": "<à fournir par le client>",
    })
    r = runner.invoke(app, ["bucket", "presign", BID, "k"])
    out = " ".join(r.output.split())
    assert "AES256" in out
    assert out.count("<votre valeur>") == 2
    assert "autre formulation" not in out


def test_list_json_sans_cle_inventee(runner, mock_api, monkeypatch) -> None:
    monkeypatch.setenv("CCP_OUTPUT", "json")
    obj = {"client_key_required": True, "public_allowed": False, "server_can_read_objects": False}
    mock_api.get("/v1/buckets").mock(return_value=httpx.Response(200, json=[
        _bucket(encryption_mode="sse_c", encryption=obj), _bucket(id="x2")]))
    rows = json.loads(runner.invoke(app, ["bucket", "list"]).output)
    assert rows[0]["encryption_mode"] == "sse_c" and rows[0]["encryption"] == obj
    assert rows[1]["encryption_mode"] == "none" and "encryption" not in rows[1]
    assert not any(isinstance(r.get("encryption"), str) for r in rows)
    assert not any("chiffrement_label" in r for r in rows)


def test_presign_bornes_1806_intactes(runner, mock_api) -> None:
    _presign(mock_api, required_headers={"Content-Length": "2048", "Content-Type": "image/png"})
    r = runner.invoke(app, ["bucket", "presign", BID, "k", "-m", "PUT",
                            "--content-length", "2048", "--content-type", "image/png"])
    assert "à l'identique" in r.output and "<votre valeur>" not in r.output


def test_presign_json_intact(runner, mock_api, monkeypatch) -> None:
    monkeypatch.setenv("CCP_OUTPUT", "json")
    _presign(mock_api, required_headers=SSE_HEADERS)
    r = runner.invoke(app, ["bucket", "presign", BID, "k"])
    assert json.loads(r.output)["required_headers"] == SSE_HEADERS


def test_create_valeur_invalide_422_lisible(runner, mock_api) -> None:
    mock_api.post("/v1/buckets").mock(return_value=httpx.Response(
        422, json={"detail": [{"loc": ["body", "encryption_mode"], "msg": "valeur inconnue"}]}))
    r = runner.invoke(app, ["bucket", "create", "-n", "c", "-r", "RNN", "--encryption", "zzz"])
    assert r.exit_code == 1
    assert "valeur inconnue" in r.output
    assert "Traceback" not in r.output


def test_presign_password_sur_sse_c_409_lisible(runner, mock_api) -> None:
    mock_api.post(f"/v1/buckets/{BID}/presign").mock(return_value=httpx.Response(
        409, json={"detail": {"code": "lien_protege_interdit",
                              "message": "Un lien protégé par mot de passe est impossible sur ce bucket."}}))
    r = runner.invoke(app, ["bucket", "presign", BID, "k", "--password", "abcd"])
    assert r.exit_code == 1
    assert "impossible sur ce bucket" in " ".join(r.output.split())


def test_presign_lecture_get_sse_c(runner, mock_api) -> None:
    _presign(mock_api, method="GET", required_headers=SSE_HEADERS)
    r = runner.invoke(app, ["bucket", "presign", BID, "k"])
    assert r.exit_code == 0, r.output
    out = " ".join(r.output.split())
    assert "<votre valeur>" in out and "head -c 32 /dev/urandom" in r.output
    assert "openssl dgst -md5 -binary" in r.output


def test_presign_melange_fixes_et_sse_c(runner, mock_api) -> None:
    _presign(mock_api, required_headers={"Content-Length": "2048", **SSE_HEADERS})
    r = runner.invoke(app, ["bucket", "presign", BID, "k", "-m", "PUT", "--content-length", "2048"])
    out = " ".join(r.output.split())
    assert "à fournir par vous" in out
    assert "à l'identique" in out


def test_presign_pas_de_doublon_daffichage(runner, mock_api) -> None:
    _presign(mock_api, required_headers=SSE_HEADERS)
    r = runner.invoke(app, ["bucket", "presign", BID, "k"])
    assert "".join(r.output.split()).count("x-amz-server-side-encryption-customer-key-md5") == 1


def test_get_table_sans_redondance(runner, mock_api) -> None:
    mock_api.get(f"/v1/buckets/{BID}").mock(return_value=httpx.Response(
        200, json=_bucket(encryption_mode="sse_c", encryption={"client_key_required": True})))
    r = runner.invoke(app, ["bucket", "get", BID])
    assert "clé client" in r.output
    assert "encryption_mode" not in r.output and "client_key_required" not in r.output
