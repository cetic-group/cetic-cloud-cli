# Command overview

Examples by area. `cetic <command> --help` lists every option.

```bash
# Authentication
cetic auth login --sso github     # SSO through the browser (github | google), since v0.34.0
cetic auth login --api-key        # store an API key created in the console (read from stdin)
# Email + password: not available in the CLI (console anti-bot check).
# CCP_API_KEY, when set, takes precedence over the stored credential.
cetic auth whoami                 # show current identity

# Compute
cetic vm list
cetic vm create --name web-01 --region RNN --plan small
cetic container list
cetic container create --name api --plan small --template ubuntu-24.04

# Cloud-init + Bastion access (since v0.29.0), on vm/container/vm-scale-set/ct-scale-set
cetic container create --name api --region RNN --vnet <VNET> \
    --cloud-init ./cloud-config.yaml      # cloud-config file applied at first boot
cetic vm create --name web --region RNN --vnet <VNET> \
    --bastion-access                      # allow SSH access through the Bastion (opt-in)
cetic vm create --name tpl-prep --region RNN --vnet <VNET> \
    --template-source                     # template preparation instance (vm/container)

# Docker in a container (since v0.42.0), container / ct-scale-set only
cetic container create --name ci-runner --region RNN --vnet <VNET> \
    --docker                              # required to run Docker (opt-in)

# Sizable / growable OS disk (since v0.41.0), on vm/container/vm-scale-set/ct-scale-set/k8s
cetic container create --name api --region RNN --vnet <VNET> \
    --disk-gb 40                           # default = plan disk when omitted
cetic container resize-disk <ID> --disk-gb 80    # grow only
cetic vm resize-disk <ID> --disk-gb 100
cetic k8s create --name prod --region RNN --disk-gb 60          # initial pool (default 20 GB, set at creation)
cetic k8s pool create <cluster-id> --name gpu --disk-gb 60
cetic db pg resize-disk <ID> --storage-gb 50     # same for mysql/redis/mongo
cetic registry create --name reg --region RNN --storage-gb 100
cetic registry resize-disk <ID> --storage-gb 200

# Windows VM (since v0.31.0): win-* template, RDP access, plan medium or larger
cetic vm create --name win-app --region RNN --vnet <VNET> \
    --plan medium --template win-2022 \
    --windows-license-consent             # CETIC Cloud does not provide Windows licenses
                                          # strong administrator password required (12+ chars, 3+ categories)
cetic vm-scale-set create --name win-pool --region RNN --vnet <VNET> \
    --plan medium --template win-2022 --desired 2 --windows-license-consent

# Compute catalog (since v0.22.0): plans, system templates, custom templates
cetic container plans                 # plans nano..xlarge (vCPU/RAM/disk/EUR)
cetic container templates             # system templates (CT: Debian/Ubuntu/...)
cetic container custom-templates      # reusable container snapshots of the org
cetic vm plans
cetic vm templates                    # system templates (VM)
cetic vm custom-templates             # reusable VM snapshots of the org
cetic scale-set plans                 # same for container scale sets
cetic scale-set templates
cetic vm-scale-set plans
cetic vm-scale-set templates
cetic lb plans                        # Load Balancer plans (lb-small/medium/large), since v0.23.0
cetic appgw plans                     # Application Gateway plans (appgw-small/medium/large), since v0.23.0

# Kubernetes
cetic k8s list
cetic k8s create --name prod --region RNN --pool-plan medium --pool-min 1 --pool-max 5
cetic k8s create --name prod --region RNN --os ubuntu   # node OS: flatcar (default)|ubuntu|rocky10
cetic k8s update <cluster-id> --os ubuntu   # default OS of new pools (existing pools keep theirs)
cetic k8s create --name prod --region RNN --version v1.32.0 --pool-version v1.31.0  # --version=control plane, --pool-version=workers of the initial pool (<= CP, omitted=inherits)
cetic k8s kubeconfig <cluster-id> > ~/.kube/config
cetic k8s plans                       # node pool plans (CCKS restriction applied)
cetic k8s versions                    # Kubernetes versions available per region
cetic k8s templates                   # node OS images (sorted by descending k8s version)
cetic k8s templates --name rocky --k8s-version 1.34   # name + version filters, since v0.34.0
cetic k8s pool list <cluster-id>      # Version column: pool (workers) version or inherited control plane version
cetic k8s pool create <cluster-id> --name gpu --version v1.31.0   # --version=workers (<= CP, omitted=inherits)
cetic k8s pool update <cluster-id> <pool-id> --version v1.31.2    # pin/upgrade the pool version

# Kubernetes: plans, upgrades, maintenance, SSO (cetic-cloud-platform#2143)
cetic k8s cluster-plans               # starter (free) | standard | pro: max nodes, etcd, HA, price
cetic k8s create --name prod --region RNN --plan standard   # --tier dev|prod deprecated (dev=starter, prod=standard)
cetic k8s set-plan <cluster-id> --plan pro                  # standard <-> pro live; starter <-> paid = recreate
cetic k8s get <cluster-id>            # plan, max nodes, etcd volume, available patch, upgrade in progress
cetic k8s upgrade-version <cluster-id> --version v1.32.0    # CONTROL PLANE only (pools stay pinned)
cetic k8s pool upgrade <cluster-id> <pool-id> --version v1.32.0   # then each pool
cetic k8s upgrade-patch <cluster-id>  # available patch in one step: control plane then pools
cetic k8s upgrades <cluster-id>       # history (manual and automatic)
cetic k8s upgrade-cancel <cluster-id> # cancel the remaining steps of a paused upgrade
cetic k8s maintenance get <cluster-id>
cetic k8s maintenance set <cluster-id> --auto-mineure --jours sam,dim --heure-debut 03:00 \
    --gel 2026-12-20:2027-01-03       # window (omitted options = unchanged), freeze periods
cetic k8s oidc set <cluster-id> --issuer-url https://sso.example.com/realms/acme --client-id kube
cetic k8s kubeconfig <cluster-id> --mode sso > ~/.kube/config     # kubelogin (kubectl oidc-login)
cetic k8s kubeconfig <cluster-id> --mode sso-private > ~/.kube/config   # SSO through the private endpoint (VPN/VNet, no public IP)
cetic k8s oidc delete <cluster-id>

# Kubernetes: custom DNS and private DNS (cetic-cloud-platform#2181)
cetic k8s get <cluster-id>            # custom_dns, and private_dns: state, VPC zones, waiting reason
cetic k8s dns get <cluster-id>        # detail: custom domains, VPC zones, excluded zones, resolver
cetic k8s dns set <cluster-id> -d corp.example=10.0.1.10,10.0.1.11 -d lab.example=10.0.2.53
                                      # replaces the WHOLE list: at most 5 domains, 1 or 2 servers
                                      # (the second as fallback) in a VPC subnet, port 53
cetic k8s dns clear <cluster-id>      # clears the custom DNS (the private DNS zones of the VPC stay)
```

> **Cluster DNS.** The private DNS zones of the VPC are always added to the
> cluster CoreDNS; `cetic k8s dns set` adds your own domains, resolved by your
> servers. No restart: CoreDNS reloads its configuration, active within
> 2 minutes. An API refusal (server outside the VPC, zone already served by the
> private DNS of the VPC...) is detailed line by line.
>
> **SSO kubeconfig.** `--mode sso` goes through the public endpoint (public IP
> attached); `--mode sso-private` through the private VNet endpoint, the one of
> `--mode private` (VPN or VNet). Both require PKCE (`S256`).

> **Behaviour changes (cetic-cloud-platform#2143)**
> - `cetic k8s upgrade-version` (and the former `cetic k8s upgrade`, now a
>   deprecated alias) only upgrades the **control plane**: the pools that
>   inherited its version stay on the old one. The command lists each pool
>   concerned with the exact command `cetic k8s pool upgrade <cluster> <pool> --version <X>`;
>   for a patch, `cetic k8s upgrade-patch` handles control plane and pools at once.
> - `cetic k8s create --tier` is deprecated in favour of `--plan` (still sent
>   as is to the API, with the matching `plan`).
> - `cetic k8s list -o json`: `tier` is the raw value (`dev`/`prod`, no Rich
>   markup anymore); new keys `plan`, `patch_disponible`, `upgrade_en_cours`.
> - API errors of the `cetic k8s` commands are written to stderr.

> **Node OS (cetic-cloud-platform#2155)**
> - The cluster OS (`os_image`) is the **default OS of new pools**:
>   `cetic k8s update <cluster> --os <os>` changes it without recreating the
>   cluster. The pools that inherited it are first pinned to their current OS:
>   no node changes.
> - Rocky Linux 9 (`rocky9`) is removed: `--os rocky9` is refused. A cluster or
>   a pool that still carries it is shown as is.

```bash
# Start/stop scheduler (since v0.41.0): power off at night and on weekends
cetic schedule list                                        # ON/OFF state + estimated cost/month
cetic schedule create weekend --vm web-01 --off "fri:20-mon:08"   # OFF Friday 20:00 to Monday 08:00
cetic schedule create nights --vm-scale-set fleet \
    --off "mon:22-tue:07" --off "tue:22-wed:07" --timezone Europe/Paris
cetic schedule create pool-night --ccks-node-pool prod gpu --off "mon:20-tue:08"
cetic schedule disable weekend                             # suspend temporarily
cetic schedule delete weekend                              # delete + power the target back on

# Private access through the Bastion (target = private IP / name / resource id)
cetic ssh 10.0.1.42                          # SSH shell (ephemeral cert, bastion picked automatically per VPC)
cetic ssh 10.0.1.42 --login ubuntu --bastion bastion.par.cloud.cetic-group.com
cetic scp ./app.tar 10.0.1.42:/srv/          # upload, since v0.34.0
cetic scp 10.0.1.42:/var/log/app ./logs -r   # recursive download
# The bastion is picked automatically among those serving the VPC of the
# target; pass --bastion if several match. (scp requires a bastion whose image
# ships a daemon recent enough to resolve CCP_TARGET.)

# Storage
cetic volume list
cetic bucket list
cetic bucket create --name backups --region RNN
cetic bucket update <bucket-uuid> --allowed-type 'image/*' --allowed-type application/pdf   # types allowed in presigned upload URLs
cetic bucket update <bucket-uuid> --max-upload-size 10MiB           # maximum size of these uploads (KiB, MiB, GiB, TiB or bytes)
cetic bucket update <bucket-uuid> --any-type --any-size             # removes the limits
# Versioning: suspended, never disabled (S3 never goes back to "never versioned")
cetic bucket versioning show <bucket-uuid>                       # state, retention period, synchronisation
cetic bucket versioning enable <bucket-uuid> --noncurrent-days 90   # enables or resumes (without -d: current period, else 30 days)
cetic bucket versioning suspend <bucket-uuid>                    # no new versions; the period does not change
cetic bucket versioning retention <bucket-uuid> --days 365       # changes the period without changing the state (1 to 3650 days)
# Confirmation asked (--yes to skip it) when old versions would be erased:
#   - shorter period;
#   - takeover of a versioning set outside the platform (often without expiry): it gets the requested period, else 30 days
# -o json / -o yaml: API response as is, nothing else on stdout

# Networking
cetic vpc list                                              # CIDR column (- if not assigned)
cetic vpc create --name prod --region RNN --cidr 10.10.0.0/16   # --cidr optional (RFC1918, /16-/24), auto-allocated when omitted
# Dedicated egress IP (since v2.2.1): without the option, shared internet egress (TCP 25 blocked)
cetic vpc create --name prod --region RNN --dedicated-egress-ip   # public IP of the VPC alone, billed, outside the IP quota
cetic vpc update <vpc-uuid> --dedicated-egress-ip                 # enable on an existing VPC (EVPN)
cetic vpc update <vpc-uuid> --no-dedicated-egress-ip [--yes]      # the IP goes back to the pool AT ONCE: it is lost
cetic vpc list                                                    # internet egress column: shared, or dedicated <IP> (status)
cetic vpc-peering list
cetic vnet-peering create --name web-to-db --vnet-a <id> --vnet-b <id>   # links 2 VNets of different VPCs
cetic vpc-peering create --name prod-to-staging --vpc-a <vpc-a-uuid> --vpc-b <vpc-b-uuid>
cetic vpc-peering get <peering-uuid>
cetic vpc-peering delete <peering-uuid>
cetic ip list
cetic ip allocate --region RNN --label prod-gateway --description "Prod static IP"
cetic ip allocate --region RNN --quantity 3 --label api-static-ip   # 3 IPs at once
cetic ip types --region RNN                                    # IP types offered (edge, firewall, nat)
cetic ip allocate --region RNN --type edge                     # pick the type (else: first type offered with free IPs)
# `firewall`: CCP private cloud only, address of the firewall private network, for every resource
cetic ip update <ip-uuid> --label new-name

# L4 Load Balancers with a Let's Encrypt certificate (since v0.19.0)
cetic lb create --name web-lb --region RNN --vnet <vnet-uuid> \
  --listener-protocol https --listener-port 443 \
  --domain www.example.com --acme-challenge http01 \
  --backend container:<ct-uuid>:8080
cetic lb acme-providers                                      # DNS-01 catalog
cetic lb backend add <lb-uuid> <listener-uuid> --container <ct-uuid> --port 8080
cetic lb backend add <lb-uuid> <listener-uuid> --vm-scale-set <vmss-uuid> --port 8080  # dynamic target
cetic lb listener add <lb-uuid> --protocol https --port 443 --domain www.example.com \
  --acme-challenge custom --cert-file fullchain.pem --key-file privkey.pem   # your own certificate
cetic lb listener rotate-cert <lb-uuid> <listener-uuid> --cert-file fullchain.pem --key-file privkey.pem
cetic lb update <lb-uuid> --error-page-file maintenance.html  # unavailability page (--reset-error-page)
cetic lb health <lb-uuid>                                    # in-service instances per scale set

# Application Gateways (L7 HTTP/HTTPS routing, since v0.11.0)
cetic appgw create --name web-edge --region RNN --plan small --vnet <VNET_UUID>
cetic appgw listener add web-edge --hostname api.example.com --acme-challenge http01
cetic appgw tg create web-edge --name api-pool
cetic appgw tg member add web-edge --tg-id <tg-uuid> --container <ct-uuid> --port 8080
cetic appgw route create web-edge --listener-id <lst-uuid> --target-group-id <tg-uuid> \
  --path /api --rate-limit 100 --waf-preset strict
cetic appgw health web-edge                                  # observed member health per replica

# Networks: egress mode (since v1.6.0)
cetic vpc vnet list <VPC>             # egress column: internet egress or isolated network
cetic k8s create --name prod --region RNN --vpc <VPC> --vnet <ISOLATED_VNET>
                                      # an isolated network is accepted (reminder shown);
                                      # --ingress-ip / --apiserver-ip are refused there:
                                      # the API would reserve the IP without being able to attach it

# Private DNS (since v1.6.0)
cetic dns zone create corp.internal --vpc prod
cetic dns record set corp.internal www A 10.0.0.10      # REPLACES the (name, type) pair
cetic dns zone get corp.internal                        # resolver: one address per subnet

# Hosted email (since v1.6.0)
cetic email domain create example.com
cetic email domain show example.com                     # DNS records + state
cetic email account create contact@example.com          # password prompted, never as an argument
cetic email alias create info@example.com --to contact@example.com

# Databases
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --plan small   # without --engine-version: catalog default version
cetic db pg versions                                     # versions offered and default version
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --engine-version 17
cetic db pg create --name app-db --region RNN --vpc <VPC> --vnet <VNET> --replicas 3 \
    --database app --pgbouncer --tag prod                # HA (3 replicas), initial database, PgBouncer (HA only, not modifiable)
cetic db redis create --name cache --region RNN --vpc <VPC> --vnet <VNET> --replicas 1  # --tier dev|prod still accepted (dev = 1, prod = 3)
cetic db pg credentials <id>

# PostgreSQL extensions: to be enabled on the instance by support first
cetic db pg extensions                                   # catalog of the default version (--version 17 for another one)
cetic db pg extensions-set <id> --allow postgis --allow postgis_topology --wait
cetic db pg extensions-set <id> --allow pg_cron --preload pg_cron \
    --cron-database jobs --yes                           # preloading: restarts the instance
cetic db pg extensions-set <id> --clear-allowed          # refused while an extension is installed
cetic db pg extensions-set <id> --clear-cron-database    # default pg_cron database
CCP_OUTPUT=json cetic db pg extensions-set <id> --allow vector --wait   # scriptable output
# then, as the database owner: CREATE EXTENSION postgis;
# pgcrypto, pg_trgm... are created directly, without allowance

# IAM Roles v1 (AWS-style, since v0.8.0)
cetic iam roles list                                     # custom + built-ins
cetic iam built-ins list                                 # 10 CETIC built-in roles
cetic iam roles create --name CIDeployer --policy-file ./ci-deployer.policy.json
cetic iam roles attach CIDeployer --principal-type service_account --principal-id ci-pipeline
cetic iam who-am-i --effective-permissions
cetic iam simulate --action registry:Pull --resource "arn:ccp:registry:rnn:UUID:registry/myreg"

# Service accounts (ccp_sa_ token, distinct from API keys)
cetic service-account create --name ci-pipeline --expires-in-days 365 --save-keyring
cetic service-account rotate ci-pipeline --save-keyring   # new token, old one invalidated
cetic service-account revoke ci-pipeline --yes

# Container registry (CCR)
cetic registry create -n myreg --region RNN              # default: --no-public --private
cetic registry create -n public-reg --region RNN --public --no-private
cetic registry update myreg --public                     # toggle Internet exposure on
cetic registry update myreg --tags env=prod,team=core    # edit tags
cetic registry login myreg                               # docker login via subprocess + keyring
cetic registry user add myreg --username ci
cetic registry acl set myreg --user ci --repo "myapp/*" --actions pull,push
cetic registry repos myreg --all
cetic registry tags myreg myapp/api
cetic registry tag delete myreg myapp/api v1.0.0 --yes
cetic registry gc myreg --wait                           # exit 1 if refused or failed
cetic registry gc-status myreg                           # last cleanup outcome
cetic registry cleanup list myreg                        # scheduled image cleanup (see registry.md)

# Templates (custom)
cetic template list
cetic template get <id>

# Help
cetic --help
cetic <command> --help
```

[Back to the README](../README.md)
