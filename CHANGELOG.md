# Changelog

## Unreleased

### Changed

- `cetic vpn config` reveals the configuration with
  `POST /v1/vpn/gateways/{id}/peers/{peer_id}/config` (cetic-cloud-platform#2575):
  the response holds the private key and the reveal of a one-time peer is
  consumed, so it is not a read. Against a platform that only knows the former
  `GET` (`405`), the CLI falls back to it; any other refusal is reported as
  is. A `403` keeps the server's detail and explains that the configuration is
  refused to the read-only role, hence to `viewer` members and to `read` and
  `write` API keys, whatever role is added. A lost or unreadable response says
  that a one-time configuration may already be consumed, and to run
  `cetic vpn rotate` if a new attempt answers `410`; an unreachable platform
  does not.

### Fixed

- `cetic vpn config`, `cetic vpn rotate` and `cetic vpn peer add` no longer
  lose a configuration the platform already returned when the `.conf` file
  cannot be written: it is saved in a `0600` file of the temporary directory,
  or printed only to an interactive terminal outside CI (`CI` unset or empty, or `0`, `false`, `no`, `off`, and no Jenkins, Azure Pipelines, TeamCity, Bamboo, GoCD, Buildkite, GitLab or GitHub Actions marker). `peer
  add` shows the peer ID before writing the file.
- `cetic vpn peer add` in sovereign mode, answered without a configuration,
  now exits in error and says to run `cetic vpn rotate` (the local private key
  is lost).
- `cetic vpn policy set` reads a file or stdin in UTF-8 (BOM allowed), in
  UTF-16/32 with a byte order mark (`>` redirection of Windows PowerShell 5.1),
  or in the local encoding (cp1252 on Windows) only when it holds no UTF-8
  sequence: a damaged UTF-8 file is reported as unreadable, never sent with
  garbled characters. An unreadable file is reported without a traceback.
- `cetic vpn rotate` and `cetic vpn peer add`: a lost, unexpected or empty
  response no longer ends in a traceback; the CLI says the key may already be
  renewed, or the peer already created (and, in sovereign mode, that its local
  private key is lost and `cetic vpn rotate` makes it usable).
- `cetic vpn config` answered `410` (configuration already retrieved) now says
  to run `cetic vpn rotate GATEWAY PEER_ID --managed`.
- The private key is written only into a `.conf` file that is mode `0600` and
  owned by the user: an existing file is switched to `0600` before anything is
  written (it was restricted only afterwards). A file whose mode cannot be
  changed (owned by another user, or a filesystem without POSIX permissions
  such as vfat, WSL `/mnt/c` or an SMB share) is left untouched and the
  configuration goes to the `0600` fallback file (exit 1); the message says to
  use a path in the home directory. Run as root (`sudo`, a container), a file
  owned by another user is accepted once in `0600`. A symbolic link owned by
  another user is refused (a link planted in a shared folder would overwrite a
  file chosen by them). An interruption or a failure while writing leaves an
  empty file, never part of a key, and a file created by the command is
  removed (the target of a symbolic link, never the link). The file is still
  written in place, so its owner, ACLs, links and a bind mount keep working.
  On Windows (Python 3.12) there are no POSIX permissions: the file keeps the
  ACLs of its folder, and the message says so instead of « mode 0600 ».
- `cetic vpn config`, `rotate` and `peer add`: an unreachable platform now
  shows the cause (unknown host, connection refused, proxy), not only the error
  class.
- `cetic vpn config`, `rotate` and `peer add`: any `5xx` (with the server
  detail, without « retry later », a retry could create a duplicate) and a Ctrl+C while the request runs
  (exit code `130`, also while saving the file) give the same advice as a lost response, since the platform
  may have acted. The advice gives the full `cetic vpn rotate GATEWAY PEER_ID`
  command (with `--managed` for a managed or one-time peer). `peer add` exits
  in error when a managed peer with `--no-store` or `--one-time` comes back
  without a configuration.
- `cetic vpn`: a server detail, a file name or a name returned by the platform
  (gateway, VPC, peer), in messages and in `list`/`get` tables (keys included), holding
  brackets is no longer read as Rich markup (text dropped, or a crash on a
  closing tag).

## v3.0.0 (2026-12-23)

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

### Added

- `cetic appgw tg create` and `tg update` accept `--hc-enabled/--no-hc-enabled`
  to turn the target group health check on or off; the CLI fails if the API
  does not confirm the requested state. `--hc-enabled` is refused on a bucket
  target group, which never has a health check. `tg list` adds a
  `Health check` column (`health_check`: `true`, `false` or `null` in json/yaml).
- `cetic appgw listener cache` reads the HTTP cache of a domain and changes it
  with `--enable` or `--disable` (`PATCH /listeners/{id}/cache`). On a mTLS
  domain, `--enable` is stored with a warning: no cache is served while mTLS is
  active. In json/yaml, `configuration`
  is `enabled`, `disabled`, `disabled_mtls`, `unset` or `unsupported`, in
  every language.
- `cetic appgw listener validation-change` requests a new ACME validation
  (`http01`, or `dns01` with `--dns-provider` and `--dns-credentials-file`)
  without removing the certificate in service, with the current
  `expected_certificate_revision`. `cetic appgw listener validation-retry`
  resumes the pending request. DNS secrets are never printed.

### Fixed

- `cetic appgw health` reads the real API contract (`state`, `replicas`,
  `backends`): it shows the measure state and the observed replicas, then one
  row per member and replica. A member is shown healthy only on an explicit
  `UP`; `no_check`, `unknown` and a missing measure are never shown healthy.
  `--output json` and `yaml` return the API response unchanged.
