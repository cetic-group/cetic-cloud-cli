# Tour d'horizon des commandes

Exemples par domaine. `cetic <commande> --help` donne toutes les options.

```bash
# Authentication
cetic auth login --sso github     # SSO via le navigateur (github | google) — depuis v0.34.0
cetic auth login --api-key        # store an API key created in the console (read from stdin)
# Email + password: not available in the CLI (console anti-bot check).
# CCP_API_KEY, when set, takes precedence over the stored credential.
cetic auth whoami                 # show current identity

# Compute
cetic vm list
cetic vm create --name web-01 --region RNN --plan small
cetic container list
cetic container create --name api --plan small --template ubuntu-24.04

# Cloud-init + accès Bastion (depuis v0.29.0) — sur vm/container/vm-scale-set/ct-scale-set
cetic container create --name api --region RNN --vnet <VNET> \
    --cloud-init ./cloud-config.yaml      # fichier cloud-config appliqué au 1er boot
cetic vm create --name web --region RNN --vnet <VNET> \
    --bastion-access                      # autoriser l'accès SSH via le Bastion (opt-in)
cetic vm create --name tpl-prep --region RNN --vnet <VNET> \
    --template-source                     # instance de préparation de template (vm/container)

# Docker dans un conteneur (depuis v0.42.0) — container / ct-scale-set uniquement
cetic container create --name ci-runner --region RNN --vnet <VNET> \
    --docker                              # requis pour exécuter Docker (opt-in)

# Disque OS dimensionnable / extensible (depuis v0.41.0) — sur vm/container/vm-scale-set/ct-scale-set/k8s
cetic container create --name api --region RNN --vnet <VNET> \
    --disk-gb 40                           # défaut = disque du plan si omis
cetic container resize-disk <ID> --disk-gb 80    # agrandissement uniquement
cetic vm resize-disk <ID> --disk-gb 100
cetic k8s create --name prod --region RNN --disk-gb 60          # pool initial (défaut 20 Go, fixé à la création)
cetic k8s pool create <cluster-id> --name gpu --disk-gb 60
cetic db pg resize-disk <ID> --storage-gb 50     # idem mysql/redis/mongo
cetic registry create --name reg --region RNN --storage-gb 100
cetic registry resize-disk <ID> --storage-gb 200

# VM Windows (depuis v0.31.0) — template win-*, accès RDP, plan medium+
cetic vm create --name win-app --region RNN --vnet <VNET> \
    --plan medium --template win-2022 \
    --windows-license-consent             # CETIC Cloud ne fournit pas les licences Windows
                                          # mot de passe administrateur fort requis (≥ 12 car., ≥ 3 catégories)
cetic vm-scale-set create --name win-pool --region RNN --vnet <VNET> \
    --plan medium --template win-2022 --desired 2 --windows-license-consent

# Catalogue compute (depuis v0.22.0) — plans, templates système, templates custom
cetic container plans                 # plans nano..xlarge (vCPU/RAM/disque/€)
cetic container templates             # templates système (CT — Debian/Ubuntu/…)
cetic container custom-templates      # snapshots container réutilisables de l'org
cetic vm plans
cetic vm templates                    # templates système (VM)
cetic vm custom-templates             # snapshots VM réutilisables de l'org
cetic scale-set plans                 # idem pour les container scale sets
cetic scale-set templates
cetic vm-scale-set plans
cetic vm-scale-set templates
cetic lb plans                        # plans Load Balancer (lb-small/medium/large) — depuis v0.23.0
cetic appgw plans                     # plans Application Gateway (appgw-small/medium/large) — depuis v0.23.0

# Kubernetes
cetic k8s list
cetic k8s create --name prod --region RNN --pool-plan medium --pool-min 1 --pool-max 5
cetic k8s create --name prod --region RNN --os ubuntu   # OS des nœuds : flatcar (défaut)|ubuntu|rocky10
cetic k8s update <cluster-id> --os ubuntu   # OS par défaut des nouveaux pools (les pools existants gardent le leur)
cetic k8s create --name prod --region RNN --version v1.32.0 --pool-version v1.31.0  # --version=control plane, --pool-version=workers du pool initial (≤ CP, omis=hérite)
cetic k8s kubeconfig <cluster-id> > ~/.kube/config
cetic k8s plans                       # plans node pool (restriction CCKS appliquée)
cetic k8s versions                    # versions Kubernetes disponibles par région
cetic k8s templates                   # images OS des nœuds (triées par version k8s décroissante)
cetic k8s templates --name rocky --k8s-version 1.34   # filtres nom + version — depuis v0.34.0
cetic k8s pool list <cluster-id>      # colonne Version : version du pool (workers) ou (héritée: <CP>)
cetic k8s pool create <cluster-id> --name gpu --version v1.31.0   # --version=workers (≤ CP, omis=hérite)
cetic k8s pool update <cluster-id> <pool-id> --version v1.31.2    # pin/upgrade la version du pool

# Kubernetes — plans, mises à niveau, maintenance, SSO (cetic-cloud-platform#2143)
cetic k8s cluster-plans               # starter (gratuit) | standard | pro : nœuds max, etcd, HA, prix
cetic k8s create --name prod --region RNN --plan standard   # --tier dev|prod déprécié (dev=starter, prod=standard)
cetic k8s set-plan <cluster-id> --plan pro                  # standard ↔ pro à chaud ; starter ↔ payant = recréer
cetic k8s get <cluster-id>            # plan, nœuds max, volume etcd, patch disponible, mise à niveau en cours
cetic k8s upgrade-version <cluster-id> --version v1.32.0    # PLAN DE CONTRÔLE seul (les pools restent épinglés)
cetic k8s pool upgrade <cluster-id> <pool-id> --version v1.32.0   # puis chaque pool
cetic k8s upgrade-patch <cluster-id>  # patch disponible en un geste : plan de contrôle puis pools
cetic k8s upgrades <cluster-id>       # historique (manuelles et automatiques)
cetic k8s upgrade-cancel <cluster-id> # annule les étapes restantes d'une mise à niveau en pause
cetic k8s maintenance get <cluster-id>
cetic k8s maintenance set <cluster-id> --auto-mineure --jours sam,dim --heure-debut 03:00 \
    --gel 2026-12-20:2027-01-03       # fenêtre (options omises = inchangées), périodes de gel
cetic k8s oidc set <cluster-id> --issuer-url https://sso.example.com/realms/acme --client-id kube
cetic k8s kubeconfig <cluster-id> --mode sso > ~/.kube/config     # kubelogin (kubectl oidc-login)
cetic k8s kubeconfig <cluster-id> --mode sso-private > ~/.kube/config   # SSO par l'endpoint privé (VPN/VNet, sans IP publique)
cetic k8s oidc delete <cluster-id>

# Kubernetes — DNS personnalisé et DNS privé (cetic-cloud-platform#2181)
cetic k8s get <cluster-id>            # custom_dns, et private_dns : état, zones du VPC, motif d'attente
cetic k8s dns get <cluster-id>        # détail : domaines personnalisés, zones du VPC, zones exclues, résolveur
cetic k8s dns set <cluster-id> -d corp.example=10.0.1.10,10.0.1.11 -d lab.example=10.0.2.53
                                      # remplace TOUTE la liste : 5 domaines au plus, 1 ou 2 serveurs
                                      # (le second en secours) dans un sous-réseau du VPC, port 53
cetic k8s dns clear <cluster-id>      # vide le DNS personnalisé (les zones DNS privées du VPC restent)
```

> **DNS du cluster.** Les zones DNS privées du VPC sont ajoutées d'office au
> CoreDNS du cluster ; `cetic k8s dns set` y ajoute vos propres domaines, résolus
> par vos serveurs. Aucun redémarrage : CoreDNS recharge sa configuration, active
> en 2 minutes au plus. Un refus de l'API (serveur hors du VPC, zone déjà portée
> par le DNS privé du VPC…) est détaillé ligne par ligne.
>
> **Kubeconfig SSO.** `--mode sso` passe par l'endpoint public (IP publique
> attachée) ; `--mode sso-private` par l'endpoint privé du VNet, celui de
> `--mode private` (VPN ou VNet). Les deux imposent PKCE (`S256`).

> **Changements de comportement (cetic-cloud-platform#2143)**
> - `cetic k8s upgrade-version` (et l'ancien `cetic k8s upgrade`, désormais alias
>   déprécié) ne met plus à niveau que le **plan de contrôle** : les pools qui
>   héritaient de sa version restent sur l'ancienne. La commande liste chaque pool
>   concerné avec la commande exacte `cetic k8s pool upgrade <cluster> <pool> --version <X>` ;
>   pour un patch, `cetic k8s upgrade-patch` traite plan de contrôle et pools en une fois.
> - `cetic k8s create --tier` est déprécié au profit de `--plan` (toujours transmis
>   tel quel à l'API, avec le `plan` correspondant).
> - `cetic k8s list -o json` : `tier` est la valeur brute (`dev`/`prod`, plus de balisage
>   Rich) ; nouvelles clés `plan`, `patch_disponible`, `upgrade_en_cours`.
> - Les erreurs de l'API des commandes `cetic k8s` sont écrites sur stderr.

> **OS des nœuds (cetic-cloud-platform#2155)**
> - L'OS du cluster (`os_image`) est l'**OS par défaut des nouveaux pools** :
>   `cetic k8s update <cluster> --os <os>` le change sans recréer le cluster. Les
>   pools qui en héritaient sont d'abord fixés sur leur OS actuel : aucun nœud ne
>   change.
> - Rocky Linux 9 (`rocky9`) est retiré : `--os rocky9` est refusé. Un cluster ou
>   un pool qui le porterait encore reste affiché tel quel.

```bash
# Planificateur marche/arrêt (depuis v0.41.0) — éteindre nuits + week-ends
cetic schedule list                                        # état ON/OFF + coût estimé/mois
cetic schedule create weekend --vm web-01 --off "fri:20-mon:08"   # OFF vendredi 20h → lundi 08h
cetic schedule create nuits --vm-scale-set fleet \
    --off "mon:22-tue:07" --off "tue:22-wed:07" --timezone Europe/Paris
cetic schedule create pool-nuit --ccks-node-pool prod gpu --off "mon:20-tue:08"
cetic schedule disable weekend                             # suspendre temporairement
cetic schedule delete weekend                              # supprime + rallume la cible

# Accès privé via le Bastion (cible = IP privée / nom / id de ressource)
cetic ssh 10.0.1.42                          # shell SSH (cert éphémère, bastion auto-sélectionné par VPC)
cetic ssh 10.0.1.42 --login ubuntu --bastion bastion.par.cloud.cetic-group.com
cetic scp ./app.tar 10.0.1.42:/srv/          # upload — depuis v0.34.0
cetic scp 10.0.1.42:/var/log/app ./logs -r   # download récursif
# Le bastion est choisi automatiquement parmi ceux qui desservent le VPC de la
# cible ; précisez --bastion si plusieurs conviennent. (scp requiert un bastion
# dont l'image embarque le daemon ≥ celui qui résout CCP_TARGET.)

# Storage
cetic volume list
cetic bucket list
cetic bucket create --name backups --region RNN
cetic bucket update <bucket-uuid> --allowed-type 'image/*' --allowed-type application/pdf   # types permis dans les URL signées d'envoi
cetic bucket update <bucket-uuid> --max-upload-size 10MiB           # taille maximale de ces envois (KiB, MiB, GiB, TiB ou octets)
cetic bucket update <bucket-uuid> --any-type --any-size             # retire les limites
# Versionnage — on suspend, on ne désactive jamais (S3 ne revient pas à « jamais versionné »)
cetic bucket versioning show <bucket-uuid>                       # état, durée de conservation, synchronisation
cetic bucket versioning enable <bucket-uuid> --noncurrent-days 90   # active ou reprend (sans -d : durée en place, sinon 30 j)
cetic bucket versioning suspend <bucket-uuid>                    # plus de nouvelles versions ; la durée ne change pas
cetic bucket versioning retention <bucket-uuid> --days 365       # change la durée sans changer l'état (1 à 3650 j)
# Confirmation demandée (--yes pour l'éviter) quand des versions anciennes seraient effacées :
#   - durée raccourcie ;
#   - prise en charge d'un versionnage posé hors plateforme (souvent sans expiration) : il reçoit la durée demandée, 30 j sinon
# -o json / -o yaml : réponse de l'API telle quelle, rien d'autre sur stdout

# Networking
cetic vpc list                                              # colonne CIDR (— si non assigné)
cetic vpc create --name prod --region RNN --cidr 10.10.0.0/16   # --cidr optionnel (RFC1918, /16-/24), auto-alloué si omis
# IP de sortie dédiée (depuis v2.2.1) — sans l'option, sortie internet partagée (TCP 25 bloqué)
cetic vpc create --name prod --region RNN --dedicated-egress-ip   # IP publique propre au VPC, facturée, hors quota d'IP
cetic vpc update <vpc-uuid> --dedicated-egress-ip                 # activer sur un VPC existant (EVPN)
cetic vpc update <vpc-uuid> --no-dedicated-egress-ip [--yes]      # l'IP retourne au pool AUSSITÔT : elle est perdue
cetic vpc list                                                    # colonne « Sortie internet » : Partagée | Dédiée <IP> (statut)
cetic vpc-peering list
cetic vnet-peering create --name web-to-db --vnet-a <id> --vnet-b <id>   # relie 2 VNets de VPC différents
cetic vpc-peering create --name prod-to-staging --vpc-a <vpc-a-uuid> --vpc-b <vpc-b-uuid>
cetic vpc-peering get <peering-uuid>
cetic vpc-peering delete <peering-uuid>
cetic ip list
cetic ip allocate --region RNN --label passerelle-prod --description "IP fixe de prod"
cetic ip allocate --region RNN --quantity 3 --label ip-fixe-api   # 3 IPs d'un coup
cetic ip types --region RNN                                    # types d'IP proposés (edge, firewall, nat)
cetic ip allocate --region RNN --type edge                     # choisir le type (sinon : 1er type proposé avec des IPs libres)
# `firewall` : cloud privé CCP uniquement — adresse du réseau privé du firewall, pour toutes les ressources
cetic ip update <ip-uuid> --label nouveau-nom

# Load Balancers L4 avec certificat Let's Encrypt (depuis v0.19.0)
cetic lb create --name web-lb --region RNN --vnet <vnet-uuid> \
  --listener-protocol https --listener-port 443 \
  --domain www.example.com --acme-challenge http01 \
  --backend container:<ct-uuid>:8080
cetic lb acme-providers                                      # catalogue DNS-01
cetic lb backend add <lb-uuid> <listener-uuid> --container <ct-uuid> --port 8080
cetic lb backend add <lb-uuid> <listener-uuid> --vm-scale-set <vmss-uuid> --port 8080  # cible dynamique
cetic lb listener add <lb-uuid> --protocol https --port 443 --domain www.example.com \
  --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem   # votre certificat
cetic lb listener rotate-cert <lb-uuid> <listener-uuid> --cert-file fullchain.pem --key-file privkey.pem
cetic lb update <lb-uuid> --error-page-file maintenance.html  # page d'indisponibilité (--reset-error-page)
cetic lb health <lb-uuid>                                    # instances en service par scale set

# Application Gateways (L7 HTTP/HTTPS routing, depuis v0.11.0)
cetic appgw create --name web-edge --region RNN --plan small --vnet <VNET_UUID>
cetic appgw listener add web-edge --hostname api.example.com --acme-challenge http01
cetic appgw tg create web-edge --name api-pool
cetic appgw tg member add web-edge --tg-id <tg-uuid> --container <ct-uuid> --port 8080
cetic appgw route create web-edge --listener-id <lst-uuid> --target-group-id <tg-uuid> \
  --path /api --rate-limit 100 --waf-preset strict
cetic appgw health web-edge                                  # UP/DOWN par backend

# Réseaux — mode de sortie (depuis v1.6.0)
cetic vpc vnet list <VPC>             # colonne « Sortie » : Sortie internet | Réseau isolé
cetic k8s create --name prod --region RNN --vpc <VPC> --vnet <VNET_ISOLE>
                                      # un réseau isolé est accepté (rappel affiché) ;
                                      # --ingress-ip / --apiserver-ip y sont refusés :
                                      # l'API réserverait l'IP sans pouvoir l'attacher

# DNS privé (depuis v1.6.0)
cetic dns zone create corp.internal --vpc prod
cetic dns record set corp.internal www A 10.0.0.10      # REMPLACE le couple (nom, type)
cetic dns zone get corp.internal                        # résolveur : une adresse par sous-réseau

# Messagerie hébergée (depuis v1.6.0)
cetic email domain create exemple.com
cetic email domain show exemple.com                     # enregistrements DNS + état
cetic email account create contact@exemple.com          # mot de passe demandé, jamais en argument
cetic email alias create info@exemple.com --to contact@exemple.com

# Databases
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --plan small   # sans --engine-version : version par défaut du catalogue
cetic db pg versions                                     # versions proposées et version par défaut
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --engine-version 17
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --replicas 3 \
    --database app --pgbouncer --tag prod                # HA (3 réplicas), base initiale, PgBouncer (HA seule, non modifiable)
cetic db redis create --name cache --region RNN --vpc <VPC> --vnet <VNET> --replicas 1  # --tier dev|prod reste accepté (dev = 1, prod = 3)
cetic db pg credentials <id>

# Extensions PostgreSQL — à activer d'abord sur l'instance par le support
cetic db pg extensions                                   # catalogue de la version par défaut (--version 17 pour une autre)
cetic db pg extensions-set <id> --allow postgis --allow postgis_topology --wait
cetic db pg extensions-set <id> --allow pg_cron --preload pg_cron \
    --cron-database jobs --yes                           # préchargement : redémarre l'instance
cetic db pg extensions-set <id> --clear-allowed          # refusé tant qu'une extension est installée
cetic db pg extensions-set <id> --clear-cron-database    # base de pg_cron par défaut
CCP_OUTPUT=json cetic db pg extensions-set <id> --allow vector --wait   # sortie scriptable
# puis, propriétaire de la base : CREATE EXTENSION postgis;
# pgcrypto, pg_trgm… se créent directement, sans autorisation

# IAM Roles v1 (AWS-style, depuis v0.8.0)
cetic iam roles list                                     # custom + built-ins
cetic iam built-ins list                                 # 10 rôles built-in CETIC
cetic iam roles create --name CIDeployer --policy-file ./ci-deployer.policy.json
cetic iam roles attach CIDeployer --principal-type service_account --principal-id ci-pipeline
cetic iam who-am-i --effective-permissions
cetic iam simulate --action registry:Pull --resource "arn:ccp:registry:rnn:UUID:registry/myreg"

# Service accounts (token ccp_sa_, distinct des API keys)
cetic service-account create --name ci-pipeline --expires-in-days 365 --save-keyring
cetic service-account rotate ci-pipeline --save-keyring   # nouveau token, ancien invalidé
cetic service-account revoke ci-pipeline --yes

# Container registry (CCR)
cetic registry create -n myreg --region RNN              # default: --no-public --private
cetic registry create -n public-reg --region RNN --public --no-private
cetic registry update myreg --public                     # toggle Internet exposure on
cetic registry update myreg --tags env=prod,team=core    # edit tags
cetic registry login myreg                               # docker login via subprocess + trousseau
cetic registry user add myreg --username ci
cetic registry acl set myreg --user ci --repo "myapp/*" --actions pull,push
cetic registry repos myreg --all
cetic registry tags myreg myapp/api
cetic registry tag delete myreg myapp/api v1.0.0 --yes
cetic registry gc myreg --wait                           # exit 1 if refused or failed
cetic registry gc-status myreg                           # last cleanup outcome
cetic registry cleanup list myreg                        # scheduled image cleanup (see section above)

# Templates (custom)
cetic template list
cetic template get <id>

# Help
cetic --help
cetic <command> --help
```

[← Retour au README](../README.md)
