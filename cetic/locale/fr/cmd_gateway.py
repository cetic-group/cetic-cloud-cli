"""French messages for cetic/commands/_gateway.py."""

MESSAGES: dict[str, str] = {
    "Cannot read \"{path}\": {error}.": "Lecture impossible de « {path} » : {error}.",
    "The page is {size} bytes long: the maximum is {max} bytes (7 KiB).":
        "La page fait {size} octets : le maximum est {max} octets (7 Kio).",
    "The page contains a null byte: an HTML file is expected.":
        "La page contient un octet nul : fichier HTML attendu.",
    "The page must be UTF-8 encoded.": "La page doit être encodée en UTF-8.",
    "The page is empty. To go back to the default page, use --reset-error-page.":
        "La page est vide. Pour revenir à la page par défaut, utilisez --reset-error-page.",
    "--cert-file and --key-file must be given together.":
        "--cert-file et --key-file doivent être fournis ensemble.",
    "\"{path}\" is not a PEM file.": "« {path} » n'est pas un fichier PEM.",
    "The private key is protected by a passphrase: provide it unencrypted "
    "(e.g. `openssl pkey -in key.pem -out key-clear.pem`).":
        "La clé privée est protégée par une phrase secrète : fournissez-la non chiffrée "
        "(ex. `openssl pkey -in cle.pem -out cle-claire.pem`).",
    "custom": "personnalisée",
    "default": "par défaut",
    "container scale set {id} (dynamic)": "scale set containers {id} (dynamique)",
    "VM scale set {id} (dynamic)": "scale set VM {id} (dynamique)",
    "{date} (expired)": "{date} (expiré)",
    "{date} (⚠ {days} d)": "{date} (⚠ {days} j)",
    "Resource created: {id}. The server did not apply replica_count={requested} "
    "(returned value: {actual}). Update the platform before creating the "
    "resource again; check the one already created.":
        "Ressource créée : {id}. Le serveur n'a pas appliqué replica_count={requested} "
        "(valeur retournée : {actual}). Mettez la plateforme à jour avant de recréer la "
        "ressource ; vérifiez celle déjà créée.",
    "ID not returned": "ID non retourné",
    "Available DNS-01 providers": "Providers DNS-01 disponibles",
    "Identifier": "Identifiant",
    "Label": "Libellé",
    "Required credentials": "Credentials requis",
}
