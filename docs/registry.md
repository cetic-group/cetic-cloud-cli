# Scheduled cleanup of registry images

`cetic registry cleanup` manages up to **4 cleanup schedules** per container
registry. A schedule selects images by **repository patterns** (`--repo`,
repeatable) and **tag patterns** (`--tag`, repeatable), with the `*` and `?`
wildcards, and a **criterion**:

| `--critere` | `--valeur` |
|---|---|
| `all` (everything that matches) | absent |
| `older_than_days` | days (1 to 3650) |
| `keep_last_n` (keep the N most recent, per repository and per tag pattern) | count (1 to 1000) |

`--cron` (5 fields, **UTC**) is optional: without a cron, the schedule only
runs on demand. Nothing is deleted on the spot: the selected images go to the
**trash** and are only deleted after the grace period of the registry; they can
be restored until then.

```bash
cetic registry cleanup create myreg -n preversions \
    --repo "app/*" --tag "*-rc-*" --tag "*-dev" \
    --critere keep_last_n --valeur 5                 # on demand only
cetic registry cleanup simulate myreg preversions    # counts the selected images, condemns nothing
cetic registry cleanup runs myreg --schedule preversions   # outcome (selected tags, bytes to free)
cetic registry cleanup run myreg preversions         # runs now (requires an up-to-date simulation)
cetic registry cleanup update myreg preversions --cron "0 3 * * *"   # then every night at 03:00 UTC
cetic registry cleanup update myreg preversions --no-cron            # back to manual
cetic registry cleanup list myreg
cetic registry cleanup trash myreg --en-attente      # restorable trash
cetic registry cleanup restore myreg <DELETION_ID>
cetic registry cleanup lift-exclusion myreg <DELETION_ID>   # the image can be condemned again
cetic registry cleanup delete myreg preversions      # history and trash are kept
```

- Validation (patterns, cron, patterns covering the whole registry, limit of 4
  schedules, `--critere` changed without `--valeur`) is done by the API; its
  error message is shown as is, preceded by the HTTP code.
- Warning: a **scheduled** run (cron) condemns images without a prior
  simulation: simulate before setting a cron. Only `run` requires a successful
  simulation on the current rules of the schedule.
- `runs` and `trash` read the runs and the trash shared with retention:
  `--origine nettoyage` (default of these commands, always sent), `retention`
  or `tout`. `--schedule` restricts `runs` to one schedule. Pagination with
  `--limit` / `--offset`.
- `update --repo` / `--tag` **replace** the list of patterns.
- Raw API output with `CCP_OUTPUT=json` (or `yaml`).

[Back to the README](../README.md)
