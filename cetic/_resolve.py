"""Helper `resolve_id(resource, id_or_name)` réutilisable.

La spec CLI CCR demande que toutes les commandes acceptent indifféremment un
UUID OU un `name` comme premier argument. Cette fonction tente d'abord un GET
direct (UUID), puis fallback sur une recherche par nom.

Extension IAM v1 : `resolve_principal(type, id_or_name)` résout un principal
(api_key par préfixe, service_account par nom, org_member par email, ccks_workload
par UUID uniquement) en UUID.
"""

from __future__ import annotations

import re

import typer
from rich import print as rprint

from cetic import client
from cetic.i18n import tr

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def looks_like_uuid(value: str) -> bool:
    return bool(_UUID_RE.match(value))


def resolve_id(collection_path: str, id_or_name: str) -> str:
    """Renvoie l'UUID de la ressource désignée par `id_or_name`.

    - `collection_path` : chemin de listing, ex `/v1/registries`
    - Si la valeur ressemble à un UUID, on la retourne telle quelle.
    - Sinon on liste la collection et on cherche par `name`.
    Erreur typer.Exit(1) si aucune ou plusieurs correspondances.
    """
    if looks_like_uuid(id_or_name):
        return id_or_name
    try:
        items = client.get(collection_path)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1) from e
    matches = [it for it in items if it.get("name") == id_or_name]
    if not matches:
        rprint("[red]" + tr("No resource named '{name}' found.").format(name=id_or_name) + "[/red]")
        raise typer.Exit(1)
    if len(matches) > 1:
        rprint("[red]" + tr("Several resources named '{name}' ({count}). Use the UUID.").format(
            name=id_or_name, count=len(matches)) + "[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]


# Endpoint collection par type de principal (IAM v1).
_PRINCIPAL_COLLECTIONS: dict[str, tuple[str, str]] = {
    # type → (collection_path, lookup_field_for_non_uuid)
    "api_key": ("/v1/api-keys", "name"),
    "service_account": ("/v1/service-accounts", "name"),
    "org_member": ("/v1/members", "email"),
    # ccks_workload : aucun listing exposé (UUID cluster_id uniquement).
    "ccks_workload": ("", ""),
}


def resolve_principal(principal_type: str, id_or_name: str) -> str:
    """Résout un principal_id en UUID selon son type.

    - `api_key` : UUID OU nom (champ `name`).
    - `service_account` : UUID OU nom.
    - `org_member` : UUID OU email.
    - `ccks_workload` : UUID uniquement (pas de listing).

    Lève `typer.Exit(1)` avec message UX si introuvable / ambigu.
    """
    if principal_type not in _PRINCIPAL_COLLECTIONS:
        rprint("[red]" + tr("Unknown principal type: {type}. Expected one of {values}.").format(
            type=repr(principal_type), values=sorted(_PRINCIPAL_COLLECTIONS)) + "[/red]")
        raise typer.Exit(1)
    if looks_like_uuid(id_or_name):
        return id_or_name
    coll_path, field = _PRINCIPAL_COLLECTIONS[principal_type]
    if not coll_path:
        rprint("[red]" + tr("For `{type}`, only a UUID is accepted "
                            "(principals of this type cannot be listed).").format(
            type=principal_type) + "[/red]")
        raise typer.Exit(1)
    try:
        items = client.get(coll_path)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1) from e
    matches = [it for it in items if it.get(field) == id_or_name]
    if not matches:
        rprint("[red]" + tr("No `{type}` principal with {field}={value}.").format(
            type=principal_type, field=field, value=repr(id_or_name)) + "[/red]")
        raise typer.Exit(1)
    if len(matches) > 1:
        rprint("[red]" + tr("Several `{type}` principals with {field}={value} ({count}). "
                            "Use the UUID.").format(
            type=principal_type, field=field, value=repr(id_or_name), count=len(matches))
            + "[/red]")
        raise typer.Exit(1)
    return matches[0]["id"]
