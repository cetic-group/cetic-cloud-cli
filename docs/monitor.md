# CCP Monitor

Espaces, clés, ressources connectées, alertes et adresses surveillées.

## Espaces et clés CCP Monitor

Un **espace** Monitor reçoit vos métriques, logs et traces. Une **clé** permet
d'y envoyer des données (`ingest`) ou de les lire (`read`).

```bash
cetic monitor workspace create --name prod --region RNN
cetic monitor workspace get prod              # attendre le statut active
# Clé d'envoi → affiche son jeton UNE SEULE FOIS
cetic monitor key create -w prod --name api --signals metrics,logs
# Clé de lecture, par exemple pour Grafana
cetic monitor key create -w prod --name grafana --kind read --signals metrics,logs,traces
cetic monitor key list -w prod
cetic monitor key rotate api -w prod          # nouveau jeton, l'ancien ne marche plus
cetic monitor key revoke api -w prod
cetic monitor key delete api -w prod          # retire une clé révoquée de la liste
cetic monitor workspace delete prod
```

- Le jeton d'une clé n'est affiché qu'à la création et au renouvellement :
  copiez-le aussitôt. S'il est perdu, renouvelez la clé.
- Les données s'envoient à l'adresse « point d'envoi OTLP » de
  `cetic monitor workspace get`, avec le jeton dans l'en-tête
  `Authorization: Bearer <jeton>`.
- Plafonds : 20 clés d'envoi et 20 clés de lecture actives par espace.
- Une clé « gérée par CCP » sert aux ressources connectées ou à la console. Elle
  ne se révoque pas. Seule celle des logs se renouvelle, sans jeton à copier :
  CCP met à jour vos machines.
- Deux clés peuvent avoir le même nom : utilisez alors l'UUID.
- Une clé révoquée reste listée 30 jours (20 au plus par espace).
  `key delete` la retire aussitôt ; une clé active est refusée.
- `workspace create` accepte aussi `--logs-retention` (jours) ou `--daily-cap`
  (dépense par jour, en euros) ; tout est dans `--help`.
- La suppression d'un espace efface ses données et prend plusieurs heures
  (statut `deleting`). Ses clés sont révoquées aussitôt.

## Ressources connectées CCP Monitor

`cetic monitor source` connecte des ressources CCP à un espace : la plateforme
collecte leurs métriques toutes les minutes, **sans agent**, avec une clé
gérée par CCP. Une ressource se désigne par son nom ou son UUID (ou l'UUID de
sa source) ; `--type` lève l'ambiguïté quand deux ressources de types
différents portent le même nom (deux ressources du même type et du même nom se
désignent par leur UUID). `--type` accepte la valeur du tableau ci-dessous, son
raccourci ou le libellé affiché (`"Load balancer"`) ; un type valide sans
ressource rend une liste vide.

| Type (`--type`) | Ressource | Logs |
|---|---|---|
| `vm`, `vm_scale_set` (`vmss`) | VM, VM Scale Set | par agent (`source logs --enable`) |
| `container`, `container_scale_set` (`css`) | Container, Container Scale Set | par agent (`source logs --enable`) |
| `database` (`db`) | Base de données (DBaaS) | non |
| `vpn_gateway` (`vpn`) | Passerelle VPN | événements des peers, inclus |
| `registry` (`ccr`) | Registry | journal (push, pull, échecs d'accès), inclus |
| `load_balancer` (`lb`) | Load balancer | pas encore |
| `application_gateway` (`appgw`) | Application Gateway | pas encore |
| `bastion` | Bastion | journal d'audit, inclus |

```bash
cetic monitor source list -w prod                   # ressources connectables et leur état
cetic monitor source list -w prod --type lb --connected
cetic monitor source connect -w prod web-1 vpn-paris registry-prod
cetic monitor source connect -w prod front --type application_gateway
cetic monitor source get bastion-prod -w prod       # dernière collecte, erreur éventuelle
cetic monitor source logs web-1 -w prod --enable    # installe l'agent de logs (payant)
cetic monitor source logs web-1 -w prod --disable
cetic monitor source disconnect web-1 -w prod
```

- La liste vient de l'API : seules les familles que vous pouvez consulter y
  figurent, plus les ressources déjà connectées à l'espace.
- Une ressource se connecte à un espace **actif** de **sa région**, et à un
  seul espace. Une ressource en création ou en erreur ne se connecte pas
  encore : `source connect` le dit, sans rien connecter (tout ou rien, 50
  ressources au plus par commande, 200 par espace).
- `source logs --enable` est refusé sur un type sans agent de logs (base,
  passerelle VPN, registry, load balancer, Application Gateway, bastion),
  comme par l'API. Le journal d'une registry, d'une passerelle VPN ou d'un
  bastion part avec la connexion.
- ⚠️ Le journal d'audit d'un bastion contient des données personnelles
  (e-mails, comptes, adresses source) : réservez la lecture de l'espace.
- Déconnecter arrête la collecte (et coupe les logs) ; les données reçues
  restent dans l'espace jusqu'à la fin de leur rétention.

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
cetic monitor alert templates -w prod --type load_balancer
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

- Chaque adresse privée est payante. La première d'un VPC y crée un
  **testeur** dans les minutes qui suivent. Autorisez ses adresses (`tester_ips`) dans votre
  pare-feu, sinon l'adresse reste hors ligne. Tarifs : console ou documentation.
- `--vpc` accepte l'UUID ou le nom, dans la région de l'espace ; le droit de
  consulter le VPC est requis.
- Le type, la portée et le VPC ne se modifient pas : supprimez puis recréez.
- État **inconnu** : le testeur n'a pas pu faire le test (ce n'est pas une
  panne de l'adresse).
- Plafonds : 20 adresses par espace, 60 adresses privées par VPC. Une adresse
  privée en pause reste facturée.

[← Retour au README](../README.md)
