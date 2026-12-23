"""French messages for cetic/commands/email.py."""

MESSAGES: dict[str, str] = {
    "Hosted email: domains, addresses and aliases":
        "Messagerie hébergée : domaines, adresses et alias",
    "Email domains": "Domaines de messagerie",
    "Addresses (mailboxes)": "Adresses (boîtes aux lettres)",
    "App tokens of an address": "Jetons d'application d'une adresse",
    "Aliases (redirections without a mailbox)": "Alias (redirections sans boîte)",
    "yes": "oui",
    "no": "non",
    "List the email domains of the organization.":
        "Liste les domaines de messagerie de l'organisation.",
    "Declare a domain. The name is reserved, nothing is routed right away.\n\n"
    "Then publish the ownership TXT record (`cetic email domain show`) "
    "and run `cetic email domain verify`.":
        "Déclare un domaine. Le nom est réservé, rien n'est routé tout de suite.\n\n"
        "Il faut ensuite publier le TXT de possession (`cetic email domain show`), "
        "puis lancer `cetic email domain verify`.",
    "Domain sheet: DNS records to create, their state, and the "
    "configuration to copy into an email client.":
        "Fiche d'un domaine : enregistrements DNS à poser, leur état, et la "
        "configuration à recopier dans un logiciel de messagerie.",
    "Check the ownership TXT record and activate the domain. Safe to run again.":
        "Constate le TXT de possession et active le domaine. Rejouable sans risque.",
    "Check the state of the zone records again and show the updated sheet.\n\n"
    "Use it right after publishing the records at the DNS provider.":
        "Re-constate l'état des enregistrements de la zone et rend la fiche à jour.\n\n"
        "À utiliser juste après avoir publié les enregistrements chez l'hébergeur DNS.",
    "Delete a domain. Refused while it holds addresses or aliases.":
        "Supprime un domaine. Refusé tant qu'il porte des adresses ou des alias.",
    "List the addresses of the organization.": "Liste les adresses de l'organisation.",
    "Mailbox password": "Mot de passe de la boîte",
    "Create a mailbox on a verified domain.\n\n"
    "The password is prompted for (masked input) or read from standard input, "
    "never passed as an argument. 12 characters minimum.":
        "Crée une boîte aux lettres sur un domaine vérifié.\n\n"
        "Le mot de passe est demandé interactivement (saisie masquée) ou lu sur "
        "l'entrée standard, jamais passé en argument. Minimum 12 caractères.",
    'Address sheet, with the "Client configuration" block.':
        "Fiche d'une adresse, avec le bloc « Configuration client ».",
    "Modify a mailbox. Only the fields provided are sent.":
        "Modifie une boîte. Seuls les champs fournis sont envoyés.",
    "New mailbox password": "Nouveau mot de passe de la boîte",
    "Reset the password of a mailbox.\n\n"
    "A reset, not a change: the platform does not know the current password. "
    "Input is masked, or read from standard input, never passed as a command argument.":
        "Remet le mot de passe d'une boîte.\n\n"
        "Remise et non changement : la plateforme ne connaît pas le mot de passe "
        "courant. La saisie est masquée, ou lue sur l'entrée standard, jamais en "
        "argument de commande.",
    "Delete an address AND the content of its mailbox. Irreversible.":
        "Supprime une adresse ET le contenu de sa boîte. Irréversible.",
    "List the app tokens of an address, never their value.":
        "Liste les jetons d'application d'une adresse, jamais leur valeur.",
    "Create an app token and show its value, only once.\n\n"
    "A token authenticates a program (backup, printer, business application) on "
    "IMAP/SMTP without handing it the mailbox password, and can be revoked on its "
    "own. The value can never be read again: copy it now.":
        "Crée un jeton d'application et affiche sa valeur, une seule fois.\n\n"
        "Un jeton authentifie un programme (sauvegarde, imprimante, application "
        "métier) en IMAP/SMTP sans lui confier le mot de passe de la boîte, et se "
        "révoque isolément. La valeur n'est jamais relisible : recopiez-la maintenant.",
    "Revoke a token. The program holding it loses access at its next call.":
        "Révoque un jeton. Le programme qui le porte perd l'accès au prochain appel.",
    "List the aliases of the organization.": "Liste les alias de l'organisation.",
    "Create an alias: one source address, N destinations, no storage.":
        "Crée un alias : une adresse source, N destinations, aucun stockage.",
    "Modify an alias. Only the fields provided are sent.\n\n"
    "⚠️ `--to` REPLACES the destinations: passing only one removes the others.":
        "Modifie un alias. Seuls les champs fournis sont envoyés.\n\n"
        "⚠️ `--to` REMPLACE les destinations : n'en passer qu'une retire les autres.",
    "Delete an alias. Mail stops being redirected immediately.":
        "Supprime un alias. Le courrier cesse aussitôt d'être redirigé.",
    "{size} B": "{size} o",
    "{size} GB": "{size} Go",
    "{size} MB": "{size} Mo",
    "No email domain '{value}'.": "Aucun domaine de messagerie '{value}'.",
    "No address '{value}'.": "Aucune adresse '{value}'.",
    "No alias '{value}'.": "Aucun alias '{value}'.",
    "DNS records expected in the domain zone":
        "Enregistrements DNS attendus dans la zone du domaine",
    "Client configuration": "Configuration client",
    "Domain name, e.g. example.com": "Nom de domaine, ex. exemple.com",
    "UUID or name of the domain": "UUID ou nom du domaine",
    "Domain deleted.": "Domaine supprimé.",
    "Only return the addresses of this domain (UUID or name).":
        "Ne rendre que les adresses de ce domaine (UUID ou nom).",
    "Full address, e.g. contact@example.com": "Adresse complète, ex. contact@exemple.com",
    "Reserved space, in GB (1 to 1024). Omitted: platform default.":
        "Espace réservé, en Go (1 à 1024). Omis : défaut plateforme.",
    "What this mailbox is for.": "À quoi sert cette boîte.",
    'Display name of the sender, e.g. "Sales team".':
        "Nom affiché en expéditeur, ex. « Service commercial ».",
    "IMAP access (enabled by default).": "Accès IMAP (activé par défaut).",
    "POP3 access (disabled by default: POP3 downloads and deletes).":
        "Accès POP3 (désactivé par défaut : POP3 rapatrie et efface).",
    "UUID or address": "UUID ou adresse",
    "Enable or disable the mailbox. Disabled, it is still billed "
    "(the space stays reserved).":
        "Active ou coupe la boîte. Coupée, elle reste facturée (l'espace reste réservé).",
    "Reserved space, in GB.": "Espace réservé, en Go.",
    "Forward destination (repeatable). ⚠️ REPLACES the existing list.":
        "Destination de renvoi (répétable). ⚠️ REMPLACE la liste existante.",
    "Disable forwarding.": "Coupe le renvoi.",
    "Keep a copy in the mailbox (yes by default). Without a copy, "
    "a destination error loses the mail for good.":
        "Conserver une copie dans la boîte (par défaut oui). Sans copie, "
        "une erreur de destination fait perdre le courrier définitivement.",
    "Force a password change at the next login.":
        "Impose le changement de mot de passe à la prochaine connexion.",
    "Address deleted.": "Adresse supprimée.",
    "What this token is for; without it, nobody will dare revoke it.":
        "À quoi sert ce jeton ; sans cela, personne n'osera le révoquer.",
    "Restrict the token to this range (repeatable), e.g. 203.0.113.7/32.":
        "Restreint le jeton à cette plage (répétable), ex. 203.0.113.7/32.",
    "UUID of the token (see token list)": "UUID du jeton (cf. token list)",
    "Token revoked.": "Jeton révoqué.",
    "Only return the aliases of this domain (UUID or name).":
        "Ne rendre que les alias de ce domaine (UUID ou nom).",
    "Address of the alias, e.g. contact@example.com. A catch-all "
    "('*@example.com') must be quoted for the shell.":
        "Adresse de l'alias, ex. contact@exemple.com. Un attrape-tout "
        "('*@exemple.com') doit être entre guillemets pour le shell.",
    "Destination (repeatable). Can be external (Gmail, partner).":
        "Destination (répétable). Peut être externe (Gmail, partenaire).",
    "Catch-all: receives everything that has no address of its own.":
        "Attrape-tout : capte tout ce qui n'a pas d'adresse propre.",
    "UUID or address of the alias": "UUID ou adresse de l'alias",
    "Destination (repeatable). ⚠️ REPLACES the existing list.":
        "Destination (répétable). ⚠️ REMPLACE la liste existante.",
    "Alias deleted.": "Alias supprimé.",
    "The zone exceeds the 10 SPF DNS lookups: the value is right, "
    "but SPF returns an error for the whole domain.":
        "La zone dépasse les 10 recherches DNS de SPF : la valeur est bonne, "
        "mais SPF répond en erreur pour tout le domaine.",
    "platform": "plateforme",
    "Copy it now: this value cannot be read afterwards.":
        "Recopiez-le maintenant : cette valeur n'est plus lisible ensuite.",
    "A mailbox password can be tried directly on IMAP/SMTP, which are "
    "exposed to the Internet without application rate limiting.":
        "Une boîte s'éprouve directement sur IMAP/SMTP, exposés à "
        "Internet et sans limitation applicative.",
    "Name": "Nom",
    "Value": "Valeur",
    "Server (MX)": "Serveur (MX)",
    "Priority": "Priorité",
    "State": "État",
    "Purpose": "À quoi ça sert",
    "Incoming": "Réception",
    "Outgoing": "Envoi",
    "Role": "Rôle",
    "Protocol": "Protocole",
    "Server": "Serveur",
    "Port": "Port",
    "Security": "Sécurité",
    "Email domains ({count})": "Domaines de messagerie ({count})",
    "Domain": "Domaine",
    "Status": "Statut",
    "Addresses": "Adresses",
    "Aliases": "Alias",
    "Verified at": "Vérifié le",
    "Managed by Terraform": "Piloté par Terraform",
    "Domain declared: [bold]{id}[/bold] (status: {status})":
        "Domaine déclaré : [bold]{id}[/bold] (statut : {status})",
    "Domain {name}": "Domaine {name}",
    "Domain [bold]{name}[/bold]: status {status}":
        "Domaine [bold]{name}[/bold] : statut {status}",
    "State checked again: status {status}": "État relu : statut {status}",
    "Addresses ({count})": "Adresses ({count})",
    "Address": "Adresse",
    "Quota": "Quota",
    "Usage": "Occupation",
    "Enabled": "Activé",
    "Forward": "Renvoi",
    "Managed by": "Géré par",
    "Address created: [bold]{address}[/bold]": "Adresse créée : [bold]{address}[/bold]",
    "Address {address}": "Adresse {address}",
    "Usage is a periodic reading, not a live measurement.":
        "L'occupation est un relevé périodique, pas une mesure en direct.",
    "--forward and --no-forward are mutually exclusive.":
        "--forward et --no-forward sont exclusifs.",
    "Nothing to modify.": "Rien à modifier.",
    "Address updated: [bold]{address}[/bold]": "Adresse mise à jour : [bold]{address}[/bold]",
    "Password reset for [bold]{address}[/bold].":
        "Mot de passe remis pour [bold]{address}[/bold].",
    "App tokens of {address} ({count})": "Jetons d'application de {address} ({count})",
    "Allowed IPs": "IP autorisées",
    "Created at": "Créé le",
    "Token created for [bold]{address}[/bold]:": "Jeton créé pour [bold]{address}[/bold] :",
    "Aliases ({count})": "Alias ({count})",
    "Alias": "Alias",
    "Destinations": "Destinations",
    "Catch-all": "Attrape-tout",
    "Comment": "Commentaire",
    "Alias created: [bold]{address}[/bold] → {destinations}":
        "Alias créé : [bold]{address}[/bold] → {destinations}",
    "Alias updated: [bold]{address}[/bold]": "Alias mis à jour : [bold]{address}[/bold]",
    "Error: {message}": "Erreur : {message}",
    "Example:": "Exemple :",
    "Records to publish: cetic email domain show {name}":
        "Enregistrements à publier : cetic email domain show {name}",
    "Delete the domain {name}?": "Supprimer le domaine {name} ?",
    "Email client settings: cetic email account show {address}":
        "Paramètres du logiciel de messagerie : cetic email account show {address}",
    "Delete the address {address} and all the mail it holds? "
    "There is no recycle bin.":
        "Supprimer l'adresse {address} et tout le courrier qu'elle contient ? "
        "Il n'y a pas de corbeille.",
    "The identifier returned here is indicative; before any revocation, "
    "list: cetic email account token list {address}":
        "L'identifiant rendu ici est indicatif ; avant toute révocation, "
        "listez : cetic email account token list {address}",
    "Revoke the token {token} of {address}?": "Révoquer le jeton {token} de {address} ?",
    "Delete the alias {address}?": "Supprimer l'alias {address} ?",
    "No password received on standard input.":
        "Aucun mot de passe reçu sur l'entrée standard.",
    "Password too short: {min} characters minimum.":
        "Mot de passe trop court : {min} caractères minimum.",
}
