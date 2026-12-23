"""cetic secret — Secret Manager CETIC Cloud.

Coffre-fort centralisé pour vos données sensibles (mots de passe, clés API,
certificats, fichiers de configuration). Chiffrement AES-256-GCM au repos.

Un secret est un container agnostic de paires clé/valeur. Il peut être
consommé par n'importe quel outil : CLI, Terraform, application, CRD
CCPSecret côté Kubernetes (qui décide alors du type K8s natif à
synchroniser : Opaque, TLS, dockerconfigjson, basic-auth, ssh-auth).

Sous-commandes :
    cetic secret list
    cetic secret get ID|NAME
    cetic secret create NAME --data key=value --data "cert=@/path/to/file"
    cetic secret update ID|NAME --description "..." --tag env:prod
    cetic secret rotate ID|NAME --data key=value
    cetic secret value ID|NAME [--key KEY] [--yes]
    cetic secret delete ID|NAME [--yes]

Support du préfixe `@` côté `--data` : la valeur est lue depuis le fichier
(UTF-8 si possible, sinon base64). Exemple :
    cetic secret create my-cert \\
        --data "tls.crt=@/etc/ssl/fullchain.pem" \\
        --data "tls.key=@/etc/ssl/privkey.pem"

Cf. spec figée SPEC_SM.md section 13 (CLI).
"""
from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any

import typer
from rich import print as rprint

from cetic import client
from cetic._resolve import resolve_id
from cetic.commands._render import render_list, render_one
from cetic._auth_hint import NON_AUTHENTIFIE
from cetic.i18n import tr


SECRET_PATH = "/v1/secrets"

# Validation alignée backend / console
MAX_ENTRIES = 100
MAX_PAYLOAD_BYTES = 1024 * 1024  # 1 MiB
KEY_REGEX = re.compile(r"^[a-zA-Z0-9._-]+$")
KEY_MAX_LEN = 253


app = typer.Typer(help=tr("CETIC Cloud secrets management (Secret Manager)"))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_api_error(e: client.APIError) -> str:
    if e.status_code == 401:
        return NON_AUTHENTIFIE
    if e.status_code == 403:
        return tr("Access denied: insufficient permissions (action secrets:*).")
    if e.status_code == 404:
        return tr("Secret not found.")
    if e.status_code == 409:
        return tr("Conflict: {detail}").format(detail=e.detail)
    if e.status_code == 422:
        return tr("Invalid data: {detail}").format(detail=e.detail)
    if e.status_code == 429:
        return tr("Too many requests: rate limit exceeded. Try again in a few seconds.")
    if e.status_code >= 500:
        return tr("Server error ({status}). Try again later.").format(status=e.status_code)
    return e.detail or tr("HTTP error {status}").format(status=e.status_code)


def _bail(e: client.APIError) -> typer.Exit:
    rprint("[red]" + tr("Error: {message}").format(message=_format_api_error(e)) + "[/red]")
    return typer.Exit(1)


def _resolve_secret(id_or_name: str) -> str:
    return resolve_id(SECRET_PATH, id_or_name)


def _read_file_value(path: str) -> str:
    """Lit un fichier et renvoie son contenu en UTF-8 si possible, sinon base64.

    Lève BadParameter si le fichier est introuvable ou illisible.
    """
    p = Path(path).expanduser()
    if not p.exists() or not p.is_file():
        raise typer.BadParameter(tr("File not found: {path}.").format(path=repr(path)))
    try:
        raw = p.read_bytes()
    except OSError as exc:
        raise typer.BadParameter(tr("Cannot read {path}: {reason}.").format(
            path=repr(path), reason=exc)) from exc
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return base64.b64encode(raw).decode("ascii")


_TAG_RE = re.compile(r"^[a-z0-9._:/-]{1,50}$")


def _tags(tag: list[str], label: list[str]) -> list[str]:
    """Tags du secret : l'API attend `tags: list[str]` (minuscules, chiffres,
    `. _ : / -`, 50 caractères au plus). `--label key=value`, l'ancienne
    option, était ignoré par l'API ; il reste accepté et devient le tag
    `key:value`.

    Compatibilité : un label qui ne donne pas un tag valide
    (`owner=Jean Dupont`, `url=https://x?y`) est ignoré avec un avertissement,
    comme l'API l'ignorait, au lieu de faire échouer la commande en 422 ; et
    `--label` sans `=` reste refusé, comme avant."""
    convertis: list[str] = []
    for item in label:
        if "=" not in item:
            raise typer.BadParameter(
                tr("--label '{item}': expected format 'key=value'.").format(item=item))
        candidat = item.replace("=", ":", 1).strip().lower()
        if _TAG_RE.fullmatch(candidat):
            convertis.append(candidat)
        else:
            rprint("[yellow]⚠ " + tr(
                "--label '{item}' ignored: a tag only accepts lowercase letters, "
                "digits and `. _ : / -` (50 characters at most). Use --tag.").format(item=item)
                + "[/yellow]")
    return [*tag, *convertis]


def _parse_kv(items: list[str], *, allow_file_ref: bool = False) -> dict[str, str]:
    """Parse une liste de tokens `key=value`.

    Si `allow_file_ref=True`, les valeurs préfixées par `@` sont lues depuis
    le fichier correspondant (UTF-8 ou base64 selon le contenu).

    Lève BadParameter sur format invalide.
    """
    result: dict[str, str] = {}
    for raw in items:
        if "=" not in raw:
            raise typer.BadParameter(
                tr("Invalid format '{raw}': expected 'key=value'.").format(raw=raw)
            )
        key, _, value = raw.partition("=")
        key = key.strip()
        if not key:
            raise typer.BadParameter(tr(
                "Empty key in '{raw}': expected 'key=value' with a non-empty key."
            ).format(raw=raw))
        if allow_file_ref and value.startswith("@"):
            file_path = value[1:]
            value = _read_file_value(file_path)
        result[key] = value
    return result


def _validate_data_dict(data: dict[str, str]) -> None:
    """Validation client : limites et regex sur les clés."""
    if not data:
        raise typer.BadParameter(tr("At least one --data 'key=value' pair is required."))
    if len(data) > MAX_ENTRIES:
        raise typer.BadParameter(tr(
            "Limit reached: {max} entries at most per secret (got {count})."
        ).format(max=MAX_ENTRIES, count=len(data)))
    for key in data:
        if not KEY_REGEX.match(key) or len(key) > KEY_MAX_LEN:
            raise typer.BadParameter(tr(
                "Invalid key: {key}. Letters, digits, dots, hyphens "
                "and underscores only ({max} characters at most)."
            ).format(key=repr(key), max=KEY_MAX_LEN))
    total = sum(
        len(k.encode("utf-8")) + len(v.encode("utf-8"))
        for k, v in data.items()
    )
    if total > MAX_PAYLOAD_BYTES:
        raise typer.BadParameter(tr(
            "Total size exceeded: {total} bytes, maximum {max} bytes (1 MiB)."
        ).format(total=total, max=MAX_PAYLOAD_BYTES))


# ---------------------------------------------------------------------------
# Commandes
# ---------------------------------------------------------------------------


@app.command(name="list", help=tr(
    "List the secrets of the current organization (without the values).\n\n"
    "When a PREFIX is given, only the secrets whose name starts with "
    "`<prefix>/` (or is exactly `<prefix>`) are kept. The direct "
    "subfolders are summarized first (Vault KV style).\n\n"
    "Examples:\n\n"
    "    cetic secret list                  # all the secrets\n\n"
    "    cetic secret list prod             # everything under prod/\n\n"
    "    cetic secret list prod/db          # everything under prod/db/"
))
def list_secrets(
    prefix: str | None = typer.Argument(
        None,
        metavar="[PREFIX]",
        help=tr("Client-side filter by path-based prefix (e.g. 'prod/db'). "
                "Also shows a summary of the subfolders first."),
    ),
) -> None:
    try:
        items = client.get(SECRET_PATH)
    except client.APIError as e:
        raise _bail(e) from e

    if prefix is not None:
        prefix = prefix.strip().strip("/")

    if prefix:
        prefix_segs = prefix.split("/")
        filtered: list[dict[str, Any]] = []
        folder_counts: dict[str, int] = {}
        for s in items:
            name = s.get("name", "")
            segs = name.split("/")
            # Doit matcher le préfixe (tous les segments du prefix doivent matcher)
            if len(segs) < len(prefix_segs):
                continue
            if any(segs[i] != prefix_segs[i] for i in range(len(prefix_segs))):
                continue
            # Feuille directe (segment unique après le prefix) → liste plate
            if len(segs) == len(prefix_segs) + 1:
                filtered.append(s)
            elif len(segs) > len(prefix_segs) + 1:
                # Sous-dossier → on compte
                folder = "/".join(segs[: len(prefix_segs) + 1])
                folder_counts[folder] = folder_counts.get(folder, 0) + 1
            elif len(segs) == len(prefix_segs):
                # Le secret a EXACTEMENT le même nom que le prefix → on l'affiche
                filtered.append(s)
        items = filtered

        if folder_counts:
            rprint(tr("[dim]Subfolders of [/dim][bold]{prefix}/[/bold] [dim]({count})[/dim]").format(
                prefix=prefix, count=len(folder_counts)))
            for folder in sorted(folder_counts):
                count = folder_counts[folder]
                label = "secret" if count == 1 else "secrets"
                rprint(f"  📁 [cyan]{folder}/[/cyan] [dim]({count} {label})[/dim]")
            rprint("")

    rows = [
        {
            "id": s["id"],
            "name": s["name"],
            "version": str(s.get("version", 1)),
            "rotated": (s.get("last_rotated_at") or "-")[:10],
            "created": (s.get("created_at") or "-")[:10],
            "labels": ", ".join(s.get("tags") or [])
                       or "-",
        }
        for s in items
    ]
    title = (
        tr("Secrets under {prefix}/ ({count})").format(prefix=prefix, count=len(rows))
        if prefix
        else tr("Secrets ({count})").format(count=len(rows))
    )
    render_list(
        rows,
        title=title,
        columns=[
            ("id", "ID"),
            ("name", tr("Name")),
            ("version", tr("Version")),
            ("rotated", tr("Rotation")),
            ("created", tr("Created")),
            ("labels", tr("Tags")),
        ],
    )


@app.command(help=tr("Details of a secret (metadata, without the value)."))
def get(id_or_name: str = typer.Argument(..., metavar="ID|NAME")) -> None:
    sid = _resolve_secret(id_or_name)
    try:
        secret = client.get(f"{SECRET_PATH}/{sid}")
    except client.APIError as e:
        raise _bail(e) from e
    # Filtre tout champ legacy k8s_type éventuellement renvoyé par d'anciennes
    # versions backend — le secret CCP n'a plus de type côté producteur.
    secret.pop("k8s_type", None)
    render_one(secret, title=f"Secret {secret.get('name', sid)}")


@app.command(help=tr(
    "Create a new secret (vault of key/value pairs).\n\n"
    "The values are passed in clear text with `--data`. They are encrypted "
    "at rest by the API (AES-256-GCM). To load a value from a file, prefix "
    "it with `@`.\n\n"
    "Examples:\n\n"
    "    cetic secret create db-prod --data password=p@ssw0rd --data username=admin "
    "--description \"Prod database\" --tag env:prod\n\n"
    "    cetic secret create my-cert --data \"tls.crt=@/etc/ssl/fullchain.pem\" "
    "--data \"tls.key=@/etc/ssl/privkey.pem\" --tag app:web"
))
def create(
    name: str = typer.Argument(
        ...,
        help=tr("Secret name. Supports Vault KV style path-based names "
                "(e.g. 'prod/db/credentials'). Each segment must be DNS-friendly "
                "(1-63 chars, lowercase letters, digits, hyphens)."),
    ),
    data: list[str] = typer.Option(
        ..., "--data", "-d",
        help=tr("'key=value' pair (repeatable, at least one). Prefix the value "
                "with '@' to read it from a file "
                "(e.g. --data 'cert=@/path/to/cert.pem')."),
    ),
    description: str | None = typer.Option(
        None, "--description", help=tr("Short description")),
    tag: list[str] = typer.Option(
        [], "--tag", "-t",
        help=tr("Tag (repeatable, optional), e.g. 'env:prod'."),
    ),
    label: list[str] = typer.Option(
        [], "--label", "-l", hidden=True,
        help=tr("Former 'key=value' form, converted to the tag 'key:value'."),
    ),
) -> None:
    data_dict = _parse_kv(data, allow_file_ref=True)
    _validate_data_dict(data_dict)
    body: dict[str, Any] = {
        "name": name,
        "data": data_dict,
        "tags": _tags(tag, label),
    }
    if description is not None:
        body["description"] = description

    try:
        secret = client.post(SECRET_PATH, json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr(
        "Secret created: [bold]{name}[/bold] ([dim]{id}[/dim], v{version})").format(
            name=secret["name"], id=secret["id"], version=secret.get("version", 1)))


@app.command(help=tr(
    "Update the metadata of a secret (description, tags).\n\n"
    "To rotate the value, use `cetic secret rotate`."))
def update(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    description: str | None = typer.Option(
        None, "--description", help=tr("New description")),
    tag: list[str] = typer.Option(
        [], "--tag", "-t",
        help=tr("Replace the tags (repeatable). Without this argument, tags are unchanged."),
    ),
    label: list[str] = typer.Option(
        [], "--label", "-l", hidden=True,
        help=tr("Former 'key=value' form, converted to the tag 'key:value'."),
    ),
) -> None:
    sid = _resolve_secret(id_or_name)
    body: dict[str, Any] = {}
    if description is not None:
        body["description"] = description if description else None
    # Seulement si au moins un tag reste : l'API remplace la liste, et un
    # `--label` entièrement ignoré enverrait `tags: []`, ce qui effacerait les
    # tags existants alors que le message dit « ignoré ».
    tags = _tags(tag, label)
    if tags:
        body["tags"] = tags
    if not body:
        rprint("[yellow]" + tr("Nothing to change (pass --description or --tag).") + "[/yellow]")
        raise typer.Exit(0)
    try:
        secret = client.patch(f"{SECRET_PATH}/{sid}", json=body)
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Secret [bold]{name}[/bold] updated.").format(
        name=secret.get("name", sid)))


@app.command(help=tr(
    "Rotate the value of a secret (version bump, the former value is lost).\n\n"
    "The operation is recorded in the IAM audit log."))
def rotate(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    data: list[str] = typer.Option(
        ..., "--data", "-d",
        help=tr("New value as 'key=value' pairs (repeatable). "
                "The '@' prefix loads the value from a file."),
    ),
) -> None:
    sid = _resolve_secret(id_or_name)
    data_dict = _parse_kv(data, allow_file_ref=True)
    _validate_data_dict(data_dict)
    try:
        secret = client.post(f"{SECRET_PATH}/{sid}/rotate", json={"data": data_dict})
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Secret [bold]{name}[/bold] rotated (version v{version}).").format(
        name=secret.get("name", sid), version=secret.get("version", "?")))


@app.command(help=tr(
    "Reveal the value of a secret in clear text.\n\n"
    "⚠ This command shows the secret in clear text. The operation is recorded "
    "in the IAM audit log on the server.\n\n"
    "Without `--key`, all the keys are shown (the format follows CCP_OUTPUT). "
    "With `--key FOO`, only the value of FOO is printed on stdout, handy "
    "for scripts:\n\n"
    "    export DB_PASSWORD=$(cetic secret value db-prod --key password --yes)"))
def value(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    key: str | None = typer.Option(
        None, "--key", "-k",
        help=tr("Show only the value of this key (useful for scripts)."),
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    sid = _resolve_secret(id_or_name)
    if not yes:
        rprint("[yellow]⚠ " + tr("This command shows the secret in clear text.") + "[/yellow]")
        if not typer.confirm(tr("Continue?")):
            raise typer.Abort()
    try:
        secret = client.get(f"{SECRET_PATH}/{sid}/value")
    except client.APIError as e:
        raise _bail(e) from e
    data: dict[str, str] = secret.get("data", {})

    if key is not None:
        if key not in data:
            rprint("[red]" + tr("Key '{key}' is not in the secret. Available keys: {keys}").format(
                key=key, keys=sorted(data)) + "[/red]")
            raise typer.Exit(1)
        # Output brut sur stdout pour usage scripté — pas de rich, pas de wrapping.
        print(data[key])  # noqa: T201
        return

    render_one(
        {
            "id": secret.get("id"),
            "name": secret.get("name"),
            "version": secret.get("version"),
            "data": data,
        },
        title=tr("Value of secret {name}").format(name=secret.get("name", sid)),
    )


@app.command(help=tr(
    "Delete a secret (irreversible).\n\n"
    "All the consumers (CLI, Terraform, applications, CCPSecret CRD on "
    "Kubernetes) will fail on their next read."))
def delete(
    id_or_name: str = typer.Argument(..., metavar="ID|NAME"),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    sid = _resolve_secret(id_or_name)
    if not yes and not typer.confirm(
        tr("Delete secret {name}? This action is irreversible.").format(name=id_or_name)
    ):
        raise typer.Abort()
    try:
        client.delete(f"{SECRET_PATH}/{sid}")
    except client.APIError as e:
        raise _bail(e) from e
    rprint("[green]✓[/green] " + tr("Secret deleted."))


@app.command(name="delete-folder", help=tr(
    "Delete a KV folder and all the secrets it contains (recursive).\n\n"
    "Same semantics as `vault kv delete -recurse <prefix>`: the exact leaf "
    "`<prefix>` AND all the secrets under `<prefix>/...` are deleted in a "
    "single transaction on the server (atomic). Each individual deletion is "
    "recorded in the IAM audit log with `bulk_prefix=<prefix>` as metadata.\n\n"
    "This action is IRREVERSIBLE. All the consuming applications will fail "
    "on their next read.\n\n"
    "Examples:\n\n"
    "    cetic secret delete-folder prod/db\n\n"
    "    cetic secret delete-folder staging --yes"))
def delete_folder(
    prefix: str = typer.Argument(
        ...,
        help=tr("Folder prefix (e.g. 'prod/db'). Deletes the leaf "
                "`prefix` (if it exists) AND the whole subtree `prefix/...`."),
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help=tr("Skip the confirmation.")),
) -> None:
    normalized = prefix.strip().strip("/")
    if not normalized:
        rprint("[red]" + tr("Error: empty prefix.") + "[/red]")
        raise typer.Exit(1)

    # Étape 1 — preview clientside (liste les secrets matchés)
    try:
        all_secrets = client.get(SECRET_PATH)
    except client.APIError as e:
        raise _bail(e) from e

    matched = [
        s for s in all_secrets
        if s.get("name") == normalized
        or s.get("name", "").startswith(f"{normalized}/")
    ]

    if not matched:
        rprint("[yellow]" + tr("No secret under '{prefix}'.").format(prefix=normalized) + "[/yellow]")
        raise typer.Exit(0)

    rprint("[yellow]⚠ " + tr("{count} secret(s) will be deleted under [bold]{prefix}/[/bold]:").format(
        count=len(matched), prefix=normalized) + "[/yellow]")
    for s in matched[:10]:
        rprint(f"  [red]-[/red] [cyan]{s['name']}[/cyan]")
    if len(matched) > 10:
        rprint("  [dim]" + tr("... and {count} more").format(count=len(matched) - 10) + "[/dim]")

    if not yes and not typer.confirm(
        tr("Confirm the deletion of the folder? This action is irreversible."),
    ):
        raise typer.Abort()

    # Étape 2 — appel API (atomique côté backend)
    from urllib.parse import quote
    try:
        result = client.delete(
            f"{SECRET_PATH}?prefix={quote(normalized, safe='/')}",
        )
    except client.APIError as e:
        raise _bail(e) from e

    deleted = result.get("deleted_count", 0)
    rprint("[green]✓[/green] " + tr("[bold]{count}[/bold] secret(s) deleted under '{prefix}/'.").format(
        count=deleted, prefix=normalized))
    if result.get("truncated"):
        rprint("[dim]" + tr(
            "Note: the response truncated the list of names to 100 "
            "entries (the deletion is complete).") + "[/dim]")
