"""cetic — CETIC Cloud Platform CLI.

Usage:
  cetic auth login --sso github
  cetic auth whoami
  cetic config view
  cetic config set region PAR
  cetic region list
  cetic key add --name "dev" --file ~/.ssh/id_ed25519.pub
  cetic key list
  cetic key delete <id>
  cetic registry create -n myreg -r RNN              # private by default
  cetic registry create -n pub -r RNN --public --no-private
  cetic registry update myreg --public               # toggle exposure live
  cetic registry login myreg
  cetic registry repos myreg --all
  cetic registry user add myreg --username ci
  cetic monitor alert rule list --workspace prod

Environment variables:
  CCP_API_KEY    API key (Bearer token)
  CCP_REGION     stored region, not read by the commands yet
  CCP_OUTPUT     output format (table | json | yaml)
  CCP_LANG       CLI language: en (default) or fr
  CCP_API_URL    API URL override
"""

import typer
from rich import print as rprint

from cetic import __version__
from cetic.i18n import tr
from cetic.commands import (
    api_key,
    appgw,
    auth,
    bastion,
    billing,
    bucket,
    completion,
    config_cmd,
    container,
    db,
    dns,
    email,
    iam,
    ip,
    k8s,
    key,
    lb,
    member,
    monitor,
    org,
    quota,
    region,
    registry,
    scale_set,
    schedule,
    secret,
    service_account,
    ssh,
    support,
    tag,
    template,
    vm,
    volume,
    vpc,
    vpc_peering,
    vnet_peering,
    vpn,
)

app = typer.Typer(
    name="cetic",
    help="CETIC Cloud Platform CLI. Deep infrastructure. Endless possibilities.",
    no_args_is_help=True,
    rich_markup_mode="rich",
    # `-h` en plus de `--help` partout (Click propage help_option_names aux sous-commandes).
    context_settings={"help_option_names": ["-h", "--help"]},
)

app.add_typer(auth.app, name="auth")
app.add_typer(config_cmd.app, name="config")
app.add_typer(region.app, name="region")
app.add_typer(key.app, name="key")
app.add_typer(container.app, name="container")
app.add_typer(vm.app, name="vm")
app.add_typer(vpc.app, name="vpc")
app.add_typer(vpc_peering.app, name="vpc-peering")
app.add_typer(vnet_peering.app, name="vnet-peering")
app.add_typer(volume.app, name="volume")
app.add_typer(bucket.app, name="bucket")
app.add_typer(lb.app, name="lb")
app.add_typer(appgw.app, name="appgw")
app.add_typer(ip.app, name="ip")
app.add_typer(iam.app, name="iam")
app.add_typer(db.app, name="db")
app.add_typer(k8s.app, name="k8s")
app.add_typer(billing.app, name="billing")
app.add_typer(scale_set.container_app, name="ct-scale-set")
# Alias rétro-compat : `cetic scale-set` reste accepté (renommé en ct-scale-set).
app.add_typer(scale_set.container_app, name="scale-set", hidden=True)
app.add_typer(scale_set.vm_app, name="vm-scale-set")
app.add_typer(schedule.app, name="schedule")
app.add_typer(secret.app, name="secret")
app.add_typer(service_account.app, name="service-account")
app.add_typer(template.app, name="template")
app.add_typer(api_key.app, name="api-key")
app.add_typer(member.app, name="member")
app.add_typer(support.app, name="support")
app.add_typer(org.app, name="org")
app.add_typer(quota.app, name="quota")
app.add_typer(registry.app, name="registry")
app.add_typer(tag.app, name="tag")
app.add_typer(bastion.app, name="bastion")
app.add_typer(vpn.app, name="vpn")
app.add_typer(dns.app, name="dns")
app.add_typer(email.app, name="email")
app.add_typer(monitor.app, name="monitor")

# Commandes de premier niveau (PAS sous une sous-app) : accès et transfert
# sécurisés vers une cible privée via le bastion.
app.command(name="completion", help=completion.HELP)(completion.completion)
app.command(name="ssh", help=ssh.SSH_HELP)(ssh.ssh)
app.command(name="scp", help=ssh.SCP_HELP)(ssh.scp)


def version_callback(value: bool) -> None:
    if value:
        rprint(f"cetic version [bold cyan]{__version__}[/bold cyan]")
        raise typer.Exit()


@app.callback(help="CETIC Cloud Platform CLI")
def main(
    version: bool = typer.Option(  # noqa: FBT001
        False,
        "--version",
        "-v",
        help=tr("Show the version and exit."),
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    pass


if __name__ == "__main__":
    app()
