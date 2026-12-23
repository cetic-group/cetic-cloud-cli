# CCP Monitor

Workspaces, keys, connected resources, alerts and monitored addresses.

## CCP Monitor workspaces and keys

A Monitor **workspace** receives your metrics, logs and traces. A **key** lets
you send data to it (`ingest`) or read it (`read`).

```bash
cetic monitor workspace create --name prod --region RNN
cetic monitor workspace get prod              # wait for the active status
# Ingest key: shows its token ONLY ONCE
cetic monitor key create -w prod --name api --signals metrics,logs
# Read key, for example for Grafana
cetic monitor key create -w prod --name grafana --kind read --signals metrics,logs,traces
cetic monitor key list -w prod
cetic monitor key rotate api -w prod          # new token, the old one stops working
cetic monitor key revoke api -w prod
cetic monitor key delete api -w prod          # removes a revoked key from the list
cetic monitor workspace delete prod
```

- The token of a key is only shown at creation and rotation: copy it right
  away. If it is lost, rotate the key.
- Data is sent to the OTLP ingest endpoint shown by
  `cetic monitor workspace get`, with the token in the
  `Authorization: Bearer <token>` header.
- Limits: 20 active ingest keys and 20 active read keys per workspace.
- A key "managed by CCP" serves connected resources or the console. It cannot
  be revoked. Only the logs one can be rotated, with no token to copy: CCP
  updates your machines.
- Two keys may share a name: use the UUID then.
- A revoked key stays listed for 30 days (at most 20 per workspace).
  `key delete` removes it at once; an active key is refused.
- `workspace create` also accepts `--logs-retention` (days) or `--daily-cap`
  (spending per day, in euros); everything is in `--help`.
- Deleting a workspace erases its data and takes several hours (status
  `deleting`). Its keys are revoked at once.

## CCP Monitor connected resources

`cetic monitor source` connects CCP resources to a workspace: the platform
collects their metrics every minute, **without an agent**, with a key managed
by CCP. A resource is designated by its name or its UUID (or the UUID of its
source); `--type` resolves the ambiguity when two resources of different types
share a name (two resources of the same type and name are designated by their
UUID). `--type` accepts the value of the table below, its shortcut or the
displayed label (`"Load balancer"`); a valid type without resources returns an
empty list.

| Type (`--type`) | Resource | Logs |
|---|---|---|
| `vm`, `vm_scale_set` (`vmss`) | VM, VM Scale Set | through an agent (`source logs --enable`) |
| `container`, `container_scale_set` (`css`) | Container, Container Scale Set | through an agent (`source logs --enable`) |
| `database` (`db`) | Database (DBaaS) | no |
| `vpn_gateway` (`vpn`) | VPN gateway | peer events, included |
| `registry` (`ccr`) | Registry | log (push, pull, access failures), included |
| `load_balancer` (`lb`) | Load balancer | not yet |
| `application_gateway` (`appgw`) | Application Gateway | not yet |
| `bastion` | Bastion | audit log, included |

```bash
cetic monitor source list -w prod                   # connectable resources and their state
cetic monitor source list -w prod --type lb --connected
cetic monitor source connect -w prod web-1 vpn-paris registry-prod
cetic monitor source connect -w prod front --type application_gateway
cetic monitor source get bastion-prod -w prod       # last collection, possible error
cetic monitor source logs web-1 -w prod --enable    # installs the logs agent (paid)
cetic monitor source logs web-1 -w prod --disable
cetic monitor source disconnect web-1 -w prod
```

- The list comes from the API: only the families you can read show up, plus
  the resources already connected to the workspace.
- A resource connects to an **active** workspace of **its region**, and to a
  single workspace. A resource being created or in error cannot connect yet:
  `source connect` says so, without connecting anything (all or nothing, at
  most 50 resources per command, 200 per workspace).
- `source logs --enable` is refused on a type without a logs agent (database,
  VPN gateway, registry, load balancer, Application Gateway, bastion), as the
  API does. The log of a registry, a VPN gateway or a bastion comes with the
  connection.
- Warning: the audit log of a bastion holds personal data (emails, accounts,
  source addresses): restrict read access to the workspace.
- Disconnecting stops the collection (and cuts the logs); the data received
  stays in the workspace until the end of its retention.

## CCP Monitor alerts

`cetic monitor alert` describes the **alert rules** of a Monitor workspace and
the **action groups** to notify; CCP synchronises them to the rulers and the
Alertmanager of the region (never exposed directly). `--workspace` (`-w`)
accepts the UUID or the name of the workspace, and so do rules and action
groups.

```bash
# Who to notify: organization members by email, signed webhook, Slack, Teams
cetic monitor alert action-group create -w prod --name on-call \
  --email ops@example.com --webhook https://hooks.example.com/ccp \
  --slack https://hooks.slack.com/services/T…/B…/…
# -> shows the webhook signing secret ONLY ONCE
cetic monitor alert action-group test on-call -w prod
cetic monitor alert action-group rotate-secret on-call -w prod

# What to watch: a ready-made template, or a PromQL/LogQL query
cetic monitor alert templates -w prod
cetic monitor alert templates -w prod --type load_balancer
cetic monitor alert rule create -w prod --name "VM CPU" \
  --from-template vm_cpu_high --threshold 0.8 --action-group on-call
cetic monitor alert rule create -w prod --name api-errors --signal logs \
  --query 'sum(count_over_time({app="api"} |= "ERROR" [5m]))' \
  --operator gt --threshold 10 --for 0 --severity critical \
  --label team=api --action-group on-call
cetic monitor alert rule get "VM CPU" -w prod           # sync_status, sync_error
cetic monitor alert rule update "VM CPU" -w prod --disabled

# What happened (90 days), next page with --before
cetic monitor alert history -w prod --rule "VM CPU" --limit 20
```

- `--operator`: `>` `>=` `<` `<=` `==` `!=` (quoted) or `gt` `ge` `lt` `le`
  `eq` `ne`; `--for` 0 to 24 h and `--interval` 1 min to 1 h, in seconds or
  `30s`, `5m`, `1h`.
- The query is checked by the ruler asynchronously: a syntax error shows up in
  `sync_status = error` and `sync_error`.
- `alert history`: the notifications not sent (limit reached, rule without a
  group) of one rule are grouped per hour. The notifications column counts
  them (`×N`), the last column dates the last one, and the alerts column then
  gives a maximum per notification (`≤ N`).
- On update, `--label` and `--action-group` **replace** the list
  (`--clear-labels`, `--clear-action-groups` to empty it); the receiver options
  of an action group replace all the receivers, URLs included (the API never
  returns the URLs, only `url_hint`). The signal cannot be changed.
- Limits: 100 rules and 20 action groups per workspace, 10 receivers per group,
  5 groups per rule, 60 notifications per hour and per workspace (tests
  included).
- Signed webhook: `X-CCP-Signature: v1=<hex>`, HMAC-SHA256 of the secret over
  `"<X-CCP-Timestamp>.<raw body>"`; refuse a timestamp older than 5 minutes.

## CCP Monitor monitored addresses

`cetic monitor probe` monitors the availability of an address: HTTP(S) site or
TCP port, every 1 or 5 minutes. A **public** address is tested from the
Internet; a **private** address (`--vpc`) is tested from inside your VPC,
without exposing it.

```bash
# Public
cetic monitor probe create -w prod --name site --target https://www.example.com
# Private: a port, or a name of the VPC private DNS
cetic monitor probe create -w prod --name base --kind tcp --target 10.0.1.12:5432 --vpc prod
cetic monitor probe create -w prod --name intranet --target http://intranet.corp.lan --vpc prod

cetic monitor probe list -w prod
cetic monitor probe get base -w prod          # state, tester_status, tester_ips
cetic monitor probe update base -w prod --interval 5m --disabled
cetic monitor probe delete base -w prod
```

- Each private address is paid. The first one of a VPC creates a **tester**
  there within minutes. Allow its addresses (`tester_ips`) in your firewall,
  otherwise the address stays offline. Prices: console or documentation.
- `--vpc` accepts the UUID or the name, in the region of the workspace; the
  right to read the VPC is required.
- Type, scope and VPC cannot be changed: delete and create again.
- **Unknown** state: the tester could not run the test (this is not an outage
  of the address).
- Limits: 20 addresses per workspace, 60 private addresses per VPC. A paused
  private address is still billed.

[Back to the README](../README.md)
