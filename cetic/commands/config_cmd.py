"""cetic config: get, set, view."""

import os

import typer
from rich import print as rprint
from rich.table import Table

from cetic import config, i18n
from cetic.i18n import tr

app = typer.Typer(help=tr("CETIC Cloud CLI configuration"))

SETTABLE_KEYS = {
    "region": tr("Stored region ({values}), not applied by the commands yet").format(
        values=", ".join(config.VALID_REGIONS)),
    "output": tr("Output format ({values})").format(values=", ".join(config.VALID_OUTPUTS)),
    "lang": tr("CLI language ({values}), English by default").format(
        values=", ".join(config.VALID_LANGS)),
    "api_url": tr("API URL (development only)"),
}


@app.command(help=tr("Show the whole current configuration."))
def view() -> None:
    table = Table(title=tr("CETIC Cloud configuration"))
    table.add_column(tr("Key"), style="cyan")
    table.add_column(tr("Value"), style="white")
    table.add_column(tr("Source"), style="dim")

    for key, val in config.view_all().items():
        source = "env" if os.environ.get(f"CCP_{key.upper()}") else tr("file")
        table.add_row(key, val or "[dim]-[/dim]", source)

    rprint(table)


_SECRETES = {"api_key", "refresh_token"}


@app.command(help=tr("Show the value of a configuration key (token masked unless --reveal)."))
def get(
    key: str = typer.Argument(..., help=tr("Configuration key")),
    reveal: bool = typer.Option(False, "--reveal", help=tr("Show a secret value in clear text")),
) -> None:
    val = config.get(key)
    if val is None:
        rprint("[yellow]" + tr("Key '{key}' is not set.").format(key=key) + "[/yellow]")
        raise typer.Exit(1)
    # Le jeton s'affichait en clair (historique du terminal, partage d'écran) :
    # masqué comme dans `config view` (`***`).
    if key in _SECRETES and not reveal:
        rprint("*** [dim]" + tr("(masked: use --reveal to show it)") + "[/dim]")
        return
    rprint(val)


@app.command(name="set", help=tr("Set a configuration value."))
def set_cmd(
    key: str = typer.Argument(..., help=tr("Configuration key")),
    value: str = typer.Argument(..., help=tr("Value")),
) -> None:
    if key not in SETTABLE_KEYS:
        rprint("[red]" + tr("Unknown key: '{key}'. Valid keys: {keys}").format(
            key=key, keys=", ".join(SETTABLE_KEYS)) + "[/red]")
        raise typer.Exit(1)

    accepted = {
        "region": (config.VALID_REGIONS, tr("Invalid region. Accepted values: {values}")),
        "output": (config.VALID_OUTPUTS, tr("Invalid format. Accepted values: {values}")),
        "lang": (config.VALID_LANGS, tr("Invalid language. Accepted values: {values}")),
    }
    if key in accepted and value not in accepted[key][0]:
        values, message = accepted[key]
        rprint("[red]" + message.format(values=", ".join(values)) + "[/red]")
        raise typer.Exit(1)

    config.set_value(key, value)
    rprint(f"[green]{key}[/green] -> {value}")
    if key == "lang":
        # Les messages suivants sont dans la nouvelle langue.
        i18n.reset()
        rprint("[dim]" + tr("The CLI now speaks English. CCP_LANG overrides this setting.")
               + "[/dim]")
    elif key == "region":
        # Enregistrée mais lue par aucune commande : le dire plutôt que laisser
        # croire qu'elle s'applique.
        rprint("[yellow]" + tr("The commands do not read this region yet: pass --region.")
               + "[/yellow]")
