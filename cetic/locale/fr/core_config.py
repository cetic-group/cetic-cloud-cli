"""French messages for cetic/config.py."""

MESSAGES: dict[str, str] = {
    "Error: {path} cannot be rewritten without losing values (key `{key}` "
    "spread over several lines or quoted?). Nothing was changed: fix the "
    "file by hand.":
        "Erreur : {path} ne peut pas être réécrit sans perdre des valeurs (clé "
        "`{key}` sur plusieurs lignes ou entre guillemets ?). Rien n'a été "
        "modifié : corrigez le fichier à la main.",
}
