"""cetic bucket — stockage objet S3 CETIC Cloud."""

import re

import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one
from cetic.commands.bucket_cors import cors_app
from cetic.commands.bucket_versioning import versioning_app

app = typer.Typer(help="Buckets S3 CETIC Cloud")
app.add_typer(cors_app, name="cors")
app.add_typer(versioning_app, name="versioning")


@app.command(name="list")
def list_buckets(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    """Liste les buckets S3."""
    try:
        items = client.get("/v1/buckets", params={"region": region} if region else None)
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": b["id"], "name": b["name"], "region": b["region"], "status": b["status"]}
        for b in items
    ]
    render_list(rows, title=f"Buckets ({len(rows)})",
                columns=[("id", "ID"), ("name", "Nom"), ("region", "Région"), ("status", "Statut")])


@app.command()
def get(bucket_id: str = typer.Argument(...)) -> None:
    """Détails d'un bucket."""
    try:
        b = client.get(f"/v1/buckets/{bucket_id}")
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    render_one(b, title=f"Bucket {b.get('name', bucket_id)}")


@app.command()
def credentials(bucket_id: str = typer.Argument(...)) -> None:
    """Affiche les credentials master S3 du bucket."""
    try:
        creds = client.get(f"/v1/buckets/{bucket_id}/credentials")
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    render_one(creds, title="Credentials S3")


@app.command()
def create(
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
) -> None:
    """Crée un bucket S3."""
    try:
        b = client.post("/v1/buckets", json={"name": name, "region": region})
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    rprint(f"[green]✓[/green] Bucket créé : [bold]{b['id']}[/bold]")


@app.command()
def delete(
    bucket_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Supprime un bucket."""
    if not yes and not typer.confirm(f"Supprimer le bucket {bucket_id} ?"):
        raise typer.Abort()
    try:
        client.delete(f"/v1/buckets/{bucket_id}")
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] Bucket supprimé.")


# ── Clés S3 scopées par bucket ─────────────────────────────────────────────

key_app = typer.Typer(help="Clés S3 scopées par bucket")
app.add_typer(key_app, name="key")


@key_app.command(name="list")
def list_keys(
    bucket: str | None = typer.Option(
        None, "--bucket", "-b",
        help="UUID du bucket : ses clés. Sans --bucket : anciennes clés de "
             "l'organisation (créées avant les clés par bucket)."),
    region: str | None = typer.Option(None, "--region", "-r",
                                      help="Filtre des anciennes clés (sans --bucket)"),
) -> None:
    """Liste les clés S3 d'un bucket, ou les anciennes clés de l'organisation."""
    if bucket and region:
        # Les clés d'un bucket sont dans sa région : le filtre serait ignoré
        # en silence.
        rprint("[red]--region ne s'applique qu'aux anciennes clés (sans --bucket).[/red]")
        raise typer.Exit(1)
    try:
        if bucket:
            items = client.get(f"/v1/buckets/{bucket}/keys")
        else:
            items = client.get("/v1/object-storage/keys",
                               params={"region": region} if region else None)
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": k["id"], "label": k["label"], "region": k["region"],
         "access_level": k.get("access_level", "—"),
         "prefix": k.get("access_key_prefix", "—"),
         "expires": (k.get("expires_at") or "—")[:10]}
        for k in items
    ]
    render_list(rows, title=f"Clés S3 ({len(rows)})",
                columns=[("id", "ID"), ("label", "Label"), ("region", "Région"),
                         ("access_level", "Accès"), ("prefix", "Prefix clé"), ("expires", "Expire le")])


@key_app.command()
def create(
    bucket: str = typer.Option(..., "--bucket", "-b", help="UUID du bucket"),
    label: str = typer.Option(..., "--label", "-l"),
    access_level: str = typer.Option("readwrite", "--access", "-a",
                                     help="read | write | readwrite | full"),
    expires_in_days: int | None = typer.Option(None, "--expires-days",
                                               help="Durée de validité en jours (1–3650)"),
) -> None:
    """Crée une clé S3 limitée à un bucket. Les credentials ne sont affichés qu'une seule fois."""
    # Clés scopées par bucket : `POST /v1/buckets/{id}/keys`. L'ancienne route
    # `POST /v1/object-storage/keys` répond 410.
    body: dict = {"label": label, "access_level": access_level}
    if expires_in_days:
        body["expires_in_days"] = expires_in_days
    try:
        k = client.post(f"/v1/buckets/{bucket}/keys", json=body)
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    rprint(f"[green]✓[/green] Clé créée : [bold]{k['id']}[/bold]")
    rprint(f"  [dim]Access Key :[/dim] {k.get('access_key')}")
    rprint(f"  [dim]Secret Key :[/dim] {k.get('secret_key')}")
    rprint(f"  [dim]Endpoint   :[/dim] {k.get('endpoint_url')}")
    if k.get("s3_bucket_name"):
        rprint(f"  [dim]Bucket S3  :[/dim] {k.get('s3_bucket_name')}")
    rprint("[yellow]⚠ Sauvegardez ces credentials — ils ne seront plus affichés.[/yellow]")


@key_app.command()
def revoke(
    key_id: str = typer.Argument(...),
    bucket: str | None = typer.Option(
        None, "--bucket", "-b",
        help="UUID du bucket de la clé. Sans --bucket : ancienne clé de l'organisation."),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Révoque une clé S3 (suppression permanente)."""
    if not yes and not typer.confirm(f"Révoquer la clé {key_id} ?"):
        raise typer.Abort()
    try:
        if bucket:
            client.delete(f"/v1/buckets/{bucket}/keys/{key_id}")
        else:
            client.delete(f"/v1/object-storage/keys/{key_id}")
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        if e.status_code == 404 and not bucket:
            # Sans --bucket, seule une ancienne clé d'organisation est cherchée ;
            # les nouvelles clés appartiennent à un bucket.
            rprint("[yellow]Clé d'un bucket ? Relancez avec --bucket <UUID>.[/yellow]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] Clé révoquée.")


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


@app.command()
def update(
    bucket_id: str = typer.Argument(..., help="UUID du bucket"),
    public: bool | None = typer.Option(
        None, "--public/--private", help="Rendre le bucket public ou privé"),
    allowed_types: list[str] | None = typer.Option(
        None, "--allowed-type",
        help="Type de fichier permis dans les URL signées d'envoi (ex. application/pdf, "
             "'image/*'). Répétable ; remplace la liste en place."),
    any_type: bool = typer.Option(False, "--any-type", help="Retire la limite de types"),
    max_upload_size: str | None = typer.Option(
        None, "--max-upload-size",
        help="Taille maximale d'un envoi par URL signée : octets, ou nombre entier suivi de "
             "KiB, MiB, GiB ou TiB (ex. 10MiB)"),
    any_size: bool = typer.Option(False, "--any-size", help="Retire la limite de taille"),
) -> None:
    """Modifie la visibilité d'un bucket et les limites de ses URL signées d'envoi.

    Les limites valent pour les nouvelles URL signées (PUT). Elles ne changent ni les
    URL déjà créées, ni les droits des clés d'accès."""
    if allowed_types and any_type:
        rprint("[red]--allowed-type et --any-type s'excluent.[/red]")
        raise typer.Exit(1)
    if max_upload_size is not None and any_size:
        rprint("[red]--max-upload-size et --any-size s'excluent.[/red]")
        raise typer.Exit(1)

    limits: dict = {}
    if allowed_types:
        types = [t.strip() for v in allowed_types for t in v.split(",") if t.strip()]
        if not types:
            # Une liste vide retirerait la limite : cela se demande avec --any-type.
            rprint("[red]--allowed-type est vide. Pour retirer la limite : --any-type.[/red]")
            raise typer.Exit(1)
        limits["allowed_content_types"] = types
    elif any_type:
        limits["allowed_content_types"] = None
    if max_upload_size is not None:
        try:
            limits["max_upload_bytes"] = _parse_size(max_upload_size)
        except ValueError:
            rprint("[red]--max-upload-size : nombre entier d'octets, ou suivi de KiB, MiB, GiB "
                   "ou TiB, de 1 octet à 5 TiB (ex. 10MiB).[/red]")
            raise typer.Exit(1)
    elif any_size:
        limits["max_upload_bytes"] = None

    body: dict = dict(limits)
    if public is not None:
        body["is_public"] = public
    if not body:
        rprint("[yellow]Précisez [bold]--public[/bold] ou [bold]--private[/bold], "
               "ou une limite d'envoi (voir --help).[/yellow]")
        raise typer.Exit(0)
    try:
        b = client.patch(f"/v1/buckets/{bucket_id}", json=body)
    except client.APIError as e:
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    if public is not None:
        rprint(f"[green]✓[/green] Bucket désormais [bold]{'public' if public else 'privé'}[/bold].")
    # Une API qui ne connaît pas ces champs les ignore et répond 200 : on
    # n'annonce que ce qu'elle rend.
    if any(field not in (b or {}) for field in limits):
        rprint("[red]L'API n'a pas enregistré les limites d'envoi : elle ne les prend pas "
               "encore en charge.[/red]")
        raise typer.Exit(1)
    if "allowed_content_types" in limits:
        kept = b["allowed_content_types"]
        rprint(f"[green]✓[/green] Types permis : {', '.join(kept) if kept else 'tous'}")
    if "max_upload_bytes" in limits:
        size = b["max_upload_bytes"]
        rprint(f"[green]✓[/green] Taille maximale : {f'{size} octets' if size else 'sans limite'}")


@app.command()
def presign(
    bucket_id: str = typer.Argument(..., help="UUID du bucket"),
    key: str = typer.Argument(..., help="Clé de l'objet (chemin complet)"),
    method: str = typer.Option("GET", "--method", "-m", help="GET (lecture) ou PUT (envoi)"),
    expires: int = typer.Option(3600, "--expires", "-e", help="Durée de validité en secondes (60 à 604800)"),
    content_length: int | None = typer.Option(
        None, "--content-length", help="PUT : taille exacte du fichier en octets, signée dans le lien"),
    content_type: str | None = typer.Option(
        None, "--content-type", help="PUT : type du fichier (ex. image/png), signé dans le lien"),
    password: str | None = typer.Option(
        None, "--password", help="Protège le lien par un mot de passe (4 caractères minimum)"),
) -> None:
    """Génère une URL signée pour lire (GET) ou envoyer (PUT) un objet.

    Avec --content-length et --content-type, le stockage refuse tout envoi dont la
    taille ou le type diffère. Le lien reste utilisable jusqu'à son expiration."""
    method = method.upper()
    if method not in {"GET", "PUT"}:
        rprint("[red]La méthode doit être GET ou PUT.[/red]")
        raise typer.Exit(1)
    if method != "PUT" and (content_length is not None or content_type is not None):
        rprint("[red]--content-length et --content-type ne s'appliquent qu'à un envoi (--method PUT).[/red]")
        raise typer.Exit(1)
    if content_length is not None and content_length < 1:
        rprint("[red]--content-length doit être un nombre d'octets supérieur à 0.[/red]")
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
        rprint(f"[red]Erreur : {e.detail}[/red]")
        raise typer.Exit(1)
    render_one(
        {"url": r["url"], "method": r["method"], "expires_at": r["expires_at"],
         "password_protected": r.get("password_protected", False),
         **({"required_headers": r["required_headers"]} if r.get("required_headers") else {})},
        title="URL signée",
    )
    if r.get("required_headers"):
        rprint("[yellow]L'envoi doit reprendre ces en-têtes à l'identique, sinon le stockage le refuse.[/yellow]")
