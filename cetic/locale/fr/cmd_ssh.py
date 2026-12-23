"""French messages for cetic/commands/ssh.py."""

MESSAGES: dict[str, str] = {
    'Error: {detail}':
        'Erreur : {detail}',
    '[red]No bastion available.[/red] Create one with [cyan]cetic bastion create --name <name> --region <region> --vpc <vpc>[/cyan], or give a host with [cyan]--bastion[/cyan].':
        '[red]Aucun bastion disponible.[/red] Créez-en un avec [cyan]cetic bastion create --name <nom> --region <région> --vpc <vpc>[/cyan], ou précisez un hôte via [cyan]--bastion[/cyan].',
    '[red]No bastion serves the VPC of target {target}.[/red]\nCreate a bastion in this VPC, add this VPC to an existing bastion, or pass [cyan]--bastion <host>[/cyan].':
        '[red]Aucun bastion ne dessert le VPC de la cible {target}.[/red]\nCréez un bastion dans ce VPC, ajoutez ce VPC à un bastion existant, ou précisez [cyan]--bastion <hôte>[/cyan].',
    '[red]Several bastions are available and none can be identified as reaching "{target}".[/red]\nPass [cyan]--bastion <host>[/cyan]. Bastions: {hosts}':
        '[red]Plusieurs bastions disponibles et impossible de déterminer lequel atteint « {target} ».[/red]\nPrécisez [cyan]--bastion <hôte>[/cyan]. Bastions : {hosts}',
    'Error: `{name}` was not found in the PATH.':
        'Erreur : `{name}` est introuvable dans le PATH.',
    'Error: could not generate the ephemeral key.':
        'Erreur : impossible de générer la clé éphémère.',
    'Error: certificate signature refused: {detail}':
        'Erreur : signature du certificat refusée : {detail}',
    'Error: the platform returned no certificate.':
        "Erreur : la plateforme n'a pas renvoyé de certificat.",
    ', serial number {serial}':
        ', n° de série {serial}',
    'Private IP address of the instance to reach (bastion access enabled). The certificate is only valid for this address.':
        "Adresse IP privée de l'instance à atteindre (accès bastion activé). Le certificat n'est valable que pour cette adresse.",
    'Login user on the target.':
        'Utilisateur de connexion sur la cible.',
    'Bastion host to go through. Defaults to the bastion that serves the VPC of the target.':
        'Hôte du bastion à emprunter. Par défaut, le bastion qui dessert le VPC de la cible.',
    'Lifetime of the ephemeral SSH certificate, in seconds.':
        'Durée de vie du certificat SSH éphémère, en secondes.',
    'Error: --ttl must be a positive integer.':
        'Erreur : --ttl doit être un entier positif.',
    'Secure SSH access to [cyan]{target}[/cyan] through bastion [cyan]{bastion}[/cyan] (certificate valid {ttl}s{serial}).':
        'Accès SSH sécurisé vers [cyan]{target}[/cyan] via le bastion [cyan]{bastion}[/cyan] (certificat valable {ttl}s{serial}).',
    'Source. Remote = TARGET:path (e.g. 10.0.1.42:/etc/hosts), otherwise a local path.':
        'Source. Distante = TARGET:chemin (ex 10.0.1.42:/etc/hosts), sinon chemin local.',
    'Destination. Remote = TARGET:path, otherwise a local path.':
        'Destination. Distante = TARGET:chemin, sinon chemin local.',
    'Copy directories recursively (enabled automatically when the local source is a directory).':
        'Copier récursivement les répertoires (auto-activé si la source locale est un répertoire).',
    'Bastion host to go through. Defaults to the bastion of the VPC of the target.':
        'Hôte du bastion à emprunter. Par défaut, le bastion du VPC de la cible.',
    '[red]Error: exactly one end must be remote ([cyan]TARGET:path[/cyan] format).[/red]\nExamples: [cyan]cetic scp ./f 10.0.1.42:/tmp/[/cyan] (upload) or [cyan]cetic scp 10.0.1.42:/etc/hosts ./[/cyan] (download).':
        '[red]Erreur : exactement une extrémité doit être distante (format [cyan]TARGET:chemin[/cyan]).[/red]\nExemples : [cyan]cetic scp ./f 10.0.1.42:/tmp/[/cyan] (upload) ou [cyan]cetic scp 10.0.1.42:/etc/hosts ./[/cyan] (download).',
    'Secure transfer through bastion [cyan]{bastion}[/cyan] to target [cyan]{target}[/cyan] (certificate valid {ttl}s{serial}).':
        'Transfert sécurisé via le bastion [cyan]{bastion}[/cyan] vers la cible [cyan]{target}[/cyan] (certificat valable {ttl}s{serial}).',
    'Open a secure SSH session to a private target through the bastion.\n\nAn ephemeral key pair is generated locally, signed by the platform (short-lived certificate), then used to connect through the bastion. No static key is deployed.\n\nExamples:\n\n    cetic ssh 10.0.1.42\n\n    cetic ssh web-01 --login ubuntu --ttl 600\n\n    cetic ssh 10.0.1.42 --bastion bastion.par.cloud.cetic-group.com':
        "Ouvre une session SSH sécurisée vers une cible privée via le bastion.\n\nUne paire de clés éphémère est générée localement, signée par la plateforme (certificat à courte durée de vie), puis utilisée pour se connecter à travers le bastion. Aucune clé statique n'est déployée.\n\nExemples :\n\n    cetic ssh 10.0.1.42\n\n    cetic ssh web-01 --login ubuntu --ttl 600\n\n    cetic ssh 10.0.1.42 --bastion bastion.par.cloud.cetic-group.com",
    'Copy files or directories to or from a private target through the bastion.\n\nExactly one of the two ends must be remote, in the `TARGET:path` format (TARGET = private IP address of the instance, bastion access enabled).\n\nExamples:\n\n    cetic scp ./app.tar 10.0.1.42:/srv/            # upload\n\n    cetic scp 10.0.1.42:/var/log/app ./logs -r     # recursive download\n\n    cetic scp ./site 10.0.1.42:/var/www -r         # recursive upload':
        "Copie des fichiers ou répertoires vers ou depuis une cible privée via le bastion.\n\nExactement une des deux extrémités doit être distante, au format `TARGET:chemin` (TARGET = adresse IP privée de l'instance, accès bastion activé).\n\nExemples :\n\n    cetic scp ./app.tar 10.0.1.42:/srv/            # upload\n\n    cetic scp 10.0.1.42:/var/log/app ./logs -r     # download récursif\n\n    cetic scp ./site 10.0.1.42:/var/www -r         # upload récursif",
}
