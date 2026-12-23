"""French messages for cetic/commands/scale_set.py."""

MESSAGES: dict[str, str] = {
    'CETIC Cloud container scale sets':
        'Container scale sets CETIC Cloud',
    'CETIC Cloud VM scale sets':
        'VM scale sets CETIC Cloud',
    'List the container scale sets.':
        'Liste les container scale sets.',
    'Create a container scale set (auto-scaling group of containers).':
        'Crée un container scale set (auto-scaling group de containers).',
    'Details of a scale set.':
        "Détails d'un scale set.",
    'Change the number of replicas.':
        'Change le nombre de replicas.',
    'Delete a scale set (its replicas too).':
        'Supprime un scale set (et ses replicas).',
    'List the available compute plans (shared by VMs and containers).':
        'Liste les plans compute disponibles (partagés VM/container).',
    'List the available container (CT) templates.':
        'Liste les templates container (CT) disponibles.',
    'List the VM scale sets.':
        'Liste les VM scale sets.',
    'Create a VM scale set (auto-scaling group of virtual machines, Linux or Windows).\n\nFor a Windows scale set (`win-*` template or custom Windows template), pass `--windows-license-consent`: RDP access, `medium` or larger plan and an administrator password of at least 12 characters covering at least 3 categories.':
        "Crée un VM scale set (auto-scaling group de machines virtuelles, Linux ou Windows).\n\nPour un scale set Windows (template `win-*` ou template custom Windows), passer `--windows-license-consent` : accès RDP, plan `medium` ou plus et mot de passe administrateur d'au moins 12 caractères couvrant au moins 3 catégories.",
    'Details of a VM scale set.':
        "Détails d'un VM scale set.",
    'Delete a VM scale set.':
        'Supprime un VM scale set.',
    'List the available virtual machine templates.':
        'Liste les templates de machines virtuelles disponibles.',
    'Change the scaling of a container scale set.':
        "Modifie le scaling d'un container scale set.",
    'Change the name, the scaling or the tags of a VM scale set.':
        "Modifie le nom, le scaling ou les tags d'un VM scale set.",
    'Name':
        'Nom',
    'Region':
        'Région',
    'Plan':
        'Plan',
    'Replicas':
        'Replicas',
    'Status':
        'Statut',
    'VNet UUID':
        'UUID du VNet',
    'OS disk size (GB); defaults to the plan disk, can be grown later.':
        'Taille du disque OS (Go) ; par défaut le disque du plan, extensible ensuite.',
    'Desired replicas at start.':
        'Replicas souhaités au démarrage.',
    'Minimum replicas (autoscaling).':
        'Replicas minimum (autoscaling).',
    'Maximum replicas (autoscaling).':
        'Replicas maximum (autoscaling).',
    'SSH key UUID(s) (repeat).':
        'UUID(s) des clés SSH (répéter).',
    'Tag(s) (repeat).':
        'Tag(s) (répéter).',
    'Shell script run by bash at first boot (no #cloud-config on a container).':
        'Script shell exécuté par bash au premier démarrage (pas de #cloud-config sur un conteneur).',
    'Allow SSH access through the tenant Bastion (opt-in).':
        "Autoriser l'accès SSH via le Bastion du tenant (opt-in).",
    'Required to run Docker on each replica (opt-in).':
        'Requis pour exécuter Docker sur chaque réplica (opt-in).',
    'Root password (8 characters min). Prompted for if not given.':
        'Mot de passe root (8 caractères min). Demandé interactivement si non fourni.',
    'Scale set deleted.':
        'Scale set supprimé.',
    'Container scale set plans':
        'Plans container scale set',
    'cloud-init file (cloud-config) applied at first boot.':
        'Fichier cloud-init (cloud-config) appliqué au premier démarrage.',
    'Mandatory for a Windows template (win-*): acknowledge that CETIC Cloud does not provide Windows licenses. A medium or larger plan and a strong administrator password are required.':
        'Obligatoire pour un template Windows (win-*) : reconnaître que CETIC Cloud ne fournit pas les licences Windows. Plan medium ou plus et mot de passe administrateur fort requis.',
    'Root (Linux) or administrator (Windows) password. 8 characters min (Windows: 12 characters min and 3 categories). Prompted for if not given.':
        'Mot de passe root (Linux) ou administrateur (Windows). 8 caractères min (Windows : 12 caractères min et 3 catégories). Demandé interactivement si non fourni.',
    'VM scale set deleted.':
        'VM scale set supprimé.',
    'VM scale set plans':
        'Plans VM scale set',
    'Scale set UUID':
        'UUID du scale set',
    'Minimum replicas (autoscaling)':
        'Replicas minimum (autoscaling)',
    'Maximum replicas (autoscaling)':
        'Replicas maximum (autoscaling)',
    'Desired replicas':
        'Replicas souhaités',
    'Automatic repair':
        'Réparation automatique',
    'New name':
        'Nouveau nom',
    'Tag (repeatable; replaces the whole set of tags)':
        "Tag (répétable ; remplace l'ensemble des tags)",
    'Scaling to {replicas} replicas requested.':
        'Scale à {replicas} replicas demandé.',
    'Error: the root password must be at least 8 characters long.':
        'Erreur : le mot de passe root doit faire au moins 8 caractères.',
    '{kind} created: {id} ({status}, {desired} replicas)':
        '{kind} créé : {id} ({status}, {desired} replicas)',
    'Nothing to change.':
        'Rien à modifier.',
    '{kind} updated: {name}':
        '{kind} mis à jour : {name}',
    'Delete scale set {id}?':
        'Supprimer le scale set {id} ?',
    'Delete VM scale set {id}?':
        'Supprimer le VM scale set {id} ?',
    'Error: {detail}':
        'Erreur : {detail}',
}
