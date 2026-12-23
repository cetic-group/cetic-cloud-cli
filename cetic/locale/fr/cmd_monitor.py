"""French messages for cetic/commands/monitor.py."""

MESSAGES: dict[str, str] = {
    "CCP Monitor: workspaces, keys, connected resources, alerts and monitored addresses":
        "CCP Monitor : espaces, clés, ressources connectées, alertes et adresses surveillées",
    "Alerts of a Monitor workspace: rules, action groups, history":
        "Alertes d'un espace Monitor : règles, groupes d'actions, historique",
    "Alert rules (PromQL or LogQL compared with a threshold)":
        "Règles d'alerte (PromQL ou LogQL comparé à un seuil)",
    "Action groups: who to notify (email, signed webhook, Slack, Teams)":
        "Groupes d'actions : qui notifier (e-mail, webhook signé, Slack, Teams)",
    "Monitored addresses of a Monitor workspace, public or in a VPC":
        "Adresses surveillées d'un espace Monitor, publiques ou dans un VPC",
    "Monitor workspaces: where your metrics, logs and traces land":
        "Espaces Monitor : où arrivent vos métriques, logs et traces",
    "Keys of a Monitor workspace, to send or read data":
        "Clés d'un espace Monitor, pour envoyer ou lire des données",
    "Monitor workspace (UUID or name)":
        "Espace Monitor (UUID ou nom)",
    "Limit reached: 100 alert rules per workspace.":
        "Plafond atteint : 100 règles d'alerte par espace.",
    "Limit reached: 20 action groups per workspace.":
        "Plafond atteint : 20 groupes d'actions par espace.",
    "This action group is used by at least one rule: remove it from the rules (`cetic monitor alert rule update … --action-group …` or `--clear-action-groups`) before deleting it.":
        "Ce groupe d'actions est utilisé par au moins une règle : retirez-le des règles (`cetic monitor alert rule update … --action-group …` ou `--clear-action-groups`) avant de le supprimer.",
    "Alerts are not available yet in the region of this workspace (the Monitor stack of the region is not up to date yet). Try again later.":
        "Les alertes ne sont pas encore disponibles dans la région de cet espace (pile Monitor de la région pas encore à jour). Réessayez plus tard.",
    "Access denied: insufficient rights (write scope required to modify).":
        "Accès refusé : droits insuffisants (scope write requis pour modifier).",
    "Not found (workspace, rule or action group missing from the organization).":
        "Introuvable (espace, règle ou groupe d'actions absent de l'organisation).",
    "Conflict: {detail}":
        "Conflit : {detail}",
    "Invalid data: {detail}":
        "Données invalides : {detail}",
    "Server error ({status}). Try again later.":
        "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}":
        "Erreur HTTP {status}",
    "Error: {message}":
        "Erreur : {message}",
    "No {what} named '{name}' in this workspace.":
        "Aucun(e) {what} nommé(e) '{name}' dans cet espace.",
    "Several {what} items named '{name}'. Use the UUID.":
        "Plusieurs {what} nommé(e)s '{name}'. Utilisez l'UUID.",
    "Invalid {option}: {value} (expected a number of seconds, or 30s, 5m, 1h).":
        "{option} invalide : {value} (attendu un nombre de secondes, ou 30s, 5m, 1h).",
    "{option} out of range: {seconds} s (expected {lo}..{hi} s).":
        "{option} hors bornes : {seconds} s (attendu {lo}..{hi} s).",
    "Invalid --operator: {value} (expected {operators}, or gt ge lt le eq ne).":
        "--operator invalide : {value} (attendu {operators}, ou gt ge lt le eq ne).",
    "Invalid {option}: {value} (expected {choices}).":
        "{option} invalide : {value} (attendu {choices}).",
    "--threshold must be a finite number.":
        "--threshold doit être un nombre fini.",
    "Invalid --label: {spec} (expected key=value).":
        "--label invalide : {spec} (attendu cle=valeur).",
    "--label {key} given twice.":
        "--label {key} donné deux fois.",
    "Ready-to-use rule templates (`rule create --from-template ID`).":
        "Modèles de règles prêts à l'emploi (`rule create --from-template ID`).",
    "Only the templates of this resource type (e.g. vm, database, bastion, load_balancer)":
        "Seulement les modèles de ce type de ressource (ex. vm, database, bastion, load_balancer)",
    "Unknown --type: {value} (template types: {types}).":
        "--type inconnu : {value} (types des modèles : {types}).",
    "Alert templates ({count})":
        "Modèles d'alerte ({count})",
    "Resource":
        "Ressource",
    "Duration":
        "Durée",
    "Severity":
        "Sévérité",
    "yes":
        "oui",
    "no":
        "non",
    "Synchronization failed: {error}":
        "Synchronisation en erreur : {error}",
    "Synchronization in progress (a few seconds): run `cetic monitor alert rule get` again to read sync_status.":
        "Synchronisation en cours (quelques secondes) : relancez `cetic monitor alert rule get` pour lire sync_status.",
    "action group":
        "groupe d'actions",
    "List the alert rules of the workspace.":
        "Liste les règles d'alerte de l'espace.",
    "Alert rules ({count})":
        "Règles d'alerte ({count})",
    "Name":
        "Nom",
    "Enabled":
        "Activé",
    "Sync":
        "Synchro",
    "Groups":
        "Groupes",
    "Details of a rule (including sync_status and sync_error).":
        "Détails d'une règle (dont sync_status et sync_error).",
    "rule":
        "règle",
    "Rule {name}":
        "Règle {name}",
    "≤ 1000 characters":
        "≤ 1000 caractères",
    "PromQL (metrics) or LogQL (logs) query, ≤ 4096 characters":
        "Requête PromQL (metrics) ou LogQL (logs), ≤ 4096 caractères",
    "> >= < <= == != (or gt ge lt le eq ne); put it in quotes":
        "> >= < <= == != (ou gt ge lt le eq ne) ; mettre entre guillemets",
    "Threshold (finite number)":
        "Seuil (nombre fini)",
    "How long the condition must hold: seconds, 30s, 5m, 1h (0..24h, default 5m)":
        "Durée pendant laquelle la condition doit tenir : secondes, 30s, 5m, 1h (0..24h, défaut 5m)",
    "Evaluation interval: 60s..1h (default 1m)":
        "Intervalle d'évaluation : 60s..1h (défaut 1m)",
    "critical | warning | info (default warning)":
        "critical | warning | info (défaut warning)",
    "key=value label added to the alerts (repeatable, ≤ 10; never ccp_*, alertname, severity)":
        "Label cle=valeur ajouté aux alertes (répétable, ≤ 10 ; jamais ccp_*, alertname, severity)",
    "Action group to notify, UUID or name (repeatable, ≤ 5)":
        "Groupe d'actions à notifier, UUID ou nom (répétable, ≤ 5)",
    "Rule enabled, or kept but removed from evaluation":
        "Règle active, ou gardée mais retirée de l'évaluation",
    "Source template (informative)":
        "Modèle d'origine (informatif)",
    "Create an alert rule. The query syntax is checked at synchronization.":
        "Crée une règle d'alerte. La syntaxe de la requête est vérifiée à la synchronisation.",
    "1..100 characters, unique in the workspace":
        "1..100 caractères, unique dans l'espace",
    "Prefill signal, query, operator, threshold, duration and severity from a template (`cetic monitor alert templates`); the other options win":
        "Préremplit signal, requête, opérateur, seuil, durée et sévérité depuis un modèle (`cetic monitor alert templates`) ; les autres options l'emportent",
    "metrics (PromQL) | logs (LogQL); immutable":
        "metrics (PromQL) | logs (LogQL) ; immuable",
    "none":
        "aucun",
    "Unknown template: {template} (available: {ids}).":
        "Modèle inconnu : {template} (disponibles : {ids}).",
    "Missing options: {options} (or --from-template).":
        "Options manquantes : {options} (ou --from-template).",
    "Rule created: {name} ({id})":
        "Règle créée : {name} ({id})",
    "Modify a rule (only the given options change; the signal is immutable).":
        "Modifie une règle (seules les options données changent ; le signal est immuable).",
    "New name":
        "Nouveau nom",
    "key=value label (repeatable): REPLACES all the labels of the rule":
        "Label cle=valeur (répétable) : REMPLACE tous les labels de la règle",
    "Remove all the labels":
        "Retire tous les labels",
    "Action group, UUID or name (repeatable): REPLACES the list of the rule":
        "Groupe d'actions, UUID ou nom (répétable) : REMPLACE la liste de la règle",
    "Remove all the action groups of the rule":
        "Retire tous les groupes d'actions de la règle",
    "--label or --clear-labels, not both.":
        "--label ou --clear-labels, pas les deux.",
    "--action-group or --clear-action-groups, not both.":
        "--action-group ou --clear-action-groups, pas les deux.",
    "Nothing to modify: give at least one option.":
        "Rien à modifier : précisez au moins une option.",
    "Rule modified: {name}":
        "Règle modifiée : {name}",
    "Delete a rule (the history of its alerts is kept).":
        "Supprime une règle (l'historique de ses alertes est conservé).",
    "Do not ask for confirmation":
        "Ne demande pas de confirmation",
    "Delete the alert rule {rule}?":
        "Supprimer la règle d'alerte {rule} ?",
    "Rule deleted.":
        "Règle supprimée.",
    "signing_secret is returned only once: keep it now.":
        "signing_secret n'est rendu qu'une seule fois : conservez-le maintenant.",
    "Webhook signing secret (copy it now, it will never be shown again):":
        "Secret de signature des webhooks (à copier maintenant, il ne sera plus jamais affiché) :",
    "Check X-CCP-Signature (v1=HMAC-SHA256 of \"<X-CCP-Timestamp>.<raw body>\") with this secret. Lost: `cetic monitor alert action-group rotate-secret`.":
        "Vérifiez X-CCP-Signature (v1=HMAC-SHA256 de « <X-CCP-Timestamp>.<corps brut> ») avec ce secret. Perdu : `cetic monitor alert action-group rotate-secret`.",
    "Email address of an organization member (repeatable)":
        "Adresse e-mail d'un membre de l'organisation (répétable)",
    "https URL of a signed webhook, port 443 or 8443 (repeatable)":
        "URL https d'un webhook signé, port 443 ou 8443 (répétable)",
    "Slack incoming webhook URL (hooks.slack.com, repeatable)":
        "URL de webhook entrant Slack (hooks.slack.com, répétable)",
    "Teams or Workflows webhook URL (repeatable)":
        "URL de webhook Teams ou Workflows (répétable)",
    "List the action groups of the workspace.":
        "Liste les groupes d'actions de l'espace.",
    "Action groups ({count})":
        "Groupes d'actions ({count})",
    "Receivers":
        "Récepteurs",
    "Rules":
        "Règles",
    "Details of an action group (the URLs are never returned: url_hint).":
        "Détails d'un groupe d'actions (les URL ne sont jamais rendues : url_hint).",
    "Action group {name}":
        "Groupe d'actions {name}",
    "Create an action group (1 to 10 receivers).\n\nThe webhook signing secret is shown ONLY ONCE.":
        "Crée un groupe d'actions (1 à 10 récepteurs).\n\nLe secret de signature des webhooks est affiché UNE SEULE FOIS.",
    "Description":
        "Description",
    "At least one receiver: --email, --webhook, --slack or --teams.":
        "Au moins un récepteur : --email, --webhook, --slack ou --teams.",
    "Action group created: {name} ({id})":
        "Groupe d'actions créé : {name} ({id})",
    "Modify an action group.\n\nA receiver option REPLACES the whole list: give again all the receivers to keep, URLs included (the API never returns them).":
        "Modifie un groupe d'actions.\n\nUne option de récepteur REMPLACE la liste entière : redonnez tous les récepteurs à garder, URL comprises (l'API ne les rend jamais).",
    "Action group modified: {name}":
        "Groupe d'actions modifié : {name}",
    "Receivers replaced: {count} now.":
        "Récepteurs remplacés : {count} désormais.",
    "Delete an action group (refused while a rule still uses it).":
        "Supprime un groupe d'actions (refusé s'il est encore utilisé par une règle).",
    "Delete the action group {name}?":
        "Supprimer le groupe d'actions {name} ?",
    "Action group deleted.":
        "Groupe d'actions supprimé.",
    "Regenerate the webhook signing secret (the old one stops signing at once).":
        "Régénère le secret de signature des webhooks (l'ancien cesse de signer aussitôt).",
    "Regenerate the secret of {name}? The webhooks that check the old one will refuse the notifications until they are updated.":
        "Régénérer le secret de {name} ? Les webhooks qui vérifient l'ancien refuseront les notifications jusqu'à leur mise à jour.",
    "Secret regenerated for {name}.":
        "Secret régénéré pour {name}.",
    "Request a test notification to all the receivers (counts in the hourly limit).\n\nThe API answers 202: the notification is queued, its result per receiver is then read in the history.":
        "Demande une notification de test vers tous les récepteurs (compte dans le plafond horaire).\n\nL'API répond 202 : la notification est mise en file, son résultat par récepteur se lit ensuite dans l'historique.",
    "Test notification requested (event {event}).":
        "Notification de test demandée (événement {event}).",
    "Result per receiver: {command}":
        "Résultat par récepteur : {command}",
    "Rule (UUID or name)":
        "Règle (UUID ou nom)",
    "1..200 (default 50)":
        "1..200 (défaut 50)",
    "Events received before this ISO 8601 instant (next page)":
        "Événements reçus avant cet instant ISO 8601 (page suivante)",
    "History of the alerts and tests (90 days, most recent first).":
        "Historique des alertes et des tests (90 jours, du plus récent au plus ancien).",
    "Alert history ({count})":
        "Historique des alertes ({count})",
    "Received":
        "Reçu",
    "Last":
        "Dernière",
    "Rule":
        "Règle",
    "State":
        "État",
    "Alerts":
        "Alertes",
    "Deliveries":
        "Envois",
    "Next page: {option}":
        "Suite : {option}",
    "name not found":
        "nom introuvable",
    "no response":
        "pas de réponse",
    "connection failed":
        "connexion impossible",
    "invalid certificate":
        "certificat invalide",
    "secure connection failed":
        "connexion sécurisée en échec",
    "the site answers with an error":
        "le site répond par une erreur",
    "invalid HTTP response":
        "réponse HTTP invalide",
    "address outside the VPC":
        "adresse hors du VPC",
    "no private DNS left in the VPC":
        "plus de DNS privé dans le VPC",
    "test impossible":
        "test impossible",
    "No monitored address '{name}' in this workspace.":
        "Aucune adresse surveillée '{name}' dans cet espace.",
    "paused":
        "en pause",
    "unknown":
        "inconnu",
    "pending":
        "en attente",
    "online":
        "en ligne",
    "offline ({reason})":
        "hors ligne ({reason})",
    "offline":
        "hors ligne",
    "private":
        "privée",
    "public":
        "publique",
    "Invalid --interval: {value} (expected 1m or 5m).":
        "--interval invalide : {value} (attendu 1m ou 5m).",
    "state":
        "état",
    "since":
        "depuis",
    "last test":
        "dernier test",
    "duration (ms)":
        "durée (ms)",
    "HTTP code":
        "code HTTP",
    "certificate valid until":
        "certificat jusqu'au",
    "VPC tester in error: the private addresses of this VPC are not tested. If it lasts, contact support.":
        "Testeur du VPC en erreur : les adresses privées de ce VPC ne sont pas testées. Si cela dure, contactez le support.",
    "VPC tester stopped: the private addresses of this VPC are not tested.":
        "Testeur du VPC arrêté : les adresses privées de ce VPC ne sont pas testées.",
    "The test comes from: {ips}. Allow these addresses in your firewall.":
        "Le test part de : {ips}. Autorisez ces adresses dans votre pare-feu.",
    "VPC tester being created: run `cetic monitor probe get` again to read its IP addresses, to allow in your firewall.":
        "Testeur du VPC en cours de création : relancez `cetic monitor probe get` pour lire ses adresses IP, à autoriser dans votre pare-feu.",
    "List the monitored addresses of the workspace and their state.":
        "Liste les adresses surveillées de l'espace et leur état.",
    "Address":
        "Adresse",
    "Scope":
        "Portée",
    "Frequency":
        "Fréquence",
    "Since":
        "Depuis",
    "Tester":
        "Testeur",
    "Monitored addresses ({count})":
        "Adresses surveillées ({count})",
    "Details of a monitored address: last test, VPC tester.":
        "Détails d'une adresse surveillée : dernier test, testeur du VPC.",
    "Monitored address {name}":
        "Adresse surveillée {name}",
    "Monitor an address, public or private.\n\nA private address (`--vpc`) is tested from inside the VPC, by a tester created with the first address. Each private address is charged: the first one of a VPC, tester included, then each of the next ones. The right to read the VPC is required.":
        "Surveille une adresse, publique ou privée.\n\nUne adresse privée (`--vpc`) est testée depuis l'intérieur du VPC, par un testeur créé avec la première adresse. Chaque adresse privée est payante : la première d'un VPC, testeur compris, puis chacune des suivantes. Droit de consulter le VPC requis.",
    "https://… or http://… (kind http), host:port (kind tcp)":
        "https://… ou http://… (kind http), hôte:port (kind tcp)",
    "http | tcp; immutable":
        "http | tcp ; immuable",
    "1m (default) or 5m":
        "1m (défaut) ou 5m",
    "public (default, from the Internet) | private (from a VPC); immutable":
        "public (défaut, depuis Internet) | private (depuis un VPC) ; immuable",
    "VPC from which to test a private address, UUID or name; implies --scope private; immutable":
        "VPC d'où tester une adresse privée, UUID ou nom ; implique --scope private ; immuable",
    "--scope private needs a VPC: add --vpc.":
        "--scope private demande un VPC : ajoutez --vpc.",
    "--vpc only applies to a private address (--scope private).":
        "--vpc ne vaut que pour une adresse privée (--scope private).",
    "Monitored address: {name} ({id})":
        "Adresse surveillée : {name} ({id})",
    "Modify a monitored address, pause it or resume it.\n\nThe kind, the scope and the VPC do not change: delete then create again.":
        "Modifie une adresse surveillée, la met en pause ou la reprend.\n\nLe type, la portée et le VPC ne changent pas : supprimez puis recréez.",
    "New address (clears the last result)":
        "Nouvelle adresse (efface le dernier résultat)",
    "1m or 5m":
        "1m ou 5m",
    "Resume, or pause (a paused private address is still charged)":
        "Reprendre, ou mettre en pause (une adresse privée en pause reste facturée)",
    "Monitored address modified: {name}":
        "Adresse surveillée modifiée : {name}",
    "Stop monitoring an address (the measures already written stay).":
        "Arrête de surveiller une adresse (les mesures déjà écrites restent).",
    "Stop monitoring {probe}?":
        "Ne plus surveiller {probe} ?",
    "Address deleted: {probe}":
        "Adresse supprimée : {probe}",
    "{what} '{name}': several have this name, use the UUID.":
        "{what} '{name}' : plusieurs portent ce nom, utilisez l'UUID.",
    "{what} '{name}': name not found.":
        "{what} '{name}' : nom introuvable.",
    "Monitor workspace":
        "Espace Monitor",
    "name":
        "nom",
    "region":
        "région",
    "status":
        "statut",
    "error":
        "erreur",
    "OTLP endpoint":
        "point d'envoi OTLP",
    "metrics retention (d)":
        "rétention métriques (j)",
    "logs retention (d)":
        "rétention logs (j)",
    "traces retention (d)":
        "rétention traces (j)",
    "created at":
        "créé le",
    "daily cap":
        "plafond par jour",
    "cap alert (%)":
        "alerte du plafond (%)",
    "Monitor workspace {name}":
        "Espace Monitor {name}",
    "Daily cap reached: the data sent is refused until midnight UTC.":
        "Plafond du jour atteint : les données envoyées sont refusées jusqu'à minuit UTC.",
    "Deletion in progress: it takes several hours.":
        "Suppression en cours : elle prend plusieurs heures.",
    "List the Monitor workspaces of the organization.":
        "Liste les espaces Monitor de l'organisation.",
    "Monitor workspaces ({count})":
        "Espaces Monitor ({count})",
    "Region":
        "Région",
    "Status":
        "Statut",
    "Created at":
        "Créé le",
    "Details of a workspace: status, OTLP endpoint, retentions, cap.":
        "Détails d'un espace : statut, point d'envoi OTLP, rétentions, plafond.",
    "Create a Monitor workspace. The data sent is charged.\n\nThe workspace is ready when its status becomes `active`: the keys are created afterwards (`cetic monitor key create`).":
        "Crée un espace Monitor. Les données envoyées sont payantes.\n\nL'espace est prêt quand son statut passe à `active` : les clés se créent ensuite (`cetic monitor key create`).",
    "1..100 characters, unique in the organization":
        "1..100 caractères, unique dans l'organisation",
    "Region of the workspace, e.g. RNN":
        "Région de l'espace, ex. RNN",
    "Retention of the metrics, in days (1..400, default 30)":
        "Rétention des métriques, en jours (1..400, défaut 30)",
    "Retention of the logs, in days (1..400, default 30)":
        "Rétention des logs, en jours (1..400, défaut 30)",
    "Retention of the traces, in days (1..400, default 30)":
        "Rétention des traces, en jours (1..400, défaut 30)",
    "Daily spending cap, from 1 to 100000 euros (default: none); once reached, the data sent is refused until midnight UTC":
        "Plafond de dépense par jour, de 1 à 100000 euros (défaut : aucun) ; une fois atteint, les données envoyées sont refusées jusqu'à minuit UTC",
    "Alert email at this % of the cap (default 80)":
        "E-mail d'alerte à ce % du plafond (défaut 80)",
    "--daily-cap must be an amount in euros.":
        "--daily-cap doit être un montant en euros.",
    "Workspace being created: {name} ({id})":
        "Espace en cours de création : {name} ({id})",
    "Follow the status: {command}":
        "Suivre le statut : {command}",
    "Delete a workspace and all its data. The deletion takes several hours.\n\nIts keys are revoked and its resources disconnected at once.":
        "Supprime un espace et toutes ses données. La suppression prend plusieurs heures.\n\nSes clés sont révoquées et ses ressources déconnectées aussitôt.",
    "Delete the Monitor workspace {workspace} and all its data? Its keys will be revoked at once.":
        "Supprimer l'espace Monitor {workspace} et toutes ses données ? Ses clés seront révoquées aussitôt.",
    "Deletion started: {workspace}":
        "Suppression lancée : {workspace}",
    "It takes several hours. Until then, the workspace stays listed with the deleting status and its name stays taken.":
        "Elle prend plusieurs heures. D'ici là, l'espace reste listé au statut deleting et son nom reste pris.",
    "ingestion":
        "ingestion",
    "read":
        "lecture",
    "Key":
        "Clé",
    "revoked on {date}":
        "révoquée le {date}",
    "active":
        "active",
    "you":
        "vous",
    "signals":
        "signaux",
    "prefix":
        "préfixe",
    "managed by":
        "gérée par",
    "rotated at":
        "renouvelée le",
    "last used":
        "dernier usage",
    "token is returned only once: keep it now.":
        "token n'est rendu qu'une seule fois : conservez-le maintenant.",
    "Key {name}":
        "Clé {name}",
    "Key token (copy it now, it will never be shown again):":
        "Jeton de la clé (à copier maintenant, il ne sera plus jamais affiché) :",
    "Lost: `cetic monitor key rotate`.":
        "Perdu : `cetic monitor key rotate`.",
    "List the keys of the workspace, the last revoked ones included.":
        "Liste les clés de l'espace, les dernières révoquées comprises.",
    "ingest (send) | read (read); default: all":
        "ingest (envoi) | read (lecture) ; défaut : toutes",
    "Keys ({count})":
        "Clés ({count})",
    "Signals":
        "Signaux",
    "Prefix":
        "Préfixe",
    "Managed by":
        "Géré par",
    "Last used":
        "Dernière utilisation",
    "1..100 characters":
        "1..100 caractères",
    "metrics, logs, traces: separated by commas":
        "metrics, logs, traces : séparés par des virgules",
    "ingest (send data) | read (read it, for example from Grafana)":
        "ingest (envoyer des données) | read (les lire, par exemple depuis Grafana)",
    "Create a key on an active workspace. Its token is shown ONLY ONCE.\n\nA read key needs the right to read each of its signals.":
        "Crée une clé sur un espace actif. Son jeton est affiché UNE SEULE FOIS.\n\nUne clé de lecture demande le droit de lire chacun de ses signaux.",
    "Key created: {name} ({id})":
        "Clé créée : {name} ({id})",
    "Rotate a key: new token shown ONLY ONCE, the old one is refused.\n\nFor the logs key managed by CCP, no token is shown: CCP updates it itself in your machines.":
        "Renouvelle une clé : nouveau jeton affiché UNE SEULE FOIS, l'ancien est refusé.\n\nPour la clé des logs gérée par CCP, aucun jeton n'est affiché : CCP le met à jour lui-même dans vos machines.",
    "Rotate the key {key}? The old token will stop working.":
        "Renouveler la clé {key} ? L'ancien jeton ne marchera plus.",
    "Key rotated: {name}":
        "Clé renouvelée : {name}",
    "Key managed by CCP: nothing to copy, CCP updates your machines. Some logs may be missing during this update.":
        "Clé gérée par CCP : rien à copier, CCP met à jour vos machines. Des logs peuvent manquer le temps de cette mise à jour.",
    "Revoke a key, for good: its token is refused within 30 seconds.":
        "Révoque une clé, définitivement : son jeton est refusé en 30 secondes au plus.",
    "Key already revoked on {date}: {key}":
        "Clé déjà révoquée le {date} : {key}",
    "Revoke the key {key}? Its token will stop working.":
        "Révoquer la clé {key} ? Son jeton ne marchera plus.",
    "Key revoked: {key}":
        "Clé révoquée : {key}",
    "Delete for good a REVOKED key, which disappears from the list.\n\nAn active key is refused: revoke it first (`cetic monitor key revoke`). Without this command, a revoked key is removed after 30 days.":
        "Supprime définitivement une clé RÉVOQUÉE, qui disparaît de la liste.\n\nUne clé active est refusée : révoquez-la d'abord (`cetic monitor key revoke`). Sans cette commande, une clé révoquée est retirée au bout de 30 jours.",
    "Delete for good the revoked key {key}?":
        "Supprimer définitivement la clé révoquée {key} ?",
    "Key deleted: {key}":
        "Clé supprimée : {key}",
    "CCP resources connected to a workspace: metrics collected without an agent":
        "Ressources CCP connectées à un espace : métriques collectées sans agent",
    "Database":
        "Base de données",
    "VPN gateway":
        "Passerelle VPN",
    "CCKS cluster":
        "Cluster CCKS",
    "Monitored address":
        "Adresse surveillée",
    "No logs agent is installed in a database.":
        "Aucun agent de logs n'est installé dans une base de données.",
    "No agent: the connections, disconnections and peer changes go to the logs of the workspace as soon as it is connected.":
        "Pas d'agent : les connexions, déconnexions et changements de peers partent dans les logs de l'espace dès la connexion.",
    "The registry log (push, pull, access failures, cleanups) is included as soon as it is connected, without an agent.":
        "Le journal de la registry (push, pull, échecs d'accès, nettoyages) est inclus dès la connexion, sans agent.",
    "Logs are not offered yet for load balancers.":
        "Les logs ne sont pas encore proposés pour les load balancers.",
    "Logs are not offered yet for Application Gateways.":
        "Les logs ne sont pas encore proposés pour les Application Gateways.",
    "The audit log of the bastion is exported with its metrics: no logs agent is needed.":
        "Le journal d'audit du bastion est exporté avec ses métriques : aucun agent de logs n'est nécessaire.",
    "activating…":
        "activation…",
    "connected":
        "connectée",
    "off":
        "coupés",
    "installing…":
        "installation…",
    "on":
        "actifs",
    "removing…":
        "retrait…",
    "other region ({region}) than the workspace":
        "autre région ({region}) que l'espace",
    "being created or in error":
        "en création ou en erreur",
    "connected to another Monitor workspace of the organization":
        "connectée à un autre espace Monitor de l'organisation",
    "inactive workspace: collection suspended":
        "espace inactif : collecte suspendue",
    "pending: no collection for 5 min":
        "en attente : aucune collecte depuis 5 min",
    "Name or UUID of the resource (or UUID of its source)":
        "Nom ou UUID de la ressource (ou UUID de sa source)",
    "Unknown --type: {value} (types: {types}).":
        "--type inconnu : {value} (types : {types}).",
    "No connectable resource '{ref}' of type {type} in this workspace (`cetic monitor source list`).":
        "Aucune ressource connectable '{ref}' de type {type} dans cet espace (`cetic monitor source list`).",
    "No connectable resource '{ref}' in this workspace (`cetic monitor source list`).":
        "Aucune ressource connectable '{ref}' dans cet espace (`cetic monitor source list`).",
    "Several resources are named '{ref}' ({types}): give --type or the UUID.":
        "Plusieurs ressources s'appellent '{ref}' ({types}) : précisez --type ou donnez l'UUID.",
    "Several {type} resources are named '{ref}': give the UUID ({ids}).":
        "Plusieurs ressources {type} s'appellent '{ref}' : donnez l'UUID ({ids}).",
    "not eligible":
        "non éligible",
    "included":
        "inclus",
    "connectable":
        "connectable",
    "not connectable: {reason}":
        "non connectable : {reason}",
    "vm, vm_scale_set, container, container_scale_set, database, vpn_gateway, registry, load_balancer, application_gateway, bastion (or vmss, css, db, vpn, lb, appgw)":
        "vm, vm_scale_set, container, container_scale_set, database, vpn_gateway, registry, load_balancer, application_gateway, bastion (ou vmss, css, db, vpn, lb, appgw)",
    "Only the resources connected to the workspace":
        "Seulement les ressources connectées à l'espace",
    "Resources of the organization connectable to the workspace, and their state.\n\nOnly the families you can read are listed, plus the ones already connected to the workspace.":
        "Ressources de l'organisation connectables à l'espace, et leur état.\n\nSeules les familles que vous pouvez consulter sont listées, plus celles déjà connectées à l'espace.",
    "Monitoring":
        "Supervision",
    "Connected resources ({count})":
        "Ressources connectées ({count})",
    "Connectable resources ({count})":
        "Ressources connectables ({count})",
    "State of a resource: eligibility, collection, logs.":
        "État d'une ressource : éligibilité, collecte, logs.",
    "Type, if the name is ambiguous":
        "Type, si le nom est ambigu",
    "resource status":
        "statut de la ressource",
    "monitoring":
        "supervision",
    "samples per minute (estimated)":
        "échantillons par minute (estimés)",
    "connected at":
        "connectée le",
    "last collection":
        "dernière collecte",
    "collection error":
        "erreur de collecte",
    "logs error":
        "erreur des logs",
    "Type, if a name is ambiguous (applies to all the named resources)":
        "Type, si un nom est ambigu (s'applique à toutes les ressources nommées)",
    "Connect 1 to 50 resources to an active workspace, all or nothing.\n\nThe collection of the metrics starts within a minute, without an agent. The resources must be in the region of the workspace and feed no other workspace. The data sent is charged (ingestion).":
        "Connecte 1 à 50 ressources à un espace actif, tout ou rien.\n\nLa collecte des métriques démarre dans la minute, sans agent. Les ressources doivent être dans la région de l'espace et n'alimenter aucun autre espace. Les données envoyées sont payantes (ingestion).",
    "{type} '{name}' not connectable: {reason}.":
        "{type} '{name}' non connectable : {reason}.",
    "At most {max} resources per command ({count} requested).":
        "Au plus {max} ressources par commande ({count} demandées).",
    "Already connected to the workspace: {type} '{name}'":
        "Déjà connectée à l'espace : {type} '{name}'",
    "Connected: {type} {name}":
        "Connectée : {type} {name}",
    "Collection within a minute at most (status activating…, then connected): cetic monitor source list --connected":
        "Collecte au plus tard dans la minute (statut activation…, puis connectée) : cetic monitor source list --connected",
    "Agent logs (VM, containers): cetic monitor source logs NAME --enable":
        "Logs par agent (VM, containers) : cetic monitor source logs NOM --enable",
    "Disconnect a resource: the collection stops, the data received stays in the workspace until the end of its retention. Also turns off its logs.":
        "Déconnecte une ressource : la collecte s'arrête, les données reçues restent dans l'espace jusqu'à la fin de leur rétention. Coupe aussi ses logs.",
    "{resource} is not connected to this workspace.":
        "{resource} n'est pas connectée à cet espace.",
    "Disconnect {resource} from the workspace? Its agent logs will be turned off and the agent removed.":
        "Déconnecter {resource} de l'espace ? Ses logs par agent seront coupés et l'agent retiré.",
    "Disconnect {resource} from the workspace?":
        "Déconnecter {resource} de l'espace ?",
    "Disconnected: {resource}":
        "Déconnectée : {resource}",
    "Turn on or off the agent logs of a connected resource.\n\nOnly for VMs, containers and their scale sets: CCP installs an agent in each machine (Linux with systemd). The ingested logs are charged. The metrics go on in all cases.":
        "Active ou coupe les logs par agent d'une ressource connectée.\n\nRéservé aux VM, containers et leurs scale sets : CCP installe un agent dans chaque machine (Linux avec systemd). Les logs ingérés sont payants. Les métriques continuent dans tous les cas.",
    "Install the logs agent, or remove it":
        "Installer l'agent de logs, ou le retirer",
    "{resource} is not connected to this workspace: `cetic monitor source connect` first.":
        "{resource} n'est pas connectée à cet espace : `cetic monitor source connect` d'abord.",
    "Agent logs are not available yet.":
        "Les logs par agent ne sont pas encore disponibles.",
    "Agent logs not offered for {resource}. {reason}":
        "Logs par agent non proposés pour {resource}. {reason}",
    "Logs already off: {resource}":
        "Logs déjà coupés : {resource}",
    "Estimate: {volume} GB/month, about {cost} € per month.":
        "Estimation : {volume} Go/mois, soit environ {cost} € par mois.",
    "Install the logs agent in {resource}?":
        "Installer l'agent de logs dans {resource} ?",
    "Logs on: {resource} ({state})":
        "Logs activés : {resource} ({state})",
    "Logs off: {resource} ({state})":
        "Logs coupés : {resource} ({state})",
}
