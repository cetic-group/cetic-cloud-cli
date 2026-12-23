# Start/stop scheduler (since v0.41.0)

`cetic schedule` schedules the automatic stop and restart of a resource along
weekly windows (power off at night, on weekends...). The resource is
**stopped**, never destroyed: storage is kept, and it restarts identically
outside the windows. Billed separately, at a flat rate per instance.

Targets (one per schedule, mutually exclusive flags) accept an ID **or** a name:

| Flag | Target resource |
|---|---|
| `--vm ID\|NAME` | a virtual machine |
| `--container ID\|NAME` | a container |
| `--scale-set ID\|NAME` | a container scale set (all its members) |
| `--vm-scale-set ID\|NAME` | a VM scale set (all its members) |
| `--ccks-node-pool CLUSTER POOL` | a managed Kubernetes node pool |
| `--db-instance UUID` | a managed database instance |

**OFF windows**: repeatable `--off` option, syntax `DAY:HOUR-DAY:HOUR`:

- `DAY`: `mon` `tue` `wed` `thu` `fri` `sat` `sun` (or `0`=Monday ... `6`=Sunday).
- `HOUR`: integer `0..24`, on the full hour (no minutes).
- The interval `[start, end)` may span Sunday to Monday (*wrap-around*).
  The resource is **off** during the window, **on** outside it.
- Several `--off` = several windows (e.g. one per weeknight + the weekend).

A stop shorter than one hour, or more than 2 start/stop cycles per day, is
refused by the API (no gain: savings are billed per hour); the business error
message is shown as is.

```bash
# Power off a VM for the whole weekend (Friday 20:00 to Monday 08:00)
cetic schedule create weekend --vm web-01 --off "fri:20-mon:08"

# Power off a VM scale set every weeknight, explicit timezone
cetic schedule create nights --vm-scale-set fleet \
    --off "mon:22-tue:07" --off "tue:22-wed:07" --off "wed:22-thu:07" \
    --off "thu:22-fri:07" --timezone Europe/Paris

# Power off a Kubernetes node pool at night
cetic schedule create pool-night --ccks-node-pool prod gpu --off "mon:20-tue:08"

cetic schedule list                    # ON/OFF state + estimated monthly cost per schedule
cetic schedule get weekend             # details (windows, state, last transition)
cetic schedule update weekend --off "fri:19-mon:09"   # replaces ALL the windows
cetic schedule disable weekend         # suspend without deleting
cetic schedule enable weekend          # enable again
cetic schedule delete weekend          # delete the schedule and power the target back on
```

## Validity period (since v2.1.0)

A schedule can be bounded in time. Dates are **inclusive** and read in the
timezone of the schedule. Before the start date and after the end date, the
resource stays on; at the end, it is powered back on and the schedule moves to
the finished state.

```bash
# Every Monday from 08:00 to 20:00 for 4 months (end included on 2027-02-19)
cetic schedule create mondays --vm web-01 --off "mon:08-mon:20" \
    --starts-on 2026-10-20 --for 4m

cetic schedule update mondays --ends-on 2027-03-31   # pushes the end back
cetic schedule update mondays --no-end               # removes the end
cetic schedule update mondays --no-start --for 4m    # new duration starting today
cetic schedule enable mondays                        # restarts a finished schedule
```

`--for` accepts a duration in weeks (`6w`) or months (`4m`), counted from
`--starts-on`, else from the start date already stored, else from today in the
timezone of the schedule. If the platform does not support the period yet, the
command fails without creating an unlimited schedule.

[Back to the README](../README.md)
