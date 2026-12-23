"""French messages for cetic/commands/k8s.py."""

MESSAGES: dict[str, str] = {
    '(inherited)':
        '(héritée)',
    'control plane':
        'plan de contrôle',
    'minor':
        'mineure',
    'in progress':
        'en cours',
    'paused':
        'en pause',
    'completed':
        'terminée',
    'failed':
        'échec',
    'cancelled':
        'annulée',
    'pending':
        'en attente',
    'Mon':
        'lun',
    'Tue':
        'mar',
    'Wed':
        'mer',
    'Thu':
        'jeu',
    'Fri':
        'ven',
    'Sat':
        'sam',
    'Sun':
        'dim',
    'applied':
        'appliqué',
    'error':
        'erreur',
    'not supported':
        'non pris en charge',
    'VPC DNS resolver not ready yet':
        'résolveur DNS du VPC pas encore prêt',
    'VPC DNS resolver unavailable':
        'résolveur DNS du VPC indisponible',
    'suspended by the platform':
        'suspendu par la plateforme',
    'nodes outside the subnet of the resolver':
        'nœuds hors du sous-réseau du résolveur',
    'cluster unreachable':
        'cluster injoignable',
    'invalid coredns-custom configuration':
        'configuration coredns-custom invalide',
    'rendering suspended by the platform':
        'rendu suspendu par la plateforme',
    'invalid resolver address':
        'adresse du résolveur invalide',
    'reserved domain':
        'domaine réservé',
    'cluster domain':
        'domaine du cluster',
    'cluster range':
        'plage du cluster',
    'declared in your coredns-custom':
        'déclaré dans votre coredns-custom',
    'invalid name':
        'nom invalide',
    'handled by the custom DNS':
        'porté par le DNS personnalisé',
    'server refused':
        'serveur refusé',
    'Spending cap reached: raise it before trying again (console, Billing).':
        'Plafond de dépenses atteint : relevez-le avant de réessayer (console, Facturation).',
    'Node pools of a K8s cluster':
        "Node pools d'un cluster K8s",
    'Automatic updates of a cluster (patches, window, freezes)':
        "Mise à jour automatique d'un cluster (patchs, fenêtre, gels)",
    'SSO (OIDC) of a cluster: kubectl login through your IdP':
        "SSO (OIDC) d'un cluster : connexion kubectl par votre IdP",
    'DNS of a cluster: custom DNS (your servers) and state of the VPC private DNS':
        "DNS d'un cluster : DNS personnalisé (vos serveurs) et état du DNS privé du VPC",
    'OS disk size (GB) of each node. Default: {size} GB (or the minimum disk of the plan if it is larger). Set when the pool is created.':
        "Taille du disque OS (Go) de chaque nœud. Défaut : {size} Go (ou le disque minimal du plan s'il est plus grand). Fixée à la création du pool.",
    ', template missing':
        ', template manquant',
    'List the K8s clusters of the tenant.':
        'Liste les clusters K8s du tenant.',
    'Details of a cluster.':
        "Détails d'un cluster.",
    'plan disk':
        'disque du plan',
    'Get the kubeconfig of the cluster (to paste into `~/.kube/config`).\n\n`private` / `public`: admin kubeconfig with a client certificate. `sso`: no certificate; `kubectl` runs `kubectl oidc-login` (kubelogin plugin, to install) and the rights come from the (Cluster)RoleBinding set on your groups (prefix `oidc:` by default). Public endpoint: the cluster must have a public IP. `sso-private`: same SSO kubeconfig, on the private endpoint of the VNet (the one of `private`): from the VPN or the VNet, without a public IP. Both SSO modes enforce PKCE (`--oidc-pkce-method=S256`).':
        "Récupère le kubeconfig du cluster (à coller dans `~/.kube/config`).\n\n`private` / `public` : kubeconfig admin par certificat client. `sso` : aucun certificat ; `kubectl` lance `kubectl oidc-login` (plugin kubelogin, à installer) et les droits viennent des (Cluster)RoleBinding posés sur vos groupes (préfixe `oidc:` par défaut). Endpoint public : le cluster doit avoir une IP publique. `sso-private` : même kubeconfig SSO, sur l'endpoint privé du VNet (celui de `private`) : depuis le VPN ou le VNet, sans IP publique. Les deux modes SSO imposent PKCE (`--oidc-pkce-method=S256`).",
    'List the plans available for K8s node pools (CCKS).\n\nCCKS restriction: only plans large enough for kubelet + CNI are offered (the nano/micro variants are excluded by the backend).':
        'Liste les plans utilisables pour les node pools K8s (CCKS).\n\nRestriction CCKS : seuls les plans assez grands pour kubelet + CNI sont proposés (les variantes nano/micro sont exclues côté backend).',
    'List the cluster plans (control plane): starter, standard, pro.\n\nThe plan sets the high availability, the maximum number of nodes (sum, per pool, of max(replicas, max)), the etcd volume and the price. Not to be confused with `cetic k8s plans` (node templates of the pools).':
        'Liste les plans du cluster (plan de contrôle) : starter, standard, pro.\n\nLe plan fixe la haute disponibilité, le nombre maximal de nœuds (somme, par pool, de max(replicas, max)), le volume etcd et le prix. À ne pas confondre avec `cetic k8s plans` (gabarits des nœuds des pools).',
    'List the available Kubernetes versions.':
        'Liste les versions Kubernetes disponibles.',
    'List the available Kubernetes OS templates.\n\nThe key (`--template` at creation) is the `os_key` (e.g. `kube-v1-34-6`). Results sorted by descending Kubernetes version (latest first).':
        "Liste les templates OS Kubernetes disponibles.\n\nLa clé (`--template` à la création) est l'`os_key` (ex `kube-v1-34-6`). Résultats triés par version Kubernetes décroissante (majeure en haut).",
    'Create a K8s cluster (provisioning ~5-15 min, asynchronous).':
        'Crée un cluster K8s (provisioning ~5-15 min, asynchrone).',
    'Change the plan of the cluster.\n\nStandard ↔ Pro: live (the control plane goes from 2 to 3 replicas, or the reverse). Starter ↔ Standard/Pro: refused, the cluster must be recreated. A downgrade is refused if the nodes of the pools exceed the limit of the target plan. The price of the plan applies as soon as it changes.':
        "Change le plan du cluster.\n\nStandard ↔ Pro : à chaud (le plan de contrôle passe de 2 à 3 réplicas, ou l'inverse). Starter ↔ Standard/Pro : refusé, il faut recréer le cluster. Une descente est refusée si les nœuds des pools dépassent la limite du plan visé. Le prix du plan s'applique dès le changement.",
    'Modify a cluster: default OS of new pools (`--os`).\n\nA pool created without `--os` takes the default OS of the cluster. Changing it touches no node: the pools that inherited it are first pinned to their current OS. Refused (422) if the OS has no template for the version of the cluster in its region, or if the chart of the cluster does not render it.':
        "Modifie un cluster : OS par défaut des nouveaux pools (`--os`).\n\nUn pool créé sans `--os` prend l'OS par défaut du cluster. Le changer ne touche à aucun nœud : les pools qui en héritaient sont d'abord fixés sur leur OS actuel. Refusé (422) si l'OS n'a pas de template pour la version du cluster dans sa région, ou si le chart du cluster ne le rend pas.",
    'Upgrade the CONTROL PLANE only (one minor at a time).\n\nThe pools do not move: those that inherited the version of the control plane are pinned to the old one. Then upgrade them one by one (`cetic k8s pool upgrade`). For a simple patch, control plane and pools at once: `cetic k8s upgrade-patch`. Refused (422) if a pool would stay more than 3 minors behind.':
        "Met à niveau le PLAN DE CONTRÔLE seul (une mineure à la fois).\n\nLes pools ne bougent pas : ceux qui héritaient de la version du plan de contrôle sont épinglés sur l'ancienne. Mettez-les ensuite à niveau un par un (`cetic k8s pool upgrade`). Pour un simple patch, plan de contrôle et pools en une fois : `cetic k8s upgrade-patch`. Refusé (422) si un pool resterait à plus de 3 mineures de retard.",
    '`cetic k8s upgrade` is deprecated: use `cetic k8s upgrade-version` (control plane only).':
        '`cetic k8s upgrade` est déprécié : utilisez `cetic k8s upgrade-version` (plan de contrôle seul).',
    'DEPRECATED: alias of `cetic k8s upgrade-version` (control plane only).':
        'DÉPRÉCIÉ : alias de `cetic k8s upgrade-version` (plan de contrôle seul).',
    'Apply the available patch in one go: control plane then pools.\n\nA PATCH upgrade that is paused (maintenance window over) is offered for immediate resumption. A paused upgrade of another type (control plane, pool, minor) is not resumed here: cancel it with `cetic k8s upgrade-cancel`.\n\nThe target is the patch shown by `cetic k8s get` (`patch_disponible`): control plane first, then each pool of the same minor, one after the other (progressive replacement of the nodes, with drain). The pools of another minor are not touched. If the available patch changes between the display and the request, the API refuses (409): run the command again.':
        "Applique le patch disponible en un geste : plan de contrôle puis pools.\n\nUne mise à niveau de PATCH en pause (fenêtre de maintenance terminée) est proposée à la reprise immédiate. Une mise à niveau en pause d'un autre type (plan de contrôle, pool, mineure) n'est pas reprise ici : annulez-la avec `cetic k8s upgrade-cancel`.\n\nLa cible est le patch affiché par `cetic k8s get` (`patch_disponible`) : plan de contrôle d'abord, puis chaque pool de la même mineure, l'un après l'autre (remplacement progressif des nœuds, avec drain). Les pools d'une autre mineure ne sont pas touchés. Si le patch disponible change entre l'affichage et l'envoi, l'API refuse (409) : relancez la commande.",
    'Cancel the remaining steps of a PAUSED upgrade.\n\nThe pending steps become « cancelled » and the version they were to set is restored; the steps already completed stay in place (no rollback). A step in progress always finishes: only a paused upgrade can be cancelled. A pool left on an older minor can no longer create a node until it is upgraded.':
        "Annule les étapes restantes d'une mise à niveau EN PAUSE.\n\nLes étapes en attente passent « annulée » et la version qu'elles devaient poser est restaurée ; les étapes déjà terminées restent en place (aucun retour arrière). Une étape en cours se termine toujours : seule une mise à niveau en pause s'annule. Un pool laissé sur une mineure plus ancienne ne peut plus créer de nœud avant d'être mis à niveau.",
    'Upgrade history of the cluster (manual and automatic).':
        'Historique des mises à niveau du cluster (manuelles et automatiques).',
    ', forced':
        ', forcée',
    'Show the automatic update settings and the next run.\n\nDefaults: automatic patch enabled, minor and major disabled, window Tuesday→Thursday 02:00 for 4 h (Europe/Paris). A patch is applied by force 30 days after the release of its template, even without auto-patch.':
        'Affiche les réglages de mise à jour automatique et la prochaine exécution.\n\nDéfauts : patch automatique activé, mineure et majeure désactivées, fenêtre mardi→jeudi 02:00 pendant 4 h (Europe/Paris). Un patch est appliqué de force 30 jours après la sortie de son template, même sans auto-patch.',
    'Modify the automatic update settings (omitted field = unchanged).\n\nThe omitted window options keep the current window.':
        'Modifie les réglages de mise à jour automatique (champ omis = inchangé).\n\nLes options de fenêtre omises reprennent la fenêtre actuelle.',
    'Show the SSO (OIDC) configuration of the cluster.':
        'Affiche la configuration SSO (OIDC) du cluster.',
    'Configure the SSO of the cluster on your identity provider (OIDC).\n\nThe omitted options keep their current value (CA and scopes included), or their default if the SSO is not configured yet. The confirmation lists what changes. The apiserver restarts if the configuration changes (brief API outage on the Starter plan). Then: `cetic k8s kubeconfig <ID> --mode sso` (or `--mode sso-private` through the private endpoint), and (Cluster)RoleBinding on your prefixed groups (e.g. `oidc:admins`).':
        "Configure le SSO du cluster sur votre fournisseur d'identité (OIDC).\n\nLes options omises gardent la valeur actuelle (CA et scopes compris), ou leur défaut si le SSO n'est pas encore configuré. La confirmation liste ce qui change. L'apiserver redémarre si la configuration change (coupure brève de l'API sur le plan Starter). Ensuite : `cetic k8s kubeconfig <ID> --mode sso` (ou `--mode sso-private` par l'endpoint privé), et des (Cluster)RoleBinding sur vos groupes préfixés (ex. `oidc:admins`).",
    'Remove the SSO of the cluster (idempotent; the apiserver restarts if it was configured). The certificate kubeconfig remains the administrator access.':
        "Retire le SSO du cluster (idempotent ; l'apiserver redémarre s'il était configuré). Le kubeconfig par certificat reste l'accès administrateur.",
    'Custom DNS':
        'DNS personnalisé',
    'State':
        'État',
    'Show the custom DNS and the state of the private DNS of the cluster.\n\nPrivate DNS: the private DNS zones of the VPC are added automatically to the CoreDNS of the cluster; the custom DNS forwards domains to your servers.':
        "Affiche le DNS personnalisé et l'état du DNS privé du cluster.\n\nDNS privé : les zones DNS privées du VPC sont ajoutées d'office au CoreDNS du cluster ; le DNS personnalisé renvoie des domaines vers vos serveurs.",
    'Set the custom DNS of the cluster (replaces the whole list).\n\nExample: `cetic k8s dns set <ID> -d corp.example=10.0.1.10,10.0.1.11`. No restart: CoreDNS reloads its configuration, active within 2 minutes at most. To remove everything: `cetic k8s dns clear <ID>`.':
        'Définit le DNS personnalisé du cluster (remplace toute la liste).\n\nExemple : `cetic k8s dns set <ID> -d corp.example=10.0.1.10,10.0.1.11`. Sans redémarrage : CoreDNS recharge sa configuration, active en 2 minutes au plus. Pour tout retirer : `cetic k8s dns clear <ID>`.',
    'Empty the custom DNS of the cluster (idempotent). The private DNS zones of the VPC, added automatically, stay in place.':
        "Vide le DNS personnalisé du cluster (idempotent). Les zones DNS privées du VPC, ajoutées d'office, restent en place.",
    'Attach a public IP to the apiserver of the cluster.':
        "Attache une IP publique à l'apiserver du cluster.",
    'Detach the public IP from the apiserver of the cluster.':
        "Détache l'IP publique de l'apiserver du cluster.",
    'Delete a cluster (cascade nodes + namespaces).':
        'Supprime un cluster (cascade nodes + namespaces).',
    'List the node pools of a cluster.':
        "Liste les node pools d'un cluster.",
    'Create a node pool.':
        'Crée un node pool.',
    'Modify a pool (replicas, autoscaler bounds, labels, taints).':
        'Modifie un pool (replicas, bornes autoscaler, labels, taints).',
    'Upgrade the nodes of ONE pool (progressive replacement with drain).\n\nTo do after `cetic k8s upgrade-version`, pool by pool. Refused if another upgrade is active on the cluster or if the pool is not active.':
        "Met à niveau les nœuds d'UN pool (remplacement progressif avec drain).\n\nÀ faire après `cetic k8s upgrade-version`, pool par pool. Refusé si une autre mise à niveau est active sur le cluster ou si le pool n'est pas actif.",
    'Change the number of replicas of a pool.':
        "Change le nombre de replicas d'un pool.",
    'Delete a pool.':
        'Supprime un pool.',
    'Starter ↔ Standard/Pro cannot be changed live: create a new cluster with --plan {plan} (cetic k8s create … --plan {plan}) then migrate the workloads.':
        'Starter ↔ Standard/Pro ne se change pas à chaud : créez un nouveau cluster avec --plan {plan} (cetic k8s create … --plan {plan}) puis migrez les charges.',
    'Free':
        'Gratuit',
    '{amount} {currency}/month':
        '{amount} {currency}/mois',
    '{name}: {plan}, {replicas} node(s), {disk}, {version}, {status}':
        '{name} : {plan}, {replicas} nœud(s), {disk}, {version}, {status}',
    'Kubeconfig endpoint: private (VNet, default) | public (Gateway) | sso (public endpoint, login through your identity provider with kubelogin, see cetic k8s oidc set) | sso-private (SSO on the private endpoint of the VNet: VPN or VNet, without a public IP).':
        "Endpoint du kubeconfig : private (VNet, défaut) | public (Gateway) | sso (endpoint public, connexion par votre fournisseur d'identité via kubelogin, cf. cetic k8s oidc set) | sso-private (SSO sur l'endpoint privé du VNet : VPN ou VNet, sans IP publique).",
    'K8s node pool plans':
        'Plans node pool K8s',
    'Filter by region':
        'Filtrer par région',
    'Filter by name (substring, case insensitive, on the key or the display name).':
        'Filtrer par nom (sous-chaîne, insensible à la casse, sur la clé ou le nom affiché).',
    'Filter by Kubernetes version (prefix, e.g. `1.34` or `v1.34.6`).':
        'Filtrer par version Kubernetes (préfixe, ex `1.34` ou `v1.34.6`).',
    'This network is isolated (no internet egress): the cluster is created normally, but no public IP can be attached to it (attaching requires a network with internet egress).':
        "Ce réseau est isolé (aucune sortie internet) : le cluster s'y crée normalement, mais aucune IP publique ne pourra lui être attachée (l'attache exige un réseau avec sortie internet).",
    'Subnet of the nodes. An isolated network (without internet egress) is accepted; no public IP can then be attached. See: cetic vpc vnet list <VPC>.':
        'Sous-réseau des nœuds. Un réseau isolé (sans sortie internet) est accepté ; aucune IP publique ne pourra alors être attachée. Voir : cetic vpc vnet list <VPC>.',
    'Kubernetes version of the CONTROL PLANE (e.g. 1.34.8). Omitted = the latest available in the region for the chosen OS.':
        "Version Kubernetes du CONTROL PLANE (ex: 1.34.8). Omis = la plus récente disponible dans la région pour l'OS choisi.",
    'Kubernetes version (workers) of the initial pool. Omitted = inherits the control plane one. Must be ≤ --version (the backend re-validates → 422).':
        'Version Kubernetes (workers) du pool initial. Omis = hérite du control plane. Doit être ≤ --version (le backend re-valide → 422).',
    'OS of the nodes of the initial pool, and default OS of new pools: flatcar (default) | ubuntu | rocky10. Can be changed later: cetic k8s update --os. With --template: the one of the template if it is the only OS of this key in the region, otherwise flatcar.':
        "OS des nœuds du pool initial, et OS par défaut des nouveaux pools : flatcar (défaut) | ubuntu | rocky10. Modifiable ensuite : cetic k8s update --os. Avec --template : celui du template s'il est le seul OS de cette clé dans la région, sinon flatcar.",
    'OS template key (e.g. kube-v1-34-8). Optional: when omitted, resolved automatically from --version + --os.':
        'Clé de template OS (ex: kube-v1-34-8). Optionnel : si omis, résolu automatiquement depuis --version + --os.',
    'Cluster plan: starter (default, free, without high availability) | standard | pro (high availability). Limits and prices: cetic k8s cluster-plans.':
        'Plan du cluster : starter (défaut, gratuit, sans haute disponibilité) | standard | pro (haute disponibilité). Limites et prix : cetic k8s cluster-plans.',
    'DEPRECATED, use --plan (dev = starter, prod = standard).':
        'DÉPRÉCIÉ, utilisez --plan (dev = starter, prod = standard).',
    'Enables the autoscaler':
        "Active l'autoscaler",
    'Delay before scale-down after a scale-up':
        'Délai avant scale-down post scale-up',
    'Time before an unneeded node is removed':
        'Temps avant suppression nœud inutile',
    'Disable the ingress controller':
        "Désactiver l'ingress controller",
    'UUID of a public IP reserved beforehand for the ingress':
        "UUID d'une IP publique pré-réservée pour l'ingress",
    'UUID of a public IP for the apiserver':
        "UUID d'une IP publique pour l'apiserver",
    'Target plan: starter | standard | pro (see cetic k8s cluster-plans).':
        'Plan visé : starter | standard | pro (cf. cetic k8s cluster-plans).',
    'Default OS of new pools: flatcar | ubuntu | rocky10. The existing pools keep their OS.':
        'OS par défaut des nouveaux pools : flatcar | ubuntu | rocky10. Les pools existants gardent leur OS.',
    'The existing pools keep their OS: no node changes.':
        'Les pools existants gardent leur OS : aucun nœud ne change.',
    'E.g. v1.32.0':
        'Ex: v1.32.0',
    'Pools left on their version, to upgrade one by one:':
        'Pools restés sur leur version, à mettre à niveau un par un :',
    '--jours: at least one day.':
        '--jours : au moins un jour.',
    '{days} at {start}, {hours} h ({tz})':
        '{days} à {start}, {hours} h ({tz})',
    'yes':
        'oui',
    'no':
        'non',
    'Patches applied automatically.':
        'Patchs appliqués automatiquement.',
    'Automatic minor upgrades (1.31 → 1.32).':
        'Montées de mineure (1.31 → 1.32) automatiques.',
    'Automatic major upgrades.':
        'Montées de majeure automatiques.',
    'Days of the window: 2,3,4 | 2-4 | mar,mer,jeu (1 = Monday).':
        'Jours de la fenêtre : 2,3,4 | 2-4 | mar,mer,jeu (1 = lundi).',
    'Start, HH:MM.':
        'Début, HH:MM.',
    'Duration of the window (4 to 24 h).':
        'Durée de la fenêtre (4 à 24 h).',
    'IANA time zone (Europe/Paris).':
        'Fuseau IANA (Europe/Paris).',
    'Period without updates YYYY-MM-DD:YYYY-MM-DD (repeatable, 31 days at most each, 12 at most). Replaces the existing list.':
        'Période sans mise à jour AAAA-MM-JJ:AAAA-MM-JJ (répétable, 31 jours au plus chacune, 12 au plus). Remplace la liste existante.',
    'Empty the list of freeze periods.':
        'Vide la liste des périodes de gel.',
    'Maintenance settings saved.':
        'Réglages de maintenance enregistrés.',
    '{n} PEM certificate(s), {size} characters':
        '{n} certificat(s) PEM, {size} caractères',
    'URL of the OIDC issuer (https, port 443, publicly reachable). Required if the SSO is not configured yet.':
        "URL de l'émetteur OIDC (https, port 443, joignable publiquement). Requise si le SSO n'est pas encore configuré.",
    'Identifier of the OIDC client. Required if the SSO is not configured yet.':
        "Identifiant du client OIDC. Requis si le SSO n'est pas encore configuré.",
    'Default: email.':
        'Défaut : email.',
    'Default: oidc:.':
        'Défaut : oidc:.',
    'Claim of the groups (default: groups; see --no-groups).':
        'Claim des groupes (défaut : groups ; cf. --no-groups).',
    'Read no groups claim.':
        'Ne lit aucun claim de groupes.',
    'Additional OIDC scope (repeatable, 10 at most). Replaces the list.':
        'Scope OIDC supplémentaire (répétable, 10 au plus). Remplace la liste.',
    'Empty the list of scopes.':
        'Vide la liste des scopes.',
    'CA (PEM) of the issuer if it is not signed by a public authority.':
        "CA (PEM) de l'émetteur s'il n'est pas signé par une autorité publique.",
    'Remove the configured CA.':
        'Retire la CA configurée.',
    'none':
        'aucun',
    'SSO configured.':
        'SSO configuré.',
    'SSO removed.':
        'SSO retiré.',
    'no private or custom DNS':
        'aucun DNS privé ni personnalisé',
    'Pending':
        'En attente',
    'Error':
        'Erreur',
    'VPC resolver':
        'Résolveur du VPC',
    'VPC zones':
        'Zones du VPC',
    'Applied on':
        'Appliqué le',
    'Checked on':
        'Vérifié le',
    'Custom DNS saved (active within 2 minutes at most).':
        'DNS personnalisé enregistré (actif en 2 minutes au plus).',
    'Custom DNS removed.':
        'DNS personnalisé retiré.',
    'UUID of a public IP of the tenant':
        "UUID d'une IP publique du tenant",
    'IP detached.':
        'IP détachée.',
    'Cluster being deleted.':
        'Cluster en cours de suppression.',
    'Kubernetes version (workers) of the pool (e.g. 1.34.8). Omitted = inherits the control plane one. Must be ≤ the control plane one (the backend re-validates).':
        'Version Kubernetes (workers) du pool (ex: 1.34.8). Omis = hérite du control plane. Doit être ≤ celle du control plane (le backend re-valide).',
    'Node label in key=value format (repeatable). E.g. --label env=prod --label zone=fr':
        'Label nœud au format key=value (répétable). Ex: --label env=prod --label zone=fr',
    'Node taint in key=value:effect or key:effect format (repeatable). effect ∈ NoSchedule|PreferNoSchedule|NoExecute':
        'Taint nœud au format key=value:effect ou key:effect (répétable). effect ∈ NoSchedule|PreferNoSchedule|NoExecute',
    'Pin/upgrade the Kubernetes version (workers) of the pool (e.g. 1.34.8). Must be ≤ the control plane one (the backend re-validates → 422). For a tracked upgrade: cetic k8s pool upgrade.':
        'Pin/upgrade la version Kubernetes (workers) du pool (ex: 1.34.8). Doit être ≤ celle du control plane (le backend re-valide → 422). Pour une mise à niveau suivie : cetic k8s pool upgrade.',
    'Node label in key=value format (repeatable). Replaces all the existing labels if at least one is passed.':
        "Label nœud au format key=value (répétable). Remplace l'ensemble des labels existants si au moins un est passé.",
    'Node taint in key=value:effect or key:effect format (repeatable). Replaces all the existing taints if at least one is passed. effect ∈ NoSchedule|PreferNoSchedule|NoExecute':
        "Taint nœud au format key=value:effect ou key:effect (répétable). Remplace l'ensemble des taints existants si au moins un est passé. effect ∈ NoSchedule|PreferNoSchedule|NoExecute",
    'Empty all the labels of the pool (incompatible with --label).':
        'Vide tous les labels du pool (incompatible avec --label).',
    'Empty all the taints of the pool (incompatible with --taint).':
        'Vide tous les taints du pool (incompatible avec --taint).',
    'Target version (e.g. v1.32.4): > version of the pool, ≤ control plane, same minor as the control plane.':
        'Version visée (ex: v1.32.4) : > version du pool, ≤ plan de contrôle, même mineure que le plan de contrôle.',
    'Pool deleted.':
        'Pool supprimé.',
    'Plan {plan}: at most {max} nodes, {requested} requested (sum, per pool, of max(replicas, max)). Lower --replicas / --max, or change the plan (cetic k8s cluster-plans, cetic k8s set-plan).':
        'Plan {plan} : {max} nœuds au plus, {requested} demandés (somme, par pool, de max(replicas, max)). Réduisez --replicas / --max, ou changez de plan (cetic k8s cluster-plans, cetic k8s set-plan).',
    'Node address block: {size}, {required} needed. This cluster cannot move up a plan live: recreate it with the target plan.':
        "Bloc d'adresses des nœuds : {size}, il en faut {required}. Ce cluster ne peut pas monter de plan à chaud : recréez-le avec le plan visé.",
    'list':
        'liste',
    '(inherited: {version})':
        '(héritée: {version})',
    'patch {version} available':
        'patch {version} disponible',
    '{size} GB':
        '{size} Go',
    'Private endpoint: reachable from the VPN or the VNet of the cluster.':
        'Endpoint privé : joignable depuis le VPN ou le VNet du cluster.',
    'K8s cluster plans':
        'Plans de cluster K8s',
    'Provisioning takes 5-15 min. Follow with: cetic k8s get <ID>':
        'Le provisioning prend 5-15 min. Suivre avec : cetic k8s get <ID>',
    'Default OS of new pools of cluster {cluster}: {current} → {new}.':
        'OS par défaut des nouveaux pools du cluster {cluster} : {current} → {new}.',
    'Apply?':
        'Appliquer ?',
    'Paused upgrade: {type} to {version} ({origin}).\nCancelled steps: {steps}; the completed steps stay in place.':
        'Mise à niveau en pause : {type} vers {version} ({origin}).\nÉtapes annulées : {steps} ; les étapes terminées restent en place.',
    'Cancel this upgrade?':
        'Annuler cette mise à niveau ?',
    'Upgrades':
        'Mises à niveau',
    ', planned on {date}':
        ', prévue le {date}',
    'SSO changes of cluster {cluster}:':
        'Modifications du SSO du cluster {cluster} :',
    'New SSO configuration of cluster {cluster}:':
        'Nouvelle configuration SSO du cluster {cluster} :',
    'Apply? The apiserver restarts.':
        "Appliquer ? L'apiserver redémarre.",
    '{n} VPC zone(s)':
        '{n} zone(s) du VPC',
    'Excluded zones':
        'Zones exclues',
    'Custom DNS of cluster {cluster}:\n  current: {current}\n  new    : {new}':
        'DNS personnalisé du cluster {cluster} :\n  actuel  : {current}\n  nouveau : {new}',
    "Invalid label '{label}', expected 'key=value'":
        "Label invalide '{label}', attendu 'key=value'",
    "Invalid label '{label}', empty key":
        "Label invalide '{label}', clé vide",
    "Invalid taint '{taint}', expected 'key=value:effect' (effect ∈ NoSchedule|PreferNoSchedule|NoExecute)":
        "Taint invalide '{taint}', attendu 'key=value:effect' (effect ∈ NoSchedule|PreferNoSchedule|NoExecute)",
    "Invalid taint effect '{effect}', must be NoSchedule|PreferNoSchedule|NoExecute":
        "Effet de taint invalide '{effect}', attendu NoSchedule|PreferNoSchedule|NoExecute",
    "Invalid taint '{taint}', empty key":
        "Taint invalide '{taint}', clé vide",
    'Spending cap reached: raise it before trying again ({url}).':
        'Plafond de dépenses atteint : relevez-le avant de réessayer ({url}).',
    "Invalid Kubernetes version: '{version}'. Expected format: X.Y.Z (e.g. 1.34.8).":
        "Version Kubernetes invalide : '{version}'. Format attendu : X.Y.Z (ex: 1.34.8).",
    '{n} pool(s)':
        '{n} pool(s)',
    '{done}/{total} steps':
        '{done}/{total} étapes',
    'K8s clusters ({n})':
        'Clusters K8s ({n})',
    'Name':
        'Nom',
    'Region':
        'Région',
    'Status':
        'Statut',
    'Update':
        'Mise à jour',
    'Cluster {name}':
        'Cluster {name}',
    'SSO kubeconfig: requires the kubelogin plugin (`kubectl krew install oidc-login`). Without a (Cluster)RoleBinding on your groups, the user has no rights.':
        "Kubeconfig SSO : nécessite le plugin kubelogin (`kubectl krew install oidc-login`). Sans (Cluster)RoleBinding sur vos groupes, l'utilisateur n'a aucun droit.",
    'K8s cluster plans ({n})':
        'Plans de cluster K8s ({n})',
    'Price':
        'Prix',
    'Max nodes':
        'Nœuds max',
    'Control plane replicas':
        'Réplicas plan de contrôle',
    'High avail.':
        'Haute dispo.',
    'Node IP block':
        "Bloc d'IP nœuds",
    'Recommended VNet':
        'VNet conseillé',
    'Kubernetes versions ({n})':
        'Versions Kubernetes ({n})',
    'Kubernetes templates ({n})':
        'Templates Kubernetes ({n})',
    'Key (version)':
        'Clé (version)',
    'Key (OS)':
        'Clé (OS)',
    'Built on':
        'Buildé le',
    'Remove the flag, or target a network with internet egress (cetic vpc vnet list <VPC>, column « Egress »).':
        'Retirez le drapeau, ou visez un réseau avec sortie internet (cetic vpc vnet list <VPC>, colonne « Sortie »).',
    '--tier is deprecated: use --plan {plan}.':
        '--tier est déprécié : utilisez --plan {plan}.',
    'Cluster created: [bold]{id}[/bold] (plan: {plan}, status: {status})':
        'Cluster créé : [bold]{id}[/bold] (plan : {plan}, status: {status})',
    'Cluster plan: [bold]{plan}[/bold] (status: {status})':
        'Plan du cluster : [bold]{plan}[/bold] (status : {status})',
    'No parameter to modify (--os).':
        'Aucun paramètre à modifier (--os).',
    'Pools pinned to {os} (they inherited it): {pools}. No node changes.':
        'Pools fixés sur {os} (ils en héritaient) : {pools}. Aucun nœud ne change.',
    'Default OS of new pools: [bold]{os}[/bold]':
        'OS par défaut des nouveaux pools : [bold]{os}[/bold]',
    'Control plane → {version} (status: {status})':
        'Plan de contrôle → {version} (status : {status})',
    'No {version} template is ready for the OS of at least one pool: the API will refuse the upgrade.':
        "Aucun template {version} n'est prêt pour l'OS d'au moins un pool : l'API refusera la mise à niveau.",
    'Patch {version} started (status: {status}).':
        'Patch {version} lancé (status : {status}).',
    'Upgrade cancelled (control plane version: {version}, status: {status}).':
        'Mise à niveau annulée (version du plan de contrôle : {version}, status : {status}).',
    'Upgrades of cluster {cluster} ({n})':
        'Mises à niveau du cluster {cluster} ({n})',
    'Origin':
        'Origine',
    'Steps':
        'Étapes',
    'End':
        'Fin',
    "Reversed freeze period: '{period}'.":
        "Période de gel inversée : '{period}'.",
    "Freeze period longer than 31 days: '{period}'.":
        "Période de gel de plus de 31 jours : '{period}'.",
    'Maintenance of cluster {cluster}':
        'Maintenance du cluster {cluster}',
    'No parameter to modify.':
        'Aucun paramètre à modifier.',
    'SSO not configured on this cluster (cetic k8s oidc set).':
        'SSO non configuré sur ce cluster (cetic k8s oidc set).',
    'SSO of cluster {cluster}':
        'SSO du cluster {cluster}',
    '--issuer-url must use https://.':
        '--issuer-url doit être en https://.',
    '{max} domains at most ({n} entered).':
        '{max} domaines au plus ({n} saisis).',
    '{n} custom domain(s)':
        '{n} domaine(s) personnalisé(s)',
    '{n} excluded':
        '{n} exclue(s)',
    'DNS of cluster {cluster}':
        'DNS du cluster {cluster}',
    'DOMAIN=IP[,IP]: domain resolved by 1 or 2 of your DNS servers (the second as a fallback), in a subnet of the VPC of the cluster, port 53. Repeatable, {max} at most.':
        'DOMAINE=IP[,IP] : domaine résolu par 1 ou 2 de vos serveurs DNS (le second en secours), dans un sous-réseau du VPC du cluster, port 53. Répétable, {max} au plus.',
    'Identical custom DNS: nothing to change.':
        'DNS personnalisé identique : rien à changer.',
    'IP attached. Apiserver: {address}':
        'IP attachée. Apiserver : {address}',
    'Pools of cluster {cluster} ({n})':
        'Pools du cluster {cluster} ({n})',
    'Disk':
        'Disque',
    'Pool created: [bold]{id}[/bold]':
        'Pool créé : [bold]{id}[/bold]',
    'Pool updated: {name} → replicas={replicas}':
        'Pool mis à jour : {name} → replicas={replicas}',
    'Pool {name} → {version} (status: {status})':
        'Pool {name} → {version} (status : {status})',
    'line {n}':
        'ligne {n}',
    'Error: {detail}':
        'Erreur : {detail}',
    '{n} cancelled':
        '{n} annulée(s)',
    'Move cluster {cluster} from plan {current} to plan {plan}? The price of the plan applies as soon as it changes.':
        "Passer le cluster {cluster} du plan {current} au plan {plan} ? Le prix du plan s'applique dès le changement.",
    'Upgrade the control plane of cluster {cluster} to {version} (the pools stay on their version)?':
        'Mettre à niveau le plan de contrôle du cluster {cluster} vers {version} (les pools restent sur leur version) ?',
    'Upgrade resumed (status: {status}).':
        'Mise à niveau reprise (status : {status}).',
    'No patch available for this cluster.':
        'Aucun patch disponible pour ce cluster.',
    'Apply patch {patch} to cluster {cluster}?':
        'Appliquer le patch {patch} au cluster {cluster} ?',
    'A step in progress always finishes; only a paused upgrade can be cancelled.':
        "Une étape en cours se termine toujours ; seule une mise à niveau en pause s'annule.",
    'No pending upgrade on this cluster.':
        'Aucune mise à niveau en attente sur ce cluster.',
    'History: cetic k8s upgrades {cluster}':
        'Historique : cetic k8s upgrades {cluster}',
    "Invalid freeze period: '{period}'. Format: YYYY-MM-DD:YYYY-MM-DD.":
        "Période de gel invalide : '{period}'. Format : AAAA-MM-JJ:AAAA-MM-JJ.",
    '12 freeze periods at most.':
        '12 périodes de gel au plus.',
    'Identical SSO configuration: nothing to change.':
        'Configuration SSO identique : rien à changer.',
    'Kubeconfig: cetic k8s kubeconfig {cluster} --mode sso (or --mode sso-private from the VPN or the VNet)':
        'Kubeconfig : cetic k8s kubeconfig {cluster} --mode sso (ou --mode sso-private depuis le VPN ou le VNet)',
    'Rights: kubectl create clusterrolebinding … --group={prefix}<group>':
        'Droits : kubectl create clusterrolebinding … --group={prefix}<groupe>',
    'Remove the SSO of cluster {cluster}?':
        'Retirer le SSO du cluster {cluster} ?',
    "'{value}': expected form DOMAIN=IP[,IP] (e.g. corp.example=10.0.1.10).":
        "'{value}' : forme attendue DOMAINE=IP[,IP] (ex. corp.example=10.0.1.10).",
    "'{domain}': invalid domain name.":
        "'{domain}' : nom de domaine invalide.",
    "'{domain}': domain reserved for the cluster (cluster.local, local, arpa).":
        "'{domain}' : domaine réservé au cluster (cluster.local, local, arpa).",
    "'{domain}': domain entered twice.":
        "'{domain}' : domaine saisi deux fois.",
    "'{domain}': give 1 or 2 DNS server addresses.":
        "'{domain}' : indiquez 1 ou 2 adresses de serveur DNS.",
    "'{domain}': the same address is entered twice.":
        "'{domain}' : la même adresse est saisie deux fois.",
    'Follow-up: cetic k8s dns get {cluster}':
        'Suivi : cetic k8s dns get {cluster}',
    'Remove all the custom DNS of cluster {cluster}?':
        'Retirer tout le DNS personnalisé du cluster {cluster} ?',
    'Detach the public IP of cluster {cluster}?':
        "Détacher l'IP publique du cluster {cluster} ?",
    'Delete cluster {cluster} (CASCADE)?':
        'Supprimer le cluster {cluster} (CASCADE) ?',
    'Upgrade pool {pool} to {version}? Its nodes are replaced one by one (drain).':
        'Mettre à niveau le pool {pool} vers {version} ? Ses nœuds sont remplacés un par un (drain).',
    'Delete pool {pool}?':
        'Supprimer le pool {pool} ?',
    '{option} {os}: {label} is retired from the platform. Allowed values: {values}.':
        '{option} {os} : {label} est retiré de la plateforme. Valeurs autorisées : {values}.',
    "Invalid {option}: '{value}'. Allowed values: {values}.":
        "{option} invalide : '{value}'. Valeurs autorisées : {values}.",
    '--ingress-ip / --apiserver-ip are refused here: the creation would reserve the IP while the cluster could never carry it.':
        "--ingress-ip / --apiserver-ip sont refusés ici : la création réserverait l'IP sans que le cluster puisse jamais la porter.",
    'The cluster is already on plan {plan}: nothing to change.':
        'Le cluster est déjà au plan {plan} : rien à changer.',
    'Moving from {current} to {plan} requires recreating the cluster.':
        'Passer de {current} à {plan} demande de recréer le cluster.',
    'Default OS of new pools already {os}: nothing to change.':
        'OS par défaut des nouveaux pools déjà {os} : rien à changer.',
    'Error: the platform did not apply the change (default OS still {os}). This change requires the API of cetic-cloud-platform#2155.':
        "Erreur : la plateforme n'a pas appliqué le changement (OS par défaut toujours {os}). Cette modification demande l'API de cetic-cloud-platform#2155.",
    'Paused upgrade: {upgrade}. Resume it now?':
        'Mise à niveau en pause : {upgrade}. La reprendre maintenant ?',
    'Follow with: cetic k8s upgrades {cluster}':
        'Suivre avec : cetic k8s upgrades {cluster}',
    'Unreadable available patch: {patch}.':
        'Patch disponible illisible : {patch}.',
    "Reversed day range: '{range}'.":
        "Plage de jours inversée : '{range}'.",
    '{a} and {b} are incompatible.':
        '{a} et {b} sont incompatibles.',
    "Invalid --heure-debut: '{value}' (HH:MM expected).":
        "--heure-debut invalide : '{value}' (HH:MM attendu).",
    '--ca-file: {path} contains no PEM certificate (-----BEGIN CERTIFICATE-----).':
        '--ca-file : {path} ne contient aucun certificat PEM (-----BEGIN CERTIFICATE-----).',
    '--ca-file: {size} characters, {max} at most.':
        '--ca-file : {size} caractères, {max} au plus.',
    'SSO not configured: {options} required.':
        'SSO non configuré : {options} requis.',
    "'{ip}': unicast IPv4 address expected.":
        "'{ip}' : adresse IPv4 unicast attendue.",
    '--plan {plan} and --tier {tier} (deprecated) disagree: pass --plan only.':
        '--plan {plan} et --tier {tier} (déprécié) en désaccord : ne passez que --plan.',
    'No {os} template in {version} available for region {region}. See: cetic k8s templates --region {region}.':
        'Aucun template {os} en {version} disponible pour la région {region}. Voir : cetic k8s templates --region {region}.',
    'Paused upgrade of another type: {upgrade}.':
        "Mise à niveau en pause d'un autre type : {upgrade}.",
    'It is not resumed by the patch update: cancel it first (cetic k8s upgrade-cancel {cluster}).':
        "Elle n'est pas reprise par la mise à jour de patch : annulez-la d'abord (cetic k8s upgrade-cancel {cluster}).",
    'Upgrade already in progress: {upgrade}.':
        'Mise à niveau déjà en cours : {upgrade}.',
    'Upgrade {status}, not paused: {upgrade}.':
        'Mise à niveau {status}, pas en pause : {upgrade}.',
    "Invalid day: '{day}'. Expected 1-7 (1 = Monday), lun…dim or lundi…dimanche.":
        "Jour invalide : '{day}'. Attendu 1-7 (1 = lundi), lun…dim ou lundi…dimanche.",
    'Unreadable --ca-file ({path}): {error}. Expected a text PEM file (a DER certificate must be converted: openssl x509 -inform der -in ca.der -out ca.pem).':
        '--ca-file illisible ({path}) : {error}. Attendu un fichier PEM texte (un certificat DER doit être converti : openssl x509 -inform der -in ca.der -out ca.pem).',
    'Template {template} does not exist in {os} in region {region} (available: {available}). Choose --os accordingly.':
        "Le template {template} n'existe pas en {os} dans la région {region} (disponible : {available}). Choisissez --os en conséquence.",
    'No {os} template available for region {region}. See: cetic k8s versions --region {region}.':
        'Aucun template {os} disponible pour la région {region}. Voir : cetic k8s versions --region {region}.',
    'Only a paused upgrade can be cancelled; current state: cetic k8s upgrades {cluster}.':
        "Seule une mise à niveau en pause s'annule ; état actuel : cetic k8s upgrades {cluster}.",
    ' and ':
        ' et ',
    'Unknown template in region {region}: {template}, its version cannot be read. Pass --version, or see: cetic k8s templates --region {region}.':
        'Template inconnu dans la région {region} : {template}, sa version ne peut pas être lue. Passez --version, ou voir : cetic k8s templates --region {region}.',
    'Template {template} does not state its version: pass --version.':
        "Le template {template} n'indique pas sa version : passez --version.",
}
