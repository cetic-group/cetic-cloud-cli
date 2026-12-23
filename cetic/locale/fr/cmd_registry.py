"""French messages for cetic/commands/registry.py."""

MESSAGES: dict[str, str] = {
    'CETIC Container Registry: managed Docker/OCI registries':
        'CETIC Container Registry : registries Docker/OCI managées',
    'Additional user accounts (CI, robots, teammates)':
        'Comptes utilisateurs additionnels (CI, robots, équipiers)',
    'Access control lists (user × repo × actions)':
        "Listes de contrôle d'accès (user × repo × actions)",
    'Image tags (OCI manifests)':
        "Tags d'images (manifests OCI)",
    'Access denied: insufficient permissions for this operation.':
        'Accès refusé : droits insuffisants pour cette opération.',
    'Resource not found.':
        'Ressource introuvable.',
    'Quota reached: registry limit exceeded for this tenant. Request an increase with `cetic quota request`.':
        'Quota atteint : limite de registries dépassée pour ce tenant. Demandez une augmentation via `cetic quota request`.',
    'Conflict: {detail}':
        'Conflit : {detail}',
    'Server error ({status}). Try again later.':
        'Erreur serveur ({status}). Réessayez plus tard.',
    'HTTP error {status}':
        'Erreur HTTP {status}',
    'Error: {message}':
        'Erreur : {message}',
    'User not found in this registry: {user}':
        'Utilisateur introuvable dans cette registry : {user}',
    'Create a new registry (Distribution + cesanta JWT auth).\n\nExposure is chosen with `--public` / `--private` (at least one of them must be enabled). No network resource (VPC/VNet/IP) is required: routing relies on the platform Gateways and a unique hostname `<slug>-<id8>.registry-<region>.cloud.cetic-group.com`.\n\nThe auto-generated admin password is shown ONLY ONCE and can be saved in the system keyring.':
        "Crée une nouvelle registry (Distribution + auth JWT cesanta).\n\nL'exposition se choisit via `--public` / `--private` (au moins l'un des deux doit être activé). Aucune ressource réseau (VPC/VNet/IP) n'est requise : le routage s'appuie sur les Gateways de la plateforme et un hostname unique `<slug>-<id8>.registry-<region>.cloud.cetic-group.com`.\n\nLe mot de passe admin auto-généré est affiché UNE SEULE FOIS et peut être sauvegardé dans le trousseau système.",
    'Registry name (slug)':
        'Nom de la registry (slug)',
    'Expose the registry on the Internet through the public Gateway (default: disabled)':
        'Expose la registry sur Internet via le Gateway public (défaut : désactivé)',
    'Expose the registry on the private LAN through the private Gateway (default: enabled)':
        'Expose la registry sur le LAN privé via le Gateway privé (défaut : activé)',
    'Tag of the Distribution image to deploy (default: let the server choose)':
        "Tag de l'image Distribution à déployer (défaut : laisser le serveur choisir)",
    'Storage volume size (GB); server default if omitted, can be grown later.':
        'Taille du volume de stockage (Go) ; défaut serveur si omis, extensible ensuite.',
    'Tag (repeat)':
        'Tag (répéter)',
    'At least one exposure must be enabled: use `--public` and/or `--private`.':
        'Au moins une exposition doit être activée : utilisez `--public` et/ou `--private`.',
    'Registry created: {id} ({url})':
        'Registry créée : {id} ({url})',
    'URL being provisioned':
        'URL en cours de provisionnement',
    'Admin password (shown only once):':
        'Mot de passe admin (affiché une seule fois) :',
    'user:':
        'utilisateur :',
    'password:':
        'mot de passe :',
    'Update an existing registry: toggle exposure or edit the tags.\n\nAt least one of `--public/--no-public`, `--private/--no-private`, `--tags` must be given. Replaces the former `attach-ip` / `detach-ip` endpoints.':
        'Modifie une registry existante : toggle expose ou édite les tags.\n\nAu moins un de `--public/--no-public`, `--private/--no-private`, `--tags` doit être fourni. Remplace les anciens endpoints `attach-ip` / `detach-ip`.',
    'Enable/disable public exposure (live toggle)':
        "Active/désactive l'exposition publique (toggle à chaud)",
    'Enable/disable private exposure (live toggle)':
        "Active/désactive l'exposition privée (toggle à chaud)",
    'CSV list of tags `prod,team-core` (replaces the existing tags; empty to remove all)':
        'Liste de tags CSV `prod,team-core` (remplace les tags existants ; vide pour tout retirer)',
    'No change requested. Pass `--public`/`--no-public`, `--private`/`--no-private`, or `--tags`.':
        'Aucune modification demandée. Fournissez `--public`/`--no-public`, `--private`/`--no-private`, ou `--tags`.',
    'Registry updated: {name}':
        'Registry mise à jour : {name}',
    '[DEPRECATED] Use `cetic registry update <id> --public`.':
        '[DÉPRÉCIÉ] Utilisez `cetic registry update <id> --public`.',
    'The `{command}` command was removed in v0.7.0.':
        'La commande `{command}` a été supprimée dans v0.7.0.',
    'Use instead:':
        'Utilisez plutôt :',
    '[DEPRECATED] Use `cetic registry update <id> --no-public`.':
        '[DÉPRÉCIÉ] Utilisez `cetic registry update <id> --no-public`.',
    'Internet+Private':
        'Internet+Privé',
    'Private':
        'Privé',
    'List the tenant registries.':
        'Liste les registries du tenant.',
    '{size} GB':
        '{size} Go',
    'Name':
        'Nom',
    'Region':
        'Région',
    'Exposure':
        'Exposition',
    'Status':
        'Statut',
    'Storage':
        'Stockage',
    'Last push':
        'Dernier push',
    'Registry details.':
        "Détails d'une registry.",
    'Reveal the secrets (admin password, S3 keys), masked by default':
        'Révèle les secrets (mot de passe admin, clés S3), masqués par défaut',
    'Resize the storage of a registry (growing only).':
        "Redimensionne le stockage d'une registry (agrandissement uniquement).",
    'New size of the storage volume (GB), growing only.':
        'Nouvelle taille du volume de stockage (Go), agrandissement uniquement.',
    'Resize the storage of registry {name} to {size} GB?':
        'Redimensionner le stockage de la registry {name} à {size} Go ?',
    'Resize requested. New status: {status}':
        'Redimensionnement demandé. Nouveau statut : {status}',
    'Delete a registry (and all its repos/tags). This cannot be undone.':
        'Supprime une registry (et tous ses repos/tags). Action irréversible.',
    'Delete registry {name}? This cannot be undone.':
        'Supprimer la registry {name} ? Cette action est irréversible.',
    'Registry deleted.':
        'Registry supprimée.',
    '`docker login` to the registry, using the keyring or a prompt.':
        '`docker login` sur la registry, via le trousseau ou une saisie.',
    'User name (default: admin)':
        "Nom d'utilisateur (défaut : admin)",
    'docker not found on the PATH. Install Docker, or set DOCKER_HOST for Podman.':
        'docker non trouvé sur le PATH. Installez Docker, ou définissez DOCKER_HOST pour Podman.',
    'Registry without URL: provisioning may still be in progress.':
        'Registry sans URL : provisioning peut-être en cours.',
    'No password saved for {user}@{host}.':
        'Aucun mot de passe enregistré pour {user}@{host}.',
    'Password for {user}':
        'Mot de passe pour {user}',
    'docker not found: it is not installed.':
        'docker introuvable : installation manquante.',
    'docker login failed: {output}':
        'Échec docker login : {output}',
    'Logged in to {host} as {user}.':
        'Connecté à {host} en tant que {user}.',
    'pending':
        'en attente',
    'running':
        'en cours',
    'succeeded':
        'réussi',
    'failed':
        "échec",
    'refused':
        'refusé',
    'The API does not publish the cleanup status (older platform): its outcome cannot be followed here.':
        "L'API ne publie pas le statut du nettoyage (plateforme antérieure) : son issue ne peut pas être suivie ici.",
    'No cleanup requested for this registry.':
        'Aucun nettoyage demandé pour cette registry.',
    'Last cleanup: {status} ({when})':
        'Dernier nettoyage : {status} ({when})',
    'Request a cleanup (garbage collection) of the registry.\n\nThe cleanup only starts if the registry content is read in full; otherwise it is refused and nothing is deleted. Follow its outcome with `--wait` or `cetic registry gc-status`.':
        "Demande un nettoyage (garbage collection) de la registry.\n\nLe nettoyage n'est lancé que si le contenu de la registry est lu entièrement ; sinon il est refusé et rien n'est supprimé. Son issue se suit avec `--wait` ou `cetic registry gc-status`.",
    'Wait for the cleanup outcome':
        "Attend l'issue du nettoyage",
    'Seconds between 2 reads':
        'Secondes entre 2 lectures',
    'Maximum wait (seconds)':
        'Attente maximale (secondes)',
    'Cleanup requested.':
        'Nettoyage demandé.',
    'Unknown cleanup status: {status}.':
        'Statut de nettoyage inconnu : {status}.',
    'Timed out: the cleanup may still be running.':
        'Délai dépassé : le nettoyage est peut-être encore en cours.',
    'Outcome of the last cleanup (status, date, message).':
        'Issue du dernier nettoyage (statut, date, message).',
    'Cleanup':
        'Nettoyage',
    'Create an additional user account. Password shown once.':
        'Crée un compte utilisateur additionnel. Mot de passe affiché 1×.',
    'User name to create':
        "Nom d'utilisateur à créer",
    'User created: {user}':
        'Utilisateur créé : {user}',
    'Password (copy it now):':
        'Mot de passe (à copier maintenant) :',
    'Save it in the system keyring?':
        'Sauvegarder dans le trousseau système ?',
    'Password saved.':
        'Mot de passe enregistré.',
    'List the users of a registry.':
        "Liste les utilisateurs d'une registry.",
    'Users ({count})':
        'Utilisateurs ({count})',
    'User':
        'Utilisateur',
    'Created on':
        'Créé le',
    'Last login':
        'Dernière connexion',
    'Reset the password of a user. New password shown once.':
        "Réinitialise le mot de passe d'un utilisateur. Nouveau mot de passe affiché 1×.",
    'User (name or UUID) whose password is reset':
        'Utilisateur (nom ou UUID) dont le mot de passe est réinitialisé',
    'Reset the password of {user}?':
        'Réinitialiser le mot de passe de {user} ?',
    'Password reset for {user}.':
        'Mot de passe réinitialisé pour {user}.',
    'New password (shown once):':
        'Nouveau mot de passe (1×) :',
    'Update the system keyring?':
        'Mettre à jour le trousseau système ?',
    'Delete a user account.':
        'Supprime un compte utilisateur.',
    'User (name or UUID)':
        'Utilisateur (nom ou UUID)',
    'Delete user {user}?':
        "Supprimer l'utilisateur {user} ?",
    'User deleted.':
        'Utilisateur supprimé.',
    'Create or update the ACL rule of (user, pattern), idempotent.':
        'Crée ou met à jour la règle ACL de (utilisateur, motif), idempotent.',
    'Repo pattern (e.g. myapp/*)':
        'Motif de repo (ex : myapp/*)',
    'Comma-separated actions: pull, push, all':
        'Actions séparées par virgule : pull, push, all',
    'Target user (name or UUID); without --user: global rule':
        'Utilisateur ciblé (nom ou UUID) ; sans --user : règle globale',
    '--actions cannot be empty.':
        '--actions ne peut pas être vide.',
    '{count} duplicate rule(s) for this pattern deleted.':
        '{count} règle(s) en double pour ce motif supprimée(s).',
    'ACL applied: {user} → {repo} ({actions})':
        'ACL appliquée : {user} → {repo} ({actions})',
    'all users':
        'tous les utilisateurs',
    'List the ACLs of a registry.':
        "Liste les ACL d'une registry.",
    'Delete an ACL rule.':
        'Supprime une règle ACL.',
    'UUID of the ACL rule':
        'UUID de la règle ACL',
    'Delete ACL {id}?':
        "Supprimer l'ACL {id} ?",
    'ACL deleted.':
        'ACL supprimée.',
    'Registry indexing in progress: the list may be incomplete, run the command again in a few seconds.':
        'Indexation du registre en cours : la liste peut être incomplète, relancez la commande dans quelques secondes.',
    'List the image repositories of the registry (Distribution v2 paging).':
        "Liste les dépôts d'images de la registry (paginé Distribution v2).",
    'Page size (default 100)':
        'Taille de page (défaut 100)',
    'Loop over all the pages':
        'Boucle sur toutes les pages',
    'Size':
        'Taille',
    'List the tags of an image repository.':
        "Liste les tags d'un dépôt d'images.",
    'Repository name (e.g. myapp/api)':
        'Nom du dépôt (ex : myapp/api)',
    'Tags of {repo} ({count})':
        'Tags de {repo} ({count})',
    'Pushed on':
        'Poussé le',
    'Delete a tag (the blob is reclaimed at the next GC).\n\nThe image the tag points to is deleted: the other tags pointing to the same image disappear too.':
        "Supprime un tag (le blob est récupéré au prochain GC).\n\nL'image désignée par le tag est supprimée : les autres tags qui pointent sur la même image disparaissent aussi.",
    'Repository name':
        'Nom du dépôt',
    'Tag to delete':
        'Tag à supprimer',
    'Delete tag {repo}:{tag}?':
        'Supprimer le tag {repo}:{tag} ?',
    'According to the index (up to 5 min behind), the tags {tags} point to the same image and will be deleted too. Continue?':
        "D'après l'index (jusqu'à 5 min de retard), les tags {tags} pointent sur la même image et seront supprimés aussi. Continuer ?",
    'Tag deleted':
        'Tag supprimé',
    'The blob will be reclaimed at the next GC.':
        'Le blob sera recyclé au prochain GC.',
    'The tag index was behind: the deletion applied to the current image of the tag, not the one in the index.':
        "L'index des tags était en retard : la suppression a porté sur l'image actuelle du tag, pas sur celle de l'index.",
}
