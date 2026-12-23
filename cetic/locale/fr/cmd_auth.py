"""French messages for cetic/commands/auth.py."""

MESSAGES: dict[str, str] = {
    'CETIC Cloud authentication':
        'Authentification CETIC Cloud',
    'Log in to CETIC Cloud: stores the credential locally.\n\n[cyan]--sso github|google[/cyan]: opens the browser (an ephemeral local server collects the token, like `gh`). [cyan]--api-key[/cyan]: stores an API key created in the console. The [cyan]CCP_API_KEY[/cyan] variable, when set, takes precedence over the stored credential.':
        "Connexion à CETIC Cloud : stocke l'identifiant localement.\n\n[cyan]--sso github|google[/cyan] : ouvre le navigateur (un serveur local éphémère récupère le jeton, façon `gh`). [cyan]--api-key[/cyan] : enregistre une clé d'API créée dans la console. La variable [cyan]CCP_API_KEY[/cyan], si elle est définie, prime sur l'identifiant enregistré.",
    'Log in through an SSO provider: {providers}.':
        'Connexion via fournisseur SSO : {providers}.',
    'Store an API key (read from standard input, without echo) as the persistent credential of the CLI.':
        "Enregistre une clé d'API (lue sur l'entrée standard, sans écho) comme identifiant persistant de la CLI.",
    '--sso and --api-key are mutually exclusive.':
        '--sso et --api-key sont exclusifs.',
    '[red]Logging in with an e-mail and a password is not available in the CLI.[/red] It requires the anti-robot check of the console login page.\n\nLog in another way:\n  • with SSO: [cyan]cetic auth login --sso {providers}[/cyan] (account with the same e-mail at the provider);\n  • with an API key, created in the console (API keys): [cyan]cetic auth login --api-key[/cyan] (stored) or [cyan]export CCP_API_KEY=<key>[/cyan] (shell session).':
        "[red]La connexion par e-mail et mot de passe n'est pas disponible dans la CLI.[/red] Elle exige la vérification anti-robot de la page de connexion de la console.\n\nConnectez-vous autrement :\n  • par SSO : [cyan]cetic auth login --sso {providers}[/cyan] (compte du même e-mail chez le fournisseur) ;\n  • par clé d'API, créée dans la console (Clés d'API) : [cyan]cetic auth login --api-key[/cyan] (enregistrée) ou [cyan]export CCP_API_KEY=<clé>[/cyan] (session du shell).",
    'API key: ':
        "Clé d'API : ",
    'No key read.':
        'Aucune clé lue.',
    '[red]This is not a CETIC Cloud API key[/red] (unexpected character or abnormal length): check what you pasted. Nothing was stored.':
        "[red]Ce n'est pas une clé d'API CETIC Cloud[/red] (caractère inattendu ou longueur anormale) : vérifiez le collage. Rien n'a été enregistré.",
    'API key stored.':
        "Clé d'API enregistrée.",
    '[green]API key stored[/green] (account {email}).':
        "[green]Clé d'API enregistrée[/green] (compte {email}).",
    'API unreachable ({error}): the key could not be checked. Nothing was stored.':
        "API injoignable ({error}) : la clé n'a pas pu être vérifiée. Rien n'a été enregistré.",
    '[red]Key refused: {detail}[/red] Nothing was stored.':
        "[red]Clé refusée : {detail}[/red] Rien n'a été enregistré.",
    'The key is genuine but is not allowed to read the account profile ({detail}): commands outside its rights will be refused.':
        "La clé est authentique mais n'a pas le droit de lire le profil du compte ({detail}) : les commandes hors de ses droits seront refusées.",
    '[red]Key refused by the API[/red] (unknown, revoked or expired). Nothing was stored.':
        "[red]Clé refusée par l'API[/red] (inconnue, révoquée ou expirée). Rien n'a été enregistré.",
    'The key could not be checked (HTTP {status}). Nothing was stored.':
        "Vérification de la clé impossible (HTTP {status}). Rien n'a été enregistré.",
    'restricted scope or role':
        'scope ou rôle restreint',
    'The CCP_API_KEY variable is set: it takes precedence over the stored credential. Run `unset CCP_API_KEY` to use the stored one.':
        "La variable CCP_API_KEY est définie : elle prime sur l'identifiant enregistré. `unset CCP_API_KEY` pour utiliser celui-ci.",
    '[red]Error: unknown SSO provider "{provider}".[/red] Accepted values: {values}.':
        '[red]Erreur : fournisseur SSO inconnu « {provider} ».[/red] Valeurs acceptées : {values}.',
    'Login succeeded: you can close this tab and go back to the terminal.':
        'Connexion réussie : vous pouvez fermer cet onglet et revenir au terminal.',
    'Login failed. Go back to the terminal for the details.':
        'Échec de la connexion. Revenez au terminal pour les détails.',
    'SSO login with {provider}':
        'Connexion SSO via {provider}',
    'Opening the browser... If nothing opens, paste this URL:':
        "Ouverture du navigateur… Si rien ne s'ouvre, collez cette URL :",
    'Timed out ({seconds}s) without an answer from the provider.':
        'Délai dépassé ({seconds}s) sans réponse du fournisseur.',
    'SSO error: {error}':
        'Erreur SSO : {error}',
    'Error: no token received from the provider.':
        'Erreur : aucun jeton reçu du fournisseur.',
    'Logged in with SSO.':
        'Connecté avec succès via SSO.',
    'Log out: deletes the local token.':
        'Déconnexion : supprime le jeton local.',
    'Logged out.':
        'Déconnecté.',
    'Show the information of the logged-in account.':
        'Affiche les informations du compte connecté.',
    'Not logged in. Use {how}.':
        'Non connecté. Utilisez {how}.',
    'Error: {detail}':
        'Erreur : {detail}',
    'Email':
        'E-mail',
    'First name':
        'Prénom',
    'Last name':
        'Nom',
    'Company':
        'Société',
    'Status':
        'Statut',
    'Stored region':
        'Région enregistrée',
    '(the commands ask for --region)':
        '(les commandes demandent --region)',
}
