"""French messages for cetic/commands/config_cmd.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud CLI configuration": "Configuration CLI CETIC Cloud",
    "Stored region ({values}), not applied by the commands yet":
        "Région enregistrée ({values}), pas encore appliquée par les commandes",
    "Output format ({values})": "Format de sortie ({values})",
    "CLI language ({values}), English by default": "Langue de la CLI ({values}), anglais par défaut",
    "API URL (development only)": "URL API (développement uniquement)",
    "Show the whole current configuration.": "Affiche toute la configuration courante.",
    "CETIC Cloud configuration": "Configuration CETIC Cloud",
    "Key": "Clé",
    "Value": "Valeur",
    "Source": "Source",
    "file": "fichier",
    "Show the value of a configuration key (token masked unless --reveal).":
        "Affiche la valeur d'une clé de configuration (jeton masqué sauf --reveal).",
    "Configuration key": "Clé de configuration",
    "Show a secret value in clear text": "Affiche une valeur secrète en clair",
    "Key '{key}' is not set.": "Clé '{key}' non définie.",
    "(masked: use --reveal to show it)": "(masqué : --reveal pour l'afficher)",
    "Set a configuration value.": "Définit une valeur de configuration.",
    "Unknown key: '{key}'. Valid keys: {keys}": "Clé inconnue : '{key}'. Clés valides : {keys}",
    "Invalid region. Accepted values: {values}": "Région invalide. Valeurs acceptées : {values}",
    "Invalid format. Accepted values: {values}": "Format invalide. Valeurs acceptées : {values}",
    "Invalid language. Accepted values: {values}": "Langue invalide. Valeurs acceptées : {values}",
    "The CLI now speaks English. CCP_LANG overrides this setting.":
        "La CLI parle désormais français. CCP_LANG a priorité sur ce réglage.",
    "The commands do not read this region yet: pass --region.":
        "Les commandes ne lisent pas encore cette région : passez --region.",
}
