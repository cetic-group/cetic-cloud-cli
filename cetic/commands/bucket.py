"""cetic bucket : stockage objet S3 CETIC Cloud."""

import re

import typer
from rich import print as rprint

from cetic import client
from cetic.i18n import tr
from cetic.commands._render import render_list, render_one
from cetic.commands.bucket_cors import cors_app
from cetic.commands.bucket_versioning import versioning_app

app = typer.Typer(help=tr("CETIC Cloud S3 buckets"))
app.add_typer(cors_app, name="cors")
app.add_typer(versioning_app, name="versioning")


@app.command(name="list", help=tr("List S3 buckets."))
def list_buckets(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    try:
        items = client.get("/v1/buckets", params={"region": region} if region else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": b["id"], "name": b["name"], "region": b["region"], "status": b["status"]}
        for b in items
    ]
    render_list(rows, title=f"Buckets ({len(rows)})",
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         ("status", tr("Status"))])


@app.command(help=tr("Show a bucket."))
def get(bucket_id: str = typer.Argument(...)) -> None:
    try:
        b = client.get(f"/v1/buckets/{bucket_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(b, title=f"Bucket {b.get('name', bucket_id)}")


@app.command(help=tr("Show the master S3 credentials of the bucket."))
def credentials(bucket_id: str = typer.Argument(...)) -> None:
    try:
        creds = client.get(f"/v1/buckets/{bucket_id}/credentials")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(creds, title=tr("S3 credentials"))


@app.command(help=tr("Create an S3 bucket."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
) -> None:
    try:
        b = client.post("/v1/buckets", json={"name": name, "region": region})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Bucket created: {id}").format(id=f"[bold]{b['id']}[/bold]"))


@app.command(help=tr("Delete a bucket."))
def delete(
    bucket_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete bucket {id}?").format(id=bucket_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/buckets/{bucket_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Bucket deleted."))


# ── Clés S3 scopées par bucket ─────────────────────────────────────────────

key_app = typer.Typer(help=tr("S3 keys scoped to a bucket"))
app.add_typer(key_app, name="key")


@key_app.command(name="list",
                 help=tr("List the S3 keys of a bucket, or the legacy keys of the organization."))
def list_keys(
    bucket: str | None = typer.Option(
        None, "--bucket", "-b",
        help=tr("Bucket UUID: its keys. Without --bucket: legacy keys of the "
                "organization (created before per-bucket keys).")),
    region: str | None = typer.Option(None, "--region", "-r",
                                      help=tr("Filter of the legacy keys (without --bucket)")),
) -> None:
    if bucket and region:
        # Les clés d'un bucket sont dans sa région : le filtre serait ignoré
        # en silence.
        rprint("[red]" + tr("--region only applies to legacy keys (without --bucket).") + "[/red]")
        raise typer.Exit(1)
    try:
        if bucket:
            items = client.get(f"/v1/buckets/{bucket}/keys")
        else:
            items = client.get("/v1/object-storage/keys",
                               params={"region": region} if region else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": k["id"], "label": k["label"], "region": k["region"],
         "access_level": k.get("access_level", "-"),
         "prefix": k.get("access_key_prefix", "-"),
         "expires": (k.get("expires_at") or "-")[:10]}
        for k in items
    ]
    render_list(rows, title=tr("S3 keys ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("label", tr("Label")), ("region", tr("Region")),
                         ("access_level", tr("Access")), ("prefix", tr("Key prefix")),
                         ("expires", tr("Expires on"))])


@key_app.command(help=tr("Create an S3 key limited to one bucket. The credentials are shown only once."))
def create(
    bucket: str = typer.Option(..., "--bucket", "-b", help=tr("Bucket UUID")),
    label: str = typer.Option(..., "--label", "-l"),
    access_level: str = typer.Option("readwrite", "--access", "-a",
                                     help="read | write | readwrite | full"),
    expires_in_days: int | None = typer.Option(None, "--expires-days",
                                               help=tr("Validity in days (1 to 3650)")),
) -> None:
    # Clés scopées par bucket : `POST /v1/buckets/{id}/keys`. L'ancienne route
    # `POST /v1/object-storage/keys` répond 410.
    body: dict = {"label": label, "access_level": access_level}
    if expires_in_days:
        body["expires_in_days"] = expires_in_days
    try:
        k = client.post(f"/v1/buckets/{bucket}/keys", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Key created: {id}").format(id=f"[bold]{k['id']}[/bold]"))
    rprint(f"  [dim]Access Key:[/dim] {k.get('access_key')}")
    rprint(f"  [dim]Secret Key:[/dim] {k.get('secret_key')}")
    rprint(f"  [dim]Endpoint:  [/dim] {k.get('endpoint_url')}")
    if k.get("s3_bucket_name"):
        rprint(f"  [dim]{tr('S3 bucket:')}[/dim] {k.get('s3_bucket_name')}")
    rprint("[yellow]⚠ " + tr("Save these credentials: they will not be shown again.") + "[/yellow]")


@key_app.command(help=tr("Revoke an S3 key (permanent deletion)."))
def revoke(
    key_id: str = typer.Argument(...),
    bucket: str | None = typer.Option(
        None, "--bucket", "-b",
        help=tr("UUID of the key's bucket. Without --bucket: legacy key of the organization.")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Revoke key {id}?").format(id=key_id)):
        raise typer.Abort()
    try:
        if bucket:
            client.delete(f"/v1/buckets/{bucket}/keys/{key_id}")
        else:
            client.delete(f"/v1/object-storage/keys/{key_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        if e.status_code == 404 and not bucket:
            # Sans --bucket, seule une ancienne clé d'organisation est cherchée ;
            # les nouvelles clés appartiennent à un bucket.
            rprint("[yellow]" + tr("A bucket key? Run again with --bucket <UUID>.") + "[/yellow]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Key revoked."))


# Bornes de l'API : 1 octet à 5 Tio.
_MAX_UPLOAD_BYTES = 5 * 1024**4
_SIZE_UNITS = {"": 1, "b": 1, "kib": 1024, "mib": 1024**2, "gib": 1024**3, "tib": 1024**4}


def _parse_size(value: str) -> int:
    """« 10485760 » ou « 10MiB » → octets. Lève `ValueError` sinon."""
    m = re.fullmatch(r"([0-9]+)\s*([a-z]*)", value.strip().lower())
    if not m or m[2] not in _SIZE_UNITS:
        raise ValueError
    size = int(m[1]) * _SIZE_UNITS[m[2]]
    if not 1 <= size <= _MAX_UPLOAD_BYTES:
        raise ValueError
    return size


@app.command(help=tr(
    "Change the visibility of a bucket and the limits of its signed upload URLs.\n\n"
    "The limits apply to new signed URLs (PUT). They change neither the URLs "
    "already created nor the rights of the access keys."))
def update(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    public: bool | None = typer.Option(
        None, "--public/--private", help=tr("Make the bucket public or private")),
    allowed_types: list[str] | None = typer.Option(
        None, "--allowed-type",
        help=tr("File type allowed in signed upload URLs (e.g. application/pdf, "
                "'image/*'). Repeatable; replaces the current list.")),
    any_type: bool = typer.Option(False, "--any-type", help=tr("Remove the type limit")),
    max_upload_size: str | None = typer.Option(
        None, "--max-upload-size",
        help=tr("Maximum size of an upload through a signed URL: bytes, or an integer "
                "followed by KiB, MiB, GiB or TiB (e.g. 10MiB)")),
    any_size: bool = typer.Option(False, "--any-size", help=tr("Remove the size limit")),
) -> None:
    if allowed_types and any_type:
        rprint("[red]" + tr("--allowed-type and --any-type are mutually exclusive.") + "[/red]")
        raise typer.Exit(1)
    if max_upload_size is not None and any_size:
        rprint("[red]" + tr("--max-upload-size and --any-size are mutually exclusive.") + "[/red]")
        raise typer.Exit(1)

    limits: dict = {}
    if allowed_types:
        types = [t.strip() for v in allowed_types for t in v.split(",") if t.strip()]
        if not types:
            # Une liste vide retirerait la limite : cela se demande avec --any-type.
            rprint("[red]" + tr("--allowed-type is empty. To remove the limit: --any-type.") + "[/red]")
            raise typer.Exit(1)
        limits["allowed_content_types"] = types
    elif any_type:
        limits["allowed_content_types"] = None
    if max_upload_size is not None:
        try:
            limits["max_upload_bytes"] = _parse_size(max_upload_size)
        except ValueError:
            rprint("[red]" + tr("--max-upload-size: an integer number of bytes, or followed by KiB, "
                              "MiB, GiB or TiB, from 1 byte to 5 TiB (e.g. 10MiB).") + "[/red]")
            raise typer.Exit(1)
    elif any_size:
        limits["max_upload_bytes"] = None

    body: dict = dict(limits)
    if public is not None:
        body["is_public"] = public
    if not body:
        rprint("[yellow]" + tr("Specify [bold]--public[/bold] or [bold]--private[/bold], "
                            "or an upload limit (see --help).") + "[/yellow]")
        raise typer.Exit(0)
    try:
        b = client.patch(f"/v1/buckets/{bucket_id}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    if public is not None:
        rprint("[green]✓[/green] " + (tr("Bucket is now [bold]public[/bold].") if public
                                      else tr("Bucket is now [bold]private[/bold].")))
    # Une API qui ne connaît pas ces champs les ignore et répond 200 : on
    # n'annonce que ce qu'elle rend.
    if any(field not in (b or {}) for field in limits):
        rprint("[red]" + tr("The API did not store the upload limits: it does not support "
                           "them yet.") + "[/red]")
        raise typer.Exit(1)
    if "allowed_content_types" in limits:
        kept = b["allowed_content_types"]
        rprint("[green]✓[/green] " + tr("Allowed types: {types}").format(
            types=", ".join(kept) if kept else tr("all")))
    if "max_upload_bytes" in limits:
        size = b["max_upload_bytes"]
        rprint("[green]✓[/green] " + tr("Maximum size: {size}").format(
            size=tr("{count} bytes").format(count=size) if size else tr("no limit")))


@app.command(help=tr(
    "Generate a signed URL to read (GET) or upload (PUT) an object.\n\n"
    "With --content-length and --content-type, the storage refuses any upload whose "
    "size or type differs. The link stays usable until it expires."))
def presign(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    key: str = typer.Argument(..., help=tr("Object key (full path)")),
    method: str = typer.Option("GET", "--method", "-m", help=tr("GET (read) or PUT (upload)")),
    expires: int = typer.Option(3600, "--expires", "-e",
                                help=tr("Validity in seconds (60 to 604800)")),
    content_length: int | None = typer.Option(
        None, "--content-length",
        help=tr("PUT: exact file size in bytes, signed into the link")),
    content_type: str | None = typer.Option(
        None, "--content-type", help=tr("PUT: file type (e.g. image/png), signed into the link")),
    password: str | None = typer.Option(
        None, "--password", help=tr("Protect the link with a password (4 characters minimum)")),
) -> None:
    method = method.upper()
    if method not in {"GET", "PUT"}:
        rprint("[red]" + tr("The method must be GET or PUT.") + "[/red]")
        raise typer.Exit(1)
    if method != "PUT" and (content_length is not None or content_type is not None):
        rprint("[red]" + tr("--content-length and --content-type only apply to an upload "
                          "(--method PUT).") + "[/red]")
        raise typer.Exit(1)
    if content_length is not None and content_length < 1:
        rprint("[red]" + tr("--content-length must be a number of bytes greater than 0.") + "[/red]")
        raise typer.Exit(1)
    body: dict = {"key": key, "method": method, "expires_in": expires}
    if content_length is not None:
        body["content_length"] = content_length
    if content_type is not None:
        body["content_type"] = content_type
    if password:
        body["password"] = password
    try:
        r = client.post(f"/v1/buckets/{bucket_id}/presign", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(
        {"url": r["url"], "method": r["method"], "expires_at": r["expires_at"],
         "password_protected": r.get("password_protected", False),
         **({"required_headers": r["required_headers"]} if r.get("required_headers") else {})},
        title=tr("Signed URL"),
    )
    if r.get("required_headers"):
        rprint("[yellow]" + tr("The upload must repeat these headers exactly, otherwise the "
                              "storage refuses it.") + "[/yellow]")
