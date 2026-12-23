"""French messages for cetic/commands/key.py."""

MESSAGES: dict[str, str] = {
    "SSH keys": "Clés SSH",
    "Access denied: insufficient rights. A `user` key can only be deleted by its "
    "creator; `org`/`tenant` keys require an admin/owner role.":
        "Accès refusé : droits insuffisants. Une clé `user` ne peut être supprimée que "
        "par son créateur ; les clés `org`/`tenant` requièrent un rôle admin/owner.",
    "SSH key not found.": "Clé SSH introuvable.",
    "Add a public SSH key to the account.": "Ajoute une clé SSH publique au compte.",
    "Name": "Nom",
    "Added on": "Ajoutée le",
    "List the visible SSH keys (user + org + tenant depending on your rights).":
        "Liste les clés SSH visibles (user + org + tenant selon vos droits).",
    "Delete an SSH key from the account.": "Supprime une clé SSH du compte.",
    "Key name": "Nom de la clé",
    "Path to the public key (e.g. ~/.ssh/id_ed25519.pub)":
        "Chemin vers la clé publique (ex. ~/.ssh/id_ed25519.pub)",
    "Key visibility (user=personal, org=organization, tenant=whole account)":
        "Visibilité de la clé (user=personnelle, org=organisation, tenant=tout le compte)",
    "SSH key ID": "ID de la clé SSH",
    "Delete without confirmation": "Supprimer sans confirmation",
    "Conflict: {detail}": "Conflit : {detail}",
    "Invalid data: {detail}": "Données invalides : {detail}",
    "Server error ({status}). Try again later.": "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}": "Erreur HTTP {status}",
    "Key added": "Clé ajoutée",
    "Key deleted.": "Clé supprimée.",
    "No SSH key registered.": "Aucune clé SSH enregistrée.",
    "Delete key {id}?": "Supprimer la clé {id} ?",
    "Error: {detail}": "Erreur : {detail}",
    "Invalid --scope: '{scope}'. Allowed values: {values}.":
        "--scope invalide : '{scope}'. Valeurs autorisées : {values}.",
}
