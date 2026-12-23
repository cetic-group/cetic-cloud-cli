"""French messages for cetic/commands/bucket.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud S3 buckets": "Buckets S3 CETIC Cloud",
    "List S3 buckets.": "Liste les buckets S3.",
    "Show a bucket.": "Détails d'un bucket.",
    "Show the master S3 credentials of the bucket.": "Affiche les credentials master S3 du bucket.",
    "Create an S3 bucket.": "Crée un bucket S3.",
    "Delete a bucket.": "Supprime un bucket.",
    "S3 keys scoped to a bucket": "Clés S3 scopées par bucket",
    "List the S3 keys of a bucket, or the legacy keys of the organization.":
        "Liste les clés S3 d'un bucket, ou les anciennes clés de l'organisation.",
    "Create an S3 key limited to one bucket. The credentials are shown only once.":
        "Crée une clé S3 limitée à un bucket. Les credentials ne sont affichés qu'une seule fois.",
    "Revoke an S3 key (permanent deletion).": "Révoque une clé S3 (suppression permanente).",
    "Change the visibility of a bucket and the limits of its signed upload URLs.\n\n"
    "The limits apply to new signed URLs (PUT). They change neither the URLs "
    "already created nor the rights of the access keys.":
        "Modifie la visibilité d'un bucket et les limites de ses URL signées d'envoi.\n\n"
        "Les limites valent pour les nouvelles URL signées (PUT). Elles ne changent ni les "
        "URL déjà créées, ni les droits des clés d'accès.",
    "Generate a signed URL to read (GET) or upload (PUT) an object.\n\n"
    "With --content-length and --content-type, the storage refuses any upload whose "
    "size or type differs. The link stays usable until it expires.":
        "Génère une URL signée pour lire (GET) ou envoyer (PUT) un objet.\n\n"
        "Avec --content-length et --content-type, le stockage refuse tout envoi dont la "
        "taille ou le type diffère. Le lien reste utilisable jusqu'à son expiration.",
    "S3 credentials": "Credentials S3",
    "Bucket deleted.": "Bucket supprimé.",
    "Bucket UUID: its keys. Without --bucket: legacy keys of the organization "
    "(created before per-bucket keys).":
        "UUID du bucket : ses clés. Sans --bucket : anciennes clés de "
        "l'organisation (créées avant les clés par bucket).",
    "Filter of the legacy keys (without --bucket)": "Filtre des anciennes clés (sans --bucket)",
    "Bucket UUID": "UUID du bucket",
    "Validity in days (1 to 3650)": "Durée de validité en jours (1 à 3650)",
    "UUID of the key's bucket. Without --bucket: legacy key of the organization.":
        "UUID du bucket de la clé. Sans --bucket : ancienne clé de l'organisation.",
    "Key revoked.": "Clé révoquée.",
    "Make the bucket public or private": "Rendre le bucket public ou privé",
    "File type allowed in signed upload URLs (e.g. application/pdf, 'image/*'). "
    "Repeatable; replaces the current list.":
        "Type de fichier permis dans les URL signées d'envoi (ex. application/pdf, "
        "'image/*'). Répétable ; remplace la liste en place.",
    "Remove the type limit": "Retire la limite de types",
    "Maximum size of an upload through a signed URL: bytes, or an integer followed by "
    "KiB, MiB, GiB or TiB (e.g. 10MiB)":
        "Taille maximale d'un envoi par URL signée : octets, ou nombre entier suivi de "
        "KiB, MiB, GiB ou TiB (ex. 10MiB)",
    "Remove the size limit": "Retire la limite de taille",
    "Object key (full path)": "Clé de l'objet (chemin complet)",
    "GET (read) or PUT (upload)": "GET (lecture) ou PUT (envoi)",
    "Validity in seconds (60 to 604800)": "Durée de validité en secondes (60 à 604800)",
    "PUT: exact file size in bytes, signed into the link":
        "PUT : taille exacte du fichier en octets, signée dans le lien",
    "PUT: file type (e.g. image/png), signed into the link":
        "PUT : type du fichier (ex. image/png), signé dans le lien",
    "Protect the link with a password (4 characters minimum)":
        "Protège le lien par un mot de passe (4 caractères minimum)",
    "Signed URL": "URL signée",
    "Save these credentials: they will not be shown again.":
        "Sauvegardez ces credentials : ils ne seront plus affichés.",
    "Name": "Nom",
    "Region": "Région",
    "Status": "Statut",
    "Bucket created: {id}": "Bucket créé : {id}",
    "--region only applies to legacy keys (without --bucket).":
        "--region ne s'applique qu'aux anciennes clés (sans --bucket).",
    "S3 keys ({count})": "Clés S3 ({count})",
    "Label": "Libellé",
    "Access": "Accès",
    "Key prefix": "Prefix clé",
    "Expires on": "Expire le",
    "Key created: {id}": "Clé créée : {id}",
    "S3 bucket:": "Bucket S3 :",
    "--allowed-type and --any-type are mutually exclusive.":
        "--allowed-type et --any-type s'excluent.",
    "--max-upload-size and --any-size are mutually exclusive.":
        "--max-upload-size et --any-size s'excluent.",
    "Specify [bold]--public[/bold] or [bold]--private[/bold], or an upload limit (see --help).":
        "Précisez [bold]--public[/bold] ou [bold]--private[/bold], "
        "ou une limite d'envoi (voir --help).",
    "Bucket is now [bold]public[/bold].": "Bucket désormais [bold]public[/bold].",
    "Bucket is now [bold]private[/bold].": "Bucket désormais [bold]privé[/bold].",
    "The API did not store the upload limits: it does not support them yet.":
        "L'API n'a pas enregistré les limites d'envoi : elle ne les prend pas encore en charge.",
    "The method must be GET or PUT.": "La méthode doit être GET ou PUT.",
    "--content-length and --content-type only apply to an upload (--method PUT).":
        "--content-length et --content-type ne s'appliquent qu'à un envoi (--method PUT).",
    "--content-length must be a number of bytes greater than 0.":
        "--content-length doit être un nombre d'octets supérieur à 0.",
    "The upload must repeat these headers exactly, otherwise the storage refuses it.":
        "L'envoi doit reprendre ces en-têtes à l'identique, sinon le stockage le refuse.",
    "Delete bucket {id}?": "Supprimer le bucket {id} ?",
    "Revoke key {id}?": "Révoquer la clé {id} ?",
    "--allowed-type is empty. To remove the limit: --any-type.":
        "--allowed-type est vide. Pour retirer la limite : --any-type.",
    "Allowed types: {types}": "Types permis : {types}",
    "Maximum size: {size}": "Taille maximale : {size}",
    "A bucket key? Run again with --bucket <UUID>.":
        "Clé d'un bucket ? Relancez avec --bucket <UUID>.",
    "--max-upload-size: an integer number of bytes, or followed by KiB, MiB, GiB or TiB, "
    "from 1 byte to 5 TiB (e.g. 10MiB).":
        "--max-upload-size : nombre entier d'octets, ou suivi de KiB, MiB, GiB ou TiB, "
        "de 1 octet à 5 TiB (ex. 10MiB).",
    "all": "tous",
    "no limit": "sans limite",
    "Error: {detail}": "Erreur : {detail}",
    "{count} bytes": "{count} octets",
}
