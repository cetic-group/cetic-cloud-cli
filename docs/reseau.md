# Réseau

Application Gateways, IP de sortie dédiée, DNS privé.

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

[← Retour au README](../README.md)
