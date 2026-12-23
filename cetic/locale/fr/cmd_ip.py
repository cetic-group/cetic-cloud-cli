"""French messages for cetic/commands/ip.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud public IPs": "IPs publiques CETIC Cloud",
    "Routed by edge": "Routée par edge",
    "Through firewall": "Via firewall",
    "The platform does not offer a choice of public IP type yet: "
    "run again without --type.":
        "La plateforme ne propose pas encore le choix du type d'IP publique : "
        "relancez sans --type.",
    "VPC egress {vpc}": "Sortie VPC {vpc}",
    "List the public IPs of the tenant.": "Liste les IPs publiques du tenant.",
    "Error: {detail}": "Erreur : {detail}",
    "Public IPs ({count})": "IPs publiques ({count})",
    "Address": "Adresse",
    "Name": "Nom",
    "Region": "Région",
    "Status": "Statut",
    "Attached to": "Attaché à",
    "Public IP types offered in a region, with the free IPs.":
        "Types d'IP publique proposés dans une région, avec les IPs libres.",
    "yes": "oui",
    "Public IP types: {region} ({count})": "Types d'IP publique : {region} ({count})",
    "Label": "Libellé",
    "Free IPs": "IPs libres",
    "Default": "Par défaut",
    "Allocate one or more public IPs.": "Alloue une ou plusieurs IPs publiques.",
    "Public IP type: edge (routed by edge), firewall (address from the "
    "firewall private network, private cloud only; every resource), nat "
    "(NAT 1:1). Without --type: the first offered type that still has "
    "free IPs in the region (see `cetic ip types`).":
        "Type d'IP publique : edge (routée par edge), firewall (adresse du réseau "
        "privé du firewall, cloud privé uniquement ; toutes les ressources), nat "
        "(NAT 1:1). Sans --type : le premier type proposé qui a encore des IPs "
        "libres dans la région (cf. `cetic ip types`).",
    "IP name (e.g. gateway-prod, fixed-ip-api)": "Nom de l'IP (ex : passerelle-prod, ip-fixe-api)",
    "What is this IP for?": "À quoi sert cette IP ?",
    "Number of IPs to allocate (1-8). If > 1, the name gets the suffix -1, -2, ...":
        "Nombre d'IPs à allouer (1-8). Si > 1, le nom est suffixé -1, -2, ...",
    "Invalid --type: '{value}'. Allowed values: {values}.":
        "--type invalide : '{value}'. Valeurs autorisées : {values}.",
    "IP allocated: {ip}": "IP allouée : {ip}",
    "Details of an IP.": "Détails d'une IP.",
    "Error: public IP not found or released: {ip}":
        "Erreur : IP publique introuvable ou libérée : {ip}",
    "Change the name / description of a public IP.":
        "Modifie le nom / la description d'une IP publique.",
    "New name (empty string to clear)": "Nouveau nom (chaîne vide pour effacer)",
    "New description (empty string to clear)": "Nouvelle description (chaîne vide pour effacer)",
    "Pass --label and/or --description": "Préciser --label et/ou --description",
    "IP updated: {ip}": "IP mise à jour : {ip}",
    "Release a public IP.": "Relâche une IP publique.",
    "Release IP {ip}?": "Relâcher l'IP {ip} ?",
    "IP released.": "IP relâchée.",
    "Attach the IP to a container, VM or LB.": "Attache l'IP à un container, VM ou LB.",
    "Pass a single target: --container, --vm or --lb":
        "Préciser une seule cible : --container, --vm ou --lb",
    "Attachment requested.": "Attachement demandé.",
    "Detach the IP.": "Détache l'IP.",
    "This IP is attached to the database {name}.":
        "Cette IP est attachée à la base de données {name}.",
    "Detach it with: {command} (engine: pg, mysql, redis or mongo).":
        "Détachez-la par : {command} (moteur : pg, mysql, redis ou mongo).",
    "Detachment requested.": "Détachement demandé.",
}
