"""Tests pour `cetic auth login --sso`.

Le flux complet (navigateur + serveur loopback) n'est pas simulé ici ; on
vérifie le garde-fou de provider et le stockage des tokens via un faux flux SSO.
"""
from __future__ import annotations

import pytest

from cetic.commands import auth as auth_cmd
from cetic.main import app


def test_sso_unknown_provider_rejected(runner):
    result = runner.invoke(app, ["auth", "login", "--sso", "facebook"])
    assert result.exit_code == 1
    assert "unknown SSO provider" in (result.stdout + result.stderr)


def test_sso_stores_tokens(runner, monkeypatch: pytest.MonkeyPatch):
    """Simule un callback loopback réussi → tokens stockés via config.set_value."""
    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value",
                        lambda k, v: stored.__setitem__(k, v))

    def fake_login_sso(provider: str) -> None:
        assert provider == "github"
        auth_cmd._store_tokens("acc-tok", "ref-tok")

    monkeypatch.setattr(auth_cmd, "_login_sso", fake_login_sso)
    result = runner.invoke(app, ["auth", "login", "--sso", "github"])
    assert result.exit_code == 0
    assert stored["api_key"] == "acc-tok"
    assert stored["refresh_token"] == "ref-tok"


def test_store_tokens_skips_empty_refresh(monkeypatch: pytest.MonkeyPatch):
    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value",
                        lambda k, v: stored.__setitem__(k, v))
    auth_cmd._store_tokens("acc-only", None)
    assert stored == {"api_key": "acc-only"}


def test_login_sans_sso_explique_et_n_appelle_pas_l_api(runner, monkeypatch: pytest.MonkeyPatch):
    """L'API refuse toujours en production un login
    par mot de passe sans jeton anti-robot (403). La CLI ne le tente plus : elle
    oriente vers le SSO ou une clé d'API, sans demander de mot de passe."""
    appels: list[str] = []
    monkeypatch.setattr(auth_cmd.client, "post", lambda path, **kw: appels.append(path))
    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value",
                        lambda k, v: stored.__setitem__(k, v))

    result = runner.invoke(app, ["auth", "login"], input="a@b.c\nsecret\n")

    assert result.exit_code == 1
    sortie = result.stdout + result.stderr
    assert "--sso" in sortie
    assert "CCP_API_KEY" in sortie
    assert "Mot de passe" not in sortie
    assert appels == []
    assert stored == {}


# ── Connexion par clé d'API ─────────────────────────────────────────


def test_login_sans_option_ecrit_sur_stderr(runner):
    result = runner.invoke(app, ["auth", "login"])
    assert result.exit_code == 1
    assert result.stdout.strip() == ""
    assert "--api-key" in result.stderr


CLE = "ccp_live_" + "A1b2_C3d4-" * 4


def _cle_valide(mock_api, cle: str = CLE):  # noqa: ANN001, ANN202
    import httpx

    def _repondre(request: httpx.Request) -> httpx.Response:
        if request.headers.get("authorization") != f"Bearer {cle}":
            return httpx.Response(401, json={"detail": "Token invalide"})
        return httpx.Response(200, json={"email": "alice@exemple.fr"})

    return mock_api.get("/v1/tenants/me").mock(side_effect=_repondre)


def test_login_api_key_enregistre_la_cle_et_efface_le_refresh(
        runner, mock_api, monkeypatch: pytest.MonkeyPatch):
    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value", lambda k, v: stored.__setitem__(k, v))
    monkeypatch.delenv("CCP_API_KEY", raising=False)
    route = _cle_valide(mock_api)
    result = runner.invoke(app, ["auth", "login", "--api-key"], input=f"{CLE}\n")
    assert result.exit_code == 0, result.stdout + result.stderr
    assert route.called  # vérifiée AVANT d'être écrite
    assert stored == {"api_key": CLE, "refresh_token": ""}
    assert "alice@exemple.fr" in result.stdout
    assert "CCP_API_KEY" not in result.stderr


def test_login_signale_que_ccp_api_key_prime(runner, mock_api, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(auth_cmd.config, "set_value", lambda k, v: None)
    monkeypatch.setenv("CCP_API_KEY", "env-key")
    _cle_valide(mock_api)
    result = runner.invoke(app, ["auth", "login", "--api-key"], input=f"{CLE}\n")
    assert result.exit_code == 0
    assert "CCP_API_KEY variable is set" in result.stderr


def test_login_api_key_refusee_n_ecrit_rien(runner, mock_api, monkeypatch: pytest.MonkeyPatch):
    """Clé tronquée, révoquée ou mal tapée : refusée par l'API, rien n'est
    écrit (avant, l'erreur n'apparaissait qu'à la commande suivante)."""
    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value", lambda k, v: stored.__setitem__(k, v))
    _cle_valide(mock_api, cle="une-autre-cle-valide-xyz")
    result = runner.invoke(app, ["auth", "login", "--api-key"], input=f"{CLE}\n")
    assert result.exit_code == 1
    assert "refused" in result.stderr
    assert stored == {}


def test_login_api_key_forme_invalide_sans_appel(runner, mock_api, monkeypatch: pytest.MonkeyPatch):
    """Un `"` collé avec la clé aurait cassé le fichier de configuration."""
    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value", lambda k, v: stored.__setitem__(k, v))
    route = _cle_valide(mock_api)
    result = runner.invoke(app, ["auth", "login", "--api-key"], input=f'{CLE}"\n')
    assert result.exit_code == 1
    assert not route.called
    assert stored == {}


def test_login_api_key_vide(runner, monkeypatch: pytest.MonkeyPatch):
    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value", lambda k, v: stored.__setitem__(k, v))
    result = runner.invoke(app, ["auth", "login", "--api-key"], input="\n")
    assert result.exit_code == 1
    assert "No key read" in result.stderr
    assert stored == {}


def test_sso_et_api_key_exclusifs(runner, monkeypatch: pytest.MonkeyPatch):
    appels: list[str] = []
    monkeypatch.setattr(auth_cmd, "_login_sso", lambda p: appels.append(p))
    monkeypatch.setattr(auth_cmd, "_login_api_key", lambda: appels.append("cle"))
    result = runner.invoke(app, ["auth", "login", "--sso", "github", "--api-key"])
    assert result.exit_code == 2
    assert "mutually exclusive" in result.stderr
    assert appels == []


def test_whoami_et_401_ne_renvoient_plus_vers_le_login_nu(runner, monkeypatch: pytest.MonkeyPatch):
    from cetic._auth_hint import NON_AUTHENTIFIE

    assert "--sso" in NON_AUTHENTIFIE and "--api-key" in NON_AUTHENTIFIE
    monkeypatch.setattr(auth_cmd.config, "get", lambda k: None)
    result = runner.invoke(app, ["auth", "whoami"])
    assert result.exit_code == 1
    assert "--sso" in result.stderr
    assert result.stdout.strip() == ""


# ── Fichier de configuration ────────────────────────────


def test_fichier_de_config_prive_et_valeurs_echappees(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Le fichier porte une clé qui n'expire pas : 0600 (dossier 0700), même
    s'il existait en 0644. Une valeur avec `"` ou `\\` reste lisible, et les
    autres réglages survivent."""
    import os
    import stat
    import tomllib

    from cetic import config

    monkeypatch.setattr(config, "config_dir", lambda: tmp_path / ".ccp")
    monkeypatch.setattr(config, "config_file", lambda: tmp_path / ".ccp" / "config")
    monkeypatch.setattr(config, "_load_file", lambda: (
        tomllib.loads((tmp_path / ".ccp" / "config").read_text())
        if (tmp_path / ".ccp" / "config").exists() else {}))
    (tmp_path / ".ccp").mkdir(mode=0o755)
    (tmp_path / ".ccp" / "config").write_text('region = "PAR"\n')
    os.chmod(tmp_path / ".ccp" / "config", 0o644)

    config.set_value("api_key", 'ab"c\\d')

    assert stat.S_IMODE((tmp_path / ".ccp" / "config").stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / ".ccp").stat().st_mode) == 0o700
    data = tomllib.loads((tmp_path / ".ccp" / "config").read_text())
    assert data == {"region": "PAR", "api_key": 'ab"c\\d'}


def test_pas_de_rafraichissement_quand_la_cle_vient_de_l_environnement(
        mock_api, monkeypatch: pytest.MonkeyPatch):
    """Un 401 sur la clé de `CCP_API_KEY` ne déclenche pas de rafraîchissement,
    qui réécrirait un fichier masqué. Le rafraîchissement RÉUSSIRAIT (route
    mockée qui rend un jeton) : sans le garde, `set_value` serait appelé et la
    route touchée (l'ancien test passait sans le garde)."""
    import httpx

    from cetic import client

    ecrits: dict[str, str] = {}
    monkeypatch.setattr(client.config, "get", lambda k: "rt" if k == "refresh_token" else None)
    monkeypatch.setattr(client.config, "get_api_url", lambda: "https://api.test.cetic-group.com")
    monkeypatch.setattr(client.config, "set_value", lambda k, v: ecrits.__setitem__(k, v))
    route = mock_api.post("/v1/auth/refresh").mock(
        return_value=httpx.Response(200, json={"access_token": "nouveau", "refresh_token": "rt2"}))
    monkeypatch.setenv("CCP_API_KEY", "env-key")
    assert client._try_refresh() is False
    assert not route.called
    assert ecrits == {}


def test_rafraichissement_hors_environnement_temoin(mock_api, monkeypatch: pytest.MonkeyPatch):
    """Témoin du test précédent : sans `CCP_API_KEY`, le même montage
    rafraîchit bien (le test précédent n'est donc pas vert par construction)."""
    import httpx

    from cetic import client

    ecrits: dict[str, str] = {}
    monkeypatch.setattr(client.config, "get", lambda k: "rt" if k == "refresh_token" else None)
    monkeypatch.setattr(client.config, "get_api_url", lambda: "https://api.test.cetic-group.com")
    monkeypatch.setattr(client.config, "set_value", lambda k, v: ecrits.__setitem__(k, v))
    monkeypatch.setattr(client.config, "reecrivable", lambda *k: True)
    route = mock_api.post("/v1/auth/refresh").mock(
        return_value=httpx.Response(200, json={"access_token": "nouveau"}))
    monkeypatch.delenv("CCP_API_KEY", raising=False)
    assert client._try_refresh() is True
    assert route.called
    assert ecrits.get("api_key") == "nouveau"


def test_login_api_key_403_enregistre_avec_avertissement(
        runner, mock_api, monkeypatch: pytest.MonkeyPatch):
    """Un 403 sur le profil (clé sans scope `read`, compte
    de service sans `auth:GetProfile`) n'est pas « clé refusée » : la clé est
    authentique, elle est enregistrée avec un avertissement."""
    import httpx

    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value", lambda k, v: stored.__setitem__(k, v))
    monkeypatch.delenv("CCP_API_KEY", raising=False)
    mock_api.get("/v1/tenants/me").mock(return_value=httpx.Response(403, json={"detail": "Forbidden"}))
    result = runner.invoke(app, ["auth", "login", "--api-key"], input=f"{CLE}\n")
    assert result.exit_code == 0, result.stdout + result.stderr
    assert stored == {"api_key": CLE, "refresh_token": ""}
    assert "not allowed to read" in result.stderr
    assert "Key refused" not in result.stderr


def test_migration_legacy_en_0600(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Le fichier migré (jeton + refresh token) naît en
    0600 dans un dossier 0700, même si l'ancien était en 0644."""
    import os
    import stat

    from cetic import config

    ancien = tmp_path / "legacy" / "config.toml"
    ancien.parent.mkdir()
    ancien.write_text('api_key = "jeton"\n')
    os.chmod(ancien, 0o644)
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path / ".ccp")
    monkeypatch.setattr(config, "config_file", lambda: tmp_path / ".ccp" / "config")
    monkeypatch.setattr(config, "_legacy_config_file", lambda: ancien)
    config._migrate_legacy_if_needed()
    nouveau = tmp_path / ".ccp" / "config"
    assert nouveau.read_text() == 'api_key = "jeton"\n'
    assert stat.S_IMODE(nouveau.stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / ".ccp").stat().st_mode) == 0o700


def test_ecriture_atomique_ne_suit_pas_un_lien(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Un lien symbolique posé sur le fichier de configuration est remplacé,
    sa cible n'est pas écrasée."""
    import tomllib

    from cetic import config

    cible = tmp_path / "ailleurs"
    cible.write_text("intact\n")
    (tmp_path / ".ccp").mkdir(mode=0o700)
    (tmp_path / ".ccp" / "config").symlink_to(cible)
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path / ".ccp")
    monkeypatch.setattr(config, "config_file", lambda: tmp_path / ".ccp" / "config")
    monkeypatch.setattr(config, "_load_file", lambda: {})
    config.set_value("region", "PAR")
    assert cible.read_text() == "intact\n"
    assert not (tmp_path / ".ccp" / "config").is_symlink()
    assert tomllib.loads((tmp_path / ".ccp" / "config").read_text()) == {"region": "PAR"}



def test_migration_illisible_ne_laisse_pas_de_fichier_vide(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Un ancien fichier illisible (octet non UTF-8) ne doit pas laisser
    un `~/.ccp/config` vide, qui empêcherait toute nouvelle tentative. Une fois
    l'ancien fichier corrigé, la migration réussit."""
    from cetic import config

    ancien = tmp_path / "legacy" / "config.toml"
    ancien.parent.mkdir()
    ancien.write_bytes(b'api_key = "\xff"\n')
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path / ".ccp")
    monkeypatch.setattr(config, "config_file", lambda: tmp_path / ".ccp" / "config")
    monkeypatch.setattr(config, "_legacy_config_file", lambda: ancien)
    config._migrate_legacy_if_needed()
    assert not (tmp_path / ".ccp" / "config").exists()
    ancien.write_text('api_key = "jeton"\n')
    config._migrate_legacy_if_needed()
    assert (tmp_path / ".ccp" / "config").read_text() == 'api_key = "jeton"\n'


def _config_tmp(tmp_path, monkeypatch, contenu: str):
    import tomllib

    from cetic import config

    (tmp_path / ".ccp").mkdir(mode=0o700)
    fichier = tmp_path / ".ccp" / "config"
    fichier.write_text(contenu)
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path / ".ccp")
    monkeypatch.setattr(config, "config_file", lambda: fichier)
    monkeypatch.setattr(config, "_load_file", lambda: tomllib.loads(fichier.read_text()))
    return config, fichier


def test_tables_ajoutees_a_la_main_conservees(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Une table, une date ou un commentaire ajoutés à la main ne se réécrivent
    pas par `json.dumps` : seule la ligne de la clé change, le reste est gardé
    tel quel (le refuser bloquait le refresh et `logout`)."""
    import tomllib

    config, fichier = _config_tmp(
        tmp_path, monkeypatch,
        '# perso\nregion = "PAR"\napi_key = "ancien"\nquand = 2026-01-01\n\n[profiles]\nx = "y"\n')
    config.set_value("api_key", "nouveau")
    config.set_value("output", "json")
    data = tomllib.loads(fichier.read_text())
    assert data["api_key"] == "nouveau" and data["output"] == "json"
    assert data["profiles"] == {"x": "y"} and str(data["quand"]) == "2026-01-01"
    assert fichier.read_text().startswith("# perso\n")
    assert config.reecrivable("api_key", "refresh_token")


def test_cle_non_reecrivable_refusee_sans_toucher_le_fichier(
        tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Une clé sur plusieurs lignes ne se remplace pas ligne à ligne :
    `set_value` refuse au lieu de rendre le fichier illisible."""
    contenu = 'api_key = """a\nb"""\n'
    config, fichier = _config_tmp(tmp_path, monkeypatch, contenu)
    assert not config.reecrivable("api_key")
    with pytest.raises(SystemExit):
        config.set_value("api_key", "c")
    assert fichier.read_text() == contenu


def test_pas_de_rafraichissement_si_le_jeton_ne_peut_pas_etre_enregistre(
        mock_api, monkeypatch: pytest.MonkeyPatch):
    """Le serveur révoque l'ancien refresh token dès l'appel : si le nouveau ne
    peut pas être enregistré, le rafraîchissement n'est pas tenté (rejouer
    l'ancien révoquerait toutes les sessions du compte)."""
    import httpx

    from cetic import client

    monkeypatch.setattr(client.config, "get", lambda k: "rt" if k == "refresh_token" else None)
    monkeypatch.setattr(client.config, "get_api_url", lambda: "https://api.test.cetic-group.com")
    monkeypatch.setattr(client.config, "reecrivable", lambda *k: False)
    route = mock_api.post("/v1/auth/refresh").mock(
        return_value=httpx.Response(200, json={"access_token": "nouveau", "refresh_token": "rt2"}))
    monkeypatch.delenv("CCP_API_KEY", raising=False)
    assert client._try_refresh() is False
    assert not route.called


def test_login_api_key_403_email_non_verifie_refuse(runner, mock_api, monkeypatch: pytest.MonkeyPatch):
    """Un 403 `email_non_verifie` refuserait TOUTES les commandes : la
    clé n'est pas enregistrée et le message de l'API est affiché."""
    import httpx

    stored: dict[str, str] = {}
    monkeypatch.setattr(auth_cmd.config, "set_value", lambda k, v: stored.__setitem__(k, v))
    monkeypatch.delenv("CCP_API_KEY", raising=False)
    mock_api.get("/v1/tenants/me").mock(return_value=httpx.Response(403, json={"detail": {
        "code": "email_non_verifie", "message": "Vérifiez votre adresse e-mail pour continuer."}}))
    result = runner.invoke(app, ["auth", "login", "--api-key"], input=f"{CLE}\n")
    assert result.exit_code == 1
    assert "Vérifiez votre adresse e-mail" in result.stderr
    assert stored == {}
