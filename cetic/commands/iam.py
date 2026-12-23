"""cetic iam — Identity & Access Management (Roles v1, AWS-style).

Sous-commandes :
    cetic iam roles list [--built-in] [--custom]
    cetic iam roles get ID|NAME [--reveal-policy]
    cetic iam roles create --name NAME --policy-file FILE.json [--description DESC]
    cetic iam roles update ID|NAME [--policy-file FILE.json] [--description DESC]
    cetic iam roles delete ID|NAME [--yes]
    cetic iam roles attach ROLE_ID|NAME --principal-type T --principal-id ID|NAME [--expires-at ISO]
    cetic iam roles detach ASSIGNMENT_ID [--yes]
    cetic iam built-ins list
    cetic iam who-am-i [--effective-permissions]
    cetic iam simulate --action ACT --resource ARN [--principal-type T --principal-id ID]

Le `policy_document` est lu depuis un fichier JSON local (cf. `_load.py`).
Les ARN dans `resources` sont validés côté CLI via `parse_arn` AVANT POST.

"""
from __future__ import annotations

from typing import Any

import typer
from rich import print as rprint

from cetic import client
from cetic._format import _format_decision
from cetic._iam_arn import parse_arn
from cetic._load import _load_policy_file
from cetic._resolve import resolve_id, resolve_principal
from cetic.commands._render import render_list, render_one
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr


IAM_ROLES_PATH = "/v1/iam/roles"
IAM_BUILT_INS_PATH = "/v1/iam/built-in-roles"
IAM_SIMULATE_PATH = "/v1/iam/simulate"
IAM_PRINCIPALS_PATH = "/v1/iam/principals"

PRINCIPAL_TYPES = ("org_member", "api_key", "service_account", "ccks_workload")


app = typer.Typer(help=tr("IAM Roles v1: roles and permissions management"))
roles_app = typer.Typer(help=tr("IAM roles (custom + built-in)"))
builtins_app = typer.Typer(help=tr("Catalog of the CETIC built-in roles"))
app.add_typer(roles_app, name="roles")
app.add_typer(builtins_app, name="built-ins")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


SENSITIVE_FIELDS = (
    "policy_document",  # masqué par défaut sur `roles get`, sauf --reveal-policy
)


def _format_api_error(e: client.APIError) -> str:
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient rights for this operation.")
    if e.status_code == 404:
        return tr("Resource not found.")
    if e.status_code == 409:
        return tr("Conflict: {detail}").format(detail=e.detail)
    if e.status_code == 422:
        return tr("Invalid data: {detail}").format(detail=e.detail)
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return e.detail or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {detail}").format(detail=_format_api_error(e)) + "[/red]")
    return typer.Exit(1)


def _resolve_role(id_or_name: str) -> str:
    return resolve_id(IAM_ROLES_PATH, id_or_name)


def _redact_role(item: dict[str, Any]) -> dict[str, Any]:
    """Cache `policy_document` (sauf si --reveal-policy)."""
    out = dict(item)
    if out.get("policy_document"):
        # Valeur aussi rendue en JSON : non traduite.
        out["policy_document"] = "<hidden: use --reveal-policy>"
    return out


# ---------------------------------------------------------------------------
# Sub-app `roles`
# ---------------------------------------------------------------------------


@roles_app.command(name="list", help=tr(
    "List the IAM roles visible to the tenant (custom + built-ins)."))
def roles_list(
    built_in: bool = typer.Option(False, "--built-in", help=tr("Filter: built-ins only")),
    custom: bool = typer.Option(False, "--custom", help=tr("Filter: custom roles only")),
) -> None:
    if built_in and custom:
        rprint("[red]" + tr("The --built-in and --custom flags are mutually exclusive.") + "[/red]")
        raise typer.Exit(1)
    params: dict[str, Any] = {}
    if built_in:
        params["built_in"] = "true"
    elif custom:
        params["built_in"] = "false"
    try:
        items = client.get(IAM_ROLES_PATH, params=params or None)
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": r["id"],
            "name": r["name"],
            "kind": "built-in" if r.get("is_built_in") else "custom",
            "statements": str(len((r.get("policy_document") or {}).get("statements") or [])),
            "description": (r.get("description") or "-"),
        }
        for r in items
    ]
    render_list(
        rows,
        title=tr("IAM roles ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("kind", tr("Type")),
            ("statements", "Stmts"),
            ("description", "Description"),
        ],
    )


@roles_app.command(help=tr("Details of an IAM role. Policy hidden by default."))
def get(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    reveal_policy: bool = typer.Option(
        False, "--reveal-policy",
        help=tr("Show the full `policy_document` (hidden by default)"),
    ),
) -> None:
    rid = _resolve_role(id_or_name)
    try:
        role = client.get(f"{IAM_ROLES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    payload = role if reveal_policy else _redact_role(role)
    render_one(payload, title=tr("Role {name}").format(name=role.get("name", rid)))


@roles_app.command(help=tr(
    "Create a custom IAM role from a JSON policy file. The ARNs in `resources` "
    "are validated by the CLI (strict parsing) BEFORE the API call."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    policy_file: str = typer.Option(
        ..., "--policy-file",
        help=tr("JSON file holding the policy_document"),
    ),
    description: str | None = typer.Option(None, "--description", "-d"),
) -> None:
    doc = _load_policy_file(policy_file)
    body: dict[str, Any] = {"name": name, "policy_document": doc}
    if description is not None:
        body["description"] = description
    try:
        role = client.post(IAM_ROLES_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Role created: [bold]{name}[/bold] ({id})").format(
        name=role["name"], id=role["id"]))


@roles_app.command(help=tr("Change a custom role. Refused on the built-ins (403)."))
def update(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    policy_file: str | None = typer.Option(
        None, "--policy-file",
        help=tr("New JSON policy_document (replaces)"),
    ),
    description: str | None = typer.Option(None, "--description", "-d"),
) -> None:
    if policy_file is None and description is None:
        rprint("[red]" + tr(
            "No change requested. Pass `--policy-file` and/or `--description`."
        ) + "[/red]")
        raise typer.Exit(1)
    body: dict[str, Any] = {}
    if policy_file is not None:
        body["policy_document"] = _load_policy_file(policy_file)
    if description is not None:
        body["description"] = description
    rid = _resolve_role(id_or_name)
    try:
        role = client.patch(f"{IAM_ROLES_PATH}/{rid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Role updated: [bold]{name}[/bold]").format(
        name=role.get("name", rid)))


@roles_app.command(help=tr("Delete a custom role. Refused if assignments exist (409)."))
def delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    rid = _resolve_role(id_or_name)
    if not yes and not typer.confirm(tr("Delete role {name}?").format(name=id_or_name)):
        raise typer.Abort()
    try:
        client.delete(f"{IAM_ROLES_PATH}/{rid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Role deleted."))


# ---------------------------------------------------------------------------
# Roles attach / detach (assignments)
# ---------------------------------------------------------------------------


def _validate_principal_type(value: str) -> str:
    if value not in PRINCIPAL_TYPES:
        rprint("[red]" + tr("--principal-type must be one of {allowed} (got {value}).").format(
            allowed=list(PRINCIPAL_TYPES), value=repr(value)) + "[/red]")
        raise typer.Exit(1)
    return value


@roles_app.command(help=tr(
    "Attach a role to a principal (member / api_key / service_account / ccks_workload)."))
def attach(
    role_id_or_name: str = typer.Argument(..., metavar="ROLE_ID|NAME"),
    principal_type: str = typer.Option(
        ..., "--principal-type",
        help=tr("Principal type: {types}").format(types=" | ".join(PRINCIPAL_TYPES)),
    ),
    principal_id: str = typer.Option(
        ..., "--principal-id",
        help=tr("UUID or name/email of the principal (resolved via /v1/api-keys, /v1/members, etc.)"),
    ),
    expires_at: str | None = typer.Option(
        None, "--expires-at",
        help=tr("ISO 8601 expiration date (e.g. 2027-05-10T00:00:00Z)"),
    ),
) -> None:
    ptype = _validate_principal_type(principal_type)
    pid = resolve_principal(ptype, principal_id)
    role_id = _resolve_role(role_id_or_name)

    body: dict[str, Any] = {"principal_type": ptype, "principal_id": pid}
    if expires_at:
        body["expires_at"] = expires_at
    try:
        a = client.post(f"{IAM_ROLES_PATH}/{role_id}/assignments", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr(
        "Role attached: assignment [bold]{id}[/bold] ({type} → {principal})"
    ).format(id=a["id"], type=ptype, principal=pid[:8]))


# L'API expose `DELETE /v1/iam/roles/{role_id}/assignments/{id}` : la CLI
# cherche d'abord le rôle qui porte l'assignment parmi les rôles du tenant.
@roles_app.command(help=tr("Detach a role from a principal (by assignment ID)."))
def detach(
    assignment_id: str = typer.Argument(..., help=tr("UUID of the assignment to delete")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Detach assignment {id}?").format(id=assignment_id)):
        raise typer.Abort()
    # Trouver le role_id qui contient cet assignment.
    try:
        roles = client.get(IAM_ROLES_PATH)
    except client.APIError as e:
        raise _bail(e) from e
    role_id_found: str | None = None
    for r in roles:
        try:
            assignments = client.get(f"{IAM_ROLES_PATH}/{r['id']}/assignments")
        except client.APIError:
            continue
        if any(a["id"] == assignment_id for a in assignments):
            role_id_found = r["id"]
            break
    if role_id_found is None:
        rprint("[red]" + tr("Assignment {id} not found among the roles of the tenant.").format(
            id=assignment_id) + "[/red]")
        raise typer.Exit(1)
    try:
        client.delete(f"{IAM_ROLES_PATH}/{role_id_found}/assignments/{assignment_id}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Assignment deleted."))


# ---------------------------------------------------------------------------
# Sub-app `built-ins`
# ---------------------------------------------------------------------------


@builtins_app.command(name="list", help=tr(
    "List the 10 CETIC built-in roles (AdminAll, RegistryAdmin, ...)."))
def builtins_list() -> None:
    try:
        items = client.get(IAM_BUILT_INS_PATH)
    except client.APIError as e:
        raise _bail(e) from e
    rows = [
        {
            "id": r["id"],
            "name": r["name"],
            "statements": str(len((r.get("policy_document") or {}).get("statements") or [])),
            "description": (r.get("description") or "-"),
        }
        for r in items
    ]
    render_list(
        rows,
        title=tr("Built-in roles ({count})").format(count=len(rows)),
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("statements", "Stmts"),
            ("description", "Description"),
        ],
    )


# ---------------------------------------------------------------------------
# who-am-i + simulate
# ---------------------------------------------------------------------------


@app.command(name="who-am-i", help=tr(
    "Show the current identity of the caller (from /v1/tenants/me). With "
    "`--effective-permissions`, list the statements (effect / actions / resources) "
    "resolved by the server-side evaluator."))
def who_am_i(
    effective_permissions: bool = typer.Option(
        False, "--effective-permissions",
        help=tr("Also show the effective statements resolved by the server"),
    ),
) -> None:
    try:
        me = client.get("/v1/tenants/me")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[bold]Email[/bold]   : " + str(me.get("email", "-")))
    rprint("[bold]Tenant[/bold]  : " + str(me.get("id", "-")))
    rprint("[bold]" + tr("Status") + "[/bold]  : " + str(me.get("status", "-")))
    if me.get("company_name"):
        rprint("[bold]" + tr("Company") + "[/bold] : " + str(me["company_name"]))

    if not effective_permissions:
        return

    # Pour un humain JWT, le principal est `org_member`. On essaie de déterminer
    # le principal_id via la liste des members du tenant courant en cherchant
    # par email. Pour une API key, on n'a pas d'endpoint /self direct ; on
    # affiche un message UX.
    email = me.get("email")
    if not email:
        rprint("[yellow]" + tr("Cannot resolve the current principal (email missing).")
               + "[/yellow]")
        return
    try:
        members = client.get("/v1/members")
    except client.APIError as e:
        raise _bail(e) from e
    me_member = next((m for m in members if m.get("email") == email), None)
    if me_member is None:
        rprint("[yellow]" + tr(
            "No IAM assignment resolved: the current identity is not an invited "
            "member (owner short-circuit, or auth via API key/SA)."
        ) + "[/yellow]")
        return
    pid = me_member["id"]
    try:
        perms = client.get(
            f"{IAM_PRINCIPALS_PATH}/org_member/{pid}/effective-permissions"
        )
    except client.APIError as e:
        raise _bail(e) from e
    if not perms:
        rprint("[dim]" + tr("No effective permission (no role assigned).") + "[/dim]")
        return
    rows = [
        {
            "role": p.get("role_name", "-"),
            "effect": p.get("effect", "-"),
            "actions": ",".join(p.get("actions", [])),
            "resources": ",".join(p.get("resources", [])),
            "sid": p.get("statement_sid") or "-",
        }
        for p in perms
    ]
    render_list(
        rows,
        title=tr("Effective permissions ({count})").format(count=len(rows)),
        columns=[
            ("role", tr("Role")),
            ("effect", "Effect"),
            ("actions", "Actions"),
            ("resources", "Resources"),
            ("sid", "SID"),
        ],
    )


@app.command(help=tr(
    "Simulate an IAM decision for (principal, action, resource). The ARN is validated "
    "by the CLI (strict parsing) before the POST. The output color reflects the "
    "decision: green=Allow, red=ExplicitDeny, grey=ImplicitDeny."))
def simulate(
    action: str = typer.Option(..., "--action",
                                help=tr("Action to test, e.g. registry:Pull, bucket:GetObject")),
    resource: str = typer.Option(..., "--resource",
                                  help=tr("Target ARN (e.g. arn:ccp:bucket:rnn:UUID:bucket/foo)")),
    principal_type: str | None = typer.Option(
        None, "--principal-type",
        help=tr("Simulated principal type: {types} (default: current org_member)").format(
            types=" | ".join(PRINCIPAL_TYPES)),
    ),
    principal_id: str | None = typer.Option(
        None, "--principal-id",
        help=tr("UUID/name/email of the simulated principal (default: caller)"),
    ),
) -> None:
    # Validation ARN côté CLI (sauf wildcard global).
    if resource != "*":
        try:
            parse_arn(resource)
        except ValueError as e:
            rprint("[red]" + tr("Invalid ARN: {error}").format(error=e) + "[/red]")
            raise typer.Exit(1) from e

    # Résoudre le principal — fallback sur le caller si non fourni.
    try:
        me = client.get("/v1/tenants/me")
    except client.APIError as e:
        raise _bail(e) from e

    tenant_id = me["id"]
    org_id = me.get("active_org_id") or me.get("default_org_id") or me.get("org_id")

    if principal_type is None and principal_id is None:
        # Caller fallback : on prend org_member du caller via /v1/members (on cherche son email).
        email = me.get("email")
        members = []
        if email:
            try:
                members = client.get("/v1/members")
            except client.APIError:
                members = []
        me_member = next((m for m in members if m.get("email") == email), None)
        if me_member is None:
            rprint("[yellow]" + tr(
                "Cannot infer the current principal: pass --principal-type and "
                "--principal-id."
            ) + "[/yellow]")
            raise typer.Exit(1)
        ptype = "org_member"
        pid = me_member["id"]
    else:
        if principal_type is None or principal_id is None:
            rprint("[red]" + tr("Pass both --principal-type and --principal-id.") + "[/red]")
            raise typer.Exit(1)
        ptype = _validate_principal_type(principal_type)
        pid = resolve_principal(ptype, principal_id)

    body: dict[str, Any] = {
        "principal": {
            "type": ptype,
            "id": pid,
            "tenant_id": tenant_id,
        },
        "action": action,
        "resource_arn": resource,
    }
    if org_id:
        body["principal"]["org_id"] = org_id
    try:
        resp = client.post(IAM_SIMULATE_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    decision = resp.get("decision") or {}
    rprint(_format_decision(decision))
    matched = resp.get("matched_statements") or []
    if matched:
        rprint("\n[bold]" + tr("Evaluated statements") + "[/bold]:")
        rows = [
            {
                "role": m.get("role_name", "-"),
                "effect": m.get("effect", "-"),
                "actions": ",".join(m.get("actions", [])),
                "resources": ",".join(m.get("resources", [])),
                "sid": m.get("statement_sid") or "-",
            }
            for m in matched
        ]
        render_list(
            rows,
            title=tr("Effective permissions"),
            columns=[
                ("role", tr("Role")),
                ("effect", "Effect"),
                ("actions", "Actions"),
                ("resources", "Resources"),
                ("sid", "SID"),
            ],
        )
