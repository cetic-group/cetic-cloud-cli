"""French messages for cetic/commands/bucket_versioning.py."""

MESSAGES: dict[str, str] = {
    "Do not ask to confirm a shorter retention or taking over a versioning set "
    "outside the platform":
        "Ne demande pas de confirmer une durée raccourcie ou la prise en charge d'un "
        "versionnage posé hors plateforme",
    "Enabled": "Activé",
    "Suspended": "Suspendu",
    "Not enabled": "Non activé",
    "Set outside the platform": "Posé hors plateforme",
    "Pending": "En attente",
    "Applied": "Appliqué",
    "Not applied": "Non appliqué",
    "Bucket versioning (suspend, never disable)":
        "Versionnage d'un bucket (suspendre, jamais désactiver)",
    "Show the versioning state of the bucket.": "Affiche l'état du versionnage du bucket.",
    "Enable versioning (or resume it if suspended).":
        "Active le versionnage (ou le reprend s'il est suspendu).",
    "Suspend versioning: no new versions, the old ones stay.\n\nThe retention is not changed.":
        "Suspend le versionnage : plus de nouvelles versions, les anciennes restent.\n\n"
        "La durée de conservation n'est pas modifiée.",
    "Change the retention of noncurrent versions, without changing the state.\n\n"
    "A suspended bucket stays suspended.":
        "Change la durée de conservation des versions anciennes, sans changer l'état.\n\n"
        "Un bucket suspendu reste suspendu.",
    "Versioning": "Versionnage",
    "Retention of noncurrent versions": "Conservation des versions anciennes",
    "Synchronization": "Synchronisation",
    "Bucket UUID": "UUID du bucket",
    "Retention of noncurrent versions, in days (default: current value, otherwise 30)":
        "Conservation des versions anciennes, en jours (défaut : valeur en place, sinon 30)",
    "Versioning enabled.": "Versionnage activé.",
    "Versioning suspended.": "Versionnage suspendu.",
    "Retention of noncurrent versions, in days": "Conservation des versions anciennes, en jours",
    "This versioning was set outside the platform: its noncurrent versions may be kept "
    "without limit. Taking it over sets a retention of {days} days, and noncurrent "
    "versions older than {days} days will be erased. Continue?":
        "Ce versionnage a été posé hors de la plateforme : ses versions anciennes sont "
        "peut-être gardées sans limite. Sa prise en charge pose une conservation de {days} "
        "jours, et les versions anciennes de plus de {days} jours seront effacées. Continuer ?",
    "Shorten the retention from {before} to {days} days? "
    "Noncurrent versions older than {days} days will be erased.":
        "Raccourcir la conservation de {before} à {days} jours ? "
        "Les versions anciennes de plus de {days} jours seront effacées.",
    "The setting is stored but not applied yet: the platform retries on its own. "
    "`cetic bucket versioning show` to follow.":
        "Le réglage est enregistré mais pas encore appliqué : la plateforme réessaie "
        "d'elle-même. `cetic bucket versioning show` pour suivre.",
    "The setting is not confirmed: check with `cetic bucket versioning show` before "
    "running again.":
        "Le réglage n'est pas confirmé : vérifiez avec `cetic bucket versioning show` "
        "avant de relancer.",
    "This bucket was never versioned: enable it with "
    "`cetic bucket versioning enable --noncurrent-days N`.":
        "Ce bucket n'a jamais été versionné : activez-le avec "
        "`cetic bucket versioning enable --noncurrent-days N`.",
    "Retention of noncurrent versions: {days} days.":
        "Conservation des versions anciennes : {days} jours.",
    "Error: {detail}": "Erreur : {detail}",
    "{count} days": "{count} jours",
    "Being applied: `cetic bucket versioning show` to follow.":
        "Application en cours : `cetic bucket versioning show` pour suivre.",
    "Versioning set outside the platform. Taking it over (first `enable` or `suspend`) "
    "sets a retention of noncurrent versions ({days} days by default) and erases the "
    "oldest ones.":
        "Versionnage posé hors de la plateforme. Sa prise en charge (premier `enable` ou "
        "`suspend`) pose une conservation des versions anciennes ({days} jours par défaut) "
        "et efface les plus anciennes.",
}
