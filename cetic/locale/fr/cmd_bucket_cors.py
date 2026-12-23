"""French messages for cetic/commands/bucket_cors.py."""

MESSAGES: dict[str, str] = {
    "CORS rules of a bucket": "Règles CORS d'un bucket",
    "Show the CORS rules of the bucket.": "Affiche les règles CORS du bucket.",
    "Replace the CORS rules (or add a rule with --add).":
        "Remplace les règles CORS (ou ajoute une règle avec --add).",
    "Delete all the CORS rules of the bucket.": "Supprime toutes les règles CORS du bucket.",
    "Simulate a browser request against the stored rules.":
        "Simule une requête de navigateur contre les règles enregistrées.",
    "Bucket UUID": "UUID du bucket",
    "JSON file of rules (replaces everything)": "Fichier JSON de règles (remplace tout)",
    "Allowed origin (repeatable)": "Origine autorisée (répétable)",
    "Method (repeatable)": "Méthode (répétable)",
    "Allowed request header (repeatable)": "En-tête de requête autorisé (répétable)",
    "Exposed header (repeatable)": "En-tête exposé (répétable)",
    "Cache duration (seconds)": "Durée de mémorisation (secondes)",
    "Add the rule to the existing rules instead of replacing them":
        "Ajoute la règle aux règles existantes au lieu de les remplacer",
    "Write without checking the revision": "Écrit sans vérifier la révision",
    "CORS rules saved.": "Règles CORS enregistrées.",
    "Delete without checking the revision": "Supprime sans vérifier la révision",
    "CORS rules deleted.": "Règles CORS supprimées.",
    "Origin of the page": "Origine de la page",
    "Request header (repeatable)": "En-tête de la requête (répétable)",
    'The file must contain a list of rules (or {"rules": [...]}).':
        'Le fichier doit contenir une liste de règles (ou {"rules": [...]}).',
    "Specify at least one origin (--origin) or a file (--file).":
        "Précisez au moins une origine (--origin) ou un fichier (--file).",
    "CORS rules ({count}), status: {status}": "Règles CORS ({count}), statut : {status}",
    "Origins": "Origines",
    "Methods": "Méthodes",
    "Headers": "En-têtes",
    "Max age (s)": "Durée (s)",
    "Configuration set outside the platform: a first `set` takes it over.":
        "Configuration posée hors de la plateforme : un premier `set` la prend en charge.",
    "origin": "origine",
    "method": "méthode",
    "header": "en-tête",
    "Error: {detail}": "Erreur : {detail}",
    "--file cannot be combined with the rule options.":
        "--file ne se combine pas avec les options de règle.",
    "Delete the CORS rules of bucket {id}?": "Supprimer les règles CORS du bucket {id} ?",
    "Allowed": "Autorisé",
    "by rule {n}.": "par la règle {n}.",
    "Denied": "Refusé",
    "(cause: {cause}).": "(cause : {cause}).",
    "Unknown preset '{preset}' (choices: {choices}).":
        "Préréglage inconnu « {preset} » (choix : {choices}).",
    "Run the command again after reading the rules (`cors show`), or use --force.":
        "Relancez la commande après avoir relu les règles (`cors show`), ou utilisez --force.",
    "Headers set by the browser, not judged: {headers}":
        "En-têtes posés par le navigateur, non jugés : {headers}",
    "Unreadable file ({path}): {error}": "Fichier illisible ({path}) : {error}",
    "Unsupported method(s): {methods} (choices: {choices}).":
        "Méthode(s) non prise(s) en charge : {methods} (choix : {choices}).",
}
