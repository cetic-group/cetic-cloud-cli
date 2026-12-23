"""Messages d'aide à la connexion, partagés par toutes les commandes.

Le login par e-mail et mot de passe n'existe plus dans la CLI :
les messages ne doivent plus renvoyer vers
`cetic auth login` sans option, qui échoue toujours.
"""
from __future__ import annotations

from cetic.i18n import tr

CONNEXION = tr(
    "`cetic auth login --sso github|google`, `cetic auth login --api-key` "
    "or the `CCP_API_KEY` variable"
)

NON_AUTHENTIFIE = tr("Not authenticated: log in with {how}.").format(how=CONNEXION)
