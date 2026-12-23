"""Helpers partagés `cetic lb` / `cetic appgw` (#53, alignement cetic-cloud-platform#1579).

Page d'indisponibilité personnalisée, certificat fourni par le client et cibles
« scale set » dynamiques : les deux services exposent les mêmes champs, ce
module évite d'en écrire deux variantes qui divergeraient.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cetic.i18n import tr

# Plafond appliqué par l'API (`validate_custom_error_page`) : 7 Kio en octets
# UTF-8. Vérifié ici pour échouer avant l'appel, avec un message clair.
ERROR_PAGE_MAX_BYTES = 7 * 1024

# En dessous, l'échéance du certificat client est signalée (il ne se renouvelle
# pas tout seul, contrairement à Let's Encrypt).
CERT_WARN_DAYS = 30


def read_error_page(path: Path) -> str:
    """Lit la page HTML d'indisponibilité ; ValueError si elle sera refusée."""
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise ValueError(tr("Cannot read \"{path}\": {error}.").format(
            path=path, error=e.strerror)) from e
    if len(raw) > ERROR_PAGE_MAX_BYTES:
        raise ValueError(
            tr("The page is {size} bytes long: the maximum is {max} bytes (7 KiB).").format(
                size=len(raw), max=ERROR_PAGE_MAX_BYTES)
        )
    if b"\x00" in raw:
        raise ValueError(tr("The page contains a null byte: an HTML file is expected."))
    try:
        html = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ValueError(tr("The page must be UTF-8 encoded.")) from e
    if not html.strip():
        raise ValueError(
            tr("The page is empty. To go back to the default page, use --reset-error-page.")
        )
    return html


def read_cert_pair(cert_file: Path | None, key_file: Path | None) -> dict[str, str]:
    """Certificat (+ chaîne) et clé privée PEM → corps attendu par l'API."""
    if cert_file is None or key_file is None:
        raise ValueError(tr("--cert-file and --key-file must be given together."))
    out: dict[str, str] = {}
    for field, path in (("tls_certificate_pem", cert_file),
                        ("tls_private_key_pem", key_file)):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            raise ValueError(tr("Cannot read \"{path}\": {error}.").format(path=path, error=e)) from e
        if "-----BEGIN" not in text:
            raise ValueError(tr("\"{path}\" is not a PEM file.").format(path=path))
        out[field] = text
    if "ENCRYPTED" in out["tls_private_key_pem"]:
        raise ValueError(
            tr("The private key is protected by a passphrase: provide it unencrypted "
               "(e.g. `openssl pkey -in key.pem -out key-clear.pem`).")
        )
    return out


def error_page_label(html: str | None) -> str:
    return tr("custom") if html else tr("default")


def target_label(item: dict[str, Any]) -> str:
    """Libellé de la cible d'un backend LB / membre AppGW (une seule renseignée)."""
    if item.get("container_scale_set_id"):
        return tr("container scale set {id} (dynamic)").format(id=item["container_scale_set_id"])
    if item.get("vm_scale_set_id"):
        return tr("VM scale set {id} (dynamic)").format(id=item["vm_scale_set_id"])
    if item.get("container_id"):
        return f"container {item['container_id']}"
    if item.get("vm_instance_id"):
        return f"VM {item['vm_instance_id']}"
    if item.get("target_ip"):
        label = item.get("target_label")
        return f"{item['target_ip']} ({label})" if label else str(item["target_ip"])
    return "-"


def legacy_cert_expiry_label(not_after: str | None, *, now: datetime | None = None) -> str:
    """Valeur json/yaml de `cert_expiry_label` : celle d'avant la traduction
    (cetic-cloud-platform#2540), sans tiret cadratin."""
    if not not_after:
        return "-"
    try:
        exp = datetime.fromisoformat(not_after)
    except ValueError:
        return not_after
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    days = (exp - (now or datetime.now(UTC))).days
    date = exp.date().isoformat()
    if days < 0:
        return f"[red]{date} (expiré)[/red]"  # i18n: keep
    if days < CERT_WARN_DAYS:
        return f"[yellow]{date} (⚠ {days} j)[/yellow]"  # i18n: keep
    return date


def cert_expiry_label(not_after: str | None, *, now: datetime | None = None) -> str:
    """Date d'expiration du certificat client, avec alerte sous 30 jours."""
    if not not_after:
        return "-"
    try:
        exp = datetime.fromisoformat(not_after)
    except ValueError:
        return not_after
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    days = (exp - (now or datetime.now(UTC))).days
    date = exp.date().isoformat()
    if days < 0:
        return "[red]" + tr("{date} (expired)").format(date=date) + "[/red]"
    if days < CERT_WARN_DAYS:
        return "[yellow]" + tr("{date} (⚠ {days} d)").format(date=date, days=days) + "[/yellow]"
    return date


def network_label(item: dict[str, Any]) -> str:
    vpc = item.get("vpc_name") or item.get("vpc_id")
    vnet = item.get("vnet_name")
    cidr = item.get("vnet_cidr")
    parts = [p for p in (vpc, vnet) if p]
    if not parts:
        return "-"
    label = " / ".join(parts)
    return f"{label} ({cidr})" if cidr else label


def table_view(item: dict[str, Any]) -> dict[str, Any]:
    """Vue `table` d'un LB / d'une AppGW : la page HTML n'est pas déroulée.

    En JSON/YAML, la ressource est rendue telle que l'API la renvoie (HTML
    compris) : ce dictionnaire ne sert qu'à l'affichage tabulaire.
    """
    view = {k: v for k, v in item.items() if k not in ("listeners",)}
    if "custom_error_page_html" in view:
        view["custom_error_page_html"] = error_page_label(view["custom_error_page_html"])
    return view


def validate_created_replica_count(item: dict[str, Any], requested: int) -> None:
    """Signale une ancienne API qui ignore le mode demandé, en conservant l'ID."""
    actual = item.get("replica_count", 2)
    if actual != requested:
        raise ValueError(
            tr("Resource created: {id}. The server did not apply replica_count={requested} "
               "(returned value: {actual}). Update the platform before creating the "
               "resource again; check the one already created.").format(
                id=item.get("id", tr("ID not returned")), requested=requested, actual=actual)
        )


def render_acme_providers(data: object, *, cle: str = "name", identifiants: str = "credentials",
                          titre: str | None = None) -> None:
    """Affiche le catalogue DNS-01 partagé LB / application gateway
    (`{clé: {label, fields}}`). Un seul parseur pour les deux commandes ; la
    lecture (et la gestion d'erreur propre à chaque commande) reste à
    l'appelant.

    `cle`, `identifiants` et `titre` gardent la forme de sortie de chaque
    commande : `cetic lb acme-providers -o json` rendait `key` / `fields`, et
    un script qui lit `.[].key` ne doit pas recevoir `null` après une version
    corrective."""
    from cetic.commands._render import render_list  # noqa: PLC0415

    titre = titre or tr("Available DNS-01 providers")
    rows = []
    for key, spec in (data or {}).items():  # type: ignore[union-attr]
        spec = spec or {}
        rows.append({
            cle: key,
            "label": spec.get("label") or "-",
            identifiants: ", ".join(str(f) for f in spec.get("fields") or []) or "-",
        })
    render_list(rows, title=f"{titre} ({len(rows)})",
                columns=[(cle, tr("Identifier")), ("label", tr("Label")),
                         (identifiants, tr("Required credentials"))])
