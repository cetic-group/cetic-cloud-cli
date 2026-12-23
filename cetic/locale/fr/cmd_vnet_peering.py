"""French messages for cetic/commands/vnet_peering.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud VNet-to-VNet peerings": "Peerings VNet↔VNet CETIC Cloud",
    "Name": "Nom",
    "Status": "Statut",
    "Created": "Créé le",
    "Error: {detail}": "Erreur : {detail}",
    "List the tenant's VNet-to-VNet peerings.": "Liste les peerings VNet↔VNet du tenant.",
    "VNet-to-VNet peerings ({count})": "Peerings VNet↔VNet ({count})",
    "Details of a VNet-to-VNet peering.": "Détails d'un peering VNet↔VNet.",
    "UUID of the VNet peering": "UUID du peering VNet",
    "VNet peering {name}": "Peering VNet {name}",
    "Create a peering between two VNets of different VPCs (same region).":
        "Crée un peering entre deux VNets de VPCs différents (même région).",
    "Peering name": "Nom du peering",
    "UUID of the first VNet": "UUID du premier VNet",
    "UUID of the second VNet": "UUID du second VNet",
    "VNet peering created: [bold]{id}[/bold] (status: {status})":
        "Peering VNet créé : [bold]{id}[/bold] (statut : {status})",
    "Delete a VNet-to-VNet peering.": "Supprime un peering VNet↔VNet.",
    "Delete peering {id}?": "Supprimer le peering {id} ?",
    "VNet peering deleted.": "Peering VNet supprimé.",
}
