# CETIC Cloud CLI

Official command-line interface for [CETIC Cloud Platform](https://docs.cloud.cetic-group.com).

[![Release](https://img.shields.io/github/v/release/cetic-group/cetic-cloud-cli)](https://github.com/cetic-group/cetic-cloud-cli/releases)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue)](LICENSE)

```bash
cetic auth login --sso github
cetic vm create --name web-01 --region RNN --plan small
cetic k8s kubeconfig <cluster-id> > ~/.kube/config
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --plan small
```

## Installation

### Pre-built binary (recommended)

Download for your platform from the [Releases](https://github.com/cetic-group/cetic-cloud-cli/releases) page.

```bash
# Linux x86_64
curl -L https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-linux-amd64 -o cetic
chmod +x cetic && sudo mv cetic /usr/local/bin/

# Linux ARM64
curl -L https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-linux-arm64 -o cetic
chmod +x cetic && sudo mv cetic /usr/local/bin/

# macOS Apple Silicon
curl -L https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-darwin-arm64 -o cetic
chmod +x cetic && sudo mv cetic /usr/local/bin/

# Windows x86_64 (PowerShell)
Invoke-WebRequest -Uri https://github.com/cetic-group/cetic-cloud-cli/releases/latest/download/cetic-windows-amd64.exe -OutFile cetic.exe
```

> **macOS Gatekeeper** : `xattr -d com.apple.quarantine cetic` si bloqué.
>
> **macOS Intel** : aucun binaire n'est publié pour `darwin-amd64` — la matrice de
> build couvre `linux-amd64`, `linux-arm64`, `darwin-arm64` et `windows-amd64`.
> Sur un Mac Intel, installer depuis les sources (section suivante).

### From source (Python 3.12+)

```bash
pip install git+https://github.com/cetic-group/cetic-cloud-cli.git
```

## Configuration

The CLI reads configuration from environment variables (priority over the config file `~/.ccp/config`) :

| Variable | Description | Default |
|---|---|---|
| `CCP_API_KEY` | API key (Bearer token) | — *(optional, overrides the stored credential)* |
| `CCP_API_URL` | API base URL | `https://api.cloud.cetic-group.com` |
| `CCP_REGION` | Region (stored, not yet applied by commands: pass `--region`) | `RNN` |
| `CCP_OUTPUT` | Output format | `table` *(table / json / yaml)* |
| `CCP_LANG` | Language (no effect: the CLI is in French) | `fr` |

> Upgrading from a previous version? Your old config (`~/.config/cetic/config.toml`) is migrated automatically to `~/.ccp/config` on first run.

Generate an API key in the CETIC Cloud console under **Settings → API Keys**, then `cetic auth login --api-key` to store it, or use `cetic auth login --sso github|google` for browser authentication. Email and password login is not available in the CLI: it requires the console login page's anti-bot check.

> **Trousseau système** : les mots de passe admin des registries de conteneurs (`cetic registry`) sont stockés dans le trousseau système via la lib `keyring` (Keychain macOS, libsecret/GNOME Keyring Linux, Credential Manager Windows). Le CLI propose la sauvegarde à la création — vous pouvez aussi répondre `n` et fournir le mot de passe au login interactif.

### Keyring SA token (depuis v0.8.0)

Les **tokens de service account** (`ccp_sa_*`) sont également stockables dans le
trousseau système. À la création / rotation, le CLI affiche le token UNE SEULE
FOIS et propose la sauvegarde :

```bash
cetic service-account create --name ci-pipeline --expires-in-days 365 \
  --save-keyring                                  # stocke sans prompt
# ou sans le flag : prompt interactif Y/n
cetic service-account create --name ci-pipeline --expires-in-days 365
```

À la rotation, le token est remplacé dans le trousseau :

```bash
cetic service-account rotate ci-pipeline --save-keyring
```

À la révocation, l'entrée du trousseau est supprimée automatiquement
(`cetic service-account revoke <id>`). Les service names utilisés :

| Service trousseau | Famille |
|---|---|
| `cetic-registry` | Mots de passe admin de registry |
| `cetic-service-account` | Tokens `ccp_sa_*` |

## Application Gateways (depuis v0.11.0)

Service L7 distinct du Load Balancer L4 (`cetic lb`). L'AppGW route le trafic
HTTP/HTTPS par hostname et path, gère les certificats Let's Encrypt
automatiquement (SNI multi-domaine), et applique des politiques L7 (rate
limit, IP allow/deny, WAF, CORS, basic auth) — tout en un seul produit.

1. **Créer une gateway** (provisionne en ~3-5 min) :

   ```bash
   cetic appgw create --name web-edge --region RNN --plan small \
     --vnet <VNET_UUID>
   ```

2. **Ajouter un listener** (hostname + cert ACME automatique) :

   ```bash
   # Domaine pointant déjà vers la gateway (challenge HTTP-01)
   cetic appgw listener add web-edge \
     --hostname web-edge-abc.app.cloud.cetic-group.com --acme-challenge http01

   # Domaine custom validé par DNS (challenge DNS-01 + credentials provider)
   cetic appgw listener add web-edge --hostname api.example.com \
     --acme-challenge dns01 --acme-dns-provider cloudflare \
     --acme-dns-credential api_token=xxx

   # Votre propre certificat (vérifié à l'envoi : clé, validité, nom couvert).
   # Il ne se renouvelle pas tout seul : remplacez-le avec `rotate-cert`.
   cetic appgw listener add web-edge --hostname api.example.com \
     --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem
   cetic appgw listener rotate-cert web-edge --listener-id <listener-uuid> \
     --cert-file fullchain.pem --key-file privkey.pem
   ```

3. **Créer un target group + ajouter des backends** (containers, VMs, ou IPs) :

   ```bash
   cetic appgw tg create web-edge --name api-pool --algorithm leastconn
   cetic appgw tg member add web-edge --tg-id <tg-uuid> \
     --container <container-uuid> --port 8080
   cetic appgw tg member add web-edge --tg-id <tg-uuid> \
     --vm <vm-uuid> --port 3000 --weight 200
   # Scale set : UNE cible dynamique, ses nouvelles instances reçoivent le trafic
   cetic appgw tg member add web-edge --tg-id <tg-uuid> \
     --vm-scale-set <vmss-uuid> --port 8080
   cetic appgw tg member list web-edge --tg-id <tg-uuid>
   ```

   **Servir un bucket public sous votre domaine** (sans serveur, lecture seule
   GET/HEAD, sans liste du contenu) : un target group de type `bucket`, une route
   vers lui, un listener pour votre domaine, puis un enregistrement DNS chez
   votre hébergeur.

   ```bash
   cetic appgw tg create web-edge --name site --type bucket \
     --bucket mon-bucket --prefix site/v1        # --prefix est facultatif
   cetic appgw listener add web-edge --hostname www.example.com --acme-challenge http01
   cetic appgw route create web-edge --listener-id <listener-uuid> --target-group-id <tg-uuid>
   cetic appgw listener dns-check web-edge <listener-uuid>   # enregistrement à créer + état
   cetic appgw tg update web-edge --tg-id <tg-uuid> --prefix site/v2
   cetic appgw tg update web-edge --tg-id <tg-uuid> --bucket autre-bucket
   cetic appgw tg list web-edge        # Type, Bucket, Dossier, État de l'origine
   ```

   Le bucket doit être public (`cetic bucket update <bucket> --public`), de la
   même organisation et de la même région que la passerelle. Le type d'un
   target group est définitif ; le bucket (`--bucket`) et le dossier
   (`--prefix`) se modifient en place, ensemble ou séparément. `cetic appgw target-group` est un alias de `cetic appgw tg`.

   Le cache se règle sur la **route**. Équivalents des préréglages de la console :
   contenu stable (images, fichiers) = `--cache-mode force --cache-ttl 3600
   --cache-max-ttl 3600` ; contenu qui change souvent = `--cache-mode force
   --cache-ttl 60 --cache-max-ttl 300` ; sans cache = `--cache-mode off`.

4. **Créer une route** (host implicite via listener + path + policies) :

   ```bash
   # Route simple : tout vers un target group
   cetic appgw route create web-edge \
     --listener-id <listener-uuid> --target-group-id <tg-uuid>

   # Route path-based avec rate limit + WAF
   cetic appgw route create web-edge \
     --listener-id <listener-uuid> --target-group-id <api-tg-uuid> \
     --path /api --priority 50 --rate-limit 100 --waf-preset strict

   # Route avec IP allowlist (admin endpoint)
   cetic appgw route create web-edge \
     --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \
     --path /admin --allow-cidr 10.0.0.0/8 --allow-cidr 192.168.1.0/24
   ```

5. **Vérifier la santé des backends** (couleurs : vert UP, rouge DOWN) :

   ```bash
   cetic appgw health web-edge
   ```

6. **Page d'indisponibilité** (servie quand aucun backend ne répond, 7 Kio max) :

   ```bash
   cetic appgw update web-edge --error-page-file maintenance.html
   cetic appgw update web-edge --reset-error-page     # page par défaut
   ```

Plans disponibles : `small` (50 routes, 100 req/s), `medium` (200 routes, 1000
req/s), `large` (1000 routes, 10000 req/s + GeoIP).

> AppGW vs LB : utilisez `cetic appgw` pour HTTP/HTTPS avec routage host/path
> et politiques L7 ; gardez `cetic lb` pour TCP/UDP brut (Postgres, gRPC, jeux).

## Planificateur marche/arrêt (depuis v0.41.0)

`cetic schedule` programme l'arrêt et le redémarrage automatiques d'une ressource
selon des fenêtres hebdomadaires (éteindre la nuit, les week-ends…). La ressource
est **arrêtée**, jamais détruite : le stockage est conservé, elle redémarre à
l'identique en dehors des fenêtres. Facturation à part, forfaitaire par instance.

Cibles (une seule par planning, flags exclusifs) — acceptent un ID **ou** un nom :

| Flag | Ressource ciblée |
|---|---|
| `--vm ID\|NOM` | une machine virtuelle |
| `--container ID\|NOM` | un container |
| `--scale-set ID\|NOM` | un container scale set (tous ses membres) |
| `--vm-scale-set ID\|NOM` | un VM scale set (tous ses membres) |
| `--ccks-node-pool CLUSTER POOL` | un pool de nœuds Kubernetes managé |
| `--db-instance UUID` | une instance de base de données managée |

**Fenêtres OFF** — option `--off` répétable, syntaxe `JOUR:HEURE-JOUR:HEURE` :

- `JOUR` : `mon` `tue` `wed` `thu` `fri` `sat` `sun` (ou `0`=lundi … `6`=dimanche).
- `HEURE` : entier `0..24`, aligné à l'heure pleine (pas de minutes).
- L'intervalle `[début → fin)` peut enjamber le dimanche→lundi (*wrap-around*).
  La ressource est **éteinte** pendant la fenêtre, **allumée** en dehors.
- Plusieurs `--off` = plusieurs fenêtres (ex. une par nuit de semaine + le week-end).

Un arrêt de moins d'une heure ou plus de 2 cycles marche/arrêt par jour est refusé
par l'API (aucun gain : l'économie est facturée à l'heure) — le message d'erreur
métier est affiché tel quel.

```bash
# Éteindre une VM tout le week-end (vendredi 20h → lundi 08h)
cetic schedule create weekend --vm web-01 --off "fri:20-mon:08"

# Éteindre un VM scale set chaque nuit de semaine, fuseau explicite
cetic schedule create nuits --vm-scale-set fleet \
    --off "mon:22-tue:07" --off "tue:22-wed:07" --off "wed:22-thu:07" \
    --off "thu:22-fri:07" --timezone Europe/Paris

# Éteindre un pool de nœuds Kubernetes la nuit
cetic schedule create pool-nuit --ccks-node-pool prod gpu --off "mon:20-tue:08"

cetic schedule list                    # état ON/OFF + coût estimé mensuel par planning
cetic schedule get weekend             # détail (fenêtres, état, dernière transition)
cetic schedule update weekend --off "fri:19-mon:09"   # remplace TOUTES les fenêtres
cetic schedule disable weekend         # suspendre sans supprimer
cetic schedule enable weekend          # réactiver
cetic schedule delete weekend          # supprime le planning et rallume la cible
```

### Période de validité (depuis v2.1.0)

Un planning peut être borné dans le temps. Les dates sont **incluses** et lues
dans le fuseau du planning. Avant la date de début comme après la date de fin,
la ressource reste allumée ; à la fin, elle est rallumée et le planning passe à
l'état terminé.

```bash
# Tous les lundis de 8h à 20h pendant 4 mois (fin incluse le 19/02/2027)
cetic schedule create lundis --vm web-01 --off "mon:08-mon:20" \
    --starts-on 2026-10-20 --for 4m

cetic schedule update lundis --ends-on 2027-03-31   # repousse la fin
cetic schedule update lundis --no-end               # retire la fin
cetic schedule update lundis --no-start --for 4m    # nouvelle durée à partir d'aujourd'hui
cetic schedule enable lundis                        # relance un planning terminé
```

`--for` accepte une durée en semaines (`6w`) ou en mois (`4m`), comptée à partir
de `--starts-on`, à défaut de la date de début déjà enregistrée, sinon d'aujourd'hui
dans le fuseau du planning. Si la plateforme ne prend pas encore en
charge la période, la commande échoue sans créer de planning illimité.

## Nettoyage planifié des images d'une registry

`cetic registry cleanup` gère jusqu'à **4 planifications** de nettoyage par
registry de conteneurs. Une planification désigne des images par **motifs de
dépôt** (`--repo`, répétable) et **motifs de tag** (`--tag`, répétable), jokers
`*` et `?`, et un **critère** :

| `--critere` | `--valeur` |
|---|---|
| `all` (tout ce qui correspond) | absente |
| `older_than_days` | jours (1 à 3650) |
| `keep_last_n` (garder les N plus récents, par dépôt et par motif de tag) | nombre (1 à 1000) |

`--cron` (5 champs, **UTC**) est facultatif : sans cron, la planification ne
s'exécute qu'à la demande. Rien n'est supprimé sur-le-champ : les images
visées vont dans la **corbeille** et ne sont supprimées qu'après le délai de
grâce de la registry, restaurables d'ici là.

```bash
cetic registry cleanup create myreg -n preversions \
    --repo "app/*" --tag "*-rc-*" --tag "*-dev" \
    --critere keep_last_n --valeur 5                 # à la demande seulement
cetic registry cleanup simulate myreg preversions    # compte les images visées, ne condamne rien
cetic registry cleanup runs myreg --schedule preversions   # résultat (tags visés, octets libérables)
cetic registry cleanup run myreg preversions         # exécute maintenant (exige une simulation à jour)
cetic registry cleanup update myreg preversions --cron "0 3 * * *"   # puis chaque nuit à 03:00 UTC
cetic registry cleanup update myreg preversions --no-cron            # retour au manuel
cetic registry cleanup list myreg
cetic registry cleanup trash myreg --en-attente      # corbeille restaurable
cetic registry cleanup restore myreg <DELETION_ID>
cetic registry cleanup lift-exclusion myreg <DELETION_ID>   # l'image redevient condamnable
cetic registry cleanup delete myreg preversions      # historique et corbeille conservés
```

- La validation (motifs, cron, motifs couvrant toute la registry, limite de 4
  planifications, `--critere` changé sans `--valeur`) est faite par l'API ;
  son message d'erreur est affiché tel quel, précédé du code HTTP.
- ⚠️ Une exécution **planifiée** (cron) condamne sans simulation préalable :
  simulez avant de donner un cron. Seul `run` exige une simulation réussie
  sur les règles actuelles de la planification.
- `runs` et `trash` lisent les passages et la corbeille communs avec la
  rétention : `--origine nettoyage` (défaut de ces commandes, toujours
  envoyé), `retention` ou `tout`. `--schedule` restreint `runs` à une
  planification. Pagination `--limit` / `--offset`.
- `update --repo` / `--tag` **remplacent** la liste de motifs.
- Sortie brute de l'API avec `CCP_OUTPUT=json` (ou `yaml`).

## IP de sortie dédiée d'un VPC (depuis v2.2.1)

Par défaut, un VPC sort sur internet par la **sortie partagée** de la
plateforme : l'adresse vue par les tiers est commune à plusieurs clients et le
**TCP 25 (SMTP) est bloqué**. L'option `--dedicated-egress-ip` attribue au VPC
une **IP publique propre**, à communiquer aux partenaires qui filtrent par
adresse. Elle est **facturée** et **hors quota** d'IP publiques, et conservée
tant que l'option reste active.

```bash
cetic vpc create --name prod --region RNN --dedicated-egress-ip
cetic vpc update prod-uuid --dedicated-egress-ip       # sur un VPC existant
cetic vpc get prod-uuid                                # egress_ip, egress_ip_status
cetic vpc update prod-uuid --no-dedicated-egress-ip    # confirmation demandée (--yes pour passer outre)
```

⚠️ **La désactivation rend l'IP au pool aussitôt, sans délai de grâce** : elle
est perdue et ne peut pas être récupérée ; une réactivation attribue une autre
adresse.

- **409** : aucune IP libre dans la région (ou VPC pas encore exploitable) —
  rien n'est modifié, réessayer plus tard ;
- **422** : l'option n'est pas proposée sur cette installation, ou le VPC
  n'est pas EVPN (créer un nouveau VPC pour en bénéficier).
- Statuts de l'IP : `allocated` (réservée, pas encore en service — aucun VNet
  avec sortie internet), `attaching`, `attached` (en service), `detaching`
  (retour au pool en cours), `error`.
- `CCP_OUTPUT=json` rend les champs bruts de l'API (`dedicated_egress_ip`,
  `egress_ip`, `egress_ip_status`).
- Une plateforme qui ne connaît pas encore l'option la laisse sans effet : la
  commande échoue alors au lieu d'annoncer une IP dédiée qui n'existe pas.

## DNS privé (depuis v1.6.0)

`cetic dns` déclare des zones DNS servies **uniquement dans votre réseau privé**
(VPC) : aucun serveur public, aucune délégation depuis Internet. Les machines
créées dans ce réseau reçoivent automatiquement le résolveur comme serveur de noms.

Trois points qui ne se devinent pas :

1. **`record set` REMPLACE, il n'ajoute pas.** L'unité d'édition est le *rrset* :
   le couple (nom, type) et **toutes** ses valeurs. `cetic dns record set
   corp.internal www A 10.0.0.11` sur un nom qui portait déjà `10.0.0.10`
   **supprime** `10.0.0.10`. Pour ajouter une valeur, listez d'abord et renvoyez
   la liste complète. C'est pour cela que la commande s'appelle `set`.
2. **La portée est le VPC, pas le sous-réseau** (`--vpc`) : le résolveur a une
   patte dans chaque sous-réseau du VPC et y répond les mêmes zones. `cetic dns
   zone get` affiche **une adresse par sous-réseau** — depuis une machine, utilisez
   celle de SON sous-réseau, les autres ne lui répondent pas.
3. **`--tier` est une propriété du RÉSEAU** : toutes les zones d'un même VPC
   partagent leur résolveur, donc son niveau (`dev` = un serveur, `prod` = paire
   redondante). Un niveau différent de celui en place est refusé (409) avec le
   niveau effectif dans le message.

Un nom à suffixe interne (`corp.internal`, `home.arpa`, `lan`) part directement en
provisionnement. Un **domaine public** (`exemple.com`) naît en attente de preuve :
publiez le TXT rendu par la commande dans son DNS public, puis `zone verify`.

⚠️ Les machines reçoivent le résolveur **à leur création** : activer le DNS privé
sur un réseau déjà peuplé ne rend pas la zone visible depuis les machines existantes.

```bash
cetic dns zone create corp.internal --vpc prod            # --tier dev|prod, --ttl, --dnssec
cetic dns zone list
cetic dns zone get corp.internal                          # état + résolveur par sous-réseau
cetic dns zone verify exemple.com                         # domaines publics uniquement
cetic dns zone delete corp.internal --yes                 # refusé si elle porte des enregistrements

cetic dns record list corp.internal
cetic dns record set corp.internal www A 10.0.0.10 10.0.0.11   # les DEUX valeurs du couple
cetic dns record set corp.internal @ MX "10 mail.exemple.com."
cetic dns record delete corp.internal www A --yes
```

Types acceptés : `A` `AAAA` `CNAME` `MX` `TXT` `SRV` `CAA` `NS`. Le `NS` de l'apex
est posé par la plateforme et rendu en lecture seule ; une délégation sur un
sous-nom est refusée (une zone privée ne délègue rien). Le nom accepte le relatif
(`www`), l'absolu et `@` pour l'apex.

## Messagerie hébergée (depuis v1.6.0)

`cetic email` gère les domaines de messagerie, les boîtes aux lettres, les alias
et les jetons d'application.

- **Le mot de passe ne passe jamais en argument** : saisie interactive masquée, ou
  lecture sur l'entrée standard (`printf '%s' "$MDP" | cetic email account create …`).
  Un mot de passe en argument finit dans l'historique du shell et dans la liste des
  processus. Le plancher de 12 caractères est vérifié **avant** l'appel — sinon un
  mot de passe trop court se saisit deux fois (confirmation) pour un 422.
- **Un domaine naît en attente** : le nom est réservé, rien n'est routé tant que le
  TXT de possession n'est pas publié et constaté.
- **`--to` et `--forward` REMPLACENT** la liste existante : n'en passer qu'une
  retire les autres.
- Le **quota par défaut vient de l'API** (1 Go aujourd'hui) : `--quota-gb` omis, le
  CLI n'envoie rien.
- Les réglages antispam ne sont pas exposés (forcés côté plateforme), et « Envoyer
  en tant que » se lit sur la fiche mais ne s'active pas depuis le CLI : c'est une
  élévation de privilège dans le domaine, elle se délègue par l'IAM.
- **`CCP_OUTPUT=json` rend la charge de l'API telle quelle** sur les listes : `jq
  '.[].destinations[]'` reçoit le tableau, et une jauge reçoit `quota_bytes`, pas
  « 5.0 Go ». Les libellés lisibles n'existent qu'en table.
- **`domain show` rend le MX en trois champs** — valeur complète, serveur, priorité —
  parce que les interfaces DNS en demandent deux : coller `10 mail.exemple.com.` dans
  le champ « serveur » invalide l'enregistrement et plus aucun courrier n'arrive.

```bash
cetic email domain create exemple.com
cetic email domain show exemple.com          # enregistrements DNS à poser + leur état
cetic email domain verify exemple.com        # constate le TXT de possession
cetic email domain recheck exemple.com       # re-constate l'état des enregistrements
cetic email domain delete exemple.com --yes  # refusé s'il porte adresses ou alias

cetic email account create contact@exemple.com --quota-gb 5   # mot de passe demandé
cetic email account list --domain exemple.com
cetic email account show contact@exemple.com                  # + « Configuration client »
cetic email account update contact@exemple.com \
    --forward archive@ailleurs.com --no-forward-keep          # REMPLACE les destinations
cetic email account password contact@exemple.com              # saisie masquée
cetic email account delete contact@exemple.com --yes          # pas de corbeille

cetic email account token create contact@exemple.com \
    --comment "sauvegarde" --ip 203.0.113.7/32                # valeur révélée UNE fois
cetic email account token list contact@exemple.com            # la liste fait foi
cetic email account token revoke contact@exemple.com <TOKEN_ID> --yes

cetic email alias create info@exemple.com --to contact@exemple.com --to b@ailleurs.com
cetic email alias create "*@exemple.com" --to contact@exemple.com --wildcard
cetic email alias update info@exemple.com --to seul@ailleurs.com   # REMPLACE
cetic email alias delete info@exemple.com --yes
```

## Alertes CCP Monitor

`cetic monitor alert` décrit les **règles d'alerte** d'un espace Monitor et les
**groupes d'actions** à notifier ; CCP les synchronise vers les rulers et
l'Alertmanager de la région (jamais exposés directement). `--workspace` (`-w`)
accepte l'UUID ou le nom de l'espace, les règles et groupes d'actions aussi.

```bash
# Qui notifier : membres de l'organisation par e-mail, webhook signé, Slack, Teams
cetic monitor alert action-group create -w prod --name astreinte \
  --email ops@exemple.fr --webhook https://hooks.exemple.fr/ccp \
  --slack https://hooks.slack.com/services/T…/B…/…
# → affiche le secret de signature des webhooks UNE SEULE FOIS
cetic monitor alert action-group test astreinte -w prod
cetic monitor alert action-group rotate-secret astreinte -w prod

# Quoi surveiller : un modèle prêt à l'emploi, ou une requête PromQL/LogQL
cetic monitor alert templates -w prod
cetic monitor alert rule create -w prod --name "CPU des VM" \
  --from-template vm_cpu_high --threshold 0.8 --action-group astreinte
cetic monitor alert rule create -w prod --name erreurs-api --signal logs \
  --query 'sum(count_over_time({app="api"} |= "ERROR" [5m]))' \
  --operator gt --threshold 10 --for 0 --severity critical \
  --label equipe=api --action-group astreinte
cetic monitor alert rule get "CPU des VM" -w prod       # sync_status, sync_error
cetic monitor alert rule update "CPU des VM" -w prod --disabled

# Ce qui s'est passé (90 jours), page suivante avec --before
cetic monitor alert history -w prod --rule "CPU des VM" --limit 20
```

- `--operator` : `>` `>=` `<` `<=` `==` `!=` (entre guillemets) ou `gt` `ge` `lt`
  `le` `eq` `ne` ; `--for` 0 à 24 h et `--interval` 1 min à 1 h, en secondes
  ou `30s`, `5m`, `1h`.
- La requête est vérifiée par le ruler de façon asynchrone : une erreur de
  syntaxe apparaît dans `sync_status = error` et `sync_error`.
- `alert history` : les notifications non envoyées (plafond atteint, règle
  sans groupe) d'une même règle sont regroupées par heure. La colonne
  **Notifications** les compte (`×N`), **Dernière** date la dernière, et
  **Alertes** donne alors un maximum par notification (`≤ N`).
- En modification, `--label` et `--action-group` **remplacent** la liste
  (`--clear-labels`, `--clear-action-groups` pour vider) ; les options de
  récepteur d'un groupe d'actions remplacent tous les récepteurs, URL comprises
  (l'API ne rend jamais les URL, seulement `url_hint`). Le signal est immuable.
- Plafonds : 100 règles et 20 groupes d'actions par espace, 10 récepteurs par
  groupe, 5 groupes par règle, 60 notifications par heure et par espace (tests
  compris).
- Webhook signé : `X-CCP-Signature: v1=<hex>`, HMAC-SHA256 du secret sur
  `"<X-CCP-Timestamp>.<corps brut>"` ; refuser un horodatage de plus de 5 min.

## Adresses surveillées CCP Monitor

`cetic monitor probe` surveille la disponibilité d'une adresse : site HTTP(S)
ou port TCP, toutes les 1 ou 5 minutes. Une adresse **publique** est testée
depuis Internet ; une adresse **privée** (`--vpc`) l'est depuis l'intérieur de
votre VPC, sans l'exposer.

```bash
# Publique
cetic monitor probe create -w prod --name site --target https://www.exemple.fr
# Privée : un port, ou un nom du DNS privé du VPC
cetic monitor probe create -w prod --name base --kind tcp --target 10.0.1.12:5432 --vpc prod
cetic monitor probe create -w prod --name intranet --target http://intranet.corp.lan --vpc prod

cetic monitor probe list -w prod
cetic monitor probe get base -w prod          # état, tester_status, tester_ips
cetic monitor probe update base -w prod --interval 5m --disabled
cetic monitor probe delete base -w prod
```

- La première adresse privée d'un VPC y crée un **testeur**, payant, dans les
  minutes qui suivent. Autorisez ses adresses (`tester_ips`) dans votre
  pare-feu, sinon l'adresse reste hors ligne. Tarifs : console ou documentation.
- `--vpc` accepte l'UUID ou le nom, dans la région de l'espace ; le droit de
  consulter le VPC est requis.
- Le type, la portée et le VPC ne se modifient pas : supprimez puis recréez.
- État **inconnu** : le testeur n'a pas pu faire le test (ce n'est pas une
  panne de l'adresse).
- Plafonds : 20 adresses par espace, 60 adresses privées par VPC. Une adresse
  privée en pause reste facturée.

## IAM quickstart (depuis v0.8.0)

CETIC Cloud expose un système IAM AWS-style en additif du RBAC owner/admin/member/viewer.
Cf. [docs/iam](https://docs.cloud.cetic-group.com/services/iam) pour le détail du modèle.

1. **Examiner les 10 rôles built-in** (catalogue CETIC, non éditables) :

   ```bash
   cetic iam built-ins list                       # AdminAll, RegistryAdmin, BucketReader, ...
   cetic iam roles get RegistryAdmin --reveal-policy
   ```

2. **Créer un rôle custom** depuis un fichier JSON :

   ```json
   // ci-deployer.policy.json
   {
     "statements": [
       {
         "sid": "AllowRegistryPushOnMyReg",
         "effect": "Allow",
         "actions": ["registry:Pull", "registry:Push"],
         "resources": ["arn:ccp:registry:rnn:00000000-0000-0000-0000-000000000000:registry/myreg/*"]
       }
     ]
   }
   ```

   ```bash
   cetic iam roles create --name CIDeployer \
     --policy-file ./ci-deployer.policy.json \
     --description "Push CI vers myreg"
   ```

   Les ARN dans `resources` sont validés côté CLI **avant** l'appel API
   (parse strict identique à celui de l'API).

3. **Attacher le rôle à un service account ou un membre** :

   ```bash
   cetic iam roles attach CIDeployer \
     --principal-type service_account --principal-id ci-pipeline \
     --expires-at 2027-01-01T00:00:00Z
   ```

   `--principal-id` accepte UUID OU nom (api_key/service_account) OU email
   (org_member). `ccks_workload` exige un UUID.

4. **Simuler une décision** avant déploiement :

   ```bash
   cetic iam simulate \
     --action registry:Pull \
     --resource "arn:ccp:registry:rnn:UUID:registry/myreg" \
     --principal-type service_account --principal-id ci-pipeline
   ```

   Sortie colorée : vert (Allow), rouge (ExplicitDeny), gris (ImplicitDeny).

5. **Voir mes permissions effectives** :

   ```bash
   cetic iam who-am-i --effective-permissions
   ```

## Quickstart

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
cetic appgw tg create web-edge --name site --type bucket --bucket mon-bucket --prefix site/v1
cetic appgw listener dns-check web-edge <lst-uuid>           # enregistrement DNS à créer + état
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

## Development

```bash
# Setup
git clone https://github.com/cetic-group/cetic-cloud-cli.git
cd cetic-cloud-cli
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run from source
cetic --help

# Tests
pytest

# Lint
ruff check .

# Build standalone binary
pyinstaller --clean --noconfirm cetic.spec
./dist/cetic --help
```

## Releases

Releases are published automatically on tag push (`v*`) via GitHub Actions :
- Builds PyInstaller binaries for Linux (amd64/arm64), macOS (Intel/Apple Silicon), Windows
- Uploads to GitHub Releases with SHA256 checksums

The **tag is the single source of truth** for the version : the workflow writes it
into `cetic/__init__.py` and `pyproject.toml` before building, so `cetic --version`
always equals the tag.

```bash
git tag -a v1.6.0 -m "…" && git push origin v1.6.0
```

## License

[Apache 2.0](LICENSE)

## Links

- [Documentation](https://docs.cloud.cetic-group.com)
- [Console](https://console.cloud.cetic-group.com)
- [Terraform Provider](https://github.com/cetic-group/terraform-provider-cetic-cloud-platform)
- [Issues](https://github.com/cetic-group/cetic-cloud-cli/issues)

### Cache HTTP AppGW

Le cache est désactivé par défaut. Le plan sélectionné détermine automatiquement
le budget de cache et la taille maximale des objets, y compris pour une passerelle
existante et après un changement de plan. Ces deux dimensions se consultent avec
`cetic appgw cache show` ; elles ne sont pas modifiables séparément.
Nécessite une API avec le dimensionnement du cache par plan.

```bash
cetic appgw update web-edge --cache-enabled
cetic appgw update web-edge --plan appgw-medium
cetic appgw route update web-edge --route-id UUID --cache-mode respect --cache-debug-headers
cetic appgw cache show web-edge
cetic appgw cache purge web-edge
cetic appgw cache show web-edge
```

`--cache-ttl` définit le repli du mode `force` ; `--cache-max-ttl` borne la durée. `--cache-bypass-cookie session` est répétable. Une liste vide (`--cache-bypass-cookie ""`) exclut toute requête portant un cookie. Authorization, Set-Cookie et les réponses privées ne sont jamais cachés. `Vary: Accept-Language` contourne le cache. Suivre la purge jusqu’au succès des deux instances ; un résultat partiel demande une nouvelle tentative.

Les anciennes options expérimentales `--cache-size-mb` et `--cache-max-object-kb`
ne sont pas disponibles : retirez-les de vos scripts. L’activation de la
passerelle et les politiques des routes restent indépendantes du gabarit.

### Instance unique ou haute disponibilité

`cetic appgw create` et `cetic lb create` acceptent `--replica-count 1`
pour un environnement sans besoin de redondance. La valeur par défaut reste
`2` (haute disponibilité). Le nombre d'instances est indépendant du plan et
immuable après création : le changer nécessite de recréer la ressource.
Une instance unique implique une interruption pendant une panne ou une
maintenance de cette instance. Les capacités et le cache par instance restent
ceux du plan. Les tarifs Single et haute disponibilité sont distincts dans
le catalogue ; la CLI affiche les montants renvoyés par la plateforme.

Mettre la plateforme à jour avant de demander le mode unique. La CLI peut
être installée auparavant en conservant la valeur historique `2`. Si un ancien serveur ignore le mode demandé, la CLI affiche
l'ID créé et une erreur : vérifier cette ressource avant de réessayer.

### Tarifs AppGW/LB et option cache HTTP

`cetic appgw plans` et `cetic lb plans` affichent les tarifs du catalogue pour
chaque nombre d'instances. Les montants couvrent déjà toutes les instances du
mode choisi. La colonne « Option cache » est un supplément au tarif de base,
applicable uniquement aux Application Gateways lorsque `cache_enabled` est
activé. Le cache reste activable et désactivable ; ses dimensions viennent du
plan. Un tarif absent est indisponible, il ne vaut pas zéro.

```bash
cetic billing pricing --v2
cetic billing estimate appgw --plan small --replica-count 1 --cache-enabled
cetic billing estimate appgw --plan small --replica-count 2 --no-cache-enabled
cetic billing estimate load_balancer --plan small --replica-count 1
```

L'estimation affiche le total et les composantes renvoyés par le serveur.
Aucune multiplication par le nombre d'instances ni remise n'est calculée par
la CLI. `appgw_cache` identifie la ligne du supplément dans la grille v2.
Une plateforme ancienne qui ne confirme pas le mode demandé est signalée
avant d'afficher un devis single ou avec cache.

### Politiques d’accès Application Gateway

L’API doit annoncer la version 1 dans `/v1/platform/capabilities`. La CLI vérifie
cette capacité avant tout envoi, puis utilise la révision courante de la
passerelle pour les modifications. Un conflit HTTP 409 n’est pas rejoué : relisez
la configuration avant de réessayer. Un champ omis conserve sa valeur ; la
suppression utilise une option `--clear-*`, jamais `null`.

```sh
cetic appgw update web-edge --l4-policy-file network-policy.json
cetic appgw update web-edge --client-ip-policy-file trusted-proxies.json
cetic appgw listener update web-edge --listener-id UUID --l7-policy-file http-policy.json
cetic appgw route update web-edge --route-id UUID --l7-policy-file http-policy.json --cache-mode off
cetic appgw route update web-edge --route-id UUID --clear-l7-policy
CCP_OUTPUT=json cetic appgw get web-edge
```

`--l4-policy-file`, `--l7-policy-file` et `--client-ip-policy-file` sont aussi
acceptés à la création d’une passerelle. Les créations de listener et de route
acceptent `--l7-policy-file`. Les fichiers sont des objets JSON UTF-8 de 64 Kio
maximum ; les clés dupliquées et les valeurs non JSON sont refusées.

Exemple L4, qui filtre l’adresse du pair TCP avant la négociation TLS :

```json
{"enabled":true,"tcp_443":{"allow_cidrs":["192.0.2.0/24","2001:db8::/32"]}}
```

Exemple L7, qui exige un en-tête sur le chemin `/api` et ses descendants :

```json
{"enabled":true,"policies":[{"key":"partners","scope":{"path":{"op":"segment_prefix","value":"/api"}},"required_headers":[{"key":"partner-id","name":"X-Partner-ID","op":"in","values":["partner-a","partner-b"]}]}]}
```

Les refus priment sur les autorisations, les politiques héritées se cumulent,
et chaque en-tête obligatoire doit être satisfait. Les valeurs d’en-têtes ne
remplacent pas une authentification. Les domaines contenant une route regex
ne peuvent pas activer L7 ; les politiques fondées sur les en-têtes demandent
un cache désactivé sur les routes concernées. Un filtrage TCP/80 restrictif est
incompatible avec les certificats HTTP-01 : utiliser DNS-01 ou un certificat
fourni. Le mode `trusted_xff` exige une liste explicite de proxies de confiance.

Une écriture acceptée est une intention enregistrée. Vérifiez
`access_policy_status.state` et les observations des instances dans la réponse
JSON de `appgw get` : le statut général `active` n’atteste pas l’application.
La révocation peut fermer les connexions persistantes. Les CIDR historiques
restent des filtres HTTP sur l’adresse du pair ; ils ne sont pas convertis en L4.
