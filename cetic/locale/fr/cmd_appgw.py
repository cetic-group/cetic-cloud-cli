"""French messages for cetic/commands/appgw.py."""

MESSAGES: dict[str, str] = {
    "JSON access policy file; omitted = keep.":
        "Fichier JSON de politique d’accès ; omis = conserver.",
    "Remove this policy explicitly.":
        "Supprimer explicitement cette politique.",
    "Enable or disable the paid HTTP cache option, sized by the plan":
        "Activer ou désactiver l’option cache HTTP payante, dimensionnée par le plan",
    "off, respect or force":
        "off, respect ou force",
    "Default duration in force mode (seconds)":
        "Durée par défaut en mode force (secondes)",
    "Maximum duration (seconds)":
        "Durée maximale (secondes)",
    "Excluded session cookie, repeatable. Empty string = exclude any cookie.":
        "Cookie de session exclu, répétable. Chaîne vide = exclure tout cookie.",
    "Show X-Cache: HIT or MISS":
        "Afficher X-Cache: HIT ou MISS",
    "Error: {message}":
        "Erreur : {message}",
    "Invalid credential \"{raw}\". Expected format: KEY=VALUE.":
        "Credential « {raw} » invalide. Format attendu : KEY=VALUE.",
    "Credential \"{raw}\": missing key.":
        "Credential « {raw} » : clé manquante.",
    "L7 Application Gateways: managed HTTP/HTTPS routing":
        "Application Gateways L7 : routage HTTP/HTTPS managé",
    "Listeners (hostnames + SNI certificates)":
        "Listeners (hostnames + certificats SNI)",
    "Target groups (backend pools + health check)":
        "Target groups (pools de backends + health check)",
    "Members of a target group (container / VM / IP)":
        "Membres d'un target group (container / VM / IP)",
    "Routes (host+path conditions to target group + policies)":
        "Routes (conditions host+path → target group + policies)",
    "Public HTTP cache of the gateway":
        "Cache HTTP public de la passerelle",
    "HTTP cache":
        "Cache HTTP",
    "Cache purge":
        "Purge du cache",
    "Application Gateway plans":
        "Plans Application Gateway",
    "Access denied: insufficient permissions for this operation.":
        "Accès refusé : droits insuffisants pour cette opération.",
    "Resource not found.":
        "Ressource introuvable.",
    "Quota reached: Application Gateway limit exceeded for this tenant. Request an increase with `cetic quota request`.":
        "Quota atteint : limite d'Application Gateways dépassée pour ce tenant. Demandez une augmentation via `cetic quota request`.",
    "Conflict: {detail}":
        "Conflit : {detail}",
    "Invalid parameters: {detail}":
        "Paramètres invalides : {detail}",
    "Server error ({status}). Try again later.":
        "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}":
        "Erreur HTTP {status}",
    "Filter by region (e.g. RNN, PAR, ABJ)":
        "Filtrer par région (ex: RNN, PAR, ABJ)",
    "Name":
        "Nom",
    "Region":
        "Région",
    "Instances":
        "Instances",
    "Status":
        "Statut",
    "Public IP":
        "IP publique",
    "Address":
        "Adresse",
    "State":
        "État",
    "Renewed on":
        "Renouvelé le",
    "Expires on":
        "Expire le",
    "Algorithm":
        "Algorithme",
    "Members":
        "Membres",
    "Target":
        "Cible",
    "Weight":
        "Poids",
    "Enabled":
        "Activé",
    "Disabled":
        "Désactivé",
    "Priority":
        "Priorité",
    "Plan of the gateway; also adjusts the cache template.":
        "Plan de la passerelle ; ajuste aussi le gabarit de cache.",
    "HTML unavailability page, served when no backend responds (7 KiB max, UTF-8).":
        "Page HTML d'indisponibilité, servie quand aucun backend ne répond (7 Kio max, UTF-8).",
    "Restore the default unavailability page.":
        "Rétablit la page d'indisponibilité par défaut.",
    "Error: --error-page-file and --reset-error-page are mutually exclusive.":
        "Erreur : --error-page-file et --reset-error-page s'excluent.",
    "Error: specify --plan, --cache-enabled, --no-cache-enabled, --error-page-file, --reset-error-page or a policy option.":
        "Erreur : préciser --plan, --cache-enabled, --no-cache-enabled, --error-page-file, --reset-error-page ou une option de politique.",
    "Application Gateway updated.":
        "Application Gateway mise à jour.",
    "Name of the gateway (slug)":
        "Nom de la gateway (slug)",
    "Region (RNN/PAR/ABJ)":
        "Région (RNN/PAR/ABJ)",
    "1 instance without redundancy, or 2 in high availability (default). Immutable after creation.":
        "1 instance sans redondance, ou 2 en haute disponibilité (défaut). Immuable après création.",
    "Pricing plan: small / medium / large":
        "Plan tarifaire : small / medium / large",
    "Ignored: the VPC is the one of the VNet":
        "Ignoré : le VPC est celui du VNet",
    "UUID of the VNet":
        "UUID du VNet",
    "UUID of a pre-allocated public IP to attach (optional)":
        "UUID d'une IP publique pré-allouée à attacher (optionnel)",
    "Application Gateway created: [bold]{id}[/bold] (provisioning in progress)":
        "Application Gateway créée : [bold]{id}[/bold] (provisioning en cours)",
    "Skip the interactive confirmation":
        "Ignore la confirmation interactive",
    "Delete the Application Gateway {name}? This action is irreversible.":
        "Supprimer l'Application Gateway {name} ? Cette action est irréversible.",
    "Application Gateway deleted (teardown in progress).":
        "Application Gateway supprimée (teardown en cours).",
    "UUID of the public IP to attach":
        "UUID de l'IP publique à attacher",
    "IP attachment requested.":
        "Attachement IP demandé.",
    "IP detachment requested.":
        "Détachement IP demandé.",
    "Application Gateway health":
        "Santé Application Gateway",
    "Healthy (UP)":
        "Sain (UP)",
    "Down (DOWN)":
        "En panne (DOWN)",
    "In maintenance":
        "En maintenance",
    "Not monitored":
        "Non surveillé",
    "State unavailable":
        "État indisponible",
    "({observed}/{total} replicas)":
        "({observed}/{total} répliques)",
    "Measure available{suffix}.":
        "Mesure disponible{suffix}.",
    "Partial measure{suffix}: members that were not observed stay undetermined.":
        "Mesure partielle{suffix} : les membres non observés restent indéterminés.",
    "Measure unavailable{suffix}: no member is reported healthy without an observation.":
        "Mesure indisponible{suffix} : aucun membre n’est annoncé sain sans observation.",
    "Primary":
        "Primaire",
    "Secondary":
        "Secondaire",
    "No member state measured.":
        "Aucun état de membre mesuré.",
    "Member health ({count} observations)":
        "Santé des membres ({count} observations)",
    "Replica":
        "Réplique",
    "Instance":
        "Instance",
    "Hostname to serve (e.g. api.example.com)":
        "Hostname à servir (ex: api.example.com)",
    "Certificate: http01 or dns01 (Let's Encrypt), or custom (your certificate, with --cert-file and --key-file). Without this option, no certificate is issued.":
        "Certificat : http01 ou dns01 (Let's Encrypt), ou custom (votre certificat, avec --cert-file et --key-file). Sans cette option, aucun certificat n'est émis.",
    "PEM certificate (+ chain) for --acme-challenge custom.":
        "Certificat PEM (+ chaîne) pour --acme-challenge custom.",
    "UNENCRYPTED PEM private key for --acme-challenge custom.":
        "Clé privée PEM NON chiffrée pour --acme-challenge custom.",
    "DNS provider for dns01 (see cetic appgw acme-providers).":
        "Provider DNS pour dns01 (cf. cetic appgw acme-providers).",
    "DNS credential, repeatable. Format: KEY=VALUE (e.g. api_token=xxx).":
        "Credential DNS, répétable. Format : KEY=VALUE (ex : api_token=xxx).",
    "Error: --cert-file/--key-file require --acme-challenge custom.":
        "Erreur : --cert-file/--key-file requièrent --acme-challenge custom.",
    "Error: --acme-challenge must be one of {values}.":
        "Erreur : --acme-challenge doit être l'un de {values}.",
    "Error: the dns01 challenge requires --acme-dns-provider (see cetic appgw acme-providers).":
        "Erreur : le challenge dns01 requiert --acme-dns-provider (cf. cetic appgw acme-providers).",
    "Error: the dns01 challenge requires at least one --acme-dns-credential KEY=VALUE.":
        "Erreur : le challenge dns01 requiert au moins un --acme-dns-credential KEY=VALUE.",
    "Listener added: [bold]{name}[/bold] (your certificate, expires on {expires})":
        "Listener ajouté : [bold]{name}[/bold] (votre certificat, expire le {expires})",
    "Listener added: [bold]{name}[/bold] (certificate issuance in progress, status: {status})":
        "Listener ajouté : [bold]{name}[/bold] (émission certificat en cours, statut: {status})",
    "Listener added: [bold]{name}[/bold]":
        "Listener ajouté : [bold]{name}[/bold]",
    "⚠ no certificate will be issued (no --acme-challenge).":
        "⚠ aucun certificat ne sera émis (pas de --acme-challenge).",
    "UUID of the listener":
        "UUID du listener",
    "Error: no listener {id} on this gateway.":
        "Erreur : aucun listener {id} sur cette gateway.",
    "Error: ambiguous prefix {id} ({count} listeners match).":
        "Erreur : préfixe {id} ambigu ({count} listeners correspondent).",
    "Delete the listener {id}?":
        "Supprimer le listener {id} ?",
    "Listener deleted.":
        "Listener supprimé.",
    "To replace your certificate: cetic appgw listener rotate-cert GW --listener-id … --cert-file … --key-file …":
        "Pour remplacer votre certificat : cetic appgw listener rotate-cert GW --listener-id … --cert-file … --key-file …",
    "Certificate renewal triggered.":
        "Renouvellement de certificat déclenché.",
    "New PEM certificate (+ chain).":
        "Nouveau certificat PEM (+ chaîne).",
    "Matching UNENCRYPTED PEM private key.":
        "Clé privée PEM NON chiffrée correspondante.",
    "Certificate replaced (expires on {expires}).":
        "Certificat remplacé (expire le {expires}).",
    "Name of the target group (slug)":
        "Nom du target group (slug)",
    "Load balancing algorithm: roundrobin / leastconn / source / random":
        "Algorithme de répartition : roundrobin / leastconn / source / random",
    "Target group created: [bold]{id}[/bold] ({name})":
        "Target group créé : [bold]{id}[/bold] ({name})",
    "UUID of the target group":
        "UUID du target group",
    "Delete the target group {id}?":
        "Supprimer le target group {id} ?",
    "Target group deleted.":
        "Target group supprimé.",
    "New name of the target group (slug)":
        "Nouveau nom du target group (slug)",
    "Health check protocol: http / https / tcp":
        "Protocole de health check : http / https / tcp",
    "Health check HTTP method: GET / HEAD / POST":
        "Méthode HTTP de health check : GET / HEAD / POST",
    "Health check path (e.g. /health)":
        "Chemin de health check (ex: /health)",
    "HTTP code expected to consider the backend UP (100-599)":
        "Code HTTP attendu pour considérer le backend UP (100-599)",
    "Interval between two checks, in seconds (1-300)":
        "Intervalle entre deux checks, en secondes (1-300)",
    "Timeout of a check, in seconds (1-60)":
        "Timeout d'un check, en secondes (1-60)",
    "Number of consecutive successful checks before UP (1-10)":
        "Nombre de checks OK consécutifs avant UP (1-10)",
    "Number of consecutive failed checks before DOWN (1-10)":
        "Nombre de checks KO consécutifs avant DOWN (1-10)",
    "Invalid algorithm '{value}'. Expected values: {values}.":
        "Algorithme invalide '{value}'. Valeurs attendues : {values}.",
    "Invalid health check protocol '{value}'. Expected values: {values}.":
        "Protocole de health check invalide '{value}'. Valeurs attendues : {values}.",
    "Invalid health check HTTP method '{value}'. Expected values: {values}.":
        "Méthode HTTP de health check invalide '{value}'. Valeurs attendues : {values}.",
    "Error: {option} must be between {low} and {high}.":
        "Erreur : {option} doit être compris entre {low} et {high}.",
    "Error: nothing to change. Give at least one option (--name, --algorithm, --hc-*).":
        "Erreur : aucun champ à modifier. Fournissez au moins une option (--name, --algorithm, --hc-*).",
    "Target group updated: [bold]{id}[/bold]":
        "Target group mis à jour : [bold]{id}[/bold]",
    "UUID of a backend container":
        "UUID d'un container backend",
    "UUID of a backend VM":
        "UUID d'une VM backend",
    "Raw IP in the VNet (unmanaged backend)":
        "IP brute dans le VNet (backend non-managé)",
    "UUID of a container scale set (dynamic target)":
        "UUID d'un scale set de containers (cible dynamique)",
    "UUID of a VM scale set (dynamic target)":
        "UUID d'un scale set de VM (cible dynamique)",
    "Listening port of the backend (1-65535)":
        "Port d'écoute du backend (1-65535)",
    "Relative weight (0-1000, default 100)":
        "Poids relatif (0-1000, défaut 100)",
    "Error: give exactly one of --container, --vm, --container-scale-set, --vm-scale-set or --target-ip.":
        "Erreur : fournissez exactement un de --container, --vm, --container-scale-set, --vm-scale-set ou --target-ip.",
    "Error: the port must be between 1 and 65535.":
        "Erreur : le port doit être compris entre 1 et 65535.",
    "Error: the weight must be between 0 and 1000.":
        "Erreur : le poids doit être compris entre 0 et 1000.",
    "Member added to the target group: [bold]{id}[/bold]":
        "Membre ajouté au target group : [bold]{id}[/bold]",
    "Error: no target group {id} on this gateway.":
        "Erreur : aucun target group {id} sur cette gateway.",
    "yes":
        "oui",
    "no":
        "non",
    "Members of {name} ({count})":
        "Membres de {name} ({count})",
    "UUID of the member":
        "UUID du membre",
    "Remove the member {id}?":
        "Retirer le membre {id} ?",
    "Member removed from the target group.":
        "Membre retiré du target group.",
    "Error: --basic-auth-user '{raw}' must use the user:password format.":
        "Erreur : --basic-auth-user '{raw}' doit être au format user:password.",
    "Error: --basic-auth-user '{raw}': user and password are required (format user:password).":
        "Erreur : --basic-auth-user '{raw}' : user et password sont obligatoires (format user:password).",
    "Error: user name '{user}' too long (max 64 characters).":
        "Erreur : nom d'utilisateur '{user}' trop long (max 64 caractères).",
    "Error: password of the user '{user}' too long (max 128 characters).":
        "Erreur : mot de passe de l'utilisateur '{user}' trop long (max 128 caractères).",
    "Error: user '{user}' duplicated in --basic-auth-user.":
        "Erreur : utilisateur '{user}' dupliqué dans --basic-auth-user.",
    "UUID of the target listener":
        "UUID du listener cible",
    "UUID of the destination target group":
        "UUID du target group de destination",
    "Path pattern (prefix by default, e.g. /api or /api/*)":
        "Pattern de path (prefix par défaut, ex: /api ou /api/*)",
    "Evaluation order (integer; lower = evaluated first)":
        "Ordre d'évaluation (entier ; plus bas = évalué en premier)",
    "Requests/second/IP limit for this route (NULL = inherits from the gateway)":
        "Limite requêtes/seconde/IP pour cette route (NULL = hérite de la gateway)",
    "Allowed CIDR (repeatable). If empty: no restriction.":
        "CIDR autorisé (répétable). Si vide : pas de restriction.",
    "Blocked CIDR (repeatable). Evaluated before allow.":
        "CIDR bloqué (répétable). Évalué avant allow.",
    "WAF preset: off / permissive / strict":
        "Preset WAF : off / permissive / strict",
    "Enable basic auth for this route. Format user:password (repeatable). Passwords are bcrypt-hashed and encrypted on the server side; they are never returned when reading.":
        "Active basic auth pour cette route. Format user:password (répétable). Les mots de passe sont hashés bcrypt et chiffrés côté serveur ; ils ne sont jamais retournés en lecture.",
    "If enabled and `--path` is not empty (prefix/exact mode), strip the prefix before forwarding to the backend. E.g. `/web-app/foo` becomes `/foo`.":
        "Si activé et `--path` non vide (mode prefix/exact), strippe le préfixe avant forward au backend. Ex: `/web-app/foo` devient `/foo`.",
    "Invalid WAF preset '{value}'. Expected values: {values}.":
        "Preset WAF invalide '{value}'. Valeurs attendues : {values}.",
    "Route created: [bold]{id}[/bold] (priority {priority})":
        "Route créée : [bold]{id}[/bold] (priorité {priority})",
    "(all)":
        "(tous)",
    "UUID of the route":
        "UUID de la route",
    "Error: no route {id} on this gateway.":
        "Erreur : aucune route {id} sur cette gateway.",
    "Error: ambiguous prefix {id} ({count} routes match).":
        "Erreur : préfixe {id} ambigu ({count} routes correspondent).",
    "configured (credentials masked on the server side)":
        "configuré (credentials masqués côté serveur)",
    "disabled":
        "désactivé",
    "New path pattern (e.g. /api or /api/*)":
        "Nouveau pattern de path (ex: /api ou /api/*)",
    "New destination target group (UUID)":
        "Nouveau target group de destination (UUID)",
    "New requests/second/IP limit for this route (1-100000)":
        "Nouvelle limite requêtes/seconde/IP pour cette route (1-100000)",
    "Replace the allow list with these CIDRs (repeatable). Omitted = unchanged.":
        "Remplace l'allow list par ces CIDR (répétable). Omis = inchangé.",
    "Replace the deny list with these CIDRs (repeatable). Omitted = unchanged.":
        "Remplace la deny list par ces CIDR (répétable). Omis = inchangé.",
    "New WAF preset: off / permissive / strict":
        "Nouveau preset WAF : off / permissive / strict",
    "Enable basic auth, replacing the existing users. Format user:password (repeatable). Incompatible with --no-basic-auth.":
        "Active basic auth en remplaçant les utilisateurs existants. Format user:password (répétable). Incompatible avec --no-basic-auth.",
    "Disable basic auth on this route. Incompatible with --basic-auth-user.":
        "Désactive basic auth sur cette route. Incompatible avec --basic-auth-user.",
    "Enable/disable stripping the `path_match` prefix before forwarding to the backend (e.g. `/web-app/foo` → `/foo`). Omitted = unchanged.":
        "Active/désactive le strip du préfixe `path_match` avant forward au backend (ex: `/web-app/foo` → `/foo`). Omis = inchangé.",
    "Error: --basic-auth-user and --no-basic-auth are incompatible.":
        "Erreur : --basic-auth-user et --no-basic-auth sont incompatibles.",
    "Error: nothing to change. Give at least one option (--priority, --path, --rate-limit, --waf-preset, --allow-cidr, --deny-cidr, --target-group-id, --basic-auth-user, --no-basic-auth or --strip-prefix/--no-strip-prefix).":
        "Erreur : aucun champ à modifier. Fournissez au moins une option (--priority, --path, --rate-limit, --waf-preset, --allow-cidr, --deny-cidr, --target-group-id, --basic-auth-user, --no-basic-auth ou --strip-prefix/--no-strip-prefix).",
    "Route updated: [bold]{id}[/bold]":
        "Route mise à jour : [bold]{id}[/bold]",
    "Delete the route {id}?":
        "Supprimer la route {id} ?",
    "Route deleted.":
        "Route supprimée.",
    "Specify --l7-policy-file or --clear-l7-policy.":
        "Précisez --l7-policy-file ou --clear-l7-policy.",
    "Show the plan template, the statistics and the last purge.":
        "Affiche le gabarit du plan, les statistiques et la dernière purge.",
    "Schedule a purge of the provisioned instances. Follow its result with cache show.":
        "Programme une purge des instances provisionnées. Suivre son résultat avec cache show.",
    "List the Application Gateway plans (appgw-small/medium/large).":
        "Liste les plans Application Gateway (appgw-small/medium/large).",
    (
        "List the Application Gateways of the tenant.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw list\n"
        "  cetic appgw list --region RNN"
    ):
        (
        "Liste les Application Gateways du tenant.\n"
        "\n"
        "Exemples :\n"
        "  cetic appgw list\n"
        "  cetic appgw list --region RNN"
    ),
    (
        "Show the details of an Application Gateway.\n"
        "\n"
        "Accepts a UUID or a name (resolved automatically)."
    ):
        (
        "Affiche les détails d'une Application Gateway.\n"
        "\n"
        "Accepte un UUID ou un nom (résolution automatique)."
    ),
    (
        "Change the plan, the cache or the unavailability page of an Application Gateway.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw update web-edge --error-page-file maintenance.html\n"
        "  cetic appgw update web-edge --reset-error-page\n"
        "  cetic appgw update web-edge --plan appgw-medium --cache-enabled"
    ):
        (
        "Modifie le plan, le cache ou la page d'indisponibilité d'une Application Gateway.\n"
        "\n"
        "Exemples :\n"
        "  cetic appgw update web-edge --error-page-file maintenance.html\n"
        "  cetic appgw update web-edge --reset-error-page\n"
        "  cetic appgw update web-edge --plan appgw-medium --cache-enabled"
    ),
    (
        "Create a new Application Gateway.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw create --name web-edge --region RNN --plan small \\\n"
        "    --vnet <VNET_UUID>\n"
        "\n"
        "  cetic appgw create -n api-gw -r PAR -p medium \\\n"
        "    --vnet <VNET_UUID> --public-ip <IP_UUID>\n"
        "\n"
        "Provisioning takes about 3-5 minutes. The state goes from `creating` to `active`."
    ):
        (
        "Crée une nouvelle Application Gateway.\n"
        "\n"
        "Exemples :\n"
        "  cetic appgw create --name web-edge --region RNN --plan small \\\n"
        "    --vnet <VNET_UUID>\n"
        "\n"
        "  cetic appgw create -n api-gw -r PAR -p medium \\\n"
        "    --vnet <VNET_UUID> --public-ip <IP_UUID>\n"
        "\n"
        "Le provisioning prend ~3-5 minutes. L'état passe `creating` → `active`."
    ),
    (
        "Delete an Application Gateway and all its associated resources.\n"
        "\n"
        "Irreversible action: the listeners, routes, target groups and members\n"
        "are destroyed; the attached public IP is released."
    ):
        (
        "Supprime une Application Gateway et toutes ses ressources associées.\n"
        "\n"
        "Action irréversible : les listeners, routes, target groups et members\n"
        "sont détruits ; l'IP publique attachée est libérée."
    ),
    "Attach a floating public IP to the gateway.":
        "Attache une IP publique flottante à la gateway.",
    "Detach the public IP from the gateway (it becomes internal only again).":
        "Détache l'IP publique de la gateway (elle redevient interne uniquement).",
    "Show the actually observed health of the members, per replica.":
        "Affiche la santé réellement observée des membres par réplique.",
    (
        "Add a listener (hostname + optional Let's Encrypt certificate).\n"
        "\n"
        "Without `--acme-challenge`, the listener is created without a certificate (HTTP only, or\n"
        "SNI to configure later). To issue a Let's Encrypt certificate,\n"
        "specify the ACME challenge:\n"
        "  • http01 : validation by HTTP file (the hostname must point to the GW)\n"
        "  • dns01  : validation by DNS record (provider + credentials required)\n"
        "\n"
        "Examples:\n"
        "  # Listener without certificate\n"
        "  cetic appgw listener add web-edge --hostname myapp-xyz.app.cloud.cetic-group.com\n"
        "\n"
        "  # Let's Encrypt certificate via HTTP-01\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge http01\n"
        "\n"
        "  # Let's Encrypt certificate via DNS-01 (provider + credentials required)\n"
        "  # Supported providers: see `cetic appgw acme-providers` (e.g. cloudflare,\n"
        "  # ionos with the prefix + secret fields).\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge dns01 \\\n"
        "    --acme-dns-provider cloudflare --acme-dns-credential api_token=xxx\n"
        "\n"
        "  # Your own certificate (checked on upload: key, validity, covered name)\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem"
    ):
        (
        "Ajoute un listener (hostname + certificat Let's Encrypt optionnel).\n"
        "\n"
        "Sans `--acme-challenge`, le listener est créé sans certificat (HTTP seul, ou\n"
        "SNI à configurer ultérieurement). Pour émettre un certificat Let's Encrypt,\n"
        "précisez le challenge ACME :\n"
        "  • http01 : validation par fichier HTTP (le hostname doit pointer vers la GW)\n"
        "  • dns01  : validation par enregistrement DNS (provider + credentials requis)\n"
        "\n"
        "Exemples :\n"
        "  # Listener sans certificat\n"
        "  cetic appgw listener add web-edge --hostname myapp-xyz.app.cloud.cetic-group.com\n"
        "\n"
        "  # Certificat Let's Encrypt via HTTP-01\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge http01\n"
        "\n"
        "  # Certificat Let's Encrypt via DNS-01 (provider + credentials requis)\n"
        "  # Providers supportés : cf. `cetic appgw acme-providers` (ex: cloudflare,\n"
        "  # ionos avec les champs prefix + secret).\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge dns01 \\\n"
        "    --acme-dns-provider cloudflare --acme-dns-credential api_token=xxx\n"
        "\n"
        "  # Votre propre certificat (vérifié à l'envoi : clé, validité, nom couvert)\n"
        "  cetic appgw listener add web-edge --hostname api.example.com \\\n"
        "    --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem"
    ),
    "List the listeners of a gateway.":
        "Liste les listeners d'une gateway.",
    (
        "Show the details of a listener (local search in the list).\n"
        "\n"
        "The backend offers no singleton GET for listeners; this\n"
        "command lists the gateway then filters on the client side by UUID (a prefix\n"
        "is accepted too, if the prefix is unique)."
    ):
        (
        "Affiche les détails d'un listener (recherche locale dans la liste).\n"
        "\n"
        "Le backend ne propose pas de GET singleton pour les listeners ; cette\n"
        "commande liste la gateway puis filtre côté client par UUID (préfixe\n"
        "accepté également, si le préfixe est unique)."
    ),
    "Delete a listener (the hostname will no longer be served).":
        "Supprime un listener (le hostname ne sera plus servi).",
    (
        "Force the renewal of the Let's Encrypt certificate.\n"
        "\n"
        "Renewal normally happens automatically 14 days before\n"
        "expiry. This command is useful in case of an ACME problem or to\n"
        "trigger an early renewal."
    ):
        (
        "Force le renouvellement du certificat Let's Encrypt.\n"
        "\n"
        "Normalement le renouvellement se fait automatiquement à J-14 avant\n"
        "expiration. Cette commande est utile en cas de problème ACME ou pour\n"
        "déclencher un renouvellement anticipé."
    ),
    (
        "Replace the certificate of a listener with yours.\n"
        "\n"
        "Used to rotate a certificate you provided (it does not renew\n"
        "by itself), or to replace a Let's Encrypt certificate with yours."
    ):
        (
        "Remplace le certificat d'un listener par le vôtre.\n"
        "\n"
        "Sert à la rotation d'un certificat fourni par vous (il ne se renouvelle\n"
        "pas tout seul), ou à remplacer un certificat Let's Encrypt par le vôtre."
    ),
    (
        "Create a target group (pool of backends + health check).\n"
        "\n"
        "Examples:\n"
        "  cetic appgw tg create web-edge --name api-pool\n"
        "  cetic appgw tg create web-edge --name web-pool --algorithm leastconn\n"
        "  cetic appgw tg create web-edge --name unmanaged --no-hc-enabled"
    ):
        (
        "Crée un target group (pool de backends + health check).\n"
        "\n"
        "Exemples :\n"
        "  cetic appgw tg create web-edge --name api-pool\n"
        "  cetic appgw tg create web-edge --name web-pool --algorithm leastconn\n"
        "  cetic appgw tg create web-edge --name unmanaged --no-hc-enabled"
    ),
    "List the target groups of a gateway.":
        "Liste les target groups d'une gateway.",
    "Delete a target group (the routes using it must be detached first).":
        "Supprime un target group (les routes qui l'utilisent doivent être détachées d'abord).",
    (
        "Update a target group (partial PATCH, only the given fields are changed).\n"
        "\n"
        "Examples:\n"
        "  # Rename + change the algorithm\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> \\\n"
        "    --name api-pool-v2 --algorithm leastconn\n"
        "\n"
        "  # Fine-tune the health check\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> \\\n"
        "    --hc-path /health --hc-interval-sec 10 --hc-healthy-threshold 3\n"
        "\n"
        "  # Disable the health check (the members become unmonitored)\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> --no-hc-enabled\n"
        "\n"
        "A bucket target group never has a health check: --hc-enabled is refused there."
    ):
        (
        "Met à jour un target group (PATCH partiel, seuls les champs fournis sont modifiés).\n"
        "\n"
        "Exemples :\n"
        "  # Renommer + changer l'algorithme\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> \\\n"
        "    --name api-pool-v2 --algorithm leastconn\n"
        "\n"
        "  # Affiner le health check\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> \\\n"
        "    --hc-path /health --hc-interval-sec 10 --hc-healthy-threshold 3\n"
        "\n"
        "  # Désactiver le health check (les membres deviennent non surveillés)\n"
        "  cetic appgw tg update web-edge --tg-id <tg-uuid> --no-hc-enabled\n"
        "\n"
        "Un target group bucket n’a jamais de health check : --hc-enabled y est refusé."
    ),
    (
        "Add a member (container, VM, scale set or raw IP) to a target group.\n"
        "\n"
        "Exactly one of --container / --vm / --container-scale-set /\n"
        "--vm-scale-set / --target-ip must be given. A scale set is ONE dynamic\n"
        "target: all its instances in service receive the traffic, including\n"
        "the ones added later.\n"
        "\n"
        "Examples:\n"
        "  # Container backend\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --container <ct-uuid> --port 8080\n"
        "\n"
        "  # VM backend\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --vm <vm-uuid> --port 3000\n"
        "\n"
        "  # VM scale set (instances added later are served too)\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --vm-scale-set <vmss-uuid> --port 8080\n"
        "\n"
        "  # Raw IP (legacy / unmanaged)\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --target-ip 10.0.0.5 --port 8080"
    ):
        (
        "Ajoute un membre (container, VM, scale set ou IP brute) à un target group.\n"
        "\n"
        "Exactement un de --container / --vm / --container-scale-set /\n"
        "--vm-scale-set / --target-ip doit être fourni. Un scale set est UNE cible\n"
        "dynamique : toutes ses instances en service reçoivent le trafic, y compris\n"
        "celles ajoutées après coup.\n"
        "\n"
        "Exemples :\n"
        "  # Container backend\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --container <ct-uuid> --port 8080\n"
        "\n"
        "  # VM backend\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --vm <vm-uuid> --port 3000\n"
        "\n"
        "  # Scale set de VM (les instances ajoutées plus tard sont servies aussi)\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --vm-scale-set <vmss-uuid> --port 8080\n"
        "\n"
        "  # IP brute (legacy / non-managé)\n"
        "  cetic appgw tg member add web-edge --tg-id <tg-uuid> --target-ip 10.0.0.5 --port 8080"
    ),
    "List the members of a target group (a scale set target is dynamic).":
        "Liste les membres d'un target group (une cible scale set est dynamique).",
    "Remove a member from a target group.":
        "Retire un membre d'un target group.",
    (
        "Create a route (host+path condition to target group + L7 policies).\n"
        "\n"
        "Examples:\n"
        "  # Simple route: everything to one target group\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <tg-uuid>\n"
        "\n"
        "  # Path-based route with rate limit + strict WAF\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <api-tg-uuid> \\\n"
        "    --path /api --priority 50 --rate-limit 100 --waf-preset strict\n"
        "\n"
        "  # Route with IP allowlist\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \\\n"
        "    --path /admin --allow-cidr 10.0.0.0/8 --allow-cidr 192.168.1.0/24\n"
        "\n"
        "  # Route protected by basic auth (2 users)\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \\\n"
        "    --path /admin \\\n"
        "    --basic-auth-user alice:s3cret \\\n"
        "    --basic-auth-user bob:hunter2"
    ):
        (
        "Crée une route (condition host+path → target group + policies L7).\n"
        "\n"
        "Exemples :\n"
        "  # Route simple : tout vers un target group\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <tg-uuid>\n"
        "\n"
        "  # Route path-based avec rate limit + WAF strict\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <api-tg-uuid> \\\n"
        "    --path /api --priority 50 --rate-limit 100 --waf-preset strict\n"
        "\n"
        "  # Route avec IP allowlist\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \\\n"
        "    --path /admin --allow-cidr 10.0.0.0/8 --allow-cidr 192.168.1.0/24\n"
        "\n"
        "  # Route protégée par basic auth (2 utilisateurs)\n"
        "  cetic appgw route create web-edge \\\n"
        "    --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \\\n"
        "    --path /admin \\\n"
        "    --basic-auth-user alice:s3cret \\\n"
        "    --basic-auth-user bob:hunter2"
    ),
    "List the routes of a gateway (sorted by ascending priority).":
        "Liste les routes d'une gateway (triées par priorité asc).",
    (
        "Show the details of a route (local search in the list).\n"
        "\n"
        "For the table output, the basic auth status is summarized as\n"
        "\"configured\" from `basic_auth_secret_ref`;\n"
        "the individual credentials are NEVER returned by the backend."
    ):
        (
        "Affiche les détails d'une route (recherche locale dans la liste).\n"
        "\n"
        "Pour la sortie table, le statut basic auth est résumé en\n"
        "« configuré » à partir de `basic_auth_secret_ref` ;\n"
        "les credentials individuels ne sont JAMAIS retournés par le backend."
    ),
    (
        "Update a route (partial PATCH: only the given fields are changed).\n"
        "\n"
        "Basic auth handling (3 cases):\n"
        "  • `--basic-auth-user user:pwd ...` (1 or more) → enable/replace the list\n"
        "  • `--no-basic-auth`                            → disable\n"
        "  • neither                                      → keep the current state\n"
        "\n"
        "Examples:\n"
        "  # Raise the priority (=> evaluated later)\n"
        "  cetic appgw route update web-edge --route-id <uuid> --priority 200\n"
        "\n"
        "  # Change the rate limit and the WAF preset\n"
        "  cetic appgw route update web-edge --route-id <uuid> \\\n"
        "    --rate-limit 50 --waf-preset strict\n"
        "\n"
        "  # Replace the basic auth users entirely\n"
        "  cetic appgw route update web-edge --route-id <uuid> \\\n"
        "    --basic-auth-user alice:newpwd --basic-auth-user bob:newpwd\n"
        "\n"
        "  # Remove the basic auth protection\n"
        "  cetic appgw route update web-edge --route-id <uuid> --no-basic-auth\n"
        "\n"
        "  # Replace the deny list with an empty list (= no restriction)\n"
        "  cetic appgw route update web-edge --route-id <uuid> --deny-cidr \"\""
    ):
        (
        "Met à jour une route (PATCH partiel : seuls les champs fournis sont modifiés).\n"
        "\n"
        "Gestion basic auth (3 cas) :\n"
        "  • `--basic-auth-user user:pwd ...` (1 ou plus) → active/remplace la liste\n"
        "  • `--no-basic-auth`                            → désactive\n"
        "  • aucun des deux                                → préserve l'état actuel\n"
        "\n"
        "Exemples :\n"
        "  # Augmenter la priorité (=> évaluée plus tard)\n"
        "  cetic appgw route update web-edge --route-id <uuid> --priority 200\n"
        "\n"
        "  # Changer le rate limit et le preset WAF\n"
        "  cetic appgw route update web-edge --route-id <uuid> \\\n"
        "    --rate-limit 50 --waf-preset strict\n"
        "\n"
        "  # Remplacer entièrement les utilisateurs basic auth\n"
        "  cetic appgw route update web-edge --route-id <uuid> \\\n"
        "    --basic-auth-user alice:newpwd --basic-auth-user bob:newpwd\n"
        "\n"
        "  # Retirer la protection basic auth\n"
        "  cetic appgw route update web-edge --route-id <uuid> --no-basic-auth\n"
        "\n"
        "  # Remplacer la deny list par une liste vide (= aucune restriction)\n"
        "  cetic appgw route update web-edge --route-id <uuid> --deny-cidr \"\""
    ),
    "Delete a route.":
        "Supprime une route.",
    (
        "List the DNS-01 providers supported for ACME certificates.\n"
        "\n"
        "Useful to choose the value to pass to the backend when configuring\n"
        "a custom domain certificate (looked up in the server catalog, not hard-coded\n"
        "in the CLI)."
    ):
        (
        "Liste les providers DNS-01 supportés pour les certificats ACME.\n"
        "\n"
        "Utile pour choisir la valeur à passer au backend lors de la configuration\n"
        "d'un certificat custom domain (lookup via le catalogue serveur, pas figé\n"
        "côté CLI)."
    ),
    "Change the HTTP policy of a domain without recreating its certificate.":
        "Modifie la politique HTTP d’un domaine sans recréer son certificat.",
    "Enable or disable the health check (enabled by default)":
        "Activer ou désactiver le health check (activé par défaut)",
    "Enable or disable the health check (never on a bucket target group)":
        "Activer ou désactiver le health check (jamais sur un target group bucket)",
    "The target group was created, but the API did not confirm the requested health check state. Check the group {id} before going on.":
        "Le target group a été créé, mais l’API n’a pas confirmé l’état du health check demandé. Vérifiez le groupe {id} avant de poursuivre.",
    "The API did not confirm the requested health check state. Check the target group {id} before going on.":
        "L’API n’a pas confirmé l’état du health check demandé. Vérifiez le target group {id} avant de poursuivre.",
    "Error: a bucket target group has no health check, --hc-enabled is refused.":
        "Erreur : un target group bucket n’a pas de health check, --hc-enabled est refusé.",
    "Error: no target group {id} on this gateway. Give its full UUID.":
        "Erreur : aucun target group {id} sur cette gateway. Fournissez son UUID complet.",
    (
        "Read or change the HTTP cache of a domain.\n"
        "\n"
        "The cache must first be enabled on the gateway. A historical domain\n"
        "without a choice keeps an unset state, distinct from disabled. On a mTLS\n"
        "domain, --enable is stored but no cache is served while mTLS is active.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw listener cache web-edge --listener-id <listener-uuid>\n"
        "  cetic appgw listener cache web-edge --listener-id <listener-uuid> --enable"
    ):
        (
        "Lit ou modifie le cache HTTP d’un domaine.\n"
        "\n"
        "Le cache doit d’abord être activé sur la passerelle. Un domaine historique\n"
        "sans choix garde un état non défini, distinct de désactivé. Sur un domaine\n"
        "mTLS, --enable est enregistré mais aucun cache n’est servi tant que le mTLS est actif.\n"
        "\n"
        "Exemples :\n"
        "  cetic appgw listener cache web-edge --listener-id <listener-uuid>\n"
        "  cetic appgw listener cache web-edge --listener-id <listener-uuid> --enable"
    ),
    "Enable or disable the cache for this domain; without an option, read the state":
        "Activer ou désactiver le cache pour ce domaine ; sans option, lire l’état",
    "Error: this API does not provide the per-domain cache yet. Deploy the compatible version before changing it.":
        "Erreur : cette API ne fournit pas encore le cache par domaine. Déployez la version compatible avant de le modifier.",
    "Stored, but no cache is served while mTLS is active on this domain.":
        "Enregistré, mais aucun cache n’est servi tant que le mTLS est actif sur ce domaine.",
    "Error: the API did not confirm the requested cache state. Read the domain again before going on.":
        "Erreur : l’API n’a pas confirmé l’état du cache demandé. Relisez le domaine avant de poursuivre.",
    "Unavailable (old API)":
        "Indisponible (API ancienne)",
    "Disabled (mTLS domain)":
        "Désactivé (domaine mTLS)",
    "Unset (historical domain)":
        "Non défini (domaine historique)",
    "HTTP cache of the domain":
        "Cache HTTP du domaine",
    "Error: listener not found. Give its full UUID.":
        "Erreur : listener introuvable. Fournissez son UUID complet.",
    "Unreadable DNS credentials file or invalid JSON.":
        "Fichier d’identifiants DNS illisible ou JSON invalide.",
    "The DNS file must hold a JSON object of non-empty keys and values.":
        "Le fichier DNS doit contenir un objet JSON de clés et valeurs non vides.",
    "Access denied to change the certificate validation.":
        "Accès refusé pour changer la validation du certificat.",
    "Gateway or domain not found.":
        "Passerelle ou domaine introuvable.",
    "Conflict: the gateway or the domain changed. Read the listener again.":
        "Conflit : la passerelle ou le domaine a changé. Relisez le listener.",
    "The gateway is not active. Wait until it is active, then retry.":
        "La passerelle n’est pas active. Attendez qu’elle le soit, puis réessayez.",
    "No certificate is in service on this domain.":
        "Aucun certificat n’est en service sur ce domaine.",
    "The certificate revision changed. Read the listener again.":
        "La révision du certificat a changé. Relisez le listener.",
    "A validation is already in progress on this domain.":
        "Une validation est déjà en cours sur ce domaine.",
    "The API rejected the request: check the challenge type and DNS provider.":
        "L’API a refusé la demande : vérifiez le type de challenge et le fournisseur DNS.",
    "The validation request failed. Check the listener configuration.":
        "La demande de validation a échoué. Vérifiez la configuration du listener.",
    "Error: incomplete validation response. Read the listener again.":
        "Erreur : réponse de validation incomplète. Relisez le listener.",
    "Error: the API did not confirm the request. Read the listener again before any new action.":
        "Erreur : l’API n’a pas confirmé la demande. Relisez le listener avant toute nouvelle action.",
    "Completed":
        "Terminée",
    "Certificate validation":
        "Validation du certificat",
    (
        "Request a new ACME validation without removing the active certificate.\n"
        "\n"
        "The CLI reads the current certificate revision first and sends it as\n"
        "expected_certificate_revision: a stale revision or a validation already\n"
        "in progress is refused (409). Follow the state with `listener get`; a\n"
        "failure keeps the certificate in service.\n"
        "\n"
        "Examples:\n"
        "  cetic appgw listener validation-change web-edge \\\n"
        "    --listener-id <listener-uuid> --acme-challenge http01\n"
        "  cetic appgw listener validation-change web-edge \\\n"
        "    --listener-id <listener-uuid> --acme-challenge dns01 \\\n"
        "    --dns-provider ovh --dns-credentials-file ./dns-credentials.json"
    ):
        (
        "Demande une nouvelle validation ACME sans retirer le certificat actif.\n"
        "\n"
        "Le CLI lit d’abord la révision courante du certificat et l’envoie comme\n"
        "expected_certificate_revision : une révision périmée ou une validation déjà\n"
        "en cours est refusée (409). Suivez l’état avec `listener get` ; un échec\n"
        "conserve le certificat en service.\n"
        "\n"
        "Exemples :\n"
        "  cetic appgw listener validation-change web-edge \\\n"
        "    --listener-id <listener-uuid> --acme-challenge http01\n"
        "  cetic appgw listener validation-change web-edge \\\n"
        "    --listener-id <listener-uuid> --acme-challenge dns01 \\\n"
        "    --dns-provider ovh --dns-credentials-file ./dns-credentials.json"
    ),
    "Full UUID of the listener":
        "UUID complet du listener",
    "New method: http01 or dns01":
        "Nouvelle méthode : http01 ou dns01",
    "DNS provider for dns01":
        "Fournisseur DNS pour dns01",
    "Local JSON file of the DNS credentials; no value on the command line":
        "Fichier JSON local des identifiants DNS ; aucune valeur dans la ligne de commande",
    "Error: --acme-challenge must be http01 or dns01.":
        "Erreur : --acme-challenge doit être http01 ou dns01.",
    "Error: dns01 requires --dns-provider and --dns-credentials-file.":
        "Erreur : dns01 requiert --dns-provider et --dns-credentials-file.",
    "Error: http01 takes no DNS credentials.":
        "Erreur : http01 ne prend pas d’identifiants DNS.",
    "Error: no certificate in service or no certificate revision. Read the listener again.":
        "Erreur : aucun certificat en service ou révision du certificat indisponible. Relisez le listener.",
    "Retry a staged validation after a failure or a lost dispatch.":
        "Relance une validation différée après un échec ou un dispatch perdu.",
    "Error: no pending validation to retry.":
        "Erreur : aucune validation en attente à reprendre.",
}
