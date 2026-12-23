"""French messages for cetic/commands/_appgw_security.py."""

MESSAGES: dict[str, str] = {
    "Error: {message}": "Erreur : {message}",
    "Unreadable policy: a strict UTF-8 JSON object of at most 64 KiB is required, "
    "without duplicate keys.":
        "Politique illisible : objet JSON UTF-8 strict de 64 Kio maximum requis, sans clé "
        "dupliquée.",
    "The policy file and its explicit removal cannot be combined.":
        "Le fichier de politique et sa suppression explicite sont incompatibles.",
    "This installation does not support version 1 of the access policies.":
        "Cette installation ne prend pas en charge la version 1 des politiques d’accès.",
    "New policies are disabled on this installation; removing them is still available.":
        "Les nouvelles politiques sont désactivées sur cette installation ; leur suppression "
        "reste disponible.",
    "The security revision is not available; no change was sent.":
        "La révision de sécurité n’est pas disponible ; aucune modification envoyée.",
    "The response does not confirm the stored policies. Read the gateway again "
    "before retrying.":
        "La réponse ne confirme pas les politiques enregistrées. Relisez la passerelle avant "
        "de réessayer.",
    "The response contains an invalid policy; read the gateway again.":
        "La réponse contient une politique invalide ; relisez la passerelle.",
    "The response does not confirm the requested policy. Read the gateway "
    "again before retrying.":
        "La réponse ne confirme pas la politique demandée. Relisez la passerelle avant de "
        "réessayer.",
    "Policy stored; its enforcement is tracked in the security state of the gateway.":
        "Politique enregistrée ; son application est suivie dans l’état de sécurité de la "
        "passerelle.",
    "Access denied: insufficient permissions for this operation.":
        "Accès refusé : droits insuffisants pour cette opération.",
    "Resource not found.": "Ressource introuvable.",
    "The security configuration changed or is not available. Read the gateway "
    "again and check your changes before retrying manually.":
        "La configuration de sécurité a changé ou n’est pas disponible. Relisez la passerelle "
        "et vérifiez vos modifications avant de réessayer manuellement.",
    "Policy rejected: check its criteria, its limits and its compatibility with "
    "the certificates and the cache.":
        "Politique refusée : vérifiez ses critères, ses limites et sa compatibilité avec les "
        "certificats et le cache.",
    "The policy request failed. Read the gateway again before retrying.":
        "La demande de politique a échoué. Relisez la passerelle avant de réessayer.",
}
