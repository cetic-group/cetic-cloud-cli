"""French messages for cetic/commands/bastion.py."""

MESSAGES: dict[str, str] = {
    'CETIC Cloud SSH bastion (secure SSH access)':
        'Bastion SSH CETIC Cloud (accès SSH sécurisé)',
    'VPCs covered by a bastion':
        'VPC couverts par un bastion',
    'Access denied: insufficient rights to manage the bastion.':
        'Accès refusé : droits insuffisants pour gérer le bastion.',
    'Bastion not found.':
        'Bastion introuvable.',
    'Conflict: {detail}':
        'Conflit : {detail}',
    'Invalid data: {detail}':
        'Données invalides : {detail}',
    'Too many requests: rate limit exceeded. Try again in a few seconds.':
        'Trop de requêtes : limite de débit dépassée. Réessayez dans quelques secondes.',
    'Server error ({status}). Try again later.':
        'Erreur serveur ({status}). Réessayez plus tard.',
    'HTTP error {status}':
        'Erreur HTTP {status}',
    'Error: {detail}':
        'Erreur : {detail}',
    'List the SSH bastions of the current organization.':
        "Liste les bastions SSH de l'organisation courante.",
    'SSH bastions ({count})':
        'Bastions SSH ({count})',
    'Name':
        'Nom',
    'Region':
        'Région',
    'Status':
        'Statut',
    'Host':
        'Hôte',
    'Details of an SSH bastion.':
        "Détail d'un bastion SSH.",
    'Bastion ID':
        'ID du bastion',
    'Create an SSH bastion in a VPC.\n\nThe bastion exposes a single, auditable SSH entry point to the private resources of the VPC. Once it is `active`, open a session with `cetic ssh <TARGET> --bastion <host>`.':
        "Crée un bastion SSH dans un VPC.\n\nLe bastion expose un point d'entrée SSH unique et auditable vers les ressources privées du VPC. Une fois `active`, ouvrez une session avec `cetic ssh <CIBLE> --bastion <hôte>`.",
    'Bastion name':
        'Nom du bastion',
    'Region (e.g. RNN, PAR, ABJ)':
        'Région (ex : RNN, PAR, ABJ)',
    'ID of the VPC where the bastion is deployed':
        'ID du VPC où déployer le bastion',
    'Sizing plan: small | medium | large (see `cetic bastion plans`).':
        'Plan de dimensionnement : small | medium | large (cf. `cetic bastion plans`).',
    'Bastion created: [bold]{name}[/bold] ([dim]{id}[/dim], status {status})':
        'Bastion créé : [bold]{name}[/bold] ([dim]{id}[/dim], statut {status})',
    'Host: [cyan]{host}[/cyan]:':
        'Hôte : [cyan]{host}[/cyan]:',
    'List the sizing plans of the SSH bastion (small/medium/large).':
        'Liste les plans de dimensionnement du Bastion SSH (small/medium/large).',
    'SSH bastion plans':
        'Plans Bastion SSH',
    'Delete an SSH bastion (irreversible).':
        'Supprime un bastion SSH (irréversible).',
    'Skip the confirmation.':
        'Ne demande pas de confirmation.',
    'Delete bastion {id}? This action is irreversible.':
        'Supprimer le bastion {id} ? Cette action est irréversible.',
    'Bastion deleted.':
        'Bastion supprimé.',
    'List the VPCs covered by a bastion.':
        'Liste les VPC couverts par un bastion.',
    'Bastion ID.':
        'ID du bastion.',
    'Covered VPCs ({count})':
        'VPC couverts ({count})',
    'Network':
        'Réseau',
    'Add (hot-plug) a VPC to the coverage of a bastion.':
        "Ajoute (hot-plug) un VPC à la couverture d'un bastion.",
    'ID of the VPC to cover.':
        'ID du VPC à couvrir.',
    'VPC added to the coverage: [bold]{name}[/bold] ([dim]{id}[/dim])':
        'VPC ajouté à la couverture : [bold]{name}[/bold] ([dim]{id}[/dim])',
    'Remove a VPC from the coverage of a bastion.':
        "Retire un VPC de la couverture d'un bastion.",
    'ID of the VPC to remove.':
        'ID du VPC à retirer.',
    'Remove VPC {vpc} from the coverage of bastion {bastion}?':
        'Retirer le VPC {vpc} de la couverture du bastion {bastion} ?',
    'VPC removed from the coverage.':
        'VPC retiré de la couverture.',
    'Attach a public IP to a bastion.\n\nWithout `--public-ip`, an available public IP of the bastion region is allocated automatically. The bastion host switches to this IP.':
        "Attache une IP publique à un bastion.\n\nSans `--public-ip`, une IP publique disponible de la région du bastion est allouée automatiquement. L'hôte du bastion bascule sur cette IP.",
    'ID of an existing public IP to attach (otherwise an available IP of the region is allocated automatically).':
        "ID d'une IP publique existante à attacher (sinon une IP disponible de la région est allouée automatiquement).",
    'Public IP attached: [cyan]{address}[/cyan]':
        'IP publique attachée : [cyan]{address}[/cyan]',
    'Detach the public IP of a bastion.\n\nThe host switches back to the private address; the IP goes back to the pool.':
        "Détache l'IP publique d'un bastion.\n\nL'hôte rebascule sur l'adresse privée ; l'IP est rendue au pool.",
    'Detach the public IP of bastion {id}?':
        "Détacher l'IP publique du bastion {id} ?",
    'Public IP detached.':
        'IP publique détachée.',
    'Show the public key of the SSH certificate authority.\n\nThe `user` CA signs the ephemeral client certificates (see `cetic ssh`); the `host` CA signs the host certificates. Add the `host` key to your `known_hosts` (`@cert-authority` directive) to check the identity of the bastion without TOFU.':
        "Affiche la clé publique de l'autorité de certification SSH.\n\nLa CA `user` signe les certificats clients éphémères (cf. `cetic ssh`) ; la CA `host` signe les certificats d'hôtes. Ajoutez la clé `host` à votre `known_hosts` (directive `@cert-authority`) pour valider l'identité du bastion sans TOFU.",
    'SSH CA type to show (user = signs the client certificates, host = signs the host certificates).':
        'Type de CA SSH à afficher (user = signe les certificats clients, host = signe les certificats des hôtes).',
    "Invalid --kind: '{kind}'. Allowed values: {values}.":
        "--kind invalide : '{kind}'. Valeurs autorisées : {values}.",
    'Revoke an SSH certificate (by serial number or by key_id).\n\nThe certificate is added to the revocation list (KRL) of the platform and refused at once by the bastion. Give at least `--serial` or `--key-id`.':
        'Révoque un certificat SSH (par numéro de série ou par key_id).\n\nLe certificat est ajouté à la liste de révocation (KRL) de la plateforme et refusé immédiatement par le bastion. Fournissez au moins `--serial` ou `--key-id`.',
    'Serial number of the certificate to revoke.':
        'Numéro de série du certificat à révoquer.',
    'Key identifier (key_id) of the certificate to revoke.':
        'Identifiant de clé (key_id) du certificat à révoquer.',
    'Reason for the revocation (logged).':
        'Motif de la révocation (journalisé).',
    'Error: give at least --serial or --key-id.':
        'Erreur : fournissez au moins --serial ou --key-id.',
    'Certificate revoked (added to the KRL).':
        'Certificat révoqué (ajouté à la KRL).',
    'Show the revocation list of SSH certificates (KRL).\n\nLists the certificates revoked by serial number and by key_id.':
        'Affiche la liste de révocation des certificats SSH (KRL).\n\nListe les certificats révoqués par numéro de série et par key_id.',
    'No revoked certificate.':
        'Aucun certificat révoqué.',
    'Revoked certificates ({count})':
        'Certificats révoqués ({count})',
    'Value':
        'Valeur',
}
