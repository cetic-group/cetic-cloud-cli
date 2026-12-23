"""French messages for cetic/commands/org.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud organizations (orgs)": "Organisations CETIC Cloud (orgs)",
    "Error: {detail}": "Erreur : {detail}",
    "List the organizations of the current tenant.": "Liste les organisations du tenant courant.",
    "Orgs ({count})": "Orgs ({count})",
    "Name": "Nom",
    "Default": "Par défaut",
    "Card": "Carte",
    "Subscr.": "Abonn.",
    "Details of an org.": "Détails d'une org.",
    "Create an org. A payment card must be attached to the account.":
        "Crée une org. Une carte de paiement doit être attachée au compte.",
    "Org created: [bold]{id}[/bold]": "Org créée : [bold]{id}[/bold]",
    "Delete an org (not possible if is_default).": "Supprime une org (impossible si is_default).",
    "Delete org {id}?": "Supprimer l'org {id} ?",
    "Org deleted.": "Org supprimée.",
    "Update the name or the description of an org.":
        "Met à jour le nom ou la description d'une org.",
    "No change requested.": "Aucune modification demandée.",
    "Org updated: [bold]{name}[/bold]": "Org mise à jour : [bold]{name}[/bold]",
    "Activate an org (renews the JWT with the new active_org_id).":
        "Active une org (renouvelle le JWT avec le nouveau active_org_id).",
    "Active org = [bold]{active}[/bold] (requested: {requested}).":
        "Org active = [bold]{active}[/bold] (demandée : {requested}).",
    "Active org updated.": "Org active mise à jour.",
}
