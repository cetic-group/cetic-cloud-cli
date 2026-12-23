# Networking

Application Gateways, dedicated egress IP, private DNS.

## Application Gateways (since v0.11.0)

An L7 service, distinct from the L4 Load Balancer (`cetic lb`). The AppGW routes
HTTP/HTTPS traffic by hostname and path, manages Let's Encrypt certificates
automatically (multi-domain SNI), and applies L7 policies (rate limit, IP
allow/deny, WAF, CORS, basic auth), all in a single product.

1. **Create a gateway** (provisioned in about 3 to 5 minutes):

   ```bash
   cetic appgw create --name web-edge --region RNN --plan small \
     --vnet <VNET_UUID>
   ```

2. **Add a listener** (hostname + automatic ACME certificate):

   ```bash
   # Domain already pointing to the gateway (HTTP-01 challenge)
   cetic appgw listener add web-edge \
     --hostname web-edge-abc.app.cloud.cetic-group.com --acme-challenge http01

   # Custom domain validated through DNS (DNS-01 challenge + provider credentials)
   cetic appgw listener add web-edge --hostname api.example.com \
     --acme-challenge dns01 --acme-dns-provider cloudflare \
     --acme-dns-credential api_token=xxx

   # Your own certificate (checked on upload: key, validity, covered name).
   # It does not renew itself: replace it with `rotate-cert`.
   cetic appgw listener add web-edge --hostname api.example.com \
     --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem
   cetic appgw listener rotate-cert web-edge --listener-id <listener-uuid> \
     --cert-file fullchain.pem --key-file privkey.pem
   ```

   Read the cache of a domain with `cetic appgw listener cache web-edge
   --listener-id <listener-uuid>`. Use `--enable` or `--disable` to change it,
   once the cache is enabled on the gateway. A historical domain can have an
   unset state, distinct from disabled. On a mTLS domain, `--enable` is stored
   (to prepare the cache before removing mTLS), but no cache is served while
   mTLS is active: the CLI prints a warning. The CLI fails if the API response does not
   confirm the requested state.

   A new ACME method or DNS provider can be requested without removing the
   certificate in service:

   ```bash
   cetic appgw listener validation-change web-edge \
     --listener-id <listener-uuid> --acme-challenge dns01 \
     --dns-provider ovh --dns-credentials-file ./dns-credentials.json
   cetic appgw listener get web-edge --listener-id <listener-uuid>
   cetic appgw listener validation-retry web-edge --listener-id <listener-uuid>
   ```

   The DNS file holds a JSON object of provider-specific keys and values. The
   secrets appear neither on the command line nor in the output. The CLI reads
   the current certificate revision before sending the request: a missing or
   stale revision blocks the change, and a validation already in progress is
   refused (409). If the new validation fails, the certificate and the active
   configuration stay in service. `validation-retry` resumes the pending request.

3. **Create a target group + add backends** (containers, VMs, or IPs):

   ```bash
   cetic appgw tg create web-edge --name api-pool --algorithm leastconn
   cetic appgw tg member add web-edge --tg-id <tg-uuid> \
     --container <container-uuid> --port 8080
   cetic appgw tg member add web-edge --tg-id <tg-uuid> \
     --vm <vm-uuid> --port 3000 --weight 200
   # Scale set: ONE dynamic target, its new instances receive the traffic
   cetic appgw tg member add web-edge --tg-id <tg-uuid> \
     --vm-scale-set <vmss-uuid> --port 8080
   cetic appgw tg member list web-edge --tg-id <tg-uuid>
   ```

   The health check is enabled by default. For a group without a probe, add
   `--no-hc-enabled` to `tg create`, or run
   `tg update web-edge --tg-id <tg-uuid> --no-hc-enabled`. The CLI checks that
   the API confirms the choice, and `tg list` shows the unmonitored groups. A
   bucket target group never has a health check: `--hc-enabled` is refused there.

4. **Create a route** (host implied by the listener + path + policies):

   ```bash
   # Simple route: everything to one target group
   cetic appgw route create web-edge \
     --listener-id <listener-uuid> --target-group-id <tg-uuid>

   # Path-based route with rate limit + WAF
   cetic appgw route create web-edge \
     --listener-id <listener-uuid> --target-group-id <api-tg-uuid> \
     --path /api --priority 50 --rate-limit 100 --waf-preset strict

   # Route with an IP allowlist (admin endpoint)
   cetic appgw route create web-edge \
     --listener-id <listener-uuid> --target-group-id <admin-tg-uuid> \
     --path /admin --allow-cidr 10.0.0.0/8 --allow-cidr 192.168.1.0/24
   ```

5. **Check member health** (green UP, red DOWN; a member is never shown healthy
   without an explicit UP measure):

   ```bash
   cetic appgw health web-edge
   ```

6. **Unavailability page** (served when no backend answers, 7 KiB max):

   ```bash
   cetic appgw update web-edge --error-page-file maintenance.html
   cetic appgw update web-edge --reset-error-page     # default page
   ```

Available plans: `small` (50 routes, 100 req/s), `medium` (200 routes, 1000
req/s), `large` (1000 routes, 10000 req/s + GeoIP).

> AppGW vs LB: use `cetic appgw` for HTTP/HTTPS with host/path routing and L7
> policies; keep `cetic lb` for raw TCP/UDP (Postgres, gRPC, games).

### AppGW HTTP cache

The cache is disabled by default. The selected plan sets the cache budget and
the maximum object size automatically, including for an existing gateway and
after a plan change. Both are shown by `cetic appgw cache show`; they cannot be
changed separately. Requires an API with per-plan cache sizing.

```bash
cetic appgw update web-edge --cache-enabled
cetic appgw update web-edge --plan appgw-medium
cetic appgw route update web-edge --route-id UUID --cache-mode respect --cache-debug-headers
cetic appgw cache show web-edge
cetic appgw cache purge web-edge
cetic appgw cache show web-edge
```

`--cache-ttl` sets the fallback of the `force` mode; `--cache-max-ttl` caps the duration. `--cache-bypass-cookie session` is repeatable. An empty list (`--cache-bypass-cookie ""`) excludes every request carrying a cookie. Authorization, Set-Cookie and private responses are never cached. `Vary: Accept-Language` bypasses the cache. Follow the purge until both instances succeed; a partial result calls for a new attempt.

The former experimental options `--cache-size-mb` and `--cache-max-object-kb`
are not available: remove them from your scripts. Enabling the gateway and the
route policies stay independent of the plan.

### Single instance or high availability

`cetic appgw create` and `cetic lb create` accept `--replica-count 1` for an
environment that needs no redundancy. The default stays `2` (high
availability). The instance count does not depend on the plan and cannot be
changed after creation: changing it requires recreating the resource. A single
instance means an interruption during an outage or a maintenance of that
instance. Capacities and per-instance cache stay those of the plan. Single and
high availability prices are separate in the catalog; the CLI shows the amounts
returned by the platform.

Upgrade the platform before asking for single mode. The CLI can be installed
earlier while keeping the historical value `2`. If an old server ignores the
requested mode, the CLI shows the created ID and an error: check that resource
before trying again.

### AppGW/LB prices and HTTP cache option

`cetic appgw plans` and `cetic lb plans` show the catalog prices for each
instance count. The amounts already cover every instance of the chosen mode.
The cache option column is a surcharge on the base price, applying only to
Application Gateways when `cache_enabled` is on. The cache can still be enabled
and disabled; its sizes come from the plan. A missing price means unavailable,
not zero.

```bash
cetic billing pricing --v2
cetic billing estimate appgw --plan small --replica-count 1 --cache-enabled
cetic billing estimate appgw --plan small --replica-count 2 --no-cache-enabled
cetic billing estimate load_balancer --plan small --replica-count 1
```

The estimate shows the total and the components returned by the server. The
CLI computes no multiplication by the instance count and no discount.
`appgw_cache` identifies the surcharge line in the v2 grid. An old platform
that does not confirm the requested mode is reported before a single or cached
quote is shown.

### Application Gateway access policies

The API must announce version 1 in `/v1/platform/capabilities`. The CLI checks
this capability before sending anything, then uses the current revision of the
gateway for changes. An HTTP 409 conflict is not replayed: read the
configuration again before retrying. An omitted field keeps its value; removal
uses a `--clear-*` option, never `null`.

```sh
cetic appgw update web-edge --l4-policy-file network-policy.json
cetic appgw update web-edge --client-ip-policy-file trusted-proxies.json
cetic appgw listener update web-edge --listener-id UUID --l7-policy-file http-policy.json
cetic appgw route update web-edge --route-id UUID --l7-policy-file http-policy.json --cache-mode off
cetic appgw route update web-edge --route-id UUID --clear-l7-policy
CCP_OUTPUT=json cetic appgw get web-edge
```

`--l4-policy-file`, `--l7-policy-file` and `--client-ip-policy-file` are also
accepted when creating a gateway. Listener and route creation accept
`--l7-policy-file`. The files are UTF-8 JSON objects of at most 64 KiB;
duplicate keys and non-JSON values are refused.

L4 example, filtering the TCP peer address before the TLS handshake:

```json
{"enabled":true,"tcp_443":{"allow_cidrs":["192.0.2.0/24","2001:db8::/32"]}}
```

L7 example, requiring a header on the `/api` path and its descendants:

```json
{"enabled":true,"policies":[{"key":"partners","scope":{"path":{"op":"segment_prefix","value":"/api"}},"required_headers":[{"key":"partner-id","name":"X-Partner-ID","op":"in","values":["partner-a","partner-b"]}]}]}
```

Denials win over allowances, inherited policies add up, and every required
header must be satisfied. Header values do not replace authentication. Domains
holding a regex route cannot enable L7; header-based policies require the cache
to be disabled on the routes concerned. A restrictive TCP/80 filter is
incompatible with HTTP-01 certificates: use DNS-01 or a provided certificate.
The `trusted_xff` mode requires an explicit list of trusted proxies.

An accepted write is a recorded intent. Check `access_policy_status.state` and
the instance observations in the JSON response of `appgw get`: the general
`active` status does not prove the policy is applied. Revocation can close
persistent connections. The historical CIDRs stay HTTP filters on the peer
address; they are not converted to L4.

## Dedicated egress IP of a VPC (since v2.2.1)

By default, a VPC reaches the internet through the **shared egress** of the
platform: the address seen by third parties is shared by several customers and
**TCP 25 (SMTP) is blocked**. The `--dedicated-egress-ip` option gives the VPC
its **own public IP**, to hand to partners that filter by address. It is
**billed**, **outside the public IP quota**, and kept as long as the option
stays on.

```bash
cetic vpc create --name prod --region RNN --dedicated-egress-ip
cetic vpc update prod-uuid --dedicated-egress-ip       # on an existing VPC
cetic vpc get prod-uuid                                # egress_ip, egress_ip_status
cetic vpc update prod-uuid --no-dedicated-egress-ip    # confirmation asked (--yes to skip it)
```

Warning: **disabling returns the IP to the pool at once, without a grace
period**: it is lost and cannot be recovered; enabling again assigns another
address.

- **409**: no free IP in the region (or VPC not usable yet); nothing is
  changed, try again later;
- **422**: the option is not offered on this installation, or the VPC is not
  EVPN (create a new VPC to benefit from it).
- IP statuses: `allocated` (reserved, not in service yet: no VNet with internet
  egress), `attaching`, `attached` (in service), `detaching` (returning to the
  pool), `error`.
- `CCP_OUTPUT=json` returns the raw API fields (`dedicated_egress_ip`,
  `egress_ip`, `egress_ip_status`).
- A platform that does not know the option yet leaves it without effect: the
  command then fails instead of announcing a dedicated IP that does not exist.

## Private DNS (since v1.6.0)

`cetic dns` declares DNS zones served **only inside your private network**
(VPC): no public server, no delegation from the Internet. Machines created in
this network get the resolver as name server automatically.

Three points you cannot guess:

1. **`record set` REPLACES, it does not add.** The editing unit is the *rrset*:
   the (name, type) pair and **all** its values. `cetic dns record set
   corp.internal www A 10.0.0.11` on a name that already held `10.0.0.10`
   **removes** `10.0.0.10`. To add a value, list first and send the full list
   back. That is why the command is called `set`.
2. **The scope is the VPC, not the subnet** (`--vpc`): the resolver has a leg
   in every subnet of the VPC and answers the same zones there. `cetic dns zone
   get` shows **one address per subnet**; from a machine, use the one of ITS
   subnet, the others do not answer it.
3. **`--tier` is a property of the NETWORK**: all the zones of one VPC share
   their resolver, hence its tier (`dev` = one server, `prod` = redundant
   pair). A tier different from the current one is refused (409) with the
   effective tier in the message.

A name with an internal suffix (`corp.internal`, `home.arpa`, `lan`) goes
straight to provisioning. A **public domain** (`example.com`) starts by waiting
for proof: publish the TXT record returned by the command in its public DNS,
then run `zone verify`.

Warning: machines get the resolver **when they are created**: enabling private
DNS on a network that already has machines does not make the zone visible from
the existing machines.

```bash
cetic dns zone create corp.internal --vpc prod            # --tier dev|prod, --ttl, --dnssec
cetic dns zone list
cetic dns zone get corp.internal                          # state + resolver per subnet
cetic dns zone verify example.com                         # public domains only
cetic dns zone delete corp.internal --yes                 # refused while it holds records

cetic dns record list corp.internal
cetic dns record set corp.internal www A 10.0.0.10 10.0.0.11   # BOTH values of the pair
cetic dns record set corp.internal @ MX "10 mail.example.com."
cetic dns record delete corp.internal www A --yes
```

Accepted types: `A` `AAAA` `CNAME` `MX` `TXT` `SRV` `CAA` `NS`. The apex `NS` is
set by the platform and shown read-only; a delegation on a sub-name is refused
(a private zone delegates nothing). The name accepts the relative form (`www`),
the absolute form and `@` for the apex.

[Back to the README](../README.md)
