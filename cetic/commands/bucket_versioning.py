"""cetic bucket versioning : versionnage d'un bucket (cetic-cloud-platform#1923).

Le versionnage est géré par la plateforme : `show` lit, `enable` active (ou
reprend), `suspend` suspend, `retention` change la durée de conservation des
versions anciennes. On ne désactive jamais : S3 ne revient pas à « jamais
versionné », un bucket versionné se suspend.

La durée n'est envoyée que par `enable --noncurrent-days` et `retention` ;
absente, la plateforme garde la valeur en place (30 jours sinon).

Deux cas effacent des versions anciennes, et la commande les fait confirmer
(`--yes` pour passer) : raccourcir la durée, et prendre en charge un
versionnage posé hors de la plateforme (souvent sans expiration), il reçoit
alors la durée demandée (30 jours sinon).

En sortie `json` / `yaml`, la réponse de l'API est rendue telle quelle et rien
d'autre n'est écrit sur stdout : un script doit pouvoir la lire.
"""
from __future__ import annotations

from typing import Any, NoReturn

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._render import render_one
from cetic.i18n import tr

versioning_app = typer.Typer(help=tr("Bucket versioning (suspend, never disable)"))

MIN_DAYS = 1
MAX_DAYS = 3650
DEFAULT_DAYS = 30

ETATS = {"Enabled": tr("Enabled"), "Suspended": tr("Suspended"), None: tr("Not enabled")}
SYNCHRO = {
    "none": "-",
    "unmanaged": tr("Set outside the platform"),
    "pending": tr("Pending"),
    "applied": tr("Applied"),
    "error": tr("Not applied"),
}


def _fail(e: client.APIError) -> NoReturn:
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
    raise typer.Exit(1)


def _structure() -> bool:
    return config.get_output() in ("json", "yaml")


def _dire(message: str) -> None:
    """Message pour un humain : jamais en sortie json/yaml, stdout doit rester lisible par un script."""
    if not _structure():
        rprint(message)


def _lire(bucket_id: str) -> dict[str, Any]:
    try:
        return client.get(f"/v1/buckets/{bucket_id}/versioning")
    except client.APIError as e:
        _fail(e)


def _afficher(cfg: dict[str, Any]) -> None:
    if _structure():
        # Charge de l'API telle quelle : clés et valeurs stables pour les scripts.
        render_one(cfg, title="")
        return
    days = cfg.get("noncurrent_version_expiration_days")
    render_one(
        {
            tr("Versioning"): ETATS.get(cfg.get("status"), cfg.get("status")),
            tr("Retention of noncurrent versions"):
                tr("{count} days").format(count=days) if days else "-",
            tr("Synchronization"): SYNCHRO.get(cfg.get("sync_status"), cfg.get("sync_status")),
        },
        title=tr("Versioning"),
    )
    if cfg.get("error_message"):
        rprint(f"[yellow]⚠ {cfg['error_message']}[/yellow]")
    if cfg.get("sync_status") == "unmanaged":
        rprint("[dim]" + tr(
            "Versioning set outside the platform. Taking it over (first `enable` or "
            "`suspend`) sets a retention of noncurrent versions ({days} days by default) "
            "and erases the oldest ones.").format(days=DEFAULT_DAYS) + "[/dim]")
    elif cfg.get("sync_status") == "pending":
        rprint("[dim]" + tr("Being applied: `cetic bucket versioning show` to follow.") + "[/dim]")


def _confirmer(courant: dict[str, Any], days: int | None, yes: bool) -> None:
    """Fait confirmer les deux cas qui effacent des versions anciennes."""
    if yes:
        return
    if courant.get("sync_status") == "unmanaged":
        # Posé hors plateforme : en général sans expiration, les versions anciennes
        # sont gardées sans limite. La prise en charge pose une durée.
        pose = days if days is not None else DEFAULT_DAYS
        question = tr(
            "This versioning was set outside the platform: its noncurrent versions may be "
            "kept without limit. Taking it over sets a retention of {days} days, and "
            "noncurrent versions older than {days} days will be erased. Continue?"
        ).format(days=pose)
    else:
        avant = courant.get("noncurrent_version_expiration_days")
        if days is None or not avant or days >= avant:
            return
        question = tr(
            "Shorten the retention from {before} to {days} days? "
            "Noncurrent versions older than {days} days will be erased."
        ).format(before=avant, days=days)
    # Sur stderr : la sortie json/yaml reste lisible même si la question est posée.
    if not typer.confirm(question, err=True):
        raise typer.Abort()


def _ecrire(bucket_id: str, status: str, days: int | None) -> dict[str, Any]:
    body: dict[str, Any] = {"status": status}
    if days is not None:
        body["noncurrent_version_expiration_days"] = days
    try:
        return client.put(f"/v1/buckets/{bucket_id}/versioning", json=body)
    except client.APIError as e:
        rprint(f"[red]{e.detail}[/red]")
        if e.status_code == 502:
            _apres_502(bucket_id)
        raise typer.Exit(1)


def _apres_502(bucket_id: str) -> None:
    """Un 502 a plusieurs causes : réglage enregistré mais pas appliqué (la
    plateforme réessaie), rien d'enregistré (état du stockage illisible), ou
    passerelle en échec avant ou après l'enregistrement. Seul le premier cas se
    reconnaît à l'état relu ; dans les autres, on ne sait pas : on le dit, et
    relancer reste sans risque (l'écriture est idempotente)."""
    try:
        cfg = client.get(f"/v1/buckets/{bucket_id}/versioning")
    except client.APIError:
        cfg = {}
    if cfg.get("sync_status") == "error":
        rprint("[dim]" + tr("The setting is stored but not applied yet: the platform retries "
                           "on its own. `cetic bucket versioning show` to follow.") + "[/dim]")
    else:
        rprint("[dim]" + tr("The setting is not confirmed: check with "
                           "`cetic bucket versioning show` before running again.") + "[/dim]")


@versioning_app.command("show", help=tr("Show the versioning state of the bucket."))
def show(bucket_id: str = typer.Argument(..., help=tr("Bucket UUID"))) -> None:
    _afficher(_lire(bucket_id))


OPTION_YES = tr("Do not ask to confirm a shorter retention or taking over a versioning set "
                "outside the platform")


@versioning_app.command("enable", help=tr("Enable versioning (or resume it if suspended)."))
def enable(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    noncurrent_days: int | None = typer.Option(
        None, "--noncurrent-days", "-d", min=MIN_DAYS, max=MAX_DAYS,
        help=tr("Retention of noncurrent versions, in days (default: current value, "
                "otherwise 30)"),
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help=OPTION_YES),
) -> None:
    _confirmer(_lire(bucket_id), noncurrent_days, yes)
    cfg = _ecrire(bucket_id, "Enabled", noncurrent_days)
    _dire("[green]✓[/green] " + tr("Versioning enabled."))
    _afficher(cfg)


@versioning_app.command("suspend", help=tr(
    "Suspend versioning: no new versions, the old ones stay.\n\n"
    "The retention is not changed."))
def suspend(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    yes: bool = typer.Option(False, "--yes", "-y", help=OPTION_YES),
) -> None:
    _confirmer(_lire(bucket_id), None, yes)
    cfg = _ecrire(bucket_id, "Suspended", None)
    _dire("[green]✓[/green] " + tr("Versioning suspended."))
    _afficher(cfg)


@versioning_app.command("retention", help=tr(
    "Change the retention of noncurrent versions, without changing the state.\n\n"
    "A suspended bucket stays suspended."))
def retention(
    bucket_id: str = typer.Argument(..., help=tr("Bucket UUID")),
    days: int = typer.Option(
        ..., "--days", "-d", min=MIN_DAYS, max=MAX_DAYS,
        help=tr("Retention of noncurrent versions, in days"),
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help=OPTION_YES),
) -> None:
    courant = _lire(bucket_id)
    status = courant.get("status")
    if status not in ("Enabled", "Suspended"):
        rprint("[red]" + tr("This bucket was never versioned: enable it with "
                          "`cetic bucket versioning enable --noncurrent-days N`.") + "[/red]")
        raise typer.Exit(1)
    _confirmer(courant, days, yes)
    cfg = _ecrire(bucket_id, status, days)
    _dire("[green]✓[/green] " + tr("Retention of noncurrent versions: {days} days.").format(
        days=days))
    _afficher(cfg)
