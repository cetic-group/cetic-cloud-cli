"""French messages for cetic/_resolve.py."""

MESSAGES: dict[str, str] = {
    "Error: {detail}": "Erreur : {detail}",
    "No resource named '{name}' found.": "Aucune ressource nommée '{name}' trouvée.",
    "Several resources named '{name}' ({count}). Use the UUID.":
        "Plusieurs ressources nommées '{name}' ({count}). Utilisez l'UUID.",
    "Unknown principal type: {type}. Expected one of {values}.":
        "Type de principal inconnu : {type}. Attendu un de {values}.",
    "For `{type}`, only a UUID is accepted (principals of this type cannot be listed).":
        "Pour `{type}`, seul un UUID est accepté (pas de listing de principals de ce type).",
    "No `{type}` principal with {field}={value}.": "Aucun principal `{type}` avec {field}={value}.",
    "Several `{type}` principals with {field}={value} ({count}). Use the UUID.":
        "Plusieurs principals `{type}` avec {field}={value} ({count}). Utilisez l'UUID.",
}
