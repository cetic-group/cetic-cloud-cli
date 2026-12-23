"""cetic db — bases de données managées CETIC Cloud (DBaaS)."""

from typing import Any

import httpx
import typer
from rich import print as rprint

from cetic import client
from cetic.commands._render import render_list, render_one
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud DBaaS (PostgreSQL, MariaDB, Valkey, FerretDB)"))
pg_app = typer.Typer(help="PostgreSQL")
my_app = typer.Typer(help="MySQL (MariaDB)")
rd_app = typer.Typer(help="Redis (Valkey)")
mg_app = typer.Typer(help="MongoDB (FerretDB)")
app.add_typer(pg_app, name="pg")
app.add_typer(my_app, name="mysql")
app.add_typer(rd_app, name="redis")
app.add_typer(mg_app, name="mongo")


def _list_engine(engine: str, region: str | None) -> None:
    try:
        items = client.get(f"/v1/db/{engine}", params={"region": region} if region else None)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    rows = [
        {"id": d["id"], "name": d["name"], "region": d["region"],
         "tier": d.get("tier", "-"), "plan": d["plan"], "status": d["status"],
         "endpoint": d.get("endpoint_vnet_ip") or "-"}
        for d in items
    ]
    render_list(rows, title=f"DBaaS {engine.upper()} ({len(rows)})",
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         ("tier", tr("Tier")), ("plan", tr("Plan")), ("status", tr("Status")),
                         ("endpoint", tr("Endpoint"))])


def _create_engine(engine: str, name: str, region: str, tier: str | None, plan: str,
                   vnet_id: str, vpc_id: str | None,
                   storage_gb: int, engine_version: str | None,
                   replicas: int | None = None, tags: list[str] | None = None,
                   database: str | None = None, pgbouncer: bool = False) -> None:
    if replicas is not None and replicas not in (1, 3):
        rprint("[red]" + tr("Error: --replicas is 1 (no redundancy) or 3 (high availability).")
               + "[/red]")
        raise typer.Exit(2)
    if tier is not None and tier not in ("dev", "prod"):
        rprint("[red]" + tr("Error: --tier is dev or prod.") + "[/red]")
        raise typer.Exit(2)
    if replicas is not None and tier is not None and replicas != (3 if tier == "prod" else 1):
        rprint("[red]" + tr("Error: --tier {tier} contradicts --replicas {replicas} "
                            "(dev = 1 replica, prod = 3). Use --replicas alone.").format(
                                tier=tier, replicas=replicas) + "[/red]")
        raise typer.Exit(2)
    effective_replicas = replicas if replicas is not None else (3 if tier == "prod" else 1)
    if pgbouncer and effective_replicas != 3:
        rprint("[red]" + tr("Error: PgBouncer requires high availability (--replicas 3).")
               + "[/red]")
        raise typer.Exit(2)
    body: dict[str, Any] = {"name": name, "region": region, "plan": plan,
                            "vnet_id": vnet_id, "storage_gb": storage_gb}
    # `replicas` est le champ canonique de l'API ; `tier` n'est envoyé que
    # s'il est donné explicitement (sinon l'API retient 1 réplique).
    if replicas is not None:
        body["replicas"] = replicas
    elif tier is not None:
        body["tier"] = tier
    if vpc_id:
        body["vpc_id"] = vpc_id
    if engine_version:
        body["engine_version"] = engine_version
    if tags:
        body["tags"] = list(dict.fromkeys(tags))
    if database:
        body["database"] = database
    if pgbouncer:
        body["pgbouncer_enabled"] = True
    try:
        d = client.post(f"/v1/db/{engine}", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("{engine} instance created: [bold]{id}[/bold]").format(
        engine=engine, id=d["id"]))


def _get_engine(engine: str, db_id: str) -> None:
    try:
        d = client.get(f"/v1/db/{engine}/{db_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(d, title=f"{engine.upper()} {d.get('name', db_id)}")


def _credentials_engine(engine: str, db_id: str) -> None:
    try:
        c = client.get(f"/v1/db/{engine}/{db_id}/credentials")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    render_one(c, title=tr("Credentials"))


def _resize_disk_engine(engine: str, db_id: str, storage_gb: int, yes: bool) -> None:
    if not yes and not typer.confirm(
        tr("Resize the storage of instance {engine}/{id} to {size} GB?").format(
            engine=engine, id=db_id, size=storage_gb)
    ):
        raise typer.Abort()
    try:
        d = client.post(f"/v1/db/{engine}/{db_id}/resize-disk", json={"storage_gb": storage_gb})
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Resize requested. New status: {status}").format(
        status=d.get("status", "-")))


def _delete_engine(engine: str, db_id: str, yes: bool) -> None:
    if not yes and not typer.confirm(
            tr("Delete instance {engine}/{id}?").format(engine=engine, id=db_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/db/{engine}/{db_id}")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    rprint("[green]✓[/green] " + tr("Instance deleted."))


# Génère un set CRUD pour chaque engine (pg/mysql/redis/mongo) — le code est
# parameterisé via une fermeture, ce qui économise 4× la duplication.
def _bind_engine(typer_app: typer.Typer, engine: str) -> None:
    @typer_app.command(name="list", help=tr("List the instances."))
    def _list(region: str | None = typer.Option(None, "--region", "-r")) -> None:
        _list_engine(engine, region)

    @typer_app.command(name="get", help=tr("Details of an instance."))
    def _get(db_id: str = typer.Argument(...)) -> None:
        _get_engine(engine, db_id)

    @typer_app.command(name="create", help=tr("Create an instance."))
    def _create(
        name: str = typer.Option(..., "--name", "-n"),
        region: str = typer.Option(..., "--region", "-r"),
        tier: str | None = typer.Option(
            None, "--tier", help=tr("Former form of --replicas: dev = 1 replica, prod = 3.")),
        replicas: int | None = typer.Option(
            None, "--replicas",
            help=tr("1 (no redundancy, platform default) or 3 (high availability).")),
        plan: str = typer.Option("nano", "--plan", "-p"),
        vnet_id: str = typer.Option(..., "--vnet"),
        # Obligatoire côté API pour tous les moteurs (422 sans lui).
        vpc_id: str = typer.Option(..., "--vpc", help=tr("UUID of the VNet's VPC")),
        storage_gb: int = typer.Option(
            20, "--storage-gb", help=tr("Size of the persistent volume (GB)")),
        engine_version: str | None = typer.Option(
            None, "--engine-version",
            help=tr("Engine version (e.g. 17 for PG). Omitted: default version of the "
                    "catalog, chosen by the platform. Available versions: "
                    "`cetic db <engine> versions` (e.g. `cetic db pg versions`)."),
        ),
        tags: list[str] | None = typer.Option(None, "--tag", help=tr("Tag (repeatable)")),
        # Options propres à PostgreSQL : masquées dans l'aide des autres moteurs.
        database: str | None = typer.Option(
            None, "--database", hidden=engine != "pg",
            help=tr("Name of the initial database. Omitted: derived from the instance name "
                    "(- becomes _).")),
        pgbouncer: bool = typer.Option(
            False, "--pgbouncer", hidden=engine != "pg",
            help=tr("Enable the PgBouncer pooler (transaction mode). Requires --replicas 3, "
                    "cannot be changed after creation.")),
    ) -> None:
        if engine != "pg" and (database or pgbouncer):
            rprint("[red]" + tr("Error: --database and --pgbouncer are specific to PostgreSQL.")
                   + "[/red]")
            raise typer.Exit(2)
        _create_engine(engine, name, region, tier, plan, vnet_id, vpc_id, storage_gb, engine_version,
                       replicas=replicas, tags=tags, database=database, pgbouncer=pgbouncer)

    @typer_app.command(name="plans", help=tr("List the plans available for this engine."))
    def _plans() -> None:
        try:
            data = client.get(f"/v1/db/plans?engine={engine}")
        except client.APIError as e:
            rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
            raise typer.Exit(1)
        rows = [{"plan": p["key"], "cpu": p.get("cpu_millicores", "-"),
                 "ram": p.get("memory_mb", "-"), "prix_mois": p.get("price_eur_month", "-")}
                for p in data]
        render_list(rows, title=f"Plans {engine.upper()} ({len(rows)})",
                    columns=[("plan", tr("Plan")), ("cpu", "CPU (m)"), ("ram", tr("RAM (MB)")),
                             ("prix_mois", tr("€/month"))])

    @typer_app.command(name="versions", help=tr("List the DB versions available for this engine."))
    def _versions() -> None:
        try:
            data = client.get(f"/v1/db/engine-versions?engine={engine}")
        except client.APIError as e:
            rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
            raise typer.Exit(1)
        # Clé `défaut` conservée telle quelle : elle sort dans `-o json`.
        default_key = "défaut"  # noqa: i18n
        rows = [{"version": v["version"], "label": v.get("label", ""),
                 default_key: "✓" if v.get("is_default") else ""}
                for v in data]
        render_list(rows, title=tr("{engine} versions").format(engine=engine.upper()),
                    columns=[("version", tr("Version")), ("label", tr("Label")),
                             (default_key, tr("Default"))])

    @typer_app.command(name="credentials", help=tr("Show the connection credentials."))
    def _credentials(db_id: str = typer.Argument(...)) -> None:
        _credentials_engine(engine, db_id)

    @typer_app.command(name="attach-ip", help=tr("Attach a public IP to the DB instance."))
    def _attach_ip(
        db_id: str = typer.Argument(...),
        ip_id: str = typer.Option(..., "--ip", help=tr("UUID of the public IP")),
    ) -> None:
        try:
            client.post(f"/v1/db/{engine}/{db_id}/attach-ip", json={"public_ip_id": ip_id})
        except client.APIError as e:
            rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
            raise typer.Exit(1)
        rprint("[green]✓[/green] " + tr("IP attachment in progress."))

    @typer_app.command(name="detach-ip", help=tr("Detach the public IP from the DB instance."))
    def _detach_ip(db_id: str = typer.Argument(...)) -> None:
        try:
            client.post(f"/v1/db/{engine}/{db_id}/detach-ip")
        except client.APIError as e:
            rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
            raise typer.Exit(1)
        rprint("[green]✓[/green] " + tr("IP detachment in progress."))

    @typer_app.command(name="resize-disk",
                       help=tr("Resize the storage of an instance (growth only)."))
    def _resize_disk(
        db_id: str = typer.Argument(...),
        storage_gb: int = typer.Option(
            ..., "--storage-gb",
            help=tr("New size of the persistent volume (GB), growth only."),
        ),
        yes: bool = typer.Option(False, "--yes", "-y"),
    ) -> None:
        _resize_disk_engine(engine, db_id, storage_gb, yes)

    @typer_app.command(name="delete", help=tr("Delete an instance."))
    def _delete(
        db_id: str = typer.Argument(...),
        yes: bool = typer.Option(False, "--yes", "-y"),
    ) -> None:
        _delete_engine(engine, db_id, yes)


_bind_engine(pg_app, "pg")
_bind_engine(my_app, "mysql")
_bind_engine(rd_app, "valkey")
_bind_engine(mg_app, "ferretdb")


# ── Extensions PostgreSQL ──────────────────────────────────────────────────
# Un client autorise des extensions du catalogue sur son instance, puis le
# propriétaire d'une base les crée avec `CREATE EXTENSION`. L'API valide les
# réglages (dépendances, préchargement) et refuse avec un message explicite :
# la CLI ne reproduit pas ces règles, qui divergeraient.

_EXT_WAIT_INTERVAL_S = 5


def _join(values: list[str] | None) -> str:
    return ", ".join(values) if values else "-"


def _default_pg_major() -> int | None:
    """Majeure par défaut du catalogue « Versions DB », celle d'une création sans version.

    Aucune version figée côté CLI (cetic-cloud-platform#1809) : la version par
    défaut se choisit au back-office. Catalogue illisible ou sans majeure
    entière : `None`, et l'API retient alors sa propre valeur.
    """
    try:
        versions = client.get("/v1/db/engine-versions", params={"engine": "pg"})
    except (client.APIError, httpx.TransportError):
        return None
    if not isinstance(versions, list) or not versions:
        return None
    default = next((v for v in versions if v.get("is_default")), versions[0])
    major = str(default.get("version", "")).split(".", 1)[0]
    return int(major) if major.isdigit() else None


@pg_app.command(name="extensions",
                help=tr("Catalog of the extensions that can be allowed for a major version."))
def pg_extensions(
    version: int | None = typer.Option(
        None, "--version", "-v",
        help=tr("PostgreSQL major version. Omitted: default version of the catalog "
                "(`cetic db pg versions`)."),
    ),
) -> None:
    from cetic import config

    if version is None:
        version = _default_pg_major()
    params = {"version": version} if version is not None else None
    try:
        cat = client.get("/v1/db/pg/extensions", params=params)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    version = cat.get("version", version)
    if config.get_output() in ("json", "yaml"):
        render_one(cat, title=tr("PostgreSQL {version} extensions").format(version=version))
        return
    rows = [
        {"name": e["name"], "description": e.get("description", ""),
         "requires": _join(e.get("requires")),
         "preload": tr("yes") if e.get("requires_preload") else "-",
         "single": tr("yes") if e.get("single_database") else "-"}
        for e in cat.get("extensions", [])
    ]
    render_list(rows, title=tr("Allowable extensions: PostgreSQL {version} ({count})").format(
                    version=version, count=len(rows)),
                columns=[("name", tr("Extension")), ("description", tr("Description")),
                         ("requires", tr("Depends on")), ("preload", tr("To preload")),
                         ("single", tr("Single database"))])
    rprint(tr("Preloadable libraries (--preload): {names}").format(
        names=_join(cat.get("preload_libraries"))))
    rprint(tr("Creatable directly, without allowing: {names}").format(
        names=_join(cat.get("direct_extensions"))))


def _is_transient(e: Exception) -> bool:
    """Erreur passagère qui ne doit pas interrompre l'attente."""
    if isinstance(e, client.APIError):
        return e.status_code == 429 or e.status_code >= 500
    return isinstance(e, httpx.TransportError)


def _wait_extensions_applied(db_id: str, timeout_s: int) -> dict:
    """Interroge l'instance jusqu'à `applied`. Une erreur passagère (5xx, 429,
    réseau) est retentée jusqu'au délai ; une erreur client (404, 403) arrête."""
    import time

    deadline = time.monotonic() + timeout_s
    d: dict = {}
    while True:
        try:
            d = client.get(f"/v1/db/pg/{db_id}")
        except (client.APIError, httpx.TransportError) as e:
            if not _is_transient(e) or time.monotonic() > deadline:
                raise
        else:
            if d.get("extensions_status") == "applied":
                return d
            if time.monotonic() > deadline:
                raise TimeoutError(d.get("error_message") or tr("still being applied"))
        time.sleep(_EXT_WAIT_INTERVAL_S)


@pg_app.command(name="extensions-set", help=tr(
    "Allow extensions on a PostgreSQL instance.\n\n"
    "An omitted option leaves the setting unchanged. An extension still installed "
    "in a database cannot be removed: drop it first (DROP EXTENSION)."))
def pg_extensions_set(
    db_id: str = typer.Argument(...),
    allow: list[str] | None = typer.Option(
        None, "--allow",
        help=tr("Allowed extension (repeatable). Replaces the list; also list its "
                "dependencies."),
    ),
    clear_allowed: bool = typer.Option(
        False, "--clear-allowed", help=tr("Remove all the allowed extensions."),
    ),
    preload: list[str] | None = typer.Option(
        None, "--preload",
        help=tr("Preloaded library (repeatable, e.g. pg_cron). Replaces the list; restarts "
                "the instance."),
    ),
    clear_preload: bool = typer.Option(
        False, "--clear-preload", help=tr("Remove all the preloaded libraries."),
    ),
    cron_database: str | None = typer.Option(
        None, "--cron-database",
        help=tr("Database where pg_cron runs its jobs (pg_cron must be preloaded)."),
    ),
    clear_cron_database: bool = typer.Option(
        False, "--clear-cron-database",
        help=tr("Remove the pg_cron database (platform default value)."),
    ),
    wait: bool = typer.Option(False, "--wait", help=tr("Wait until the settings are applied.")),
    timeout: int = typer.Option(1200, "--timeout", help=tr("Timeout of --wait, in seconds.")),
    yes: bool = typer.Option(
        False, "--yes", "-y", help=tr("Do not ask to confirm the restart.")),
) -> None:
    from cetic import config

    structured = config.get_output() in ("json", "yaml")
    if allow and clear_allowed:
        rprint("[red]" + tr("Error: --allow and --clear-allowed are mutually exclusive.")
               + "[/red]")
        raise typer.Exit(2)
    if preload and clear_preload:
        rprint("[red]" + tr("Error: --preload and --clear-preload are mutually exclusive.")
               + "[/red]")
        raise typer.Exit(2)
    if cron_database is not None and clear_cron_database:
        rprint("[red]" + tr(
            "Error: --cron-database and --clear-cron-database are mutually exclusive.")
               + "[/red]")
        raise typer.Exit(2)
    body: dict = {}
    if allow or clear_allowed:
        body["allowed_extensions"] = [] if clear_allowed else list(dict.fromkeys(allow or []))
    if preload or clear_preload:
        body["preload_libraries"] = [] if clear_preload else list(dict.fromkeys(preload or []))
    if cron_database is not None or clear_cron_database:
        body["cron_database"] = None if clear_cron_database else cron_database
    if not body:
        rprint(tr("Nothing to change: give --allow, --preload or --cron-database."))
        return
    if "preload_libraries" in body and not yes and not typer.confirm(
        tr("Changing the preloaded libraries restarts the instance (one replica at a time; "
           "short interruption without a replica). Continue?")
    ):
        raise typer.Abort()
    try:
        d = client.patch(f"/v1/db/pg/{db_id}/extensions", json=body)
    except client.APIError as e:
        rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
        raise typer.Exit(1)
    if wait and d.get("extensions_status") != "applied":
        if not structured:
            rprint(tr("Applying the settings…"))
        try:
            d = _wait_extensions_applied(db_id, timeout)
        except TimeoutError as e:
            rprint("[yellow]" + tr("Settings accepted but not applied yet: {reason}").format(
                reason=e) + "[/yellow]")
            raise typer.Exit(1)
        except client.APIError as e:
            rprint("[red]" + tr("Error: {message}").format(message=e.detail) + "[/red]")
            raise typer.Exit(1)
        except httpx.TransportError as e:
            rprint("[red]" + tr("Error: API unreachable ({reason}).").format(reason=e) + "[/red]")
            raise typer.Exit(1)
    if structured:
        render_one(d, title=tr("Instance {id}").format(id=db_id))
        return
    rprint("[green]✓[/green] " + tr(
        "Allowed extensions: {allowed} · preloaded: {preloaded} · state: {state}").format(
            allowed=_join(d.get("allowed_extensions")),
            preloaded=_join(d.get("preload_libraries")),
            state=d.get("extensions_status", "-")))
    if d.get("extensions_status") == "applied" and d.get("allowed_extensions"):
        rprint(tr("The owner of a database can now run CREATE EXTENSION."))
