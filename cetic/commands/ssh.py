"""cetic ssh / cetic scp — accès et transfert sécurisés vers une cible privée.

Flux « zéro clé statique » (commun aux deux commandes) :
  1. génération d'une paire ed25519 éphémère locale (jetable) ;
  2. signature de la clé publique par l'autorité de certification de la
     plateforme → certificat SSH à durée de vie courte ;
  3. résolution du bastion qui **dessert le VPC de la cible** (ou bastion
     explicite) ;
  4. connexion `ssh`/`scp` à travers le bastion, qui relaie vers la cible.

Aucune clé n'est déposée sur la cible : le certificat éphémère est nettoyé en
fin de session.
"""
from __future__ import annotations

import ipaddress
import shutil
import subprocess
import tempfile
from pathlib import Path

import typer
from rich import print as rprint

from cetic import client
from cetic.i18n import tr

# Statuts de bastion considérés comme utilisables.
_USABLE_STATUS = (None, "active", "running")


# ── Résolution du bastion (VPC-aware) ────────────────────────────────────────
def _parse_ip(target: str) -> ipaddress._BaseAddress | None:
    """Retourne l'adresse IP si `target` en est une, sinon None."""
    try:
        return ipaddress.ip_address(target.strip())
    except ValueError:
        return None


def _cidr_contains(cidr: str | None, ip: ipaddress._BaseAddress) -> bool:
    if not cidr:
        return False
    try:
        return ip in ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return False


def _bastion_vpc_ids(b: dict) -> set[str]:
    """Ensemble des VPC desservis par un bastion (primaire + secondaires)."""
    ids = {str(x) for x in (b.get("vpc_ids") or [])}
    if b.get("vpc_id"):
        ids.add(str(b["vpc_id"]))
    return ids


def _resolve_target_vpc_ids(ip: ipaddress._BaseAddress) -> set[str]:
    """VPC dont un CIDR (VPC ou VNet) contient `ip`.

    Essaie d'abord le bloc CIDR du VPC (1 seul appel), puis se rabat sur les
    CIDR des VNets de chaque VPC (les VPC legacy n'ont pas de bloc). Best-effort :
    toute erreur réseau → ensemble vide (la sélection retombe sur l'ambiguïté)."""
    try:
        vpcs = client.get("/v1/vpcs")
    except client.APIError:
        return set()
    matches = {str(v["id"]) for v in vpcs if _cidr_contains(v.get("cidr"), ip)}
    if matches:
        return matches
    for v in vpcs:
        try:
            vnets = client.get(f"/v1/vpcs/{v['id']}/vnets")
        except client.APIError:
            continue
        if any(_cidr_contains(n.get("cidr"), ip) for n in vnets):
            matches.add(str(v["id"]))
    return matches


def _resolve_bastion_host(explicit: str | None, target: str) -> str:
    """Résout l'hôte du bastion à emprunter pour atteindre `target`.

    - `explicit` fourni → tel quel.
    - Un seul bastion → on l'utilise.
    - Plusieurs bastions → on choisit celui qui **dessert le VPC de la cible**
      (résolu via l'IP de la cible). Si on ne peut pas trancher, on demande
      explicitement `--bastion` plutôt que d'en dialer un à l'aveugle (cause
      historique du « connexion à la cible impossible »).
    """
    if explicit:
        return explicit

    try:
        bastions = client.get("/v1/bastions")
    except client.APIError as e:
        rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]")
        raise typer.Exit(1) from e

    usable = [
        b for b in bastions
        if b.get("endpoint_host") and b.get("status") in _USABLE_STATUS
    ]
    if not usable:
        usable = [b for b in bastions if b.get("endpoint_host")]

    if not usable:
        rprint(tr(
            "[red]No bastion available.[/red] Create one with "
            "[cyan]cetic bastion create --name <name> --region <region> "
            "--vpc <vpc>[/cyan], or give a host with [cyan]--bastion[/cyan]."
        ))
        raise typer.Exit(1)

    if len(usable) == 1:
        return usable[0]["endpoint_host"]

    # Plusieurs bastions : router vers celui du VPC de la cible.
    ip = _parse_ip(target)
    if ip is not None:
        target_vpcs = _resolve_target_vpc_ids(ip)
        if target_vpcs:
            matching = [b for b in usable if _bastion_vpc_ids(b) & target_vpcs]
            if matching:
                return matching[0]["endpoint_host"]
            rprint(tr(
                "[red]No bastion serves the VPC of target {target}.[/red]\n"
                "Create a bastion in this VPC, add this VPC to an existing "
                "bastion, or pass [cyan]--bastion <host>[/cyan]."
            ).format(target=target))
            raise typer.Exit(1)

    hosts = ", ".join(b["endpoint_host"] for b in usable)
    rprint(tr(
        "[red]Several bastions are available and none can be identified as "
        "reaching \"{target}\".[/red]\n"
        "Pass [cyan]--bastion <host>[/cyan]. Bastions: {hosts}"
    ).format(target=target, hosts=hosts))
    raise typer.Exit(1)


# ── Certificat éphémère ──────────────────────────────────────────────────────
def _require_bin(name: str) -> str:
    found = shutil.which(name)
    if not found:
        rprint("[red]" + tr("Error: `{name}` was not found in the PATH.").format(name=name)
               + "[/red]")
        raise typer.Exit(1)
    return found


def _mint_ephemeral_cert(
    tmpdir: str, *, target: str, login: str, ttl: int
) -> tuple[Path, Path, int | None]:
    """Génère une paire éphémère + récupère un certificat signé par la plateforme.

    Retourne `(key_path, cert_path, serial)` ; le numéro de série est celui à
    passer à `cetic bastion revoke --serial`. Lève `typer.Exit` en cas d'échec.
    """
    keygen_bin = _require_bin("ssh-keygen")
    key_path = Path(tmpdir) / "id"
    cert_path = Path(tmpdir) / "id-cert.pub"

    gen = subprocess.run(  # noqa: S603
        [keygen_bin, "-t", "ed25519", "-N", "", "-q",
         "-C", "cetic-ephemeral", "-f", str(key_path)],
        capture_output=True, text=True,
    )
    if gen.returncode != 0:
        rprint(
            "[red]" + tr("Error: could not generate the ephemeral key.") + "[/red]\n"
            f"[dim]{gen.stderr.strip()}[/dim]"
        )
        raise typer.Exit(1)

    public_key = (key_path.with_suffix(".pub")).read_text(encoding="utf-8").strip()
    try:
        signed = client.post("/v1/ssh/sign", json={
            "public_key": public_key,
            "target": target,
            "login": login,
            "ttl_seconds": ttl,
        })
    except client.APIError as e:
        rprint("[red]" + tr("Error: certificate signature refused: {detail}").format(
            detail=e.detail) + "[/red]")
        raise typer.Exit(1) from e

    certificate = signed.get("certificate")
    if not certificate:
        rprint("[red]" + tr("Error: the platform returned no certificate.") + "[/red]")
        raise typer.Exit(1)
    cert_path.write_text(
        certificate if certificate.endswith("\n") else certificate + "\n",
        encoding="utf-8",
    )
    return key_path, cert_path, signed.get("serial")


def _serie(serial: int | None) -> str:
    """Numéro de série du certificat, à passer à `cetic bastion revoke
    --serial` : il n'était affiché nulle part."""
    return tr(", serial number {serial}").format(serial=serial) if serial is not None else ""


# ── cetic ssh ────────────────────────────────────────────────────────────────
SSH_HELP = tr(
    "Open a secure SSH session to a private target through the bastion.\n\n"
    "An ephemeral key pair is generated locally, signed by the platform "
    "(short-lived certificate), then used to connect through the bastion. "
    "No static key is deployed.\n\n"
    "Examples:\n\n"
    "    cetic ssh 10.0.1.42\n\n"
    "    cetic ssh web-01 --login ubuntu --ttl 600\n\n"
    "    cetic ssh 10.0.1.42 --bastion bastion.par.cloud.cetic-group.com"
)


def ssh(  # noqa: PLR0913
    target: str = typer.Argument(
        ...,
        metavar="TARGET",
        help=tr("Private IP address of the instance to reach (bastion access enabled). "
                "The certificate is only valid for this address."),
    ),
    login: str = typer.Option(
        "root", "--login", "-l", help=tr("Login user on the target.")
    ),
    bastion: str | None = typer.Option(
        None, "--bastion", "-b",
        help=tr("Bastion host to go through. Defaults to the bastion that serves "
                "the VPC of the target."),
    ),
    ttl: int = typer.Option(
        300, "--ttl", help=tr("Lifetime of the ephemeral SSH certificate, in seconds."),
    ),
) -> None:
    if ttl <= 0:
        rprint("[red]" + tr("Error: --ttl must be a positive integer.") + "[/red]")
        raise typer.Exit(1)

    ssh_bin = _require_bin("ssh")

    tmpdir = tempfile.mkdtemp(prefix="cetic-ssh-")
    try:
        # Le bastion est résolu AVANT la signature : sans bastion, aucun
        # certificat n'est émis pour rien.
        bastion_host = _resolve_bastion_host(bastion, target)
        key_path, cert_path, serial = _mint_ephemeral_cert(
            tmpdir, target=target, login=login, ttl=ttl)

        rprint("[dim]" + tr(
            "Secure SSH access to [cyan]{target}[/cyan] through bastion "
            "[cyan]{bastion}[/cyan] (certificate valid {ttl}s{serial})."
        ).format(target=target, bastion=bastion_host, ttl=ttl, serial=_serie(serial))
            + "[/dim]")

        # La cible est passée en argument `host=<TARGET>` que le bastion résout
        # côté serveur. `-t` force un PTY pour un shell interactif.
        cmd = [
            ssh_bin, "-t",
            "-i", str(key_path),
            "-o", f"CertificateFile={cert_path}",
            "-o", "IdentitiesOnly=yes",
            f"{login}@{bastion_host}",
            f"host={target}",
        ]
        completed = subprocess.run(cmd)  # noqa: S603
        raise typer.Exit(completed.returncode)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ── cetic scp ────────────────────────────────────────────────────────────────
SCP_HELP = tr(
    "Copy files or directories to or from a private target through the bastion.\n\n"
    "Exactly one of the two ends must be remote, in the `TARGET:path` format "
    "(TARGET = private IP address of the instance, bastion access enabled).\n\n"
    "Examples:\n\n"
    "    cetic scp ./app.tar 10.0.1.42:/srv/            # upload\n\n"
    "    cetic scp 10.0.1.42:/var/log/app ./logs -r     # recursive download\n\n"
    "    cetic scp ./site 10.0.1.42:/var/www -r         # recursive upload"
)


def _split_remote(arg: str) -> tuple[str, str] | None:
    """Découpe `TARGET:chemin` → (target, chemin). None si pas de partie distante.

    On exige au moins 2 caractères avant `:` pour ne pas confondre avec un
    chemin Windows (`C:\\...`), peu pertinent ici mais prudent.
    """
    idx = arg.find(":")
    if idx <= 0:
        return None
    return arg[:idx], arg[idx + 1:]


def scp(  # noqa: PLR0913
    source: str = typer.Argument(
        ...,
        metavar="SOURCE",
        help=tr("Source. Remote = TARGET:path (e.g. 10.0.1.42:/etc/hosts), "
                "otherwise a local path."),
    ),
    dest: str = typer.Argument(
        ...,
        metavar="DEST",
        help=tr("Destination. Remote = TARGET:path, otherwise a local path."),
    ),
    recursive: bool = typer.Option(
        False, "--recursive", "-r",
        help=tr("Copy directories recursively (enabled automatically when the local "
                "source is a directory)."),
    ),
    login: str = typer.Option(
        "root", "--login", "-l", help=tr("Login user on the target.")
    ),
    bastion: str | None = typer.Option(
        None, "--bastion", "-b",
        help=tr("Bastion host to go through. Defaults to the bastion of the VPC of "
                "the target."),
    ),
    ttl: int = typer.Option(
        300, "--ttl", help=tr("Lifetime of the ephemeral SSH certificate, in seconds."),
    ),
) -> None:
    if ttl <= 0:
        rprint("[red]" + tr("Error: --ttl must be a positive integer.") + "[/red]")
        raise typer.Exit(1)

    src_remote = _split_remote(source)
    dst_remote = _split_remote(dest)
    if (src_remote is None) == (dst_remote is None):
        rprint(tr(
            "[red]Error: exactly one end must be remote "
            "([cyan]TARGET:path[/cyan] format).[/red]\n"
            "Examples: [cyan]cetic scp ./f 10.0.1.42:/tmp/[/cyan] (upload) or "
            "[cyan]cetic scp 10.0.1.42:/etc/hosts ./[/cyan] (download)."
        ))
        raise typer.Exit(1)

    target = (src_remote or dst_remote)[0]  # type: ignore[index]

    # -r auto si la source locale est un répertoire.
    if dst_remote is not None and not recursive and Path(source).is_dir():
        recursive = True

    scp_bin = _require_bin("scp")

    tmpdir = tempfile.mkdtemp(prefix="cetic-scp-")
    try:
        bastion_host = _resolve_bastion_host(bastion, target)
        key_path, cert_path, serial = _mint_ephemeral_cert(
            tmpdir, target=target, login=login, ttl=ttl)

        # La cible est transmise au bastion via la variable d'environnement de
        # session `CCP_TARGET` (le sous-système sftp ne permet pas de passer un
        # argument `host=` comme le shell interactif).
        remote_arg = f"{login}@{bastion_host}:"
        if src_remote is not None:
            local = dest
            remote = f"{remote_arg}{src_remote[1]}"
            scp_args = [remote, local]
        else:
            local = source
            remote = f"{remote_arg}{dst_remote[1]}"  # type: ignore[index]
            scp_args = [local, remote]

        rprint("[dim]" + tr(
            "Secure transfer through bastion [cyan]{bastion}[/cyan] "
            "to target [cyan]{target}[/cyan] (certificate valid {ttl}s{serial})."
        ).format(bastion=bastion_host, target=target, ttl=ttl, serial=_serie(serial))
            + "[/dim]")

        cmd = [scp_bin]
        if recursive:
            cmd.append("-r")
        cmd += [
            "-i", str(key_path),
            "-o", f"CertificateFile={cert_path}",
            "-o", "IdentitiesOnly=yes",
            "-o", f"SetEnv=CCP_TARGET={target}",
            *scp_args,
        ]
        completed = subprocess.run(cmd)  # noqa: S603
        raise typer.Exit(completed.returncode)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
