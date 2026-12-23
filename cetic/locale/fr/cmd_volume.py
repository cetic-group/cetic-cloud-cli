"""French messages for cetic/commands/volume.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud block storage volumes": "Volumes de stockage bloc CETIC Cloud",
    "List volumes.": "Liste les volumes.",
    "Show a volume.": "Détails d'un volume.",
    "Create a volume.": "Crée un volume.",
    "Delete a volume.": "Supprime un volume.",
    "Attach a volume to a container or a VM.": "Attache un volume à un container ou une VM.",
    "Detach a volume.": "Détache un volume.",
    "Resize a volume (grow only).": "Redimensionne un volume (agrandissement uniquement).",
    "Size in GB": "Taille en GB",
    "Volume deleted.": "Volume supprimé.",
    "Target container UUID": "UUID du container cible",
    "Target VM UUID": "UUID de la VM cible",
    "Attachment requested.": "Attachement demandé.",
    "Detachment requested.": "Détachement demandé.",
    "New size in GB (must be larger than the current one)":
        "Nouvelle taille en GB (doit être supérieure à l'actuelle)",
    "Name": "Nom",
    "Region": "Région",
    "Size (GB)": "Taille (GB)",
    "Status": "Statut",
    "Attached to": "Attaché à",
    "Volume created: {id}": "Volume créé : {id}",
    "Error: specify --container or --vm (only one)":
        "Erreur : préciser --container ou --vm (un seul)",
    "Resize requested. New status: {status}":
        "Redimensionnement demandé. Nouveau statut : {status}",
    "Delete volume {id}?": "Supprimer le volume {id} ?",
    "Resize volume {id} to {size} GB?": "Redimensionner le volume {id} à {size} GB ?",
    "Error: {detail}": "Erreur : {detail}",
}
