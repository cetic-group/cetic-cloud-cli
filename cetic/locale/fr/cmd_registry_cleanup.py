"""French messages for cetic/commands/_registry_cleanup.py."""

MESSAGES: dict[str, str] = {
    'Scheduled image cleanup (schedules, runs, trash)':
        'Nettoyage planifié des images (planifications, passages, corbeille)',
    'Error {status}: {detail}':
        'Erreur {status} : {detail}',
    'response without detail':
        'réponse sans détail',
    'Error: {message}':
        'Erreur : {message}',
    'No cleanup schedule "{ref}" on this registry.':
        'Aucune planification de nettoyage « {ref} » sur cette registry.',
    'everything that matches':
        'tout ce qui correspond',
    'older than {days} d':
        'plus ancien que {days} j',
    'keep the {count} most recent':
        'garder les {count} plus récents',
    'none (on demand only)':
        'aucun (à la demande seulement)',
    'yes':
        'oui',
    'no':
        'non',
    '--origine must be one of {values}.':
        '--origine attendu parmi {values}.',
    'List the cleanup schedules of a registry (4 at most).':
        "Liste les planifications de nettoyage d'une registry (4 au plus).",
    'Schedules':
        'Planifications',
    'on demand':
        'à la demande',
    'Cleanup schedules ({count})':
        'Planifications de nettoyage ({count})',
    'Slot':
        'Créneau',
    'Name':
        'Nom',
    'Repositories':
        'Dépôts',
    'Criterion':
        'Critère',
    'Enabled':
        "Activé",
    'Last dispatch':
        'Dernier envoi',
    'Details of a schedule.':
        "Détail d'une planification.",
    'Schedule':
        'Planification',
    'Schedule {name}':
        'Planification {name}',
    'Create a cleanup schedule.\n\n⚠️ A scheduled run (cron) condemns the targeted images WITHOUT a prior simulation: simulate the schedule before giving it a cron. Condemned images go to the trash (grace period of the registry) and can be restored until then.':
        "Crée une planification de nettoyage.\n\n⚠️ Une exécution planifiée (cron) condamne les images visées SANS simulation préalable : simulez la planification avant de lui donner un cron. Les images condamnées vont dans la corbeille (délai de grâce de la registry) et restent restaurables d'ici là.",
    'Name (unique in the registry)':
        'Nom (unique dans la registry)',
    'Repository pattern, wildcards * ? (repeat, 10 at most)':
        'Motif de dépôt, jokers * ? (répéter, 10 au plus)',
    'Tag pattern, wildcards * ? (repeat, 10 at most)':
        'Motif de tag, jokers * ? (répéter, 10 au plus)',
    'Days (older_than_days) or number of images kept (keep_last_n); omitted for all':
        "Jours (older_than_days) ou nombre d'images gardées (keep_last_n) ; absent pour all",
    '5-field cron in UTC; omitted: on-demand runs only':
        'Cron 5 champs en UTC ; absent : exécution à la demande seulement',
    'Initial state':
        'État initial',
    'Schedule created: {name} (slot {slot})':
        'Planification créée : {name} (créneau {slot})',
    'Update a schedule (only the given fields are sent).\n\nChanging `--critere` (other than `all`) without `--valeur` is refused by the API. After a change of patterns, criterion or value, `run` requires a new simulation.':
        "Modifie une planification (seuls les champs fournis sont envoyés).\n\nChanger `--critere` (hors `all`) sans `--valeur` est refusé par l'API. Après un changement de motifs, de critère ou de valeur, `run` exige une nouvelle simulation.",
    'New name':
        'Nouveau nom',
    'Repository pattern (repeat); REPLACES the list':
        'Motif de dépôt (répéter) ; REMPLACE la liste',
    'Tag pattern (repeat); REPLACES the list':
        'Motif de tag (répéter) ; REMPLACE la liste',
    'New value of the criterion':
        'Nouvelle valeur du critère',
    'New cron (5 fields, UTC)':
        'Nouveau cron (5 champs, UTC)',
    'Remove the cron: on-demand runs only':
        'Retire le cron : exécution à la demande seulement',
    'Enable/disable':
        'Active/désactive',
    '--cron and --no-cron are mutually exclusive.':
        '--cron et --no-cron sont incompatibles.',
    'No change requested.':
        'Aucune modification demandée.',
    'Schedule updated: {name}':
        'Planification mise à jour : {name}',
    'Delete a schedule. Its runs and the trash are kept: the images pending in the trash will still be deleted when the grace period ends (restore them before), and the exclusions of the images restored by this schedule no longer apply.':
        "Supprime une planification. Ses passages et la corbeille sont conservés : les images en attente dans la corbeille seront quand même supprimées à l'échéance du délai de grâce (les restaurer avant), et les exclusions des images restaurées par cette planification ne s'appliquent plus.",
    'Delete schedule {name}?':
        'Supprimer la planification {name} ?',
    'Schedule deleted (history and trash kept).':
        'Planification supprimée (historique et corbeille conservés).',
    'The images still pending in the trash will be deleted when the grace period ends: restore them before ({command}).':
        "Les images encore en attente dans la corbeille seront supprimées à l'échéance du délai de grâce : restaurez-les avant ({command}).",
    'Simulation requested (status {status}, task {task}).':
        'Simulation demandée (statut {status}, tâche {task}).',
    'Run requested (status {status}, task {task}).':
        'Exécution demandée (statut {status}, tâche {task}).',
    'Result:':
        'Résultat :',
    'Simulate the schedule: count the targeted images, condemn nothing.':
        'Simule la planification : compte les images visées, ne condamne rien.',
    'Run now: the targeted images go to the trash.\n\nThe API requires a successful simulation of this schedule on its current rules (patterns, criterion, retention rules of the registry) and an enabled schedule (409 otherwise).':
        "Exécute maintenant : les images visées vont dans la corbeille.\n\nL'API exige une simulation réussie de cette planification sur ses règles actuelles (motifs, critère, règles de conservation de la registry) et une planification activée (409 sinon).",
    'Run schedule {name}? The targeted images will go to the trash.':
        'Exécuter la planification {name} ? Les images visées iront dans la corbeille.',
    'Runs of a single schedule (ignores --origine)':
        "Passages d'une seule planification (ignore --origine)",
    'nettoyage (default here) | retention | tout':
        'nettoyage (défaut ici) | retention | tout',
    'Filter on the status':
        'Filtre sur le statut',
    '200 at most':
        '200 au plus',
    'Runs (simulations, executions), most recent first.\n\n`--origine` is always sent: without it, the API only returns the runs of the retention rules (`retention`).':
        "Passages (simulations, exécutions), du plus récent au plus ancien.\n\n`--origine` est toujours envoyé : sans lui, l'API ne rend que les passages des règles de rétention (`retention`).",
    'Runs':
        'Passages',
    'Runs ({count})':
        'Passages ({count})',
    'Start':
        'Début',
    'Schedule / origin':
        'Planification / origine',
    'Status':
        'Statut',
    'Triggered by':
        'Déclenché par',
    'Tags evaluated':
        'Tags évalués',
    'Tags targeted':
        'Tags visés',
    'Reclaimable':
        'Libérable',
    'Error':
        'Erreur',
    'deleted on {date}':
        'supprimée le {date}',
    'restored (exclusion active)':
        'restaurée (exclusion active)',
    'restored (exclusion lifted)':
        'restaurée (exclusion levée)',
    'restored':
        'restaurée',
    'pending (deletion after {date})':
        'en attente (suppression après {date})',
    'Trash: condemned images, most recent first.\n\n`--origine` is always sent: without it, the API only returns the condemnations of the retention rules (`retention`).':
        "Corbeille : images condamnées, plus récentes d'abord.\n\n`--origine` est toujours envoyé : sans lui, l'API ne rend que les condamnations des règles de rétention (`retention`).",
    'Only the images neither deleted nor restored':
        'Seulement les images ni supprimées ni restaurées',
    '500 at most':
        '500 au plus',
    'Trash':
        'Corbeille',
    'Trash ({count})':
        'Corbeille ({count})',
    'Size':
        'Taille',
    'Reason':
        'Raison',
    'State':
        'État',
    'Restore an image from the trash as long as it is not deleted.':
        "Restaure une image de la corbeille tant qu'elle n'est pas supprimée.",
    'Trash entry':
        'Ligne de la corbeille',
    'Restore':
        'Restauration',
    'Image restored ({date}).':
        'Image restaurée ({date}).',
    'Lift the exclusion of a restored image (it can be condemned again).\n\nThe mechanism that condemned it (its schedule, or the retention rules) may condemn it again at its next run, into the trash with the grace period.':
        "Lève l'exclusion d'une image restaurée (de nouveau condamnable).\n\nLe mécanisme qui l'avait condamnée (sa planification, ou les règles de rétention) pourra de nouveau la condamner à son prochain passage, dans la corbeille avec le délai de grâce.",
    'Restored trash entry':
        'Ligne restaurée de la corbeille',
    'Lift the exclusion? The image may be condemned again at the next run.':
        "Lever l'exclusion ? L'image pourra de nouveau être condamnée au prochain passage.",
    'Exclusion lifted for {image} ({state}).':
        'Exclusion levée pour {image} ({state}).',
}
