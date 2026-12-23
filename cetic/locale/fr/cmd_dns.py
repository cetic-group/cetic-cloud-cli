"""French messages for cetic/commands/dns.py."""

MESSAGES: dict[str, str] = {
    "Type": "Type",
    "Name": "Nom",
    "Value": "Valeur",
    "Region": "Région",
    "Status": "Statut",
    "Values": "Valeurs",
    "Subnet": "Sous-réseau",
    "Records": "Enregistrements",
    "Address": "Adresse",
    "platform": "plateforme",
    "Subnet ID": "ID sous-réseau",
    "Managed by": "Géré par",
    "Zone deleted.": "Zone supprimée.",
    "Type: {types}": "Type : {types}",
    "Error: {detail}": "Erreur : {detail}",
    "Private DNS zones": "Zones DNS privées",
    "DNS zones ({count})": "Zones DNS ({count})",
    "Resolver: {addresses}": "Résolveur : {addresses}",
    "UUID or name of the zone": "UUID ou nom de la zone",
    "Records of a zone (rrsets)": "Enregistrements d'une zone (rrsets)",
    "Ownership record to publish": "Enregistrement de possession à publier",
    "Records of {zone} ({count})": "Enregistrements de {zone} ({count})",
    "No DNS zone named '{name}'.": "Aucune zone DNS nommée '{name}'.",
    "No {type} record on '{name}'.": "Aucun enregistrement {type} sur '{name}'.",
    "Resolver: one address per subnet": "Résolveur : une adresse par sous-réseau",
    "Delete {name} {type} ({values})?": "Supprimer {name} {type} ({values}) ?",
    "Then: cetic dns zone verify {zone}": "Puis : cetic dns zone verify {zone}",
    "Name of the zone, e.g. corp.internal": "Nom de la zone, ex. corp.internal",
    "Proof not found: the zone stays pending.":
        "Preuve non constatée : la zone reste en attente.",
    "Resolver not up yet: no address to query.":
        "Résolveur pas encore debout : aucune adresse à interroger.",
    "Record deleted: [bold]{name} {type}[/bold].":
        "Enregistrement supprimé : [bold]{name} {type}[/bold].",
    "List the private DNS zones of the organization.":
        "Liste les zones DNS privées de l'organisation.",
    "Delete the (name, type) pair and all its values.":
        "Supprime le couple (nom, type) et toutes ses valeurs.",
    "TTL in seconds (60 to 604800). API default: 3600.":
        "TTL en secondes (60 à 604800). Défaut API : 3600.",
    "Zone created: [bold]{id}[/bold] (status: {status})":
        "Zone créée : [bold]{id}[/bold] (statut : {status})",
    "Invalid --tier: '{tier}'. Allowed values: dev, prod.":
        "--tier invalide : '{tier}'. Valeurs autorisées : dev, prod.",
    "Private DNS: zones and records served in your network":
        "DNS privé : zones et enregistrements servis dans votre réseau",
    "Record created: [bold]{name} {type}[/bold] → {values}":
        "Enregistrement créé : [bold]{name} {type}[/bold] → {values}",
    "Zone verified: [bold]{name}[/bold] (status: {status})":
        "Zone vérifiée : [bold]{name}[/bold] (statut : {status})",
    "Zone sheet: state, resolver to query, ownership proof.":
        "Fiche d'une zone : état, résolveur à interroger, preuve de possession.",
    "Record replaced: [bold]{name} {type}[/bold] → {values}":
        "Enregistrement remplacé : [bold]{name} {type}[/bold] → {values}",
    "Invalid record type: {value}. Expected one of {allowed}.":
        "Type d'enregistrement invalide : {value}. Attendu un de {allowed}.",
    "Sign the zone. Pointless on a private zone (no chain of trust).":
        "Signer la zone. Sans objet sur une zone privée (aucune chaîne de confiance).",
    "Default TTL of the records (60 to 604800 s). Omitted = platform setting.":
        "TTL par défaut des enregistrements (60 à 604800 s). Omis = réglage plateforme.",
    "Values, in presentation syntax ('10 mail.example.com.', '\"v=spf1 -all\"')":
        "Valeurs, dans la syntaxe de présentation ('10 mail.exemple.com.', '\"v=spf1 -all\"')",
    "The resolver is provisioned in a few minutes. Follow with: cetic dns zone get {zone}":
        "Le résolveur est provisionné en quelques minutes. Suivre avec : "
        "cetic dns zone get {zone}",
    "Delete zone {name}? If it is the last one of the network, its resolver will be removed.":
        "Supprimer la zone {name} ? Si c'est la dernière du réseau, son résolveur sera "
        "démonté.",
    "Relative name (www), absolute name, or @ for the apex (253 characters at most, "
    "zone name included)":
        "Nom relatif (www), absolu, ou @ pour l'apex (253 caractères au plus, nom de la "
        "zone compris)",
    "This name is a public domain: publish this record in its public DNS, then run the "
    "verification again.":
        "Ce nom est un domaine public : publiez cet enregistrement dans son DNS public, "
        "puis relancez la vérification.",
    "From a machine, use the address of ITS subnet: an address taken from another "
    "network does not answer.":
        "Depuis une machine, utilisez l'adresse de SON sous-réseau : une adresse prise "
        "dans un autre réseau ne répond pas.",
    "Check the ownership proof of a public domain, then provision. Pointless on an "
    "internal suffix: nobody owns `.local`, there is nothing to prove.":
        "Constate la preuve de possession d'un domaine public, puis provisionne. Sans "
        "objet sur un suffixe interne : personne ne possède `.local`, il n'y a rien à "
        "prouver.",
    "UUID or name of the served VPC. It is the PRIVATE NETWORK, not the subnet: the "
    "resolver has a leg in each of them and answers the same zones there.":
        "UUID ou nom du VPC servi. C'est le RÉSEAU PRIVÉ, pas le sous-réseau : le "
        "résolveur a une patte dans chacun d'eux et y répond les mêmes zones.",
    "Machines receive this resolver [bold]when they are created[/bold]: those that "
    "already existed in this network keep theirs and will not see the zone.":
        "Les machines reçoivent ce résolveur [bold]à leur création[/bold] : celles qui "
        "existaient déjà dans ce réseau gardent le leur et ne verront pas la zone.",
    "List the records of the zone, values included. Those set by the platform (the NS "
    "of the apex) are read-only: they describe the zone, they cannot be changed.":
        "Liste les enregistrements de la zone, valeurs comprises. Ceux posés par la "
        "plateforme (le NS de l'apex) apparaissent en lecture seule : ils décrivent la "
        "zone, ils ne se modifient pas.",
    "dev = one server, prod = redundant pair (automatic failover). Property of the "
    "NETWORK: all the zones of the VPC share it. A tier other than the one already in "
    "place is refused (409), with the effective tier.":
        "dev = un serveur, prod = paire redondante (bascule auto). Propriété du RÉSEAU : "
        "toutes les zones du VPC la partagent. Un niveau différent de celui déjà en place "
        "est refusé (409), avec le niveau effectif.",
    "Delete a zone. Refused while it holds records. If it is the last zone of the "
    "network, the resolver is removed, and the machines already created keep querying "
    "it first: each uncached resolution waits for its timeout before falling back on "
    "the platform relay, until they are recreated.":
        "Supprime une zone. Refusée tant qu'elle porte des enregistrements. Si c'est la "
        "dernière zone du réseau, le résolveur est démonté, et les machines déjà créées "
        "continuent de l'interroger en premier : chaque résolution non mise en cache "
        "attend son délai d'expiration avant de basculer sur le relais de la plateforme, "
        "jusqu'à leur recréation.",
    "Create a private DNS zone served in a VPC. An internal suffix (`corp.internal`, "
    "`home.arpa`, `lan`) goes straight to provisioning. A **public domain** "
    "(`example.com`) starts pending proof: nothing is created until the TXT shown "
    "here is published in its public DNS and checked by `cetic dns zone verify`.":
        "Crée une zone DNS privée servie dans un VPC. Un suffixe interne "
        "(`corp.internal`, `home.arpa`, `lan`) part directement en provisionnement. Un "
        "**domaine public** (`exemple.com`) naît en attente de preuve : rien n'est créé "
        "tant que le TXT rendu ici n'est pas publié dans son DNS public et constaté par "
        "`cetic dns zone verify`.",
    "Set the (name, type) pair and ALL its values. [bold]REPLACES, does not add.[/bold] "
    "The unit of editing is the rrset: `cetic dns record set corp.internal www A "
    "10.0.0.11` on a name that already held `10.0.0.10` [bold]deletes[/bold] "
    "`10.0.0.10`. To add a value, list first (`cetic dns record list`) and send the "
    "full list again. That is why the command is called `set`: an `add` would lie.":
        "Pose le couple (nom, type) et TOUTES ses valeurs. [bold]REMPLACE, n'ajoute "
        "pas.[/bold] L'unité d'édition est le rrset : `cetic dns record set corp.internal "
        "www A 10.0.0.11` sur un nom qui portait déjà `10.0.0.10` [bold]supprime[/bold] "
        "`10.0.0.10`. Pour ajouter une valeur, listez d'abord (`cetic dns record list`) "
        "et renvoyez la liste complète. C'est pour cela que la commande s'appelle `set` : "
        "un `add` mentirait.",
}
