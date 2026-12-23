"""French messages for cetic/commands/lb.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud Load Balancers": "Load Balancers CETIC Cloud",
    "container:UUID:PORT[:WEIGHT], vm:UUID:PORT[:WEIGHT], "
    "ctss:UUID:PORT[:WEIGHT] (container scale set) or "
    "vmss:UUID:PORT[:WEIGHT] (VM scale set)":
        "container:UUID:PORT[:WEIGHT], vm:UUID:PORT[:WEIGHT], "
        "ctss:UUID:PORT[:WEIGHT] (scale set de containers) ou "
        "vmss:UUID:PORT[:WEIGHT] (scale set de VM)",
    "Backends of an LB listener": "Backends d'un listener LB",
    "Listeners of an LB (add, certificate rotation)":
        "Listeners d'un LB (ajout, rotation de certificat)",
    "List the available Load Balancer plans (lb-small/medium/large).":
        "Liste les plans Load Balancer disponibles (lb-small/medium/large).",
    "List the load balancers.": "Liste les load balancers.",
    "Details of a load balancer.": "Détails d'un load balancer.",
    "Create a load balancer, optionally with an HTTPS listener + Let's Encrypt.\n\n"
    "The plan sets the capacity of each instance. The number of instances is "
    "chosen at creation: 1 without redundancy or 2 for high availability.\n\n"
    "A single listener can be defined at creation with `--listener-protocol` + "
    "`--listener-port` (both required together), with its backends (`--backend`, "
    "repeatable) and, for an `https` listener, a Let's Encrypt certificate "
    "(`--domain` + `--acme-challenge`).\n\n"
    "Examples:\n\n"
    "  # Bare LB (add listeners with Terraform for multi-listener topologies)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid>\n\n"
    "  # LB with an HTTPS listener + Let's Encrypt cert (HTTP-01 validation)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
    "    --listener-protocol https --listener-port 443 \\\n"
    "    --domain www.example.com --acme-challenge http01 \\\n"
    "    --backend container:<ct-uuid>:8080\n\n"
    "  # DNS-01 validation (provider + credentials required)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
    "    --listener-protocol https --listener-port 443 \\\n"
    "    --domain www.example.com --acme-challenge dns01 \\\n"
    "    --acme-dns-provider cloudflare --acme-dns-credential api_token=xxx\n\n"
    "  # Your own certificate, in front of a scale set (dynamic target)\n"
    "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
    "    --listener-protocol https --listener-port 443 --domain www.example.com \\\n"
    "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem \\\n"
    "    --backend vmss:<vmss-uuid>:8080\n\n"
    "More listeners are added later with `cetic lb listener add`.":
        "Crée un load balancer, avec optionnellement un listener HTTPS + Let's Encrypt.\n\n"
        "Le plan détermine la capacité de chaque instance. Le nombre d'instances "
        "se choisit à la création : 1 sans redondance ou 2 en haute disponibilité.\n\n"
        "Un listener unique peut être défini directement à la création via "
        "`--listener-protocol` + `--listener-port` (les deux sont requis ensemble), "
        "avec ses backends (`--backend`, répétable) et, pour un listener `https`, un "
        "certificat Let's Encrypt (`--domain` + `--acme-challenge`).\n\n"
        "Exemples :\n\n"
        "  # LB nu (listeners à ajouter via Terraform pour les topologies multi-listener)\n"
        "  cetic lb create -n web -r RNN --vnet <vnet-uuid>\n\n"
        "  # LB avec un listener HTTPS + cert Let's Encrypt (validation HTTP-01)\n"
        "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
        "    --listener-protocol https --listener-port 443 \\\n"
        "    --domain www.example.com --acme-challenge http01 \\\n"
        "    --backend container:<ct-uuid>:8080\n\n"
        "  # Validation DNS-01 (provider + credentials requis)\n"
        "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
        "    --listener-protocol https --listener-port 443 \\\n"
        "    --domain www.example.com --acme-challenge dns01 \\\n"
        "    --acme-dns-provider cloudflare --acme-dns-credential api_token=xxx\n\n"
        "  # Votre propre certificat, devant un scale set (cible dynamique)\n"
        "  cetic lb create -n web -r RNN --vnet <vnet-uuid> \\\n"
        "    --listener-protocol https --listener-port 443 --domain www.example.com \\\n"
        "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem \\\n"
        "    --backend vmss:<vmss-uuid>:8080\n\n"
        "D'autres listeners s'ajoutent ensuite avec `cetic lb listener add`.",
    "UP/DOWN state of the backends of an LB (real-time state).\n\n"
    "For a scale set target, the row counts its instances in service "
    "(\"2/3\": 2 instances in service out of 3).":
        "État UP/DOWN des backends d'un LB (état temps réel).\n\n"
        "Pour une cible scale set, la ligne compte ses instances en service "
        "(« 2/3 » : 2 instances en service sur 3).",
    "Change a load balancer (name, unavailability page).\n\n"
    "Examples:\n\n"
    "  cetic lb update <lb> --error-page-file maintenance.html\n"
    "  cetic lb update <lb> --reset-error-page":
        "Modifie un load balancer (nom, page d'indisponibilité).\n\n"
        "Exemples :\n\n"
        "  cetic lb update <lb> --error-page-file maintenance.html\n"
        "  cetic lb update <lb> --reset-error-page",
    "Delete an LB.": "Supprime un LB.",
    "Attach a public IP to an LB (floating address).":
        "Attache une IP publique à un LB (adresse flottante).",
    "Detach the public IP from the LB.": "Détache l'IP publique du LB.",
    "List the DNS-01 providers supported for Let's Encrypt certificates.":
        "Liste les providers DNS-01 supportés pour les certificats Let's Encrypt.",
    "Retry issuing the Let's Encrypt certificate of an HTTPS listener.\n\n"
    "For a listener that uses your own certificate, use "
    "`cetic lb listener rotate-cert`.":
        "Relance l'émission du certificat Let's Encrypt d'un listener HTTPS.\n\n"
        "Pour un listener qui utilise votre propre certificat, utilisez "
        "`cetic lb listener rotate-cert`.",
    "Add a listener to an existing load balancer.\n\n"
    "Example (your certificate):\n\n"
    "  cetic lb listener add <lb> --protocol https --port 443 --domain www.example.com \\\n"
    "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem \\\n"
    "    --backend ctss:<scale-set-uuid>:8080":
        "Ajoute un listener à un load balancer existant.\n\n"
        "Exemple (votre certificat) :\n\n"
        "  cetic lb listener add <lb> --protocol https --port 443 --domain www.example.com \\\n"
        "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem \\\n"
        "    --backend ctss:<scale-set-uuid>:8080",
    "Replace the certificate of an HTTPS listener with yours.\n\n"
    "Used to rotate a certificate you provided (it does not renew by itself), "
    "or to replace a Let's Encrypt certificate with yours. The certificate is "
    "checked on upload: matching key, validity, covered name.":
        "Remplace le certificat d'un listener HTTPS par le vôtre.\n\n"
        "Sert à la rotation d'un certificat fourni par vous (il ne se renouvelle "
        "pas tout seul), ou à remplacer un certificat Let's Encrypt par le vôtre. "
        "Le certificat est vérifié à l'envoi : clé correspondante, validité, nom "
        "couvert.",
    "Add a backend to a listener: container, VM or scale set.\n\n"
    "A scale set is ONE dynamic target: all its instances in service receive "
    "the traffic, including those added later.":
        "Ajoute un backend à un listener : container, VM ou scale set.\n\n"
        "Un scale set est UNE cible dynamique : toutes ses instances en service "
        "reçoivent le trafic, y compris celles ajoutées après coup.",
    "Change the port and/or the weight of a backend.":
        "Modifie le port et/ou le poids d'un backend.",
    "Remove a backend from a listener.": "Retire un backend d'un listener.",
    "Load Balancer plans": "Plans Load Balancer",
    "--cert-file/--key-file require --acme-challenge custom.":
        "--cert-file/--key-file requièrent --acme-challenge custom.",
    "--acme-challenge requires an https listener.": "--acme-challenge requiert un listener https.",
    "--acme-challenge requires --domain.": "--acme-challenge requiert --domain.",
    "Load balancer name (1-100 chars).": "Nom du load balancer (1-100 caractères).",
    "Region: RNN, PAR or ABJ.": "Région : RNN, PAR ou ABJ.",
    "UUID of the VNet hosting the VIP.": "UUID du VNet hébergeant la VIP.",
    "1 instance without redundancy, or 2 for high availability (default). "
    "Immutable after creation.":
        "1 instance sans redondance, ou 2 en haute disponibilité (défaut). "
        "Immuable après création.",
    "LB capacity plan: small (default), medium or large. "
    "See cetic lb plans for the capacities and prices of the catalog. "
    "Immutable plan: changing the plan later means recreating the LB.":
        "Plan de capacité du LB : small (défaut), medium ou large. "
        "Consulter cetic lb plans pour les capacités et tarifs du catalogue. "
        "Plan immuable : changer de plan plus tard implique de recréer le LB.",
    "UUID of a public IP to attach (same region). Omit it for an internal-only LB.":
        "UUID d'une IP publique à attacher (même région). Omettre pour un LB "
        "purement interne.",
    "Free-form tag, repeatable (`--tag web --tag env:prod`).":
        "Tag libre, répétable (`--tag web --tag env:prod`).",
    "Listener protocol: tcp, http or https.": "Protocole du listener : tcp, http ou https.",
    "Listening port of the listener.": "Port d'écoute du listener.",
    "Algorithm: roundrobin, leastconn, source or random.":
        "Algorithme : roundrobin, leastconn, source ou random.",
    "Domain of the Let's Encrypt certificate (e.g. www.example.com).":
        "Domaine du certificat Let's Encrypt (ex : www.example.com).",
    "Certificate: http01 or dns01 (Let's Encrypt), or custom (your "
    "certificate, with --cert-file and --key-file).":
        "Certificat : http01 ou dns01 (Let's Encrypt), ou custom (votre "
        "certificat, avec --cert-file et --key-file).",
    "DNS provider for dns01 (see cetic lb acme-providers; e.g. cloudflare, "
    "ionos (prefix + secret fields)).":
        "Provider DNS pour dns01 (cf. cetic lb acme-providers ; ex : cloudflare, "
        "ionos (champs prefix + secret)).",
    "DNS credential, repeatable. Format: KEY=VALUE (e.g. api_token=xxx).":
        "Credential DNS, répétable. Format : KEY=VALUE (ex : api_token=xxx).",
    "PEM certificate (+ chain) for --acme-challenge custom.":
        "Certificat PEM (+ chaîne) pour --acme-challenge custom.",
    "UNENCRYPTED PEM private key for --acme-challenge custom.":
        "Clé privée PEM NON chiffrée pour --acme-challenge custom.",
    "New name.": "Nouveau nom.",
    "HTML unavailability page, served when no backend answers (7 KiB max, UTF-8).":
        "Page HTML d'indisponibilité, servie quand aucun backend ne répond "
        "(7 Kio max, UTF-8).",
    "Restore the default unavailability page.": "Rétablit la page d'indisponibilité par défaut.",
    "Load balancer updated.": "Load balancer mis à jour.",
    "Do not ask for confirmation": "Ne demande pas de confirmation",
    "LB deleted.": "LB supprimé.",
    "UUID of the public IP to attach": "UUID de l'IP publique à attacher",
    "IP attachment requested.": "Attachement IP demandé.",
    "IP detachment requested.": "Détachement IP demandé.",
    "DNS-01 providers": "Providers DNS-01",
    "Certificate reissue requested.": "Réémission du certificat demandée.",
    "tcp, http or https.": "tcp, http ou https.",
    "Listening port.": "Port d'écoute.",
    "Certificate domain.": "Domaine du certificat.",
    "http01 or dns01 (Let's Encrypt), or custom (your certificate).":
        "http01 ou dns01 (Let's Encrypt), ou custom (votre certificat).",
    "DNS provider for dns01 (see cetic lb acme-providers).":
        "Provider DNS pour dns01 (cf. cetic lb acme-providers).",
    "DNS credential, repeatable. Format: KEY=VALUE.": "Credential DNS, répétable. Format : KEY=VALUE.",
    "New PEM certificate (+ chain).": "Nouveau certificat PEM (+ chaîne).",
    "Matching UNENCRYPTED PEM private key.": "Clé privée PEM NON chiffrée correspondante.",
    "UUID of a backend container": "UUID d'un container backend",
    "UUID of a backend VM": "UUID d'une VM backend",
    "UUID of a container scale set (dynamic target)":
        "UUID d'un scale set de containers (cible dynamique)",
    "UUID of a VM scale set (dynamic target)": "UUID d'un scale set de VM (cible dynamique)",
    "Listening port of the backend": "Port d'écoute du backend",
    "Weight (0-256, default 1)": "Poids (0-256, défaut 1)",
    "Backend added.": "Backend ajouté.",
    "New port": "Nouveau port",
    "New weight (0-256)": "Nouveau poids (0-256)",
    "Backend updated.": "Backend mis à jour.",
    "Backend removed.": "Backend retiré.",
    "Backend health": "Santé backends",
    "Invalid backend \"{spec}\". Expected format: {format}.":
        "Backend invalide « {spec} ». Format attendu : {format}.",
    "Backend \"{spec}\": the type must be \"container\", \"vm\", \"ctss\" or \"vmss\".":
        "Backend « {spec} » : le type doit être « container », « vm », « ctss » ou « vmss ».",
    "Backend \"{spec}\": missing UUID.": "Backend « {spec} » : UUID manquant.",
    "Backend \"{spec}\": port must be between 1 and 65535.":
        "Backend « {spec} » : port doit être entre 1 et 65535.",
    "--listener-protocol must be one of {values}.":
        "--listener-protocol doit être l'un de {values}.",
    "--algorithm must be one of {values}.": "--algorithm doit être l'un de {values}.",
    "--acme-challenge must be one of {values}.": "--acme-challenge doit être l'un de {values}.",
    "the dns01 challenge requires --acme-dns-provider (see cetic lb acme-providers).":
        "le challenge dns01 requiert --acme-dns-provider (cf. cetic lb acme-providers).",
    "the dns01 challenge requires at least one --acme-dns-credential KEY=VALUE.":
        "le challenge dns01 requiert au moins un --acme-dns-credential KEY=VALUE.",
    "Name": "Nom",
    "Region": "Région",
    "Status": "Statut",
    "Private VIP": "VIP privée",
    "Public IP": "IP publique",
    "your certificate": "votre certificat",
    "Backend, repeatable. Format: {format}. A scale set is a dynamic target "
    "(its new instances receive the traffic).":
        "Backend, répétable. Format : {format}. Un scale set est une cible "
        "dynamique (ses nouvelles instances reçoivent le trafic).",
    "Error: --listener-protocol and --listener-port must be passed together.":
        "Erreur : --listener-protocol et --listener-port doivent être fournis ensemble.",
    "LB created: {id} (plan: {plan}, status: {status})":
        "LB créé : {id} (plan : {plan}, statut : {status})",
    "Backend health ({count})": "Santé backends ({count})",
    "State": "État",
    "Instances in service": "Instances en service",
    "Error: --error-page-file and --reset-error-page are mutually exclusive.":
        "Erreur : --error-page-file et --reset-error-page s'excluent.",
    "Error: nothing to change (--name, --error-page-file or --reset-error-page).":
        "Erreur : rien à modifier (--name, --error-page-file ou --reset-error-page).",
    "Backend, repeatable. Format: {format}.": "Backend, répétable. Format : {format}.",
    "Listener {listener} added.": "Listener {listener} ajouté.",
    "Certificate replaced (expires on {date}).": "Certificat remplacé (expire le {date}).",
    "Error: pass exactly one of --container, --vm, --container-scale-set or --vm-scale-set.":
        "Erreur : fournir exactement un de --container, --vm, --container-scale-set "
        "ou --vm-scale-set.",
    "Error: pass --port and/or --weight.": "Erreur : préciser --port et/ou --weight.",
    "Backend \"{spec}\": invalid port \"{port}\".": "Backend « {spec} » : port « {port} » invalide.",
    "Backend \"{spec}\": weight must be between 0 and 256.":
        "Backend « {spec} » : poids doit être entre 0 et 256.",
    "Invalid credential \"{raw}\". Expected format: KEY=VALUE.":
        "Credential « {raw} » invalide. Format attendu : KEY=VALUE.",
    "Credential \"{raw}\": missing key.": "Credential « {raw} » : clé manquante.",
    "Domain": "Domaine",
    "Expires on": "Expire le",
    "Delete LB {id}?": "Supprimer le LB {id} ?",
    "Remove backend {id}?": "Retirer le backend {id} ?",
    "Backend \"{spec}\": invalid weight \"{weight}\".":
        "Backend « {spec} » : poids « {weight} » invalide.",
    "Target": "Cible",
    "Weight": "Poids",
    "Error: --plan must be one of {values}.": "Erreur : --plan doit être l'un de {values}.",
    "To replace your certificate: cetic lb listener rotate-cert LB LISTENER "
    "--cert-file ... --key-file ...":
        "Pour remplacer votre certificat : cetic lb listener rotate-cert LB LISTENER "
        "--cert-file ... --key-file ...",
    "Error: {detail}": "Erreur : {detail}",
}
