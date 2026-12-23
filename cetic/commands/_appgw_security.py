"""Transport des politiques d'accès AppGW (#1828), sans interpolation de code."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, NoReturn

import typer
from rich import print as rprint

from cetic import client
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr

LIMIT = 65536
FIELDS = frozenset({"l4_policy", "l7_policy", "client_ip_policy"})


def _fail(message: str) -> NoReturn:
    rprint("[red]" + tr("Error: {message}").format(message=message) + "[/red]")
    raise typer.Exit(1)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def read_policy(path: Path) -> dict[str, Any]:
    """Lecture bornée, JSON strict ; aucun contenu de fichier dans les erreurs."""
    try:
        with path.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("oversized")
        def constant(_value):
            raise ValueError("non-finite number")
        def finite_float(raw_value):
            value = float(raw_value)
            if not math.isfinite(value):
                raise ValueError("non-finite number")
            return value
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_constant=constant, parse_float=finite_float)
        if not isinstance(value, dict):
            raise TypeError("object required")
        # json.loads accepts isolated UTF-16 surrogate escapes. HTTPX encodes
        # JSON as UTF-8, which would otherwise raise an uncontrolled exception
        # later, with the policy body available in traceback locals.
        json.dumps(value, ensure_ascii=False).encode("utf-8")
        return value
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        _fail(tr("Unreadable policy: a strict UTF-8 JSON object of at most 64 KiB is required, "
                 "without duplicate keys."))


def policy_payload(**options) -> dict[str, dict]:
    """Un champ omis n'est jamais transformé en remise à zéro."""
    result = {}
    for field, (file, clear) in options.items():
        if file is not None and clear:
            _fail(tr("The policy file and its explicit removal cannot be combined."))
        if file is not None:
            result[field] = read_policy(file)
        elif clear:
            result[field] = {}
    return result


def prepare_policy_write(body: dict, gateway_id: str | None = None, *, updating: bool = False) -> None:
    if not FIELDS.intersection(body):
        return
    capability = client.get("/v1/platform/capabilities")
    versions = capability.get("appgw_security_policy_versions", []) if isinstance(capability, dict) else []
    if not isinstance(versions, list) or not any(type(version) is int and version == 1 for version in versions):
        _fail(tr("This installation does not support version 1 of the access policies."))
    if capability.get("appgw_security_policies_enabled") is False and any(body[field] for field in FIELDS.intersection(body)):
        _fail(tr("New policies are disabled on this installation; removing them is still "
                 "available."))
    if updating:
        gateway = client.get(f"/v1/app-gateways/{gateway_id}")
        revision = gateway.get("access_policy_generation") if isinstance(gateway, dict) else None
        if type(revision) is not int or revision < 0:
            _fail(tr("The security revision is not available; no change was sent."))
        body["security_revision"] = revision


def _normalized_policy(value: Any, field: str = "") -> Any:
    """Compare the full replacement with server defaults/canonical values removed."""
    import ipaddress
    from urllib.parse import quote_from_bytes, unquote_to_bytes

    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key == "name" and isinstance(item, str):
                item = item.lower()
            if key == "value" and value.get("op") in {"exact", "segment_prefix"} and isinstance(item, str):
                item = quote_from_bytes(unquote_to_bytes(item), safe="/-._~")
            item = _normalized_policy(item, key)
            if item is None or item is False or item == [] or item == {}:
                continue
            if key == "mode" and item == "peer":
                continue
            result[key] = item
        return result
    if isinstance(value, list):
        result = []
        for item in value:
            if field in {"allow_cidrs", "deny_cidrs", "source_cidrs", "trusted_proxy_cidrs"}:
                item = str(ipaddress.ip_network(item, strict=False))
            item = _normalized_policy(item)
            if item not in result:
                result.append(item)
        return result
    return value


def verify_policy_response(body: dict, response: object) -> None:
    """Détecte notamment une API ancienne qui ignore silencieusement le champ."""
    fields = FIELDS.intersection(body)
    if not fields:
        return
    if (not isinstance(response, dict) or type(response.get("security_revision")) is not int
            or any(not isinstance(response.get(field), dict) for field in fields)):
        _fail(tr("The response does not confirm the stored policies. Read the gateway again "
                 "before retrying."))
    for field in fields:
        try:
            requested = json.dumps(_normalized_policy(body[field]), sort_keys=True)
            received = json.dumps(_normalized_policy(response[field]), sort_keys=True)
        except (TypeError, ValueError):
            _fail(tr("The response contains an invalid policy; read the gateway again."))
        if requested != received:
            _fail(tr("The response does not confirm the requested policy. Read the gateway "
                     "again before retrying."))
    rprint(tr("Policy stored; its enforcement is tracked in the security state of the gateway."))


def policy_bail(error: client.APIError) -> typer.Exit:
    """Policy failures never echo server details that may contain header values."""
    messages = {
        401: NON_AUTHENTIFIE,
        403: tr("Access denied: insufficient permissions for this operation."),
        404: tr("Resource not found."),
        409: tr("The security configuration changed or is not available. Read the gateway "
                 "again and check your changes before retrying manually."),
        422: tr("Policy rejected: check its criteria, its limits and its compatibility with "
                 "the certificates and the cache."),
    }
    message = messages.get(error.status_code, tr(
        "The policy request failed. Read the gateway again before retrying."))
    rprint("[red]" + tr("Error: {message}").format(message=message) + "[/red]")
    return typer.Exit(1)
