"""French messages for cetic/commands/container.py."""

MESSAGES: dict[str, str] = {
    'CETIC Cloud containers (CT)':
        'Containers (CT) CETIC Cloud',
    'List the containers.':
        'Liste les containers.',
    'Show the details of a container.':
        "Affiche les détails d'un container.",
    'Create a container.\n\nThe root password is mandatory (CCP v1.4.0+ policy, 8 characters min). If it is not given with `--root-password`, Typer prompts for it (masked, with confirmation).':
        "Crée un container.\n\nLe mot de passe root est obligatoire (politique CCP v1.4.0+, 8 caractères min). S'il n'est pas fourni via `--root-password`, Typer le demande interactivement (masqué, avec confirmation).",
    'Delete a container.':
        'Supprime un container.',
    'Start a container.':
        'Démarre un container.',
    'Stop a container.':
        'Stoppe un container.',
    'Restart a container.':
        'Redémarre un container.',
    'Resize the OS disk of a container (grow only).':
        "Redimensionne le disque OS d'un container (agrandissement uniquement).",
    'List the available compute plans (shared by VMs and containers).':
        'Liste les plans compute disponibles (partagés VM/container).',
    'List the available container (CT) templates.':
        'Liste les templates container (CT) disponibles.',
    "List the organization's custom container templates (reusable snapshots).":
        "Liste les templates custom container de l'organisation (snapshots réutilisables).",
    'Snapshots of a container':
        "Snapshots d'un container",
    'List the snapshots of a container.':
        "Liste les snapshots d'un container.",
    'Create a snapshot of the container.':
        'Crée un snapshot du container.',
    'Delete a snapshot.':
        'Supprime un snapshot.',
    'Restore the container from a snapshot (rollback).':
        'Restaure le container depuis un snapshot (rollback).',
    'Change the live settings of a container (name, tags).':
        "Modifie les paramètres à chaud d'un container (nom, tags).",
    'Filter by region':
        'Filtrer par région',
    'Container UUID':
        'UUID du container',
    'VNet UUID':
        'UUID du VNet',
    'OS disk size (GB); defaults to the plan disk, can be grown later.':
        'Taille du disque OS (Go) ; par défaut le disque du plan, extensible ensuite.',
    'SSH key UUID(s) (repeat)':
        'UUID(s) des clés SSH (répéter)',
    'Shell script run by bash at first boot (no #cloud-config on a container).':
        'Script shell exécuté par bash au premier démarrage (pas de #cloud-config sur un conteneur).',
    'Allow SSH access through the tenant Bastion (opt-in).':
        "Autoriser l'accès SSH via le Bastion du tenant (opt-in).",
    'Create a template preparation instance (shown in "My templates").':
        'Créer une instance de préparation de template (visible dans « Mes templates »).',
    'Required to run Docker in the container (opt-in).':
        'Requis pour exécuter Docker dans le conteneur (opt-in).',
    'Root password (8 characters min). Prompted for if not given.':
        'Mot de passe root (8 caractères min). Demandé interactivement si non fourni.',
    'Skip confirmation':
        'Ne pas demander de confirmation',
    'Container deleted.':
        'Container supprimé.',
    'Start requested.':
        'Démarrage demandé.',
    'Stop requested.':
        'Arrêt demandé.',
    'Restart requested.':
        'Redémarrage demandé.',
    'New OS disk size (GB), grow only.':
        'Nouvelle taille du disque OS (Go), agrandissement uniquement.',
    'Container plans':
        'Plans container',
    'Snapshot deleted.':
        'Snapshot supprimé.',
    'Restore in progress.':
        'Restauration en cours.',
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
    'Container created: {id}':
        'Container créé : {id}',
    'Resize requested. New status: {status}':
        'Redimensionnement demandé. Nouveau statut : {status}',
    'Snapshots of container {id} ({count})':
        'Snapshots du container {id} ({count})',
    'Size':
        'Taille',
    'Created':
        'Créé le',
    'Snapshot created: {id}':
        'Snapshot créé : {id}',
    'Nothing to change (--name and/or --tag).':
        'Rien à modifier (--name et/ou --tag).',
    'Container updated: {name}':
        'Container mis à jour : {name}',
    'Delete container {id}?':
        'Supprimer le container {id} ?',
    'Resize the OS disk of {id} to {size} GB?':
        'Redimensionner le disque OS de {id} à {size} Go ?',
    'Delete snapshot {id}?':
        'Supprimer le snapshot {id} ?',
    'Restore container {id} from snapshot {snapshot}?':
        'Restaurer le container {id} depuis le snapshot {snapshot} ?',
    'Error: {detail}':
        'Erreur : {detail}',
}
