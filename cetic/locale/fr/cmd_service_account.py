"""French messages for cetic/commands/service_account.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud service accounts (ccp_sa_ tokens)": "Service Accounts CETIC Cloud (tokens ccp_sa_)",
    "Access denied: insufficient rights (admin required).":
        "Accès refusé : droits insuffisants (admin requis).",
    "Service account not found.": "Service account introuvable.",
    "Conflict: {detail}": "Conflit : {detail}",
    "Invalid data: {detail}": "Données invalides : {detail}",
    "Server error ({status}). Try again later.": "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}": "Erreur HTTP {status}",
    "Error: {detail}": "Erreur : {detail}",
    "Token (copy it now, it will never be shown again):":
        "Token (à copier maintenant, il ne sera plus jamais affiché) :",
    "Visible prefix: {prefix}": "Préfixe visible : {prefix}",
    "Token saved in the keyring.": "Token enregistré dans le trousseau.",
    "List the service accounts of the current organization.":
        "Liste les service accounts de l'organisation courante.",
    "Service accounts ({count})": "Service accounts ({count})",
    "Name": "Nom",
    "Prefix": "Préfixe",
    "Created": "Créé le",
    "Last used": "Dernière utilisation",
    "Expires": "Expire",
    "Rotated": "Rotation",
    "Details of a service account (never the token: only the prefix is shown).":
        "Détails d'un service account (jamais le token : seul le préfixe est exposé).",
    "Service account {name}": "Service account {name}",
    "Invalid date: {date} (expected format YYYY-MM-DD, no time).":
        "Date invalide : {date} (format attendu AAAA-MM-JJ, sans heure).",
    "The expiration date must be between tomorrow and 3650 days.":
        "La date d'expiration doit être entre demain et 3650 jours.",
    "Create a service account. The full token is returned ONLY ONCE. Optionally, "
    "`--save-keyring` stores the token in the system keyring (macOS Keychain, Linux "
    "libsecret, Windows Credential Manager).":
        "Crée un service account. Token complet retourné UNE SEULE FOIS. Optionnellement, "
        "`--save-keyring` stocke le token dans le trousseau système (Keychain macOS, "
        "libsecret Linux, Credential Manager Windows).",
    "Name of the service account": "Nom du service account",
    "Validity in days (1-3650)": "Durée de validité en jours (1-3650)",
    "Expiration date YYYY-MM-DD (UTC day), converted into days for the API; "
    "a time is not accepted (the API counts whole days).":
        "Date d'expiration AAAA-MM-JJ (jour UTC), convertie en jours pour l'API ; "
        "l'heure n'est pas acceptée (l'API compte des jours entiers).",
    "Store the token in the system keyring (no prompt)":
        "Stocke le token dans le trousseau système (sans prompt)",
    "--expires-in-days or --expires-at, not both.": "--expires-in-days ou --expires-at, pas les deux.",
    "Service account created: [bold]{name}[/bold] ({id})":
        "Service account créé : [bold]{name}[/bold] ({id})",
    "Regenerate the token (the old one is invalid immediately, no grace period).":
        "Régénère le token (ancien invalide immédiatement, pas de période de grâce).",
    "Store the new token in the system keyring": "Stocke le nouveau token dans le trousseau système",
    "Token rotated for [bold]{name}[/bold]. The old token is now invalid.":
        "Token rotaté pour [bold]{name}[/bold]. L'ancien token est désormais invalide.",
    "Delete a service account (irreversible).": "Supprime un service account (irréversible).",
    "Delete service account {name}? This cannot be undone.":
        "Supprimer le service account {name} ? Cette action est irréversible.",
    "Service account deleted.": "Service account supprimé.",
}
