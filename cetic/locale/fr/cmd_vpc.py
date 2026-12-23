"""French messages for cetic/commands/vpc.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud VPCs": "VPCs CETIC Cloud",
    "VNets, sub-resources of a VPC": "VNets, sous-ressources d'un VPC",
    "Private IP reservations in a VNet": "Réservations d'IP privées dans un VNet",
    "Firewall rules of a VNet": "Règles de firewall d'un VNet",
    "Internet egress": "Sortie internet",
    "Isolated network": "Réseau isolé",
    "reserved, not in service yet": "réservée, pas encore en service",
    "being put in service": "mise en service",
    "in service": "en service",
    "returning to the pool": "retour au pool en cours",
    "in error": "en erreur",
    "Shared (IP {ip}: {status})": "Partagée (IP {ip} : {status})",
    "Shared": "Partagée",
    "Dedicated, IP awaiting allocation": "Dédiée, IP en attente d'attribution",
    "Dedicated {ip} ({status})": "Dédiée {ip} ({status})",
    "unknown status": "statut inconnu",
    "HTTP error {code}": "Erreur HTTP {code}",
    "Dedicated egress IP unavailable for now: {detail}":
        "IP de sortie dédiée indisponible pour le moment : {detail}",
    "Dedicated egress IP refused: {detail}": "IP de sortie dédiée refusée : {detail}",
    "Error: {detail}": "Erreur : {detail}",
    "the platform did not apply the dedicated egress IP option "
    "(feature not available on this platform yet).":
        "la plateforme n'a pas pris en compte l'option d'IP de sortie dédiée "
        "(fonctionnalité pas encore disponible sur cette plateforme).",
    "List the VPCs.": "Liste les VPCs.",
    "VPCs ({count})": "VPCs ({count})",
    "Name": "Nom",
    "Region": "Région",
    "Status": "Statut",
    "Details of a VPC.": "Détails d'un VPC.",
    "Create a VPC.": "Crée un VPC.",
    "Private address block of the VPC (RFC1918, /16-/24). Allocated "
    "automatically when omitted.":
        "Bloc d'adressage privé du VPC (RFC1918, /16-/24). Auto-alloué si omis.",
    "Public egress IP of the VPC's own, kept while the option stays "
    "enabled (billed, outside the public IP quota). Without the option: "
    "shared platform internet egress, TCP 25 blocked.":
        "IP publique de sortie propre au VPC, conservée tant que l'option reste "
        "active (facturée, hors quota d'IP publiques). Sans l'option : sortie "
        "internet partagée de la plateforme, TCP 25 bloqué.",
    "VPC {id} was created with the shared internet egress.":
        "Le VPC {id} a été créé avec la sortie internet partagée.",
    "VPC created: [bold]{id}[/bold]": "VPC créé : [bold]{id}[/bold]",
    "Internet egress: {egress}": "Sortie internet : {egress}",
    "Delete a VPC.": "Supprime un VPC.",
    "Delete VPC {id}?": "Supprimer le VPC {id} ?",
    "VPC deleted.": "VPC supprimé.",
    "List the VNets of a VPC.": "Liste les VNets d'un VPC.",
    "UUID of the parent VPC": "UUID du VPC parent",
    "VNets of VPC {vpc} ({count})": "VNets du VPC {vpc} ({count})",
    "Egress": "Sortie",
    "Create a VNet in a VPC (isolated network by default; CIDR "
    "allocated automatically when omitted).":
        "Crée un VNet dans un VPC (réseau isolé par défaut ; CIDR auto-attribué si omis).",
    "e.g. 10.0.0.0/24, allocated automatically when omitted":
        "ex : 10.0.0.0/24, auto-attribué si omis",
    "--snat = internet egress; --no-snat (default) = isolated network":
        "--snat = sortie internet ; --no-snat (défaut) = réseau isolé",
    "VNet created: [bold]{id}[/bold]": "VNet créé : [bold]{id}[/bold]",
    "Delete a VNet.": "Supprime un VNet.",
    "Delete VNet {id}?": "Supprimer le VNet {id} ?",
    "VNet deleted.": "VNet supprimé.",
    "Enable or disable the isolation (firewall) of a VNet.":
        "Active ou désactive l'isolation (firewall) d'un VNet.",
    "UUID of the VNet": "UUID du VNet",
    "Enable or disable the isolation": "Activer ou désactiver l'isolation",
    "Isolation enabled on VNet {vnet}.": "Isolation activée sur le VNet {vnet}.",
    "Isolation disabled on VNet {vnet}.": "Isolation désactivée sur le VNet {vnet}.",
    "List the IP reservations of a VNet.": "Liste les réservations IP d'un VNet.",
    "IP reservations of VNet {vnet} ({count})": "Réservations IP du VNet {vnet} ({count})",
    "Range end": "Fin plage",
    "Type": "Type",
    "IP count": "Nb IPs",
    "Reserve a private IP or IP range in a VNet.":
        "Réserve une IP ou une plage d'IPs privées dans un VNet.",
    "Reservation name": "Nom de la réservation",
    "First IP (or single IP)": "IP de début (ou IP unique)",
    "Last IP of a range": "IP de fin pour une plage",
    "Reservation created: [bold]{id}[/bold]": "Réservation créée : [bold]{id}[/bold]",
    "Delete an IP reservation.": "Supprime une réservation IP.",
    "UUID of the reservation": "UUID de la réservation",
    "Delete reservation {id}?": "Supprimer la réservation {id} ?",
    "Reservation deleted.": "Réservation supprimée.",
    "List the firewall rules of a VNet.": "Liste les règles de firewall d'un VNet.",
    "Firewall rules of VNet {vnet} ({count})": "Règles firewall du VNet {vnet} ({count})",
    "Enabled": "Activé",
    "Create a firewall rule on a VNet (with or without isolation "
    "enabled).":
        "Crée une règle de firewall sur un VNet (avec ou sans isolation activée).",
    "Source CIDR, e.g. 10.0.0.0/24": "CIDR source, ex : 10.0.0.0/24",
    "Destination CIDR": "CIDR destination",
    "Destination port, e.g. 443 or 8000-9000": "Port destination, ex : 443 ou 8000-9000",
    "Position (evaluation order)": "Position (ordre d'évaluation)",
    "Rule created: [bold]{id}[/bold]": "Règle créée : [bold]{id}[/bold]",
    "Rule {id}": "Règle {id}",
    "Delete a firewall rule.": "Supprime une règle de firewall.",
    "UUID of the rule": "UUID de la règle",
    "Delete rule {id}?": "Supprimer la règle {id} ?",
    "Rule deleted.": "Règle supprimée.",
    "Change the name / internet access of a VNet.":
        "Modifie le nom / l'accès internet d'un VNet.",
    "UUID of the VPC": "UUID du VPC",
    "New name": "Nouveau nom",
    "Enable/disable outbound internet access": "Activer/désactiver l'accès internet sortant",
    "Nothing to change (--name and/or --snat).": "Rien à modifier (--name et/ou --snat).",
    "VNet updated.": "VNet mis à jour.",
    "Change the live settings of a VPC (name, tags, dedicated egress IP).":
        "Modifie les paramètres à chaud d'un VPC (nom, tags, IP de sortie dédiée).",
    "Tag (repeatable; replaces the whole set of tags)":
        "Tag (répétable ; remplace l'ensemble des tags)",
    "Enable / disable the dedicated public egress IP of the VPC. "
    "Disabling returns the IP to the pool AT ONCE: it is lost.":
        "Activer / désactiver l'IP publique de sortie dédiée du VPC. "
        "Désactiver rend l'IP au pool AUSSITÔT : elle est perdue.",
    "Do not ask for confirmation (disabling)": "Ne pas demander de confirmation (désactivation)",
    "Nothing to change (--name, --tag and/or "
    "--dedicated-egress-ip/--no-dedicated-egress-ip).":
        "Rien à modifier (--name, --tag et/ou "
        "--dedicated-egress-ip/--no-dedicated-egress-ip).",
    "VPC updated: [bold]{name}[/bold]": "VPC mis à jour : [bold]{name}[/bold]",
    "IP {ip} of VPC {vpc}": "L'IP {ip} du VPC {vpc}",
    "The dedicated egress IP of VPC {vpc}": "L'IP de sortie dédiée du VPC {vpc}",
    "{which} will return to the pool AT ONCE, with no grace period: it is lost "
    "and cannot be recovered (enabling the option again allocates another IP). "
    "The VPC goes back to the shared internet egress (TCP 25 blocked): think of "
    "the partners that filter on this IP.":
        "{which} retournera au pool AUSSITÔT, sans délai de grâce : elle est perdue "
        "et ne pourra pas être récupérée (une réactivation attribue une autre IP). "
        "Le VPC repasse sur la sortie internet partagée (TCP 25 bloqué) : pensez "
        "aux partenaires qui filtrent sur cette IP.",
    "Disable the dedicated egress IP?": "Désactiver l'IP de sortie dédiée ?",
}
