"""cetic auth — login (SSO ou clé d'API), logout, whoami."""
from __future__ import annotations

import getpass
import http.server
import os
import re
import secrets
import sys
import threading
import webbrowser
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
import typer
from rich import print as rprint
from rich.console import Console
from rich.markup import escape

from cetic import client, config
from cetic._auth_hint import CONNEXION
from cetic.i18n import tr

_err = Console(stderr=True)

app = typer.Typer(help=tr("CETIC Cloud authentication"))

_SSO_PROVIDERS = ("github", "google")
_SSO_TIMEOUT_SECONDS = 180


@app.command(help=tr(
    "Log in to CETIC Cloud: stores the credential locally.\n\n"
    "[cyan]--sso github|google[/cyan]: opens the browser (an ephemeral local "
    "server collects the token, like `gh`). [cyan]--api-key[/cyan]: stores an "
    "API key created in the console. The [cyan]CCP_API_KEY[/cyan] variable, when "
    "set, takes precedence over the stored credential."
))
def login(
    sso: str | None = typer.Option(
        None, "--sso",
        help=tr("Log in through an SSO provider: {providers}.").format(
            providers=', '.join(_SSO_PROVIDERS)),
    ),
    api_key: bool = typer.Option(
        False, "--api-key",
        help=tr("Store an API key (read from standard input, without echo) "
                "as the persistent credential of the CLI."),
    ),
) -> None:
    if sso is not None and api_key:
        _err.print("[red]" + tr("--sso and --api-key are mutually exclusive.") + "[/red]")
        raise typer.Exit(2)
    if sso is not None:
        _login_sso(sso.lower())
        _avertir_si_env()
        return
    if api_key:
        _login_api_key()
        _avertir_si_env()
        return
    # La connexion par e-mail et mot de passe exige la vérification anti-robot
    # de la page de connexion de la console : l'API la refuse toujours en
    # production à un client qui n'est pas un navigateur (403 « Vérification
    # anti-robot échouée »). La CLI ne la propose donc plus. Message sur
    # stderr : la sortie standard reste propre pour un script.
    _err.print(tr(
        "[red]Logging in with an e-mail and a password is not available "
        "in the CLI.[/red] It requires the anti-robot check of the console "
        "login page.\n\n"
        "Log in another way:\n"
        "  • with SSO: [cyan]cetic auth login --sso {providers}[/cyan] "
        "(account with the same e-mail at the provider);\n"
        "  • with an API key, created in the console (API keys): "
        "[cyan]cetic auth login --api-key[/cyan] (stored) or "
        "[cyan]export CCP_API_KEY=<key>[/cyan] (shell session)."
    ).format(providers='|'.join(_SSO_PROVIDERS)))
    raise typer.Exit(1)


# Clé d'API (`ccp_live_…`) ou jeton de service account (`ccp_sa_…`) : préfixe
# puis base64 urlsafe. Toute autre forme est une erreur de collage, et un `"`
# ou un `\` aurait en plus cassé le fichier de configuration.
_FORME_CLE = re.compile(r"[A-Za-z0-9_\-]{16,512}")


def _login_api_key() -> None:
    """Lit la clé sur l'entrée standard (sans écho si c'est un terminal),
    la VÉRIFIE auprès de l'API, puis l'enregistre comme identifiant persistant,
    sans jeton de rafraîchissement (une clé d'API n'expire pas comme une
    session). Une clé refusée n'est jamais écrite."""
    cle = (getpass.getpass(tr("API key: ")) if sys.stdin.isatty()
           else sys.stdin.readline()).strip()
    if not cle:
        _err.print("[red]" + tr("No key read.") + "[/red]")
        raise typer.Exit(1)
    if not _FORME_CLE.fullmatch(cle):
        _err.print(tr("[red]This is not a CETIC Cloud API key[/red] (unexpected character "
                      "or abnormal length): check what you pasted. Nothing was stored."))
        raise typer.Exit(1)
    email = _verifier_cle(cle)
    # Écrase un éventuel jeton de rafraîchissement d'une session SSO : sinon
    # un 401 déclencherait un rafraîchissement qui remplacerait la clé.
    config.set_value("api_key", cle)
    config.set_value("refresh_token", "")
    if email is None:
        rprint("[green]" + tr("API key stored.") + "[/green]")
    else:
        rprint(tr("[green]API key stored[/green] (account {email}).").format(email=escape(email)))


def _verifier_cle(cle: str) -> str | None:
    """`GET /v1/tenants/me` avec CETTE clé, hors de `client._request` (aucun
    rafraîchissement, aucune lecture de la configuration). Rend l'e-mail du
    compte, ou None si la clé est authentique mais sans droit de lire le
    profil (403 : clé sans scope `read`, jeton de compte de service sans
    `auth:GetProfile`). Sort en 1 sans rien écrire si la clé est refusée (401)
    ou si l'API est injoignable."""
    from cetic import __version__  # import local : évite le cycle cetic → commands

    url = config.get_api_url().rstrip("/") + "/v1/tenants/me"
    entetes = {"Authorization": f"Bearer {cle}", "X-CCP-Client": "cli",
               "User-Agent": f"cetic-cli/{__version__}"}
    try:
        with httpx.Client(timeout=30) as http:
            resp = http.get(url, headers=entetes)
    except httpx.HTTPError as exc:
        _err.print("[red]" + tr("API unreachable ({error}): the key could not be checked. "
                                "Nothing was stored.").format(error=type(exc).__name__)
                   + "[/red]")
        raise typer.Exit(1) from None
    if resp.status_code == 403:
        detail = _detail_403(resp)
        if detail[0] == "email_non_verifie":
            # Toutes les commandes seraient refusées tant que l'adresse n'est
            # pas vérifiée : ne rien enregistrer, et dire quoi faire.
            _err.print(tr("[red]Key refused: {detail}[/red] Nothing was stored.").format(
                detail=escape(detail[1])))
            raise typer.Exit(1)
        # Authentifiée mais pas autorisée à lire le profil : la clé est
        # valide, `export CCP_API_KEY=…` fonctionnerait.
        _err.print("[yellow]⚠ " + tr(
            "The key is genuine but is not allowed to read the account profile "
            "({detail}): commands outside its rights will be refused."
        ).format(detail=escape(detail[1])) + "[/yellow]")
        return None
    if resp.status_code == 401:
        _err.print(tr("[red]Key refused by the API[/red] (unknown, revoked or expired). "
                      "Nothing was stored."))
        raise typer.Exit(1)
    if not resp.is_success:
        _err.print("[red]" + tr("The key could not be checked (HTTP {status}). "
                                "Nothing was stored.").format(status=resp.status_code)
                   + "[/red]")
        raise typer.Exit(1)
    try:
        return str(resp.json().get("email") or "?")
    except ValueError:
        return "?"


def _detail_403(resp: httpx.Response) -> tuple[str | None, str]:
    """(code, message) du `detail` d'un 403 ; message par défaut si le corps
    n'est pas lisible."""
    from cetic.client import _normalize_detail  # noqa: PLC0415 — évite un cycle d'import

    try:
        detail = resp.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    code = detail.get("code") if isinstance(detail, dict) else None
    message = _normalize_detail(detail) if detail else tr("restricted scope or role")
    return code, message


def _avertir_si_env() -> None:
    """`CCP_API_KEY` est lue avant le fichier de configuration : la signaler,
    sinon l'identifiant qui vient d'être enregistré serait ignoré en
    silence."""
    if os.environ.get("CCP_API_KEY"):
        _err.print("[yellow]⚠ " + tr(
            "The CCP_API_KEY variable is set: it takes precedence over the stored "
            "credential. Run `unset CCP_API_KEY` to use the stored one.") + "[/yellow]")


def _store_tokens(access_token: str, refresh_token: str | None) -> None:
    config.set_value("api_key", access_token)
    if refresh_token:
        config.set_value("refresh_token", refresh_token)


def _login_sso(provider: str) -> None:
    """Flux SSO loopback : navigateur → callback local → tokens stockés."""
    if provider not in _SSO_PROVIDERS:
        _err.print(tr(
            "[red]Error: unknown SSO provider \"{provider}\".[/red] "
            "Accepted values: {values}."
        ).format(provider=provider, values=', '.join(_SSO_PROVIDERS)))
        raise typer.Exit(1)

    cli_state = secrets.token_urlsafe(24)
    result: dict[str, str] = {}
    done = threading.Event()

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            params = parse_qs(parsed.query)
            # Lie le callback à CETTE invocation (anti-requête parasite locale).
            if params.get("cli_state", [""])[0] != cli_state:
                self.send_response(400)
                self.end_headers()
                return
            result["access_token"] = params.get("access_token", [""])[0]
            result["refresh_token"] = params.get("refresh_token", [""])[0]
            result["error"] = params.get("oauth_error", [""])[0]
            ok = bool(result["access_token"])
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = (
                tr("Login succeeded: you can close this tab and go back to the terminal.")
                if ok else
                tr("Login failed. Go back to the terminal for the details.")
            )
            self.wfile.write(
                f"<!doctype html><html><body style='font-family:sans-serif'>"
                f"<h2>CETIC Cloud</h2><p>{msg}</p></body></html>".encode()
            )
            done.set()

        def log_message(self, *args: object) -> None:  # silence le logging HTTP
            return

    server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    cli_redirect = f"http://127.0.0.1:{port}/callback?{urlencode({'cli_state': cli_state})}"
    authorize_url = (
        f"{config.get_api_url().rstrip('/')}/v1/auth/oauth/{provider}/authorize"
        f"?{urlencode({'cli_redirect': cli_redirect})}"
    )

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        rprint("[bold]" + tr("SSO login with {provider}").format(provider=provider) + "[/bold]")
        rprint(
            tr("Opening the browser... If nothing opens, paste this URL:") + "\n"
            f"[cyan]{authorize_url}[/cyan]"
        )
        try:
            webbrowser.open(authorize_url)
        except Exception:  # noqa: BLE001 — navigateur indispo (headless)
            pass

        if not done.wait(timeout=_SSO_TIMEOUT_SECONDS):
            _err.print("[red]" + tr(
                "Timed out ({seconds}s) without an answer from the provider."
            ).format(seconds=_SSO_TIMEOUT_SECONDS) + "[/red]")
            raise typer.Exit(1)
    finally:
        server.shutdown()

    if result.get("error"):
        # Valeur reçue dans l'URL de rappel : un `[` serait lu comme du
        # balisage Rich.
        _err.print("[red]" + tr("SSO error: {error}").format(error=escape(result['error']))
                   + "[/red]")
        raise typer.Exit(1)
    if not result.get("access_token"):
        _err.print("[red]" + tr("Error: no token received from the provider.") + "[/red]")
        raise typer.Exit(1)

    _store_tokens(result["access_token"], result.get("refresh_token"))
    rprint("[green]" + tr("Logged in with SSO.") + "[/green]")


@app.command(help=tr("Log out: deletes the local token."))
def logout() -> None:
    config.set_value("api_key", "")
    config.set_value("refresh_token", "")
    rprint("[green]" + tr("Logged out.") + "[/green]")


@app.command(help=tr("Show the information of the logged-in account."))
def whoami() -> None:
    token = config.get("api_key")
    if not token:
        _err.print("[yellow]" + tr("Not logged in. Use {how}.").format(how=CONNEXION) + "[/yellow]")
        raise typer.Exit(1)

    try:
        me = client.get("/v1/tenants/me")
    except client.APIError as e:
        _err.print("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1) from None

    rprint(f"[bold]{tr('Email')}[/bold]: {me['email']}")
    rprint(f"[bold]{tr('First name')}[/bold]: {me['first_name']}")
    rprint(f"[bold]{tr('Last name')}[/bold]: {me['last_name']}")
    if me.get("company_name"):
        rprint(f"[bold]{tr('Company')}[/bold]: {me['company_name']}")
    rprint(f"[bold]{tr('Status')}[/bold]: {me['status']}")
    rprint(f"[bold]{tr('Stored region')}[/bold]: {config.get_region()} "
           f"[dim]{tr('(the commands ask for --region)')}[/dim]")
