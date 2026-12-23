"""French messages for cetic/_load.py."""

MESSAGES: dict[str, str] = {
    "File not found: {path}": "Fichier introuvable : {path}",
    "Cannot read {path}: {error}": "Impossible de lire {path} : {error}",
    "Invalid JSON ({path}, line {line}): {error}": "JSON invalide ({path}, ligne {line}) : {error}",
    "The policy document must be a JSON object (got {type}).":
        "Le document policy doit être un objet JSON (reçu {type}).",
    "Field `statements` missing or empty. Expected format: "
    "{{ \"statements\": [ {{effect, actions, resources}}, ... ] }}":
        "Champ `statements` manquant ou vide. Format attendu : "
        "{{ \"statements\": [ {{effect, actions, resources}}, ... ] }}",
    "statements[{index}] must be a JSON object.": "statements[{index}] doit être un objet JSON.",
    "statements[{index}].effect must be `Allow` or `Deny` (got {value}).":
        "statements[{index}].effect doit être `Allow` ou `Deny` (reçu {value}).",
    "statements[{index}].actions must be a non-empty list "
    "(e.g. [\"registry:Pull\", \"bucket:*\"]).":
        "statements[{index}].actions doit être une liste non vide "
        "(ex : [\"registry:Pull\", \"bucket:*\"]).",
    "statements[{index}].actions must hold strings (got {value}).":
        "statements[{index}].actions doit contenir des chaînes (reçu {value}).",
    "statements[{index}].resources must be a non-empty list "
    "(e.g. [\"arn:ccp:bucket:*:UUID:*\"] or [\"*\"]).":
        "statements[{index}].resources doit être une liste non vide "
        "(ex : [\"arn:ccp:bucket:*:UUID:*\"] ou [\"*\"]).",
    "statements[{index}].resources must hold strings (got {value}).":
        "statements[{index}].resources doit contenir des chaînes (reçu {value}).",
    "statements[{index}].resources: invalid ARN `{arn}`: {error}":
        "statements[{index}].resources : ARN invalide `{arn}` : {error}",
}
