"""French messages for cetic/commands/db.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud DBaaS (PostgreSQL, MariaDB, Valkey, FerretDB)":
        "DBaaS CETIC Cloud (PostgreSQL, MariaDB, Valkey, FerretDB)",
    "Error: {message}": "Erreur : {message}",
    "Name": "Nom",
    "Region": "Région",
    "Tier": "Tier",
    "Plan": "Plan",
    "Status": "Statut",
    "Endpoint": "Endpoint",
    "Error: --replicas is 1 (no redundancy) or 3 (high availability).":
        "Erreur : --replicas vaut 1 (sans redondance) ou 3 (haute disponibilité).",
    "Error: --tier is dev or prod.": "Erreur : --tier vaut dev ou prod.",
    "Error: --tier {tier} contradicts --replicas {replicas} "
    "(dev = 1 replica, prod = 3). Use --replicas alone.":
        "Erreur : --tier {tier} contredit --replicas {replicas} "
        "(dev = 1 réplique, prod = 3). Utilisez --replicas seul.",
    "Error: PgBouncer requires high availability (--replicas 3).":
        "Erreur : PgBouncer exige la haute disponibilité (--replicas 3).",
    "{engine} instance created: [bold]{id}[/bold]": "Instance {engine} créée : [bold]{id}[/bold]",
    "Credentials": "Credentials",
    "Resize the storage of instance {engine}/{id} to {size} GB?":
        "Redimensionner le stockage de l'instance {engine}/{id} à {size} Go ?",
    "Resize requested. New status: {status}":
        "Redimensionnement demandé. Nouveau statut : {status}",
    "Delete instance {engine}/{id}?": "Supprimer l'instance {engine}/{id} ?",
    "Instance deleted.": "Instance supprimée.",
    "List the instances.": "Liste les instances.",
    "Details of an instance.": "Détails d'une instance.",
    "Create an instance.": "Crée une instance.",
    "Former form of --replicas: dev = 1 replica, prod = 3.":
        "Ancienne forme de --replicas : dev = 1 réplique, prod = 3.",
    "1 (no redundancy, platform default) or 3 (high availability).":
        "1 (sans redondance, défaut de la plateforme) ou 3 (haute disponibilité).",
    "UUID of the VNet's VPC": "UUID du VPC du VNet",
    "Size of the persistent volume (GB)": "Taille du volume persistant (Go)",
    "Engine version (e.g. 17 for PG). Omitted: default version of the "
    "catalog, chosen by the platform. Available versions: "
    "`cetic db <engine> versions` (e.g. `cetic db pg versions`).":
        "Version du moteur (ex : 17 pour PG). Omise : version par défaut du "
        "catalogue, choisie par la plateforme. Versions disponibles : "
        "`cetic db <engine> versions` (ex : `cetic db pg versions`).",
    "Tag (repeatable)": "Tag (répétable)",
    "Name of the initial database. Omitted: derived from the instance name (- becomes _).":
        "Nom de la base initiale. Omis : dérivé du nom de l'instance (- devient _).",
    "Enable the PgBouncer pooler (transaction mode). Requires --replicas 3, "
    "cannot be changed after creation.":
        "Active le pooler PgBouncer (mode transaction). Exige --replicas 3, "
        "non modifiable après la création.",
    "Error: --database and --pgbouncer are specific to PostgreSQL.":
        "Erreur : --database et --pgbouncer sont propres à PostgreSQL.",
    "List the plans available for this engine.": "Liste les plans disponibles pour ce moteur.",
    "RAM (MB)": "RAM (Mo)",
    "€/month": "€/mois",
    "List the DB versions available for this engine.":
        "Liste les versions DB disponibles pour ce moteur.",
    "{engine} versions": "Versions {engine}",
    "Version": "Version",
    "Label": "Libellé",
    "Default": "Par défaut",
    "Show the connection credentials.": "Affiche les credentials de connexion.",
    "Attach a public IP to the DB instance.": "Attache une IP publique à l'instance DB.",
    "UUID of the public IP": "UUID de l'IP publique",
    "IP attachment in progress.": "Attache IP en cours.",
    "Detach the public IP from the DB instance.": "Détache l'IP publique de l'instance DB.",
    "IP detachment in progress.": "Détachement IP en cours.",
    "Resize the storage of an instance (growth only).":
        "Redimensionne le stockage d'une instance (agrandissement uniquement).",
    "New size of the persistent volume (GB), growth only.":
        "Nouvelle taille du volume persistant (Go), agrandissement uniquement.",
    "Delete an instance.": "Supprime une instance.",
    "Catalog of the extensions that can be allowed for a major version.":
        "Catalogue des extensions autorisables pour une version majeure.",
    "PostgreSQL major version. Omitted: default version of the catalog "
    "(`cetic db pg versions`).":
        "Version majeure de PostgreSQL. Omise : version par défaut du catalogue "
        "(`cetic db pg versions`).",
    "PostgreSQL {version} extensions": "Extensions PostgreSQL {version}",
    "yes": "oui",
    "Allowable extensions: PostgreSQL {version} ({count})":
        "Extensions autorisables : PostgreSQL {version} ({count})",
    "Extension": "Extension",
    "Description": "Description",
    "Depends on": "Dépend de",
    "To preload": "À précharger",
    "Single database": "Une seule base",
    "Preloadable libraries (--preload): {names}":
        "Bibliothèques préchargeables (--preload) : {names}",
    "Creatable directly, without allowing: {names}":
        "Créables directement, sans autorisation : {names}",
    "still being applied": "toujours en cours d'application",
    "Allow extensions on a PostgreSQL instance.\n\n"
    "An omitted option leaves the setting unchanged. An extension still installed "
    "in a database cannot be removed: drop it first (DROP EXTENSION).":
        "Autorise des extensions sur une instance PostgreSQL.\n\n"
        "Une option omise laisse le réglage inchangé. Une extension encore installée "
        "dans une base ne peut pas être retirée : supprimez-la d'abord (DROP EXTENSION).",
    "Allowed extension (repeatable). Replaces the list; also list its dependencies.":
        "Extension autorisée (répétable). Remplace la liste ; listez aussi ses dépendances.",
    "Remove all the allowed extensions.": "Retire toutes les extensions autorisées.",
    "Preloaded library (repeatable, e.g. pg_cron). Replaces the list; restarts the instance.":
        "Bibliothèque préchargée (répétable, ex. pg_cron). Remplace la liste ; "
        "redémarre l'instance.",
    "Remove all the preloaded libraries.": "Retire toutes les bibliothèques préchargées.",
    "Database where pg_cron runs its jobs (pg_cron must be preloaded).":
        "Base où pg_cron exécute ses tâches (pg_cron doit être préchargé).",
    "Remove the pg_cron database (platform default value).":
        "Retire la base de pg_cron (valeur par défaut de la plateforme).",
    "Wait until the settings are applied.": "Attend que les réglages soient appliqués.",
    "Timeout of --wait, in seconds.": "Délai d'attente de --wait, en secondes.",
    "Do not ask to confirm the restart.": "Ne pas demander confirmation du redémarrage.",
    "Error: --allow and --clear-allowed are mutually exclusive.":
        "Erreur : --allow et --clear-allowed s'excluent.",
    "Error: --preload and --clear-preload are mutually exclusive.":
        "Erreur : --preload et --clear-preload s'excluent.",
    "Error: --cron-database and --clear-cron-database are mutually exclusive.":
        "Erreur : --cron-database et --clear-cron-database s'excluent.",
    "Nothing to change: give --allow, --preload or --cron-database.":
        "Rien à modifier : précisez --allow, --preload ou --cron-database.",
    "Changing the preloaded libraries restarts the instance (one replica at a time; "
    "short interruption without a replica). Continue?":
        "Changer les bibliothèques préchargées redémarre l'instance (une réplique à la "
        "fois ; courte interruption sans réplique). Continuer ?",
    "Applying the settings…": "Application des réglages en cours…",
    "Settings accepted but not applied yet: {reason}":
        "Réglages acceptés mais pas encore appliqués : {reason}",
    "Error: API unreachable ({reason}).": "Erreur : API injoignable ({reason}).",
    "Instance {id}": "Instance {id}",
    "Allowed extensions: {allowed} · preloaded: {preloaded} · state: {state}":
        "Extensions autorisées : {allowed} · préchargées : {preloaded} · état : {state}",
    "The owner of a database can now run CREATE EXTENSION.":
        "Le propriétaire d'une base peut maintenant exécuter CREATE EXTENSION.",
}
