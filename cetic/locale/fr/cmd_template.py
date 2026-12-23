"""French messages for cetic/commands/template.py."""

MESSAGES: dict[str, str] = {
    "Custom templates (reusable container/VM snapshots)":
        "Templates custom (snapshots container/VM réutilisables)",
    "Name": "Nom",
    "Region": "Région",
    "Status": "Statut",
    "Disk GB": "Disque GB",
    "List the custom templates of the organization.":
        "Liste les templates customs de l'organisation.",
    "Show a custom template.": "Affiche un template custom.",
    "Create a template from a container snapshot.\n\n"
    "No need to stop it: the platform stops it while cloning, then restarts it. "
    "Creation is asynchronous: check the state with `cetic template get <id>`.":
        "Crée un template à partir d'un snapshot container.\n\n"
        "Inutile de l'arrêter : la plateforme l'arrête le temps du clonage puis le "
        "redémarre. La création est asynchrone : vérifier l'état avec "
        "`cetic template get <id>`.",
    "Create a template from a VM snapshot.\n\n"
    "No need to stop it: the platform stops it while cloning, then restarts it. "
    "Creation is asynchronous: check the state with `cetic template get <id>`.":
        "Crée un template à partir d'un snapshot VM.\n\n"
        "Inutile de l'arrêter : la plateforme l'arrête le temps du clonage puis la "
        "redémarre. La création est asynchrone : vérifier l'état avec "
        "`cetic template get <id>`.",
    "Update the name or the description of a template.":
        "Met à jour le nom ou la description d'un template.",
    "Delete a custom template.": "Supprime un template custom.",
    "Custom templates": "Templates custom",
    "Template UUID": "UUID du template",
    "Source container UUID": "UUID du container source",
    "Template name": "Nom du template",
    "Source VM UUID": "UUID de la VM source",
    "Skip the confirmation": "Passe la confirmation",
    "Template being created": "Template en création",
    "Template updated": "Template mis à jour",
    "Template deleted": "Template supprimé",
    "Nothing to update (use --name or --description).":
        "Rien à mettre à jour (utiliser --name ou --description).",
    "Delete template {id}?": "Supprimer le template {id} ?",
    "Error: {detail}": "Erreur : {detail}",
}
