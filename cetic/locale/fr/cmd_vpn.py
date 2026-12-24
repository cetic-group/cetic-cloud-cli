"""French messages for cetic/commands/vpn.py."""

MESSAGES: dict[str, str] = {
    "CETIC Cloud VPN (encrypted private access)": "VPN CETIC Cloud (accès privé chiffré)",
    "VPN gateways": "Passerelles VPN (gateways)",
    "VPCs covered by a VPN gateway": "VPC couverts par une passerelle VPN",
    "VPN peers (one per workstation/user)": "Peers VPN (un par poste/utilisateur)",
    "Access policy of the VPN gateway": "Politique d'accès de la passerelle VPN",
    "Access denied: insufficient permissions to manage the VPN.":
        "Accès refusé : droits insuffisants pour gérer le VPN.",
    "VPN resource not found.": "Ressource VPN introuvable.",
    "Conflict: {detail}": "Conflit : {detail}",
    "Unavailable: {detail}": "Indisponible : {detail}",
    "Invalid data: {detail}": "Données invalides : {detail}",
    "Too many requests: rate limit exceeded. Retry in a few seconds.":
        "Trop de requêtes : rate limit dépassé. Réessayez dans quelques secondes.",
    "Server error ({status}). Retry later.": "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}": "Erreur HTTP {status}",
    "Error: {message}": "Erreur : {message}",
    "[bold]Site-to-site:[/bold] deploy [cyan]{path}[/cyan] on your remote "
    "WireGuard-compatible router/firewall (the site end).":
        "[bold]Site-à-site :[/bold] déployez [cyan]{path}[/cyan] sur votre "
        "routeur/pare-feu distant compatible WireGuard (l'extrémité du site).",
    "On this device, enable IP routing (IP forwarding) and "
    "route your LAN / VNet through the tunnel.":
        "Sur cet équipement, activez le routage IP (IP forwarding) et "
        "routez votre LAN / VNet à travers le tunnel.",
    "Import [cyan]{path}[/cyan] into the [bold]WireGuard[/bold] app "
    "(Windows / macOS / Linux / iOS / Android) to connect to your private VPN.":
        "Importez [cyan]{path}[/cyan] dans l'application [bold]WireGuard[/bold] "
        "(Windows / macOS / Linux / iOS / Android) pour vous connecter à votre VPN privé.",
    "Download the app:": "Téléchargez l'application :",
    "Create a VPN gateway covering one or more VPCs.":
        "Crée une passerelle VPN couvrant un ou plusieurs VPC.",
    "Name of the VPN gateway.": "Nom de la passerelle VPN.",
    "Region (e.g. RNN, PAR, ABJ).": "Région (ex : RNN, PAR, ABJ).",
    "ID of a VPC to cover (repeatable, 1 to 5).": "ID de VPC à couvrir (répétable, 1 à 5).",
    "Sizing plan: small | medium | large.": "Plan de dimensionnement : small | medium | large.",
    "ID of an existing public IP to use (automatic otherwise).":
        "ID d'une IP publique existante à utiliser (sinon auto).",
    "Internal DNS server served to clients (split DNS).":
        "Serveur DNS interne servi aux clients (split-DNS).",
    "Private address range allocated to peers (RFC1918).":
        "Plage d'adresses privées allouée aux peers (RFC1918).",
    "Tag (repeatable).": "Étiquette (répétable).",
    "VPN gateway created: [bold]{name}[/bold] ([dim]{id}[/dim], status {status})":
        "Passerelle VPN créée : [bold]{name}[/bold] ([dim]{id}[/dim], statut {status})",
    "Endpoint: [cyan]{host}[/cyan]:{port}": "Point d'accès : [cyan]{host}[/cyan]:{port}",
    "List the VPN gateways of the current organization.":
        "Liste les passerelles VPN de l'organisation courante.",
    "VPN gateways ({count})": "Passerelles VPN ({count})",
    "Name": "Nom",
    "Region": "Région",
    "Status": "Statut",
    "Endpoint": "Endpoint",
    "Details of a VPN gateway.": "Détail d'une passerelle VPN.",
    "ID of the VPN gateway.": "ID de la passerelle VPN.",
    "VPN gateway {name}": "Passerelle VPN {name}",
    "Delete a VPN gateway (irreversible).": "Supprime une passerelle VPN (irréversible).",
    "Skip the confirmation.": "Ne demande pas de confirmation.",
    "Delete the VPN gateway {id}? This action is irreversible.":
        "Supprimer la passerelle VPN {id} ? Cette action est irréversible.",
    "VPN gateway deleted.": "Passerelle VPN supprimée.",
    "List the VPCs covered by a VPN gateway.": "Liste les VPC couverts par une passerelle VPN.",
    "Covered VPCs ({count})": "VPC couverts ({count})",
    "Network": "Réseau",
    "Add (hot-plug) a VPC to the coverage of a VPN gateway.":
        "Ajoute (hot-plug) un VPC à la couverture d'une passerelle VPN.",
    "ID of the VPC to cover.": "ID du VPC à couvrir.",
    "VPC added to the coverage: [bold]{name}[/bold] ([dim]{id}[/dim])":
        "VPC ajouté à la couverture : [bold]{name}[/bold] ([dim]{id}[/dim])",
    "Remove a VPC from the coverage of a VPN gateway.":
        "Retire un VPC de la couverture d'une passerelle VPN.",
    "ID of the VPC to remove.": "ID du VPC à retirer.",
    "Remove the VPC {vpc} from the coverage of the gateway {gateway}?":
        "Retirer le VPC {vpc} de la couverture de la passerelle {gateway} ?",
    "VPC removed from the coverage.": "VPC retiré de la couverture.",
    "Attach a public IP to a VPN gateway.\n\n"
    "An available public IP of the gateway region is allocated automatically, "
    "then the VPN endpoint switches to it.":
        "Attache une IP publique à une passerelle VPN.\n\n"
        "Une IP publique disponible de la région de la passerelle est allouée "
        "automatiquement, puis le point d'accès du VPN bascule dessus.",
    "Public IP attached: [cyan]{address}[/cyan]": "IP publique attachée : [cyan]{address}[/cyan]",
    "Detach the public IP from a VPN gateway.\n\n"
    "The endpoint switches back to the private address; the IP returns to the pool.":
        "Détache l'IP publique d'une passerelle VPN.\n\n"
        "Le point d'accès rebascule sur l'adresse privée ; l'IP est rendue au pool.",
    "Detach the public IP from the gateway {id}?":
        "Détacher l'IP publique de la passerelle {id} ?",
    "Public IP detached.": "IP publique détachée.",
    "Add a peer to a VPN gateway and write <NAME>.conf (mode 0600).\n\n"
    "In sovereign mode (default), the private key is generated locally and injected "
    "into the file; the platform never knows it. In `--managed` mode, the platform "
    "generates the key pair and returns the complete configuration.\n\n"
    "With `--site`, the peer is site-to-site: the generated configuration is meant "
    "for a remote router/firewall that connects a whole network to the VPN.":
        "Ajoute un peer à une passerelle VPN et écrit <NAME>.conf (mode 0600).\n\n"
        "En mode souverain (défaut), la clé privée est générée localement et injectée "
        "dans le fichier ; la plateforme ne la connaît jamais. En mode `--managed`, "
        "la plateforme génère la paire et renvoie la configuration complète.\n\n"
        "Avec `--site`, le peer est de type site-à-site : la config produite est "
        "destinée à un routeur/pare-feu distant qui relie un réseau entier au VPN.",
    "Name of the peer (e.g. alice-laptop).": "Nom du peer (ex : alice-laptop).",
    "Managed mode: the platform generates the key (one-click). "
    "By default the key is generated locally (sovereign).":
        "Mode géré : la plateforme génère la clé (one-click). "
        "Par défaut la clé est générée localement (souverain).",
    "(--managed mode) Do not keep the private key on the platform.":
        "(mode --managed) Ne pas conserver la clé privée côté plateforme.",
    "(--managed mode) Configuration downloadable only once.":
        "(mode --managed) Configuration téléchargeable une seule fois.",
    "Site-to-site peer: one or more remote networks (CIDR) to "
    "make reachable through this peer. Repeatable or comma-separated "
    "(e.g. 192.168.10.0/24,192.168.20.0/24). The generated configuration "
    "is meant for the remote router/firewall, not for a workstation.":
        "Peer site-à-site : un ou plusieurs réseaux distants (CIDR) à "
        "rendre accessibles via ce peer. Répétable ou séparé par des virgules "
        "(ex : 192.168.10.0/24,192.168.20.0/24). La config produite est "
        "destinée au routeur/pare-feu distant, pas à un poste.",
    "Error: --no-store and --one-time only apply to --managed mode.":
        "Erreur : --no-store et --one-time ne s'appliquent qu'au mode --managed.",
    "Peer created: [bold]{name}[/bold] ([dim]{id}[/dim]); no configuration returned.":
        "Peer créé : [bold]{name}[/bold] ([dim]{id}[/dim]) ; aucune configuration retournée.",
    "Peer created: [bold]{name}[/bold] ([dim]{id}[/dim], IP {ip})":
        "Peer créé : [bold]{name}[/bold] ([dim]{id}[/dim], IP {ip})",
    "Configuration written: [cyan]{path}[/cyan] ({rights})":
        "Configuration écrite : [cyan]{path}[/cyan] ({rights})",
    "mode 0600": "mode 0600",
    "permissions inherited from the folder": "droits hérités du dossier",
    "One-time download: keep this file, it cannot be downloaded again.":
        "Téléchargement unique : conservez ce fichier, il ne pourra plus être re-téléchargé.",
    "List the peers of a VPN gateway.": "Liste les peers d'une passerelle VPN.",
    "VPN peers ({count})": "Peers VPN ({count})",
    "Model": "Modèle",
    "Last connection": "Dernière connexion",
    "Remove a peer from a VPN gateway (irreversible).":
        "Retire un peer d'une passerelle VPN (irréversible).",
    "ID of the peer.": "ID du peer.",
    "Remove the peer {id}? This action is irreversible.":
        "Retirer le peer {id} ? Cette action est irréversible.",
    "Peer removed.": "Peer retiré.",
    "Download the configuration of a peer again (managed mode with stored key only).\n\n"
    "In sovereign mode (key generated locally) or with `--no-store`, the platform does "
    "not know the private key: use `cetic vpn rotate` instead.":
        "Re-télécharge la configuration d'un peer (mode géré conservé uniquement).\n\n"
        "En mode souverain (clé générée localement) ou `--no-store`, la plateforme "
        "ne connaît pas la clé privée : il faut alors utiliser `cetic vpn rotate`.",
    "Name of the .conf file (<peer_id> otherwise).": "Nom du fichier .conf (sinon <peer_id>).",
    "Access denied: {detail}": "Accès refusé : {detail}",
    "If the refusal comes from the role: the configuration contains the private "
    "key of the peer and is refused to the read-only role, hence to viewer "
    "members and to read and write API keys, whatever role is added. Members "
    "with the member or admin role, the owner and admin API keys holding neither "
    "the read nor the write scope have access.":
        "Si le refus vient du rôle : la configuration contient la clé privée du peer "
        "et elle est refusée au rôle de lecture seule, donc aux membres viewer et aux "
        "clés d'API read et write, quel que soit le rôle ajouté. Y accèdent les "
        "membres member ou admin, le propriétaire et les clés d'API admin qui ne "
        "portent ni la portée read ni la portée write.",
    "unexpected response from the platform.": "réponse inattendue de la plateforme.",
    "no configuration returned.": "aucune configuration retournée.",
    "If it is listed, its private key was generated locally and is lost: run "
    "`cetic vpn rotate {gateway} PEER_ID` to use it.":
        "S'il est listé, sa clé privée, générée localement, est perdue : lancez "
        "`cetic vpn rotate {gateway} PEER_ID` pour l'utiliser.",
    "Run `cetic vpn rotate {gateway} {peer} --managed` to get a new configuration.":
        "Lancez `cetic vpn rotate {gateway} {peer} --managed` pour obtenir une nouvelle "
        "configuration.",
    "The peer is created ({id}) but its configuration cannot be used: run "
    "`cetic vpn rotate {gateway} {id}{managed}` to get one.":
        "Le peer est créé ({id}) mais sa configuration est inutilisable : lancez "
        "`cetic vpn rotate {gateway} {id}{managed}` pour en obtenir une.",
    "interrupted: the request may have reached the platform.":
        "interrompu : la requête a peut-être atteint la plateforme.",
    "server error ({status}).": "erreur du serveur ({status}).",
    "the file is not private (mode 0600, owned by you) and its permissions could "
    "not be restricted; on a file system without POSIX permissions (WSL /mnt/c, "
    "SMB share, USB drive), use a path in your home directory":
        "le fichier n'est pas privé (mode 0600, à vous) et ses droits n'ont pas pu "
        "être restreints ; sur un système de fichiers sans droits POSIX (WSL /mnt/c, "
        "partage SMB, clé USB), utilisez un chemin de votre dossier personnel",
    "the file is a symbolic link owned by another user":
        "le fichier est un lien symbolique d'un autre utilisateur",
    "interrupted while saving the configuration.":
        "interrompu pendant la sauvegarde de la configuration.",
    "If it is listed, its configuration is lost: run "
    "`cetic vpn rotate {gateway} PEER_ID --managed` to use it.":
        "S'il est listé, sa configuration est perdue : lancez "
        "`cetic vpn rotate {gateway} PEER_ID --managed` pour l'utiliser.",
    "The configuration could not be saved.": "La configuration n'a pas pu être sauvegardée.",
    "The peer may already be created: check with `cetic vpn peer list {gateway}` "
    "before trying again.":
        "Le peer est peut-être déjà créé : vérifiez avec `cetic vpn peer list {gateway}` "
        "avant de réessayer.",
    "The key may already be renewed on the platform: run "
    "`cetic vpn rotate {gateway} {peer}{managed}` again to get a working "
    "configuration.":
        "La clé est peut-être déjà renouvelée sur la plateforme : relancez "
        "`cetic vpn rotate {gateway} {peer}{managed}` pour obtenir une configuration "
        "valide.",
    "the platform could not be reached ({error}).":
        "la plateforme est injoignable ({error}).",
    "cannot write {file} ({error}).": "impossible d'écrire {file} ({error}).",
    "The configuration is printed below: save it now, it may not be "
    "returned again.":
        "La configuration est affichée ci-dessous : sauvegardez-la maintenant, elle ne "
        "sera peut-être plus rendue.",
    "Configuration saved instead in [cyan]{path}[/cyan] (mode 0600): move it, "
    "it may not be returned again.":
        "Configuration sauvegardée à la place dans [cyan]{path}[/cyan] (mode 0600) : "
        "déplacez-la, elle ne sera peut-être plus rendue.",
    "the request did not complete ({error}).": "la requête n'a pas abouti ({error}).",
    "For a one-time peer, the configuration may already be consumed: if a new "
    "attempt answers 410, run `cetic vpn rotate {gateway} {peer} --managed` to get "
    "a new one.":
        "Pour un peer à usage unique, la configuration est peut-être déjà consommée : "
        "si un nouvel essai répond 410, lancez `cetic vpn rotate {gateway} {peer} "
        "--managed` pour en obtenir une nouvelle.",
    "Renew the key of a peer and rewrite its configuration.\n\n"
    "Sovereign mode (default): generates a new key pair locally and sends the new "
    "public key. `--managed` mode: the platform generates the new key pair.":
        "Renouvelle la clé d'un peer et réécrit sa configuration.\n\n"
        "Mode souverain (défaut) : régénère la paire localement et envoie la nouvelle "
        "clé publique. Mode `--managed` : la plateforme régénère la paire.",
    "The peer is in managed mode: the platform generates the new key. "
    "By default, sovereign rotation (key generated again locally).":
        "Le peer est en mode géré : la plateforme régénère la clé. "
        "Par défaut, rotation souveraine (clé régénérée localement).",
    "Key renewed. Configuration written: [cyan]{path}[/cyan] ({rights})":
        "Clé renouvelée. Configuration écrite : [cyan]{path}[/cyan] ({rights})",
    "Show the access policy of a VPN gateway (JSON).":
        "Affiche la politique d'accès d'une passerelle VPN (JSON).",
    "Replace the access policy of a VPN gateway.\n\n"
    "The policy (groups and rules, Rule Builder JSON format) is read from a file "
    "(`--file`) or from standard input.":
        "Remplace la politique d'accès d'une passerelle VPN.\n\n"
        "La politique (groupes et règles, format JSON Rule Builder) est lue depuis un "
        "fichier (`--file`) ou sur l'entrée standard.",
    "JSON policy file (read from stdin otherwise).":
        "Fichier JSON de politique (sinon lecture sur stdin).",
    "File not found: {file}": "Fichier introuvable : {file}",
    "Cannot read {file}: {error}": "Impossible de lire {file} : {error}",
    "Error: no policy provided (empty file or empty stdin).":
        "Erreur : aucune politique fournie (fichier vide ou stdin vide).",
    "Invalid JSON (line {line}): {error}": "JSON invalide (ligne {line}) : {error}",
    "The policy must be a JSON object (got {type}).":
        "La politique doit être un objet JSON (reçu {type}).",
    "Access policy updated ({count} rule(s)).":
        "Politique d'accès mise à jour ({count} règle(s)).",
}
