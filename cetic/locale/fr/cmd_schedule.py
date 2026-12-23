"""French messages for cetic/commands/schedule.py."""

MESSAGES: dict[str, str] = {
    "Start/stop scheduler for CETIC Cloud resources":
        "Planificateur marche/arrêt des ressources CETIC Cloud",
    "Invalid day: {token}. Expected mon|tue|wed|thu|fri|sat|sun or 0..6 (0=Monday).":
        "Jour invalide : {token}. Attendu mon|tue|wed|thu|fri|sat|sun ou 0..6 (0=lundi).",
    "Invalid hour: {token}. Expected an integer 0..24.":
        "Heure invalide : {token}. Attendu un entier 0..24.",
    "Hour out of range: {value}. Expected 0..24 (whole hour).":
        "Heure hors bornes : {value}. Attendu 0..24 (heure pleine).",
    "Invalid window: {spec}. Expected format 'DAY:HOUR-DAY:HOUR' (e.g. 'fri:20-mon:08').":
        "Fenêtre invalide : {spec}. Format attendu 'JOUR:HEURE-JOUR:HEURE' "
        "(ex : 'fri:20-mon:08').",
    "No node pool named '{pool}' in cluster {cluster}.":
        "Aucun node pool nommé '{pool}' dans le cluster {cluster}.",
    "Several node pools named '{pool}' ({count}). Use the UUID.":
        "Plusieurs node pools nommés '{pool}' ({count}). Utilisez l'UUID.",
    "No target: give exactly one of --vm / --container / --scale-set / --vm-scale-set / "
    "--ccks-node-pool / --db-instance.":
        "Aucune cible : précisez exactement une de --vm / --container / --scale-set / "
        "--vm-scale-set / --ccks-node-pool / --db-instance.",
    "Several targets: a single resource per schedule (mutually exclusive flags).":
        "Cibles multiples : une seule ressource par planning (flags mutuellement exclusifs).",
    "{flag} expects a YYYY-MM-DD date (got: {value}).":
        "{flag} attend une date AAAA-MM-JJ (reçu : {value}).",
    "--for expects a number followed by w (weeks) or m (months), e.g. 4m (got: {value}).":
        "--for attend un nombre suivi de w (semaines) ou m (mois), ex : 4m (reçu : {value}).",
    "--for and --ends-on are mutually exclusive.": "--for et --ends-on sont exclusifs.",
    "--no-start and --starts-on are mutually exclusive.":
        "--no-start et --starts-on sont exclusifs.",
    "--no-end excludes --ends-on and --for.": "--no-end est exclusif de --ends-on et --for.",
    "--for: unknown start date.": "--for : date de départ inconnue.",
    "The end date must follow the start date.": "La date de fin doit suivre la date de début.",
    "the platform did not record the validity period "
    "(feature not yet available on this platform).":
        "la plateforme n'a pas enregistré la période de validité "
        "(fonctionnalité pas encore disponible sur cette plateforme).",
    "ended ({end})": "terminé ({end})",
    "ended": "terminé",
    "from {start}": "à partir du {start}",
    "until {end}": "jusqu'au {end}",
    "Access denied: insufficient permissions (action schedules:*).":
        "Accès refusé : droits insuffisants (action schedules:*).",
    "Schedule or target resource not found.": "Planning ou ressource cible introuvable.",
    "Schedule quota reached. Delete a schedule or raise the quota.":
        "Quota de plannings atteint. Supprimez un planning ou augmentez le quota.",
    "Server error ({status}). Try again later.":
        "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}": "Erreur HTTP {status}",
    "Error: {message}": "Erreur : {message}",
    "{amount} €/month": "{amount} €/mois",
    "List the schedules of the current organization (ON/OFF state and estimated cost).":
        "Liste les plannings de l'organisation courante (état ON/OFF et coût estimé).",
    "Schedules ({count})": "Plannings ({count})",
    "Name": "Nom",
    "Type": "Type",
    "Target": "Cible",
    "State": "État",
    "Enabled": "Activé",
    "OFF windows": "Fenêtres OFF",
    "Period": "Période",
    "Estimated cost": "Coût estimé",
    "yes": "oui",
    "no": "non",
    "Details of a schedule (current ON/OFF state, windows, estimated cost).":
        "Détail d'un planning (état courant ON/OFF, fenêtres, coût estimé).",
    "Schedule {name}": "Planification {name}",
    "Create a start/stop schedule for a resource.\n\n"
    "The target is set at creation (a single resource, exclusive flags). The "
    "windows describe the intervals when the resource is STOPPED; it is "
    "RUNNING outside them.\n\n"
    "Examples:\n\n"
    "    cetic schedule create night-vm --vm web-01 --off \"mon:22-tue:07\" "
    "--off \"tue:22-wed:07\"\n\n"
    "    cetic schedule create weekend --vm-scale-set fleet "
    "--off \"fri:20-mon:08\" --timezone Europe/Paris\n\n"
    "    cetic schedule create night-pool --ccks-node-pool prod gpu --off \"mon:20-tue:08\"\n\n"
    "    cetic schedule create mondays --vm web-01 --off \"mon:08-mon:20\" --for 4m":
        "Crée un planning marche/arrêt pour une ressource.\n\n"
        "La cible est fixée à la création (une seule ressource, flags exclusifs). Les "
        "fenêtres décrivent les intervalles où la ressource est ÉTEINTE ; elle est "
        "ALLUMÉE en dehors.\n\n"
        "Exemples :\n\n"
        "    cetic schedule create nuit-vm --vm web-01 --off \"mon:22-tue:07\" "
        "--off \"tue:22-wed:07\"\n\n"
        "    cetic schedule create weekend --vm-scale-set fleet "
        "--off \"fri:20-mon:08\" --timezone Europe/Paris\n\n"
        "    cetic schedule create nuit-pool --ccks-node-pool prod gpu "
        "--off \"mon:20-tue:08\"\n\n"
        "    cetic schedule create lundis --vm web-01 --off \"mon:08-mon:20\" --for 4m",
    "Schedule name (unique in the organization).":
        "Nom du planning (unique dans l'organisation).",
    "Target: virtual machine (ID or name).": "Cible : machine virtuelle (ID ou nom).",
    "Target: container (ID or name).": "Cible : container (ID ou nom).",
    "Target: container scale set (ID or name).": "Cible : container scale set (ID ou nom).",
    "Target: VM scale set (ID or name).": "Cible : VM scale set (ID ou nom).",
    "Target: Kubernetes node pool (cluster then pool, ID or name).":
        "Cible : pool de nœuds Kubernetes (cluster puis pool, ID ou nom).",
    "Target: managed database instance (UUID).":
        "Cible : instance de base de données managée (UUID).",
    "Weekly OFF window 'DAY:HOUR-DAY:HOUR' (repeatable, at least one). "
    "E.g. --off 'fri:20-mon:08'.":
        "Fenêtre OFF hebdomadaire 'JOUR:HEURE-JOUR:HEURE' (répétable, au moins une). "
        "Ex : --off 'fri:20-mon:08'.",
    "IANA time zone (e.g. Africa/Abidjan). Default: Europe/Paris.":
        "Fuseau IANA (ex : Africa/Abidjan). Par défaut : Europe/Paris.",
    "Create the schedule disabled (no transition applied).":
        "Crée le planning inactif (aucune transition appliquée).",
    "First day (included) the schedule applies. Before it: resource running.":
        "Premier jour (inclus) où le planning s'applique. Avant : ressource allumée.",
    "Last day (included). Then the resource is restarted and the schedule ended.":
        "Dernier jour (inclus). Ensuite la ressource est rallumée et le planning terminé.",
    "Duration from --starts-on (or today): 6w (weeks) or 4m (months).":
        "Durée à partir de --starts-on (ou d'aujourd'hui) : 6w (semaines) ou 4m (mois).",
    "Error: {reason} The schedule was not created.":
        "Erreur : {reason} Le planning n'a pas été créé.",
    "Error: {reason} Schedule {id} was created WITHOUT a period: "
    "delete it (`cetic schedule delete`).":
        "Erreur : {reason} Le planning {id} a été créé SANS période : "
        "supprimez-le (`cetic schedule delete`).",
    "Schedule created: [bold]{name}[/bold] ([dim]{id}[/dim]), target {type} {target}":
        "Planning créé : [bold]{name}[/bold] ([dim]{id}[/dim]), cible {type} {target}",
    "Period: {period}": "Période : {period}",
    "Update a schedule (name, windows, time zone, period).\n\n"
    "To enable or disable a schedule, use `cetic schedule enable|disable`. The "
    "target of a schedule cannot be changed (create a new one). To restart an "
    "ended schedule: push back its end (--ends-on DATE, --no-end, or a new "
    "duration counted from today: --no-start --for 4m) then "
    "`cetic schedule enable`. On its own, --for starts from the stored start date.":
        "Modifie un planning (nom, fenêtres, fuseau, période).\n\n"
        "Pour activer ou désactiver un planning, utilisez `cetic schedule enable|disable`. "
        "La cible d'un planning ne peut pas être changée (créez-en un nouveau). Pour "
        "relancer un planning terminé : repoussez sa fin (--ends-on DATE, --no-end, ou "
        "une nouvelle durée comptée d'aujourd'hui : --no-start --for 4m) puis "
        "`cetic schedule enable`. Seul, --for part de la date de début enregistrée.",
    "New name.": "Nouveau nom.",
    "Replace ALL the OFF windows (repeatable). Without this argument, windows are unchanged.":
        "Remplace TOUTES les fenêtres OFF (répétable). Sans cet argument, fenêtres inchangées.",
    "New IANA time zone.": "Nouveau fuseau IANA.",
    "New first day (included).": "Nouveau premier jour (inclus).",
    "New last day (included).": "Nouveau dernier jour (inclus).",
    "New end: duration from --starts-on (or today), e.g. 4m, 6w.":
        "Nouvelle fin : durée à partir de --starts-on (ou d'aujourd'hui), ex : 4m, 6w.",
    "Remove the start date.": "Retire la date de début.",
    "Remove the end date.": "Retire la date de fin.",
    "Nothing to change (use --name, --off, --timezone or a period option).":
        "Rien à modifier (utilisez --name, --off, --timezone ou une option de période).",
    "The other changes were applied.": "Les autres modifications ont été appliquées.",
    "Error: {reason} {others}": "Erreur : {reason} {others}",
    "Schedule [bold]{name}[/bold] updated.": "Planning [bold]{name}[/bold] mis à jour.",
    "Delete a schedule (the target resource is restarted).":
        "Supprime un planning (la ressource cible est rallumée).",
    "Skip the confirmation.": "Ne demande pas de confirmation.",
    "Delete schedule {name}? The target resource will be restarted.":
        "Supprimer le planning {name} ? La ressource cible sera rallumée.",
    "Schedule deleted.": "Planning supprimé.",
    "Enable a schedule (start/stop transitions resume).":
        "Active un planning (les transitions marche/arrêt reprennent).",
    "Schedule [bold]{name}[/bold] enabled.": "Planning [bold]{name}[/bold] activé.",
    "Disable a schedule (no transition applied; the resource state is frozen).":
        "Désactive un planning (aucune transition appliquée ; état de la ressource figé).",
    "Schedule [bold]{name}[/bold] disabled.": "Planning [bold]{name}[/bold] désactivé.",
}
