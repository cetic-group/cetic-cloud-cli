"""French messages for cetic/commands/iam.py."""

MESSAGES: dict[str, str] = {
    "IAM Roles v1: roles and permissions management":
        "IAM Roles v1 : gestion des rôles et permissions",
    "IAM roles (custom + built-in)": "Rôles IAM (custom + built-in)",
    "Catalog of the CETIC built-in roles": "Catalogue des rôles built-in CETIC",
    "Access denied: insufficient rights for this operation.":
        "Accès refusé : droits insuffisants pour cette opération.",
    "Resource not found.": "Ressource introuvable.",
    "Conflict: {detail}": "Conflit : {detail}",
    "Invalid data: {detail}": "Données invalides : {detail}",
    "Server error ({status}). Try again later.": "Erreur serveur ({status}). Réessayez plus tard.",
    "HTTP error {status}": "Erreur HTTP {status}",
    "Error: {detail}": "Erreur : {detail}",
    "List the IAM roles visible to the tenant (custom + built-ins).":
        "Liste les rôles IAM visibles par le tenant (custom + built-ins).",
    "Filter: built-ins only": "Filtre : built-ins uniquement",
    "Filter: custom roles only": "Filtre : rôles custom uniquement",
    "The --built-in and --custom flags are mutually exclusive.":
        "Les flags --built-in et --custom sont mutuellement exclusifs.",
    "IAM roles ({count})": "Rôles IAM ({count})",
    "Name": "Nom",
    "Type": "Type",
    "Details of an IAM role. Policy hidden by default.":
        "Détails d'un rôle IAM. Policy masquée par défaut.",
    "Show the full `policy_document` (hidden by default)":
        "Affiche le `policy_document` complet (masqué par défaut)",
    "Role {name}": "Rôle {name}",
    "Create a custom IAM role from a JSON policy file. The ARNs in `resources` "
    "are validated by the CLI (strict parsing) BEFORE the API call.":
        "Crée un rôle IAM custom à partir d'un fichier policy JSON. Les ARN dans "
        "`resources` sont validés côté CLI (parse strict) AVANT l'appel API.",
    "JSON file holding the policy_document": "Fichier JSON contenant le policy_document",
    "Role created: [bold]{name}[/bold] ({id})": "Rôle créé : [bold]{name}[/bold] ({id})",
    "Change a custom role. Refused on the built-ins (403).":
        "Modifie un rôle custom. Refusé sur les built-ins (403).",
    "New JSON policy_document (replaces)": "Nouveau policy_document JSON (remplace)",
    "No change requested. Pass `--policy-file` and/or `--description`.":
        "Aucune modification demandée. Fournissez `--policy-file` et/ou `--description`.",
    "Role updated: [bold]{name}[/bold]": "Rôle mis à jour : [bold]{name}[/bold]",
    "Delete a custom role. Refused if assignments exist (409).":
        "Supprime un rôle custom. Refusé si des assignments existent (409).",
    "Delete role {name}?": "Supprimer le rôle {name} ?",
    "Role deleted.": "Rôle supprimé.",
    "--principal-type must be one of {allowed} (got {value}).":
        "--principal-type doit être un de {allowed} (reçu {value}).",
    "Attach a role to a principal (member / api_key / service_account / ccks_workload).":
        "Attache un rôle à un principal (member / api_key / service_account / ccks_workload).",
    "Principal type: {types}": "Type de principal : {types}",
    "UUID or name/email of the principal (resolved via /v1/api-keys, /v1/members, etc.)":
        "UUID ou nom/email du principal (résolu via /v1/api-keys, /v1/members, etc.)",
    "ISO 8601 expiration date (e.g. 2027-05-10T00:00:00Z)":
        "Date ISO 8601 d'expiration (ex : 2027-05-10T00:00:00Z)",
    "Role attached: assignment [bold]{id}[/bold] ({type} → {principal})":
        "Rôle attaché : assignment [bold]{id}[/bold] ({type} → {principal})",
    "Detach a role from a principal (by assignment ID).":
        "Détache un rôle d'un principal (par ID d'assignment).",
    "UUID of the assignment to delete": "UUID de l'assignment à supprimer",
    "Detach assignment {id}?": "Détacher l'assignment {id} ?",
    "Assignment {id} not found among the roles of the tenant.":
        "Assignment {id} introuvable parmi les rôles du tenant.",
    "Assignment deleted.": "Assignment supprimé.",
    "List the 10 CETIC built-in roles (AdminAll, RegistryAdmin, ...).":
        "Liste les 10 rôles built-in CETIC (AdminAll, RegistryAdmin, ...).",
    "Built-in roles ({count})": "Rôles built-in ({count})",
    "Show the current identity of the caller (from /v1/tenants/me). With "
    "`--effective-permissions`, list the statements (effect / actions / resources) "
    "resolved by the server-side evaluator.":
        "Affiche l'identité courante du caller (depuis /v1/tenants/me). Avec "
        "`--effective-permissions`, liste les statements (effect / actions / resources) "
        "résolus par l'évaluateur côté serveur.",
    "Also show the effective statements resolved by the server":
        "Affiche aussi les statements effectifs résolus côté serveur",
    "Status": "Statut",
    "Company": "Société",
    "Cannot resolve the current principal (email missing).":
        "Impossible de résoudre le principal courant (email manquant).",
    "No IAM assignment resolved: the current identity is not an invited "
    "member (owner short-circuit, or auth via API key/SA).":
        "Aucun assignment IAM résolu : l'identité courante n'est pas un membre "
        "invité (owner short-circuit, ou auth via API key/SA).",
    "No effective permission (no role assigned).":
        "Aucune permission effective (rôle non assigné).",
    "Effective permissions ({count})": "Permissions effectives ({count})",
    "Role": "Rôle",
    "Simulate an IAM decision for (principal, action, resource). The ARN is validated "
    "by the CLI (strict parsing) before the POST. The output color reflects the "
    "decision: green=Allow, red=ExplicitDeny, grey=ImplicitDeny.":
        "Simule une décision IAM pour (principal, action, resource). Valide l'ARN côté "
        "CLI (parse strict) avant le POST. La couleur de sortie reflète la décision : "
        "vert=Allow, rouge=ExplicitDeny, gris=ImplicitDeny.",
    "Action to test, e.g. registry:Pull, bucket:GetObject":
        "Action testée, ex : registry:Pull, bucket:GetObject",
    "Target ARN (e.g. arn:ccp:bucket:rnn:UUID:bucket/foo)":
        "ARN ciblé (ex : arn:ccp:bucket:rnn:UUID:bucket/foo)",
    "Simulated principal type: {types} (default: current org_member)":
        "Type de principal simulé : {types} (défaut : org_member courant)",
    "UUID/name/email of the simulated principal (default: caller)":
        "UUID/nom/email du principal simulé (défaut : caller)",
    "Invalid ARN: {error}": "ARN invalide : {error}",
    "Cannot infer the current principal: pass --principal-type and --principal-id.":
        "Impossible de déduire le principal courant : fournissez --principal-type et "
        "--principal-id.",
    "Pass both --principal-type and --principal-id.":
        "Fournissez à la fois --principal-type et --principal-id.",
    "Evaluated statements": "Statements évalués",
    "Effective permissions": "Permissions effectives",
}
