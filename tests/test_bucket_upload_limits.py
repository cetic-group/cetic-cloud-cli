"""Tests pour les limites d'envoi de `cetic bucket update` (cetic-cloud-platform#1941).

On lit le corps exact qui part à l'API : `null` retire une limite, un champ
absent ne change rien. Confondre les deux effacerait une limite en silence.
"""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from cetic.main import app

BID = "11111111-2222-3333-4444-555555555555"


def _texte(r) -> str:
    return " ".join(r.output.split())


@pytest.fixture
def corps(mock_api) -> list[dict[str, Any]]:
    """Corps reçus par l'API, qui rend le bucket modifié."""
    recus: list[dict[str, Any]] = []

    def _h(req: httpx.Request) -> httpx.Response:
        recus.append(json.loads(req.content))
        return httpx.Response(200, json={
            "id": BID, "allowed_content_types": None, "max_upload_bytes": None, **recus[-1]})

    mock_api.patch(f"/v1/buckets/{BID}").mock(side_effect=_h)
    return recus


@pytest.mark.parametrize(("args", "attendu"), [
    (["--allowed-type", "image/*", "--allowed-type", "application/pdf"],
     {"allowed_content_types": ["image/*", "application/pdf"]}),
    (["--allowed-type", "image/*, application/pdf"],
     {"allowed_content_types": ["image/*", "application/pdf"]}),
    (["--any-type"], {"allowed_content_types": None}),
    (["--max-upload-size", "10485760"], {"max_upload_bytes": 10485760}),
    (["--max-upload-size", "10MiB"], {"max_upload_bytes": 10485760}),
    (["--max-upload-size", "5 tib"], {"max_upload_bytes": 5 * 1024**4}),
    (["--any-size"], {"max_upload_bytes": None}),
    (["--private", "--max-upload-size", "1KiB"], {"is_public": False, "max_upload_bytes": 1024}),
    (["--public"], {"is_public": True}),
])
def test_corps_envoye(runner, corps, args, attendu) -> None:
    r = runner.invoke(app, ["bucket", "update", BID, *args])
    assert r.exit_code == 0, r.output
    assert corps == [attendu]


@pytest.mark.parametrize("args", [
    ["--allowed-type", "image/*", "--any-type"],
    ["--allowed-type", " , "],
    ["--allowed-type", ""],
    ["--max-upload-size", "1MiB", "--any-size"],
    *[["--max-upload-size", v] for v in ("", "0", "1.5GiB", "10MB", "10 M", "-1", "6TiB")],
])
def test_saisie_refusee_sans_appel(runner, corps, args) -> None:
    r = runner.invoke(app, ["bucket", "update", BID, *args])
    assert r.exit_code == 1, r.output
    assert corps == []


def test_affiche_ce_que_l_api_a_garde(runner, corps) -> None:
    r = runner.invoke(app, ["bucket", "update", BID, "--allowed-type", "image/*", "--any-size"])
    assert "Types permis : image/*" in _texte(r)
    assert "Taille maximale : sans limite" in _texte(r)


def test_api_sans_ces_champs_ne_passe_pas_pour_un_succes(runner, mock_api) -> None:
    mock_api.patch(f"/v1/buckets/{BID}").mock(
        return_value=httpx.Response(200, json={"id": BID, "is_public": False}))
    r = runner.invoke(app, ["bucket", "update", BID, "--max-upload-size", "1MiB"])
    assert r.exit_code == 1
    assert "pas encore en charge" in _texte(r)


def test_refus_de_l_api_affiche(runner, mock_api) -> None:
    mock_api.patch(f"/v1/buckets/{BID}").mock(
        return_value=httpx.Response(422, json={"detail": "Type de fichier invalide"}))
    r = runner.invoke(app, ["bucket", "update", BID, "--allowed-type", "pdf"])
    assert r.exit_code == 1
    assert "Type de fichier invalide" in _texte(r)
