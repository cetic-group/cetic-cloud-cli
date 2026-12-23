"""French messages for cetic/commands/vm.py."""

MESSAGES: dict[str, str] = {
    'CETIC Cloud virtual machines':
        'Machines virtuelles CETIC Cloud',
    'List the VMs.':
        'Liste les VMs.',
    'Details of a VM.':
        "Détails d'une VM.",
    'Create a VM (Linux or Windows).\n\nThe root password is mandatory (CCP v1.4.0+ policy, 8 characters min). If it is not given with `--root-password`, Typer prompts for it (masked, with confirmation).\n\nFor a Windows VM (`win-*` template or custom Windows template), pass `--windows-license-consent`: access is over RDP (administrator account), the plan must be `medium` or larger and the password must be at least 12 characters long, covering at least 3 categories (lowercase, uppercase, digit, symbol).':
        "Crée une VM (Linux ou Windows).\n\nLe mot de passe root est obligatoire (politique CCP v1.4.0+, 8 caractères min). S'il n'est pas fourni via `--root-password`, Typer le demande interactivement (masqué, avec confirmation).\n\nPour une VM Windows (template `win-*` ou template custom Windows), passer `--windows-license-consent` : l'accès se fait en RDP (compte administrateur), le plan doit être `medium` ou plus et le mot de passe doit faire au moins 12 caractères couvrant au moins 3 catégories (minuscule, majuscule, chiffre, symbole).",
    'Delete a VM.':
        'Supprime une VM.',
    'Start a VM.':
        'Démarre une VM.',
    'Stop a VM.':
        'Stoppe une VM.',
    'Restart a VM.':
        'Redémarre une VM.',
    'Resize the OS disk of a VM (grow only).':
        "Redimensionne le disque OS d'une VM (agrandissement uniquement).",
    'List the available compute plans (shared by VMs and containers).':
        'Liste les plans compute disponibles (partagés VM/container).',
    'List the available virtual machine templates.':
        'Liste les templates de machines virtuelles disponibles.',
    "List the organization's custom VM templates (reusable snapshots).":
        "Liste les templates custom VM de l'organisation (snapshots réutilisables).",
    'Snapshots of a VM':
        "Snapshots d'une VM",
    'List the snapshots of a VM.':
        "Liste les snapshots d'une VM.",
    'Create a snapshot of the VM.':
        'Crée un snapshot de la VM.',
    'Delete a snapshot.':
        'Supprime un snapshot.',
    'Restore the VM from a snapshot (rollback).':
        'Restaure la VM depuis un snapshot (rollback).',
    'Change the live settings of a VM (name, tags).':
        "Modifie les paramètres à chaud d'une VM (nom, tags).",
    'OS disk size (GB); defaults to the plan disk, can be grown later.':
        'Taille du disque OS (Go) ; par défaut le disque du plan, extensible ensuite.',
    'cloud-init file (cloud-config) applied at first boot.':
        'Fichier cloud-init (cloud-config) appliqué au premier démarrage.',
    'Allow SSH access through the tenant Bastion (opt-in).':
        "Autoriser l'accès SSH via le Bastion du tenant (opt-in).",
    'Create a template preparation instance (shown in "My templates").':
        'Créer une instance de préparation de template (visible dans « Mes templates »).',
    'Mandatory for a Windows template (win-*): acknowledge that CETIC Cloud does not provide Windows licenses (you hold a valid license per VM). A Windows VM requires a medium or larger plan and a strong administrator password.':
        'Obligatoire pour un template Windows (win-*) : reconnaître que CETIC Cloud ne fournit pas les licences Windows (vous détenez une licence valide par VM). Une VM Windows exige un plan medium ou plus et un mot de passe administrateur fort.',
    'Root (Linux) or administrator (Windows) password. 8 characters min (Windows: 12 characters min and 3 categories). Prompted for if not given.':
        'Mot de passe root (Linux) ou administrateur (Windows). 8 caractères min (Windows : 12 caractères min et 3 catégories). Demandé interactivement si non fourni.',
    'VM deleted.':
        'VM supprimée.',
    'Start requested.':
        'Démarrage demandé.',
    'Stop requested.':
        'Arrêt demandé.',
    'Restart requested.':
        'Redémarrage demandé.',
    'New OS disk size (GB), grow only.':
        'Nouvelle taille du disque OS (Go), agrandissement uniquement.',
    'VM plans':
        'Plans VM',
    'Snapshot deleted.':
        'Snapshot supprimé.',
    'Restore in progress.':
        'Restauration en cours.',
    'VM UUID':
        'UUID de la VM',
    'New name':
        'Nouveau nom',
    'Tag (repeatable; replaces the whole set of tags)':
        "Tag (répétable ; remplace l'ensemble des tags)",
    'Name':
        'Nom',
    'Region':
        'Région',
    'Plan':
        'Plan',
    'Disk (GB)':
        'Disque (Go)',
    'Status':
        'Statut',
    'Error: the root password must be at least 8 characters long.':
        'Erreur : le mot de passe root doit faire au moins 8 caractères.',
    'VM created: {id}':
        'VM créée : {id}',
    'Resize requested. New status: {status}':
        'Redimensionnement demandé. Nouveau statut : {status}',
    'Snapshots of VM {id} ({count})':
        'Snapshots de la VM {id} ({count})',
    'Size':
        'Taille',
    'Created':
        'Créé le',
    'Snapshot created: {id}':
        'Snapshot créé : {id}',
    'Nothing to change (use --name and/or --tag).':
        'Rien à modifier (utilisez --name et/ou --tag).',
    'VM updated: {name}':
        'VM mise à jour : {name}',
    'Delete VM {id}?':
        'Supprimer la VM {id} ?',
    'Resize the OS disk of {id} to {size} GB?':
        'Redimensionner le disque OS de {id} à {size} Go ?',
    'Delete snapshot {id}?':
        'Supprimer le snapshot {id} ?',
    'Restore VM {id} from snapshot {snapshot}?':
        'Restaurer la VM {id} depuis le snapshot {snapshot} ?',
    'Error: {detail}':
        'Erreur : {detail}',
}
