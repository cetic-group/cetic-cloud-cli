"""IAM ARN parser/builder/matcher — même grammaire que l'API.

Ce module est dupliqué côté CLI pour valider les `--resource ARN` AVANT
l'appel API (UX, fail-fast côté client). Toute modification de la
grammaire ARN doit être propagée des deux côtés.

Grammaire :
    arn:ccp:<service>:<region>:<tenant_id>:<resource_path>

"""
from __future__ import annotations

import fnmatch
import re
import uuid
from dataclasses import dataclass
from typing import Iterable

from cetic.i18n import tr


# Whitelist services : copie de `iam_catalog.SERVICES` (API). Elle n'en
# comptait que 14 et refusait des ARN valides (secrets, dns, email…) :
# à garder alignée sur l'API.
_KNOWN_SERVICES = frozenset({
    "iam", "registry", "bucket", "k8s", "vm", "container", "vpc", "lb",
    "publicip", "volume", "dbaas", "billing", "support", "org",
    "secrets", "schedules", "vpn", "bastion", "appgw", "blockchain", "wallet",
    "ccks", "regions", "tags", "sharelink", "telemetry", "auth", "compute",
    "dashboard", "topology", "email", "dns",
})

# Whitelist regions (lowercase) + vide
_KNOWN_REGIONS = frozenset({"rnn", "par", "abj", ""})

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ArnParts:
    """Décomposition d'un ARN."""

    service: str
    region: str
    tenant_id: str
    resource_path: str

    @property
    def is_wildcard_tenant(self) -> bool:
        return self.tenant_id == "*"

    @property
    def is_built_in(self) -> bool:
        return self.tenant_id == ""


def build_arn(
    service: str,
    region: str,
    tenant_id: str | uuid.UUID,
    resource_path: str,
) -> str:
    region_norm = (region or "").strip().lower()
    tenant_str = str(tenant_id) if isinstance(tenant_id, uuid.UUID) else tenant_id

    for label, val in (("service", service), ("region", region_norm),
                       ("tenant_id", tenant_str), ("resource_path", resource_path)):
        if ":" in val:
            raise ValueError(
                tr("build_arn: segment `{label}` cannot contain `:` (got: {value})").format(
                    label=label, value=repr(val))
            )

    return f"arn:ccp:{service}:{region_norm}:{tenant_str}:{resource_path}"


def parse_arn(arn: str) -> ArnParts:
    """Parse un ARN strict — lève `ValueError` si malformé."""
    if not isinstance(arn, str):
        raise ValueError(tr("parse_arn: must be a string (got type {type})").format(
            type=type(arn).__name__))
    if not arn:
        raise ValueError(tr("parse_arn: empty string"))

    parts = arn.split(":", 5)
    if len(parts) < 6:
        raise ValueError(
            tr("parse_arn: invalid format, expected 6 segments separated by `:` (got: {value})"
               ).format(value=repr(arn))
        )

    prefix, ns, service, region, tenant_id, resource_path = parts

    if prefix != "arn":
        raise ValueError(tr("parse_arn: must start with `arn:` (got prefix={value})").format(
            value=repr(prefix)))
    if ns != "ccp":
        raise ValueError(tr("parse_arn: namespace must be `ccp` (got: {value})").format(value=repr(ns)))
    if not service:
        raise ValueError(tr("parse_arn: `service` cannot be empty"))
    if not resource_path:
        raise ValueError(tr("parse_arn: `resource_path` cannot be empty"))

    if not _is_segment_valid_charset(service):
        raise ValueError(
            tr("parse_arn: `{segment}` contains invalid characters (got: {value})").format(
                segment="service", value=repr(service))
        )
    if "*" not in service and "?" not in service:
        if service not in _KNOWN_SERVICES:
            raise ValueError(
                tr("parse_arn: unknown `service`: got {value}, expected one of {allowed} "
                   "or a wildcard.").format(value=repr(service), allowed=sorted(_KNOWN_SERVICES))
            )

    if not _is_segment_valid_charset(region):
        raise ValueError(
            tr("parse_arn: `{segment}` contains invalid characters (got: {value})").format(
                segment="region", value=repr(region))
        )
    region_norm = region.lower()
    if "*" not in region_norm and "?" not in region_norm:
        if region_norm not in _KNOWN_REGIONS:
            raise ValueError(
                tr("parse_arn: unknown `region`: got {value}, expected one of {allowed} "
                   "or a wildcard.").format(
                    value=repr(region),
                    allowed=sorted((_KNOWN_REGIONS - {""}) | {tr("<empty>")}))
            )

    if not _is_segment_valid_charset(tenant_id):
        raise ValueError(
            tr("parse_arn: `{segment}` contains invalid characters (got: {value})").format(
                segment="tenant_id", value=repr(tenant_id))
        )
    if tenant_id and "*" not in tenant_id and "?" not in tenant_id:
        if not _UUID_RE.match(tenant_id):
            raise ValueError(
                tr("parse_arn: `tenant_id` must be a v4 UUID, empty, or a wildcard "
                   "(got: {value})").format(value=repr(tenant_id))
            )

    if not _is_segment_valid_charset(resource_path):
        raise ValueError(
            tr("parse_arn: `{segment}` contains invalid characters (got: {value})").format(
                segment="resource_path", value=repr(resource_path))
        )

    return ArnParts(
        service=service,
        region=region_norm,
        tenant_id=tenant_id,
        resource_path=resource_path,
    )


def _is_segment_valid_charset(segment: str) -> bool:
    if not segment:
        return True
    return all(c.isalnum() or c in "-_.*?/" for c in segment)


def match_arn(pattern: str, target: str) -> bool:
    if not isinstance(pattern, str) or not isinstance(target, str):
        return False

    if pattern == "*":
        return True

    target_parts = target.split(":", 5)
    if len(target_parts) < 6:
        return False
    if target_parts[0] != "arn" or target_parts[1] != "ccp":
        return False

    pattern_parts = pattern.split(":", 5)
    if len(pattern_parts) < 6:
        return False
    if pattern_parts[0] != "arn" or pattern_parts[1] != "ccp":
        return False

    for idx in (2, 3, 4):
        if not fnmatch.fnmatchcase(target_parts[idx], pattern_parts[idx]):
            return False

    return fnmatch.fnmatchcase(target_parts[5], pattern_parts[5])


def matches_any(patterns: Iterable[str], target: str) -> bool:
    for p in patterns:
        if match_arn(p, target):
            return True
    return False


def validate_arn_or_pattern(arn: str) -> None:
    """Validation CLI : accepte `*` (wildcard global) OU un ARN parsable.

    Lève `ValueError` avec message UX si invalide. Utilisé par les
    commandes `cetic iam simulate` (--resource) et `cetic iam roles
    create` pour valider les ARN dans le policy_document avant POST.
    """
    if arn == "*":
        return
    parse_arn(arn)
