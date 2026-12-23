"""French messages for cetic/commands/secret.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud secrets management (Secret Manager)":
        "Gestion des secrets CETIC Cloud (Secret Manager)",
    "Access denied: insufficient permissions (action secrets:*).":
        "Accès refusé : droits insuffisants (action secrets:*).",
    "Secret not found.": "Secret introuvable.",
    "Conflict: {detail}": "Conflit : {detail}",
    "Invalid data: {detail}": "Données invalides : {detail}",
    "Too many requests: rate limit exceeded. Try again in a few seconds.":
        "Trop de requêtes : limite de débit dépassée. Réessayez dans quelques secondes.",
    "Server error ({status}). Try again later.":
        "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}": "Erreur HTTP {status}",
    "Error: {message}": "Erreur : {message}",
    "File not found: {path}.": "Fichier introuvable : {path}.",
    "Cannot read {path}: {reason}.": "Impossible de lire {path} : {reason}.",
    "--label '{item}': expected format 'key=value'.":
        "--label '{item}' : format attendu 'key=value'.",
    "--label '{item}' ignored: a tag only accepts lowercase letters, "
    "digits and `. _ : / -` (50 characters at most). Use --tag.":
        "--label '{item}' ignoré : un tag n'accepte que lettres minuscules, "
        "chiffres et `. _ : / -` (50 caractères au plus). Utilisez --tag.",
    "Invalid format '{raw}': expected 'key=value'.":
        "Format invalide '{raw}' : attendu 'key=value'.",
    "Empty key in '{raw}': expected 'key=value' with a non-empty key.":
        "Clé vide dans '{raw}' : attendu 'key=value' avec une clé non vide.",
    "At least one --data 'key=value' pair is required.":
        "Au moins une paire --data 'key=value' requise.",
    "Limit reached: {max} entries at most per secret (got {count}).":
        "Limite atteinte : {max} entrées maximum par secret (reçu {count}).",
    "Invalid key: {key}. Letters, digits, dots, hyphens "
    "and underscores only ({max} characters at most).":
        "Clé invalide : {key}. Lettres, chiffres, points, tirets "
        "et soulignés uniquement ({max} caractères max).",
    "Total size exceeded: {total} bytes, maximum {max} bytes (1 MiB).":
        "Taille totale dépassée : {total} octets, maximum {max} octets (1 MiB).",
    "List the secrets of the current organization (without the values).\n\n"
    "When a PREFIX is given, only the secrets whose name starts with "
    "`<prefix>/` (or is exactly `<prefix>`) are kept. The direct "
    "subfolders are summarized first (Vault KV style).\n\n"
    "Examples:\n\n"
    "    cetic secret list                  # all the secrets\n\n"
    "    cetic secret list prod             # everything under prod/\n\n"
    "    cetic secret list prod/db          # everything under prod/db/":
        "Liste les secrets de l'organisation courante (sans les valeurs).\n\n"
        "Si un PREFIX est fourni, seuls les secrets dont le nom commence par "
        "`<prefix>/` (ou est exactement `<prefix>`) sont conservés. Les "
        "sous-dossiers directs sont résumés en tête (style Vault KV).\n\n"
        "Exemples :\n\n"
        "    cetic secret list                  # tous les secrets\n\n"
        "    cetic secret list prod             # tout ce qui est sous prod/\n\n"
        "    cetic secret list prod/db          # tout ce qui est sous prod/db/",
    "Client-side filter by path-based prefix (e.g. 'prod/db'). "
    "Also shows a summary of the subfolders first.":
        "Filtre côté client par préfixe path-based (ex : 'prod/db'). "
        "Affiche aussi un résumé des sous-dossiers en tête.",
    "[dim]Subfolders of [/dim][bold]{prefix}/[/bold] [dim]({count})[/dim]":
        "[dim]Sous-dossiers de [/dim][bold]{prefix}/[/bold] [dim]({count})[/dim]",
    "Secrets under {prefix}/ ({count})": "Secrets sous {prefix}/ ({count})",
    "Secrets ({count})": "Secrets ({count})",
    "Name": "Nom",
    "Version": "Version",
    "Rotation": "Rotation",
    "Created": "Créé le",
    "Tags": "Tags",
    "Details of a secret (metadata, without the value).":
        "Détail d'un secret (metadata, sans la valeur).",
    "Create a new secret (vault of key/value pairs).\n\n"
    "The values are passed in clear text with `--data`. They are encrypted "
    "at rest by the API (AES-256-GCM). To load a value from a file, prefix "
    "it with `@`.\n\n"
    "Examples:\n\n"
    "    cetic secret create db-prod --data password=p@ssw0rd --data username=admin "
    "--description \"Prod database\" --tag env:prod\n\n"
    "    cetic secret create my-cert --data \"tls.crt=@/etc/ssl/fullchain.pem\" "
    "--data \"tls.key=@/etc/ssl/privkey.pem\" --tag app:web":
        "Crée un nouveau secret (coffre-fort de paires clé/valeur).\n\n"
        "Les valeurs sont passées en clair via `--data`. Elles sont chiffrées "
        "au repos côté API (AES-256-GCM). Pour charger une valeur depuis un "
        "fichier, préfixez-la par `@`.\n\n"
        "Exemples :\n\n"
        "    cetic secret create db-prod --data password=p@ssw0rd --data username=admin "
        "--description \"Base de données prod\" --tag env:prod\n\n"
        "    cetic secret create my-cert --data \"tls.crt=@/etc/ssl/fullchain.pem\" "
        "--data \"tls.key=@/etc/ssl/privkey.pem\" --tag app:web",
    "Secret name. Supports Vault KV style path-based names "
    "(e.g. 'prod/db/credentials'). Each segment must be DNS-friendly "
    "(1-63 chars, lowercase letters, digits, hyphens).":
        "Nom du secret. Supporte les chemins path-based style Vault KV "
        "(ex : 'prod/db/credentials'). Chaque segment doit être DNS-friendly "
        "(1-63 caractères, lettres minuscules, chiffres, tirets).",
    "'key=value' pair (repeatable, at least one). Prefix the value "
    "with '@' to read it from a file "
    "(e.g. --data 'cert=@/path/to/cert.pem').":
        "Paire 'key=value' (répétable, au moins une). Préfixez la valeur "
        "par '@' pour la lire depuis un fichier "
        "(ex : --data 'cert=@/path/to/cert.pem').",
    "Short description": "Description courte",
    "Tag (repeatable, optional), e.g. 'env:prod'.": "Tag (répétable, optionnel), ex. 'env:prod'.",
    "Former 'key=value' form, converted to the tag 'key:value'.":
        "Ancienne forme 'key=value', convertie en tag 'key:value'.",
    "Secret created: [bold]{name}[/bold] ([dim]{id}[/dim], v{version})":
        "Secret créé : [bold]{name}[/bold] ([dim]{id}[/dim], v{version})",
    "Update the metadata of a secret (description, tags).\n\n"
    "To rotate the value, use `cetic secret rotate`.":
        "Modifie les metadata d'un secret (description, tags).\n\n"
        "Pour faire tourner la valeur, utilisez `cetic secret rotate`.",
    "New description": "Nouvelle description",
    "Replace the tags (repeatable). Without this argument, tags are unchanged.":
        "Remplace les tags (répétable). Sans cet argument, tags inchangés.",
    "Nothing to change (pass --description or --tag).":
        "Rien à modifier (passez --description ou --tag).",
    "Secret [bold]{name}[/bold] updated.": "Secret [bold]{name}[/bold] mis à jour.",
    "Rotate the value of a secret (version bump, the former value is lost).\n\n"
    "The operation is recorded in the IAM audit log.":
        "Fait tourner la valeur d'un secret (nouvelle version, ancienne valeur perdue).\n\n"
        "L'opération est enregistrée dans le journal d'audit IAM.",
    "New value as 'key=value' pairs (repeatable). "
    "The '@' prefix loads the value from a file.":
        "Nouvelle valeur sous forme de paires 'key=value' (répétable). "
        "Le préfixe '@' charge la valeur depuis un fichier.",
    "Secret [bold]{name}[/bold] rotated (version v{version}).":
        "Secret [bold]{name}[/bold] rotaté (version v{version}).",
    "Reveal the value of a secret in clear text.\n\n"
    "⚠ This command shows the secret in clear text. The operation is recorded "
    "in the IAM audit log on the server.\n\n"
    "Without `--key`, all the keys are shown (the format follows CCP_OUTPUT). "
    "With `--key FOO`, only the value of FOO is printed on stdout, handy "
    "for scripts:\n\n"
    "    export DB_PASSWORD=$(cetic secret value db-prod --key password --yes)":
        "Révèle la valeur d'un secret en clair.\n\n"
        "⚠ Cette commande affiche le secret en clair. L'opération est enregistrée "
        "dans le journal d'audit IAM côté serveur.\n\n"
        "Sans `--key`, toutes les clés sont affichées (le format respecte CCP_OUTPUT). "
        "Avec `--key FOO`, seule la valeur de FOO est imprimée sur stdout, pratique "
        "pour des scripts :\n\n"
        "    export DB_PASSWORD=$(cetic secret value db-prod --key password --yes)",
    "Show only the value of this key (useful for scripts).":
        "Affiche uniquement la valeur de cette clé (utile pour les scripts).",
    "Skip the confirmation.": "Ne demande pas de confirmation.",
    "This command shows the secret in clear text.":
        "Cette commande affiche le secret en clair.",
    "Continue?": "Continuer ?",
    "Key '{key}' is not in the secret. Available keys: {keys}":
        "Clé '{key}' absente du secret. Clés disponibles : {keys}",
    "Value of secret {name}": "Valeur du secret {name}",
    "Delete a secret (irreversible).\n\n"
    "All the consumers (CLI, Terraform, applications, CCPSecret CRD on "
    "Kubernetes) will fail on their next read.":
        "Supprime un secret (irréversible).\n\n"
        "Tous les consommateurs (CLI, Terraform, applications, CRD CCPSecret côté "
        "Kubernetes) échoueront à la prochaine lecture.",
    "Delete secret {name}? This action is irreversible.":
        "Supprimer le secret {name} ? Cette action est irréversible.",
    "Secret deleted.": "Secret supprimé.",
    "Delete a KV folder and all the secrets it contains (recursive).\n\n"
    "Same semantics as `vault kv delete -recurse <prefix>`: the exact leaf "
    "`<prefix>` AND all the secrets under `<prefix>/...` are deleted in a "
    "single transaction on the server (atomic). Each individual deletion is "
    "recorded in the IAM audit log with `bulk_prefix=<prefix>` as metadata.\n\n"
    "This action is IRREVERSIBLE. All the consuming applications will fail "
    "on their next read.\n\n"
    "Examples:\n\n"
    "    cetic secret delete-folder prod/db\n\n"
    "    cetic secret delete-folder staging --yes":
        "Supprime un dossier KV et tous les secrets qu'il contient (récursif).\n\n"
        "Sémantique alignée sur `vault kv delete -recurse <prefix>` : la feuille "
        "exacte `<prefix>` ET tous les secrets sous `<prefix>/...` sont supprimés "
        "en une seule transaction côté serveur (atomique). Chaque suppression "
        "individuelle est enregistrée dans le journal d'audit IAM avec "
        "`bulk_prefix=<prefix>` en métadonnée.\n\n"
        "Cette action est IRRÉVERSIBLE. Toutes les applications consommatrices "
        "verront leur prochaine lecture échouer.\n\n"
        "Exemples :\n\n"
        "    cetic secret delete-folder prod/db\n\n"
        "    cetic secret delete-folder staging --yes",
    "Folder prefix (e.g. 'prod/db'). Deletes the leaf "
    "`prefix` (if it exists) AND the whole subtree `prefix/...`.":
        "Préfixe du dossier (ex : 'prod/db'). Supprime la feuille "
        "`prefix` (si elle existe) ET tout le sous-arbre `prefix/...`.",
    "Error: empty prefix.": "Erreur : préfixe vide.",
    "No secret under '{prefix}'.": "Aucun secret sous '{prefix}'.",
    "{count} secret(s) will be deleted under [bold]{prefix}/[/bold]:":
        "{count} secret(s) vont être supprimés sous [bold]{prefix}/[/bold] :",
    "... and {count} more": "... et {count} autres",
    "Confirm the deletion of the folder? This action is irreversible.":
        "Confirmer la suppression du dossier ? Cette action est irréversible.",
    "[bold]{count}[/bold] secret(s) deleted under '{prefix}/'.":
        "[bold]{count}[/bold] secret(s) supprimé(s) sous '{prefix}/'.",
    "Note: the response truncated the list of names to 100 "
    "entries (the deletion is complete).":
        "Note : la réponse a tronqué la liste des noms à 100 "
        "entrées (suppression bien complète).",
}
