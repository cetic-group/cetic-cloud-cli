# Changelog

## Unreleased

### Breaking

- `--output json` and `--output yaml`: a missing value is now `-` instead of the
  em dash it used to be, and the dedicated VPC egress reads
  `Dédiée : IP en attente d'attribution`. Keys are unchanged, and the values no
  longer depend on the language.

### Changed

- The CLI speaks English by default. French is available with `CCP_LANG=fr` or
  `cetic config set lang fr` (`CCP_LANG` wins over the config file).
- No em dash is displayed anymore, in either language.
- README and docs are in English only; the French-named docs are renamed
  (`commands.md`, `email.md`, `scheduler.md`, `networking.md`).
