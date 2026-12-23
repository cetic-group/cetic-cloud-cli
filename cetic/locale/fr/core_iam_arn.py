"""French messages for cetic/_iam_arn.py."""

MESSAGES: dict[str, str] = {
    "build_arn: segment `{label}` cannot contain `:` (got: {value})":
        "build_arn: le segment `{label}` ne peut pas contenir `:` (reçu : {value})",
    "parse_arn: must be a string (got type {type})":
        "parse_arn: doit être une chaîne (reçu type {type})",
    "parse_arn: empty string": "parse_arn: chaîne vide",
    "parse_arn: invalid format, expected 6 segments separated by `:` (got: {value})":
        "parse_arn: format invalide, 6 segments séparés par `:` attendus (reçu : {value})",
    "parse_arn: must start with `arn:` (got prefix={value})":
        "parse_arn: doit commencer par `arn:` (reçu prefix={value})",
    "parse_arn: namespace must be `ccp` (got: {value})":
        "parse_arn: le namespace doit être `ccp` (reçu : {value})",
    "parse_arn: `service` cannot be empty": "parse_arn: `service` ne peut pas être vide",
    "parse_arn: `resource_path` cannot be empty": "parse_arn: `resource_path` ne peut pas être vide",
    "parse_arn: `{segment}` contains invalid characters (got: {value})":
        "parse_arn: `{segment}` contient des caractères invalides (reçu : {value})",
    "parse_arn: unknown `service`: got {value}, expected one of {allowed} or a wildcard.":
        "parse_arn: `service` inconnu : reçu {value}, attendu un de {allowed} ou wildcard.",
    "parse_arn: unknown `region`: got {value}, expected one of {allowed} or a wildcard.":
        "parse_arn: `region` inconnue : reçu {value}, attendu un de {allowed} ou wildcard.",
    "<empty>": "<vide>",
    "parse_arn: `tenant_id` must be a v4 UUID, empty, or a wildcard (got: {value})":
        "parse_arn: `tenant_id` doit être un UUID v4, vide, ou wildcard (reçu : {value})",
}
