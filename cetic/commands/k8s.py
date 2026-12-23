"""cetic k8s — clusters Kubernetes managés (CCKS)."""

import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, NoReturn

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._catalog import render_compute_plans
from cetic.commands._render import filter_region, render_list, render_one, shown
from cetic.i18n import tr


def _parse_label_arg(label_str: str) -> tuple[str, str]:
    """Parse `key=value` → (key, value). Raise typer.BadParameter if invalid."""
    if "=" not in label_str:
        raise typer.BadParameter(
            tr("Invalid label '{label}', expected 'key=value'").format(label=label_str))
    key, _, value = label_str.partition("=")
    key = key.strip()
    if not key:
        raise typer.BadParameter(
            tr("Invalid label '{label}', empty key").format(label=label_str))
    return key, value


def _parse_taint_arg(taint_str: str) -> dict[str, str | None]:
    """Parse `key=value:effect` or `key:effect` → dict. Raise on invalid."""
    if ":" not in taint_str:
        raise typer.BadParameter(
            tr("Invalid taint '{taint}', expected 'key=value:effect' "
               "(effect ∈ NoSchedule|PreferNoSchedule|NoExecute)").format(taint=taint_str)
        )
    head, _, effect = taint_str.rpartition(":")
    effect = effect.strip()
    if effect not in ("NoSchedule", "PreferNoSchedule", "NoExecute"):
        raise typer.BadParameter(
            tr("Invalid taint effect '{effect}', must be "
               "NoSchedule|PreferNoSchedule|NoExecute").format(effect=effect)
        )
    if "=" in head:
        key, _, value = head.partition("=")
        key = key.strip()
        value = value.strip() or None
    else:
        key = head.strip()
        value = None
    if not key:
        raise typer.BadParameter(
            tr("Invalid taint '{taint}', empty key").format(taint=taint_str))
    return {"key": key, "value": value, "effect": effect}


# ── Erreurs de l'API ──────────────────────────────────────────────────────

#: Codes machine des refus CCKS (#2143) — `detail.code` du corps de l'erreur.
CODE_PLAN_RECREATION = "ccks_plan_change_requires_recreation"
CODE_PLAN_NODE_LIMIT = "ccks_plan_node_limit"
CODE_IP_BLOCK_NOT_EXTENDABLE = "ccks_node_ip_block_not_extendable"
#: DNS personnalisé refusé (#2181) : `detail.errors`, un motif par ligne.
CODE_CUSTOM_DNS_INVALID = "custom_dns_invalid"


def _error_hint(e: client.APIError) -> str | None:
    """Conseil actionnable selon le `code` du corps (ou le statut 402).

    Le message de l'API (`e.detail`) dit ce qui est refusé ; le conseil dit
    quoi faire avec le CLI. `None` quand l'erreur n'appelle rien de plus."""
    body = e.body or {}
    if e.code == CODE_PLAN_RECREATION:
        return _recreation_hint(body.get("to") or "<plan>")
    if e.code == CODE_PLAN_NODE_LIMIT:
        plan = body.get("plan") or "?"
        return tr(
            "Plan {plan}: at most {max} nodes, {requested} requested (sum, per pool, of "
            "max(replicas, max)). Lower --replicas / --max, or change the "
            "plan (cetic k8s cluster-plans, cetic k8s set-plan)."
        ).format(plan=plan, max=body.get("max_nodes", "?"),
                 requested=body.get("requested_nodes", "?"))
    if e.code == CODE_IP_BLOCK_NOT_EXTENDABLE:
        return tr(
            "Node address block: {size}, {required} needed. This cluster cannot "
            "move up a plan live: recreate it with the target plan."
        ).format(size=body.get("node_ip_block_size", "?"), required=body.get("required", "?"))
    if e.code == CODE_CUSTOM_DNS_INVALID:
        lignes = []
        for err in body.get("errors") or []:
            if not isinstance(err, dict):
                continue
            idx = err.get("index")
            num = tr("line {n}").format(n=idx + 1) if isinstance(idx, int) else tr("list")
            dom = f" ({err['domain']})" if err.get("domain") else ""
            lignes.append(f"  {num}{dom}: {err.get('message') or err.get('reason') or '?'}")
        return "\n".join(lignes) or None
    if e.status_code == 402:
        url = body.get("action_url")
        if url:
            return tr("Spending cap reached: raise it before trying again ({url}).").format(
                url=url)
        return tr("Spending cap reached: raise it before trying again (console, Billing).")
    return None


def _recreation_hint(cible: str) -> str:
    return tr(
        "Starter ↔ Standard/Pro cannot be changed live: create a new "
        "cluster with --plan {plan} (cetic k8s create … --plan {plan}) "
        "then migrate the workloads."
    ).format(plan=cible)


def _fail(e: client.APIError) -> NoReturn:
    """Affiche l'erreur de l'API (et son conseil éventuel) puis sort en 1."""
    # stderr : `kubeconfig > fichier` et `-o json` ne reçoivent jamais l'erreur.
    rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]", file=sys.stderr)
    hint = _error_hint(e)
    if hint:
        rprint(f"[dim]{hint}[/dim]", file=sys.stderr)
    raise typer.Exit(1)


def _warn(message: str) -> None:
    """Avertissement sur stderr : la sortie json/yaml (stdout) reste lisible."""
    rprint(f"[yellow]⚠[/yellow] {message}", file=sys.stderr)


def _is_table() -> bool:
    return config.get_output() not in ("json", "yaml")


app = typer.Typer(help="CETIC Cloud Kubernetes Service (CCKS)")
pool_app = typer.Typer(help=tr("Node pools of a K8s cluster"))
app.add_typer(pool_app, name="pool")
maintenance_app = typer.Typer(
    help=tr("Automatic updates of a cluster (patches, window, freezes)"))
app.add_typer(maintenance_app, name="maintenance")
oidc_app = typer.Typer(help=tr("SSO (OIDC) of a cluster: kubectl login through your IdP"))
app.add_typer(oidc_app, name="oidc")
dns_app = typer.Typer(
    help=tr("DNS of a cluster: custom DNS (your servers) and state of the VPC private DNS"))
app.add_typer(dns_app, name="dns")


VALID_TIERS = ("dev", "prod")
VALID_KUBECONFIG_MODES = ("private", "public", "sso", "sso-private")
_SSO_KUBECONFIG_MODES = ("sso", "sso-private")

# Familles d'OS proposées pour les nœuds K8s (slug backend `os_image`).
# Rocky Linux 9 est retiré de la plateforme (cetic-cloud-platform#2155) : refusé
# en écriture, mais une valeur `rocky9` lue (cluster ou pool existant) reste
# affichée avec son libellé.
VALID_OS = ("flatcar", "ubuntu", "rocky10")
_OS_RETIRES = {"rocky9": "Rocky Linux 9"}
_OS_LABEL = {
    "flatcar": "Flatcar",
    "ubuntu": "Ubuntu",
    "rocky10": "Rocky Linux 10",
    "rocky9": "Rocky Linux 9",
}


def _normalize_os(os_slug: str, option: str = "--os") -> str:
    """Slug d'OS validé (insensible à la casse) ; sort en 1 sinon."""
    os_norm = os_slug.strip().lower()
    if os_norm in _OS_RETIRES:
        rprint("[red]" + tr("{option} {os}: {label} is retired from the "
                            "platform. Allowed values: {values}.").format(
                   option=option, os=os_norm, label=_OS_RETIRES[os_norm],
                   values=", ".join(VALID_OS)) + "[/red]",
               file=sys.stderr)
        raise typer.Exit(1)
    if os_norm not in VALID_OS:
        rprint("[red]" + tr("Invalid {option}: '{value}'. Allowed values: {values}.").format(
                   option=option, value=os_slug, values=", ".join(VALID_OS)) + "[/red]",
               file=sys.stderr)
        raise typer.Exit(1)
    return os_norm


def _fmt_os(os_slug: str | None) -> str:
    """Renvoie le libellé lisible d'un slug d'OS (`os_image`)."""
    if not os_slug:
        return "-"
    return _OS_LABEL.get(os_slug, os_slug)


# Version K8s : `vX.Y.Z` ou `X.Y.Z` (le backend re-valide ≤ control plane → 422 sinon).
_K8S_VERSION_RE = re.compile(r"^v?\d+\.\d+\.\d+$")


def _validate_k8s_version(version: str) -> str:
    """Valide le format `vX.Y.Z` / `X.Y.Z`. Raise typer.BadParameter sinon."""
    if not _K8S_VERSION_RE.match(version):
        raise typer.BadParameter(
            tr("Invalid Kubernetes version: '{version}'. Expected format: X.Y.Z "
               "(e.g. 1.34.8).").format(version=version)
        )
    return version


def _fmt_pool_version(pool_version: str | None, cp_version: str | None = None) -> str:
    """Affiche la version K8s d'un pool : la version pinée, ou « (héritée) » si null.

    Quand la version du control plane est connue, on l'affiche entre parenthèses
    pour expliciter ce qui est réellement déployé : « (héritée: v1.31.0) »."""
    if pool_version:
        return pool_version
    if cp_version:
        return tr("(inherited: {version})").format(version=cp_version)
    return tr("(inherited)")


def _legacy_pool_version(pool_version: str | None, cp_version: str | None = None) -> str:
    """Valeur json/yaml figée de `_fmt_pool_version` (avant la traduction)."""
    if pool_version:
        return pool_version
    if cp_version:
        return f"(héritée: {cp_version})"  # i18n: keep
    return "(héritée)"  # i18n: keep

# Rich styling par tier — aligné console / docs.
_TIER_STYLE = {
    "dev": "cyan",
    "prod": "yellow",  # `amber` n'existe pas natif Rich ; `yellow` est la couleur amber/ambre.
}


def _fmt_tier(tier: str | None) -> str:
    """Renvoie le tier coloré pour le rendu table Rich."""
    if not tier:
        return "-"
    style = _TIER_STYLE.get(tier, "white")
    return f"[{style}]{tier}[/{style}]"


# ── Plans du plan de contrôle (#2143) ─────────────────────────────────────

VALID_PLANS = ("starter", "standard", "pro")
# `tier` (déprécié) ↔ `plan` : mêmes correspondances que l'API.
_PLAN_FROM_TIER = {"dev": "starter", "prod": "standard"}
_TIER_FROM_PLAN = {"starter": "dev", "standard": "prod", "pro": "prod"}
_PLAN_STYLE = {"starter": "cyan", "standard": "yellow", "pro": "magenta"}

# Disque OS par défaut d'un pool (`CCKS_POOL_DISK_DEFAULT_GB` côté API).
POOL_DISK_DEFAULT_GB = 20
_DISK_HELP = tr(
    "OS disk size (GB) of each node. Default: {size} GB "
    "(or the minimum disk of the plan if it is larger). Set when the "
    "pool is created."
).format(size=POOL_DISK_DEFAULT_GB)


def _cluster_plan(c: dict) -> str | None:
    """Plan du cluster ; une API antérieure à #2143 n'expose que `tier`."""
    return c.get("plan") or _PLAN_FROM_TIER.get(c.get("tier") or "")


def _fmt_plan(plan: str | None) -> str:
    if not plan:
        return "-"
    style = _PLAN_STYLE.get(plan, "white")
    return f"[{style}]{plan}[/{style}]"


def _normalize_plan(plan: str) -> str:
    p = plan.lower()
    if p not in VALID_PLANS:
        rprint("[red]" + tr("Invalid {option}: '{value}'. Allowed values: {values}.").format(
            option="--plan", value=plan, values=", ".join(VALID_PLANS)) + "[/red]")
        raise typer.Exit(1)
    return p


def _fetch_cluster_plans() -> list[dict]:
    try:
        return client.get("/v1/k8s/clusters/plans")
    except client.APIError as e:
        _fail(e)


def _plan_entry(plan: str | None) -> dict | None:
    """Entrée du catalogue d'un plan, best-effort (`None` si illisible) :
    l'affichage d'un cluster ne doit pas échouer faute de catalogue."""
    if not plan:
        return None
    try:
        plans = client.get("/v1/k8s/clusters/plans")
    except Exception:  # noqa: BLE001 — lecture de confort
        return None
    return next((p for p in plans or [] if p.get("key") == plan), None)


def _fmt_price(p: dict) -> str:
    monthly = p.get("price_monthly")
    if monthly is None:
        return "-"
    try:
        if float(monthly) == 0:
            return tr("Free")
    except ValueError:
        pass
    return tr("{amount} {currency}/month").format(amount=monthly,
                                                  currency=p.get("currency") or "EUR")


# ── Mises à niveau (#2143) ────────────────────────────────────────────────

_UPGRADE_TYPE = {
    "plan_de_controle": tr("control plane"),
    "pool": "pool",
    "patch": "patch",
    "mineure": tr("minor"),
}
_UPGRADE_STATUT = {
    "en_cours": tr("in progress"),
    "en_pause": tr("paused"),
    "terminee": tr("completed"),
    "echec": tr("failed"),
    "annulee": tr("cancelled"),
    "en_attente": tr("pending"),
}


def _etapes_annulees(etapes: list[dict]) -> int:
    return sum(1 for e in etapes if e.get("statut") == "annulee")


def _fmt_patch_disponible(p: dict | None) -> str | None:
    """« v1.31.4 (plan de contrôle + 2 pool(s), ~25 min) »."""
    if not p:
        return None
    cibles = []
    if p.get("plan_de_controle"):
        cibles.append(tr("control plane"))
    pools = p.get("pools") or []
    if pools:
        cibles.append(tr("{n} pool(s)").format(n=len(pools)))
    parts = [" + ".join(cibles)] if cibles else []
    if p.get("duree_estimee_minutes"):
        parts.append(f"~{p['duree_estimee_minutes']} min")
    txt = p.get("version", "?") + (f" ({', '.join(parts)})" if parts else "")
    if p.get("templates_ok") is False:
        txt += tr(", template missing")
    return txt


def _fmt_upgrade(op: dict | None) -> str | None:
    """« patch v1.31.3 → v1.31.4, en cours (manuelle, 1/3 étapes) »."""
    if not op:
        return None
    etapes = op.get("etapes") or []
    faites = sum(1 for e in etapes if e.get("statut") == "terminee")
    details = [_UPGRADE_STATUT.get(op.get("statut", ""), op.get("statut") or "?")]
    extra = [op["origine"]] if op.get("origine") else []
    if etapes:
        extra.append(tr("{done}/{total} steps").format(done=faites, total=len(etapes)))
        if _etapes_annulees(etapes):
            extra.append(tr("{n} cancelled").format(n=_etapes_annulees(etapes)))
    return (
        f"{_UPGRADE_TYPE.get(op.get('type', ''), op.get('type') or '?')} "
        f"{op.get('version_depart') or '?'} → {op.get('version_cible', '?')}, "
        f"{details[0]}" + (f" ({', '.join(extra)})" if extra else "")
    )


def _fmt_update_column(c: dict) -> str:
    """Colonne « Mise à jour » de la liste : l'opération en cours prime sur le
    patch disponible."""
    op = c.get("upgrade_en_cours")
    if op:
        return f"{_UPGRADE_STATUT.get(op.get('statut', ''), op.get('statut'))} → {op.get('version_cible', '?')}"
    p = c.get("patch_disponible")
    if p:
        return tr("patch {version} available").format(version=p.get("version", "?"))
    return "-"


@app.command(name="list", help=tr("List the K8s clusters of the tenant."))
def list_clusters(region: str | None = typer.Option(None, "--region", "-r")) -> None:
    try:
        items = client.get("/v1/k8s/clusters", params={"region": region} if region else None)
    except client.APIError as e:
        _fail(e)
    items = filter_region(items, region)  # l'API ignore ?region=
    rows = [
        {"id": c["id"], "name": c["name"], "region": c["region"],
         "k8s_version": c.get("k8s_version", "-"),
         "os": _fmt_os(c.get("os_image")),
         "plan": _fmt_plan(_cluster_plan(c)) if _is_table() else _cluster_plan(c),
         "tier": _fmt_tier(c.get("tier")) if _is_table() else c.get("tier"),
         "status": c["status"],
         "patch_disponible": c.get("patch_disponible"),
         "upgrade_en_cours": c.get("upgrade_en_cours")}
        for c in items
    ]
    if _is_table():
        # Colonne de lecture humaine : jamais dans le JSON/YAML.
        for row, c in zip(rows, items, strict=True):
            row["update"] = _fmt_update_column(c)
    render_list(rows, title=tr("K8s clusters ({n})").format(n=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("region", tr("Region")),
                         ("k8s_version", "Version"), ("os", "OS"),
                         ("plan", "Plan"), ("status", tr("Status")),
                         ("update", tr("Update"))])


@app.command(help=tr("Details of a cluster."))
def get(cluster_id: str = typer.Argument(...)) -> None:
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    # Les champs `proxy_*` ne concernent pas le client : on les retire de la
    # sortie (table comme JSON/YAML).
    if isinstance(c, dict):
        c = {k: v for k, v in c.items() if not k.startswith("proxy_")}
    # Libellé OS lisible à côté du slug brut `os_image` (laissé intact pour les
    # scripts JSON/YAML).
    if "os_image" in c:
        c["os"] = _fmt_os(c.get("os_image"))
    # #2143 — plan et sa limite de nœuds (le cluster n'expose pas `max_nodes` :
    # lu dans le catalogue des plans, best-effort).
    plan = _cluster_plan(c)
    if plan:
        c["plan"] = plan
    if _is_table():
        # `max_nodes` n'est pas un champ de l'API : affiché en table seulement.
        entry = _plan_entry(plan)
        if entry and entry.get("max_nodes") is not None:
            c["max_nodes"] = entry["max_nodes"]
        c = _cluster_table_view(c)
    render_one(c, title=tr("Cluster {name}").format(name=c.get("name", cluster_id)))


def _fmt_pool_line(p: dict, cp_version: str | None) -> str:
    disk = (tr("{size} GB").format(size=p["disk_gb"]) if p.get("disk_gb")
            else tr("plan disk"))
    return tr("{name}: {plan}, {replicas} node(s), {disk}, {version}, {status}").format(
        name=p.get("name", "?"), plan=p.get("plan", "?"), replicas=p.get("replicas", "?"),
        disk=disk, version=_fmt_pool_version(p.get("k8s_version"), cp_version),
        status=p.get("status", "?"))


def _cluster_table_view(c: dict) -> dict:
    """Rendu table de `get` : objets imbriqués résumés en une ligne lisible.

    JSON/YAML gardent les objets bruts (scripts)."""
    out = dict(c)
    out["plan"] = _fmt_plan(c.get("plan"))
    if c.get("etcd_volume_gb") is not None:
        out["etcd_volume_gb"] = f"{c['etcd_volume_gb']} Gi"
    if "patch_disponible" in c:
        out["patch_disponible"] = _fmt_patch_disponible(c.get("patch_disponible"))
    if "upgrade_en_cours" in c:
        out["upgrade_en_cours"] = _fmt_upgrade(c.get("upgrade_en_cours"))
    if "oidc" in c:
        o = c.get("oidc")
        out["oidc"] = f"{o.get('issuer_url')} (client {o.get('client_id')})" if o else None
    if "custom_dns" in c:
        out["custom_dns"] = _fmt_custom_dns(c.get("custom_dns"))
    if "private_dns" in c:
        out["private_dns"] = _fmt_private_dns(c.get("private_dns"))
    if isinstance(c.get("node_pools"), list):
        out["node_pools"] = " ; ".join(
            _fmt_pool_line(p, c.get("k8s_version")) for p in c["node_pools"]
        ) or None
    return out


@app.command(help=tr(
    "Get the kubeconfig of the cluster (to paste into `~/.kube/config`).\n\n"
    "`private` / `public`: admin kubeconfig with a client certificate. "
    "`sso`: no certificate; `kubectl` runs `kubectl oidc-login` (kubelogin "
    "plugin, to install) and the rights come from the (Cluster)RoleBinding "
    "set on your groups (prefix `oidc:` by default). Public endpoint: the "
    "cluster must have a public IP. "
    "`sso-private`: same SSO kubeconfig, on the private endpoint of the VNet (the one of "
    "`private`): from the VPN or the VNet, without a public IP. "
    "Both SSO modes enforce PKCE (`--oidc-pkce-method=S256`)."
))
def kubeconfig(
    cluster_id: str = typer.Argument(...),
    mode: str = typer.Option(
        "private",
        "--mode",
        help=tr(
            "Kubeconfig endpoint: private (VNet, default) | public (Gateway) | "
            "sso (public endpoint, login through your identity provider with "
            "kubelogin, see cetic k8s oidc set) | sso-private (SSO on the private "
            "endpoint of the VNet: VPN or VNet, without a public IP)."
        ),
        case_sensitive=False,
    ),
) -> None:
    mode_norm = mode.lower()
    if mode_norm not in VALID_KUBECONFIG_MODES:
        rprint("[red]" + tr("Invalid {option}: '{value}'. Allowed values: {values}.").format(
            option="--mode", value=mode, values=", ".join(VALID_KUBECONFIG_MODES)) + "[/red]")
        raise typer.Exit(1)
    try:
        kc = client.get(
            f"/v1/k8s/clusters/{cluster_id}/kubeconfig",
            params={"mode": mode_norm},
        )
    except client.APIError as e:
        _fail(e)
    if isinstance(kc, dict) and "kubeconfig" in kc:
        print(kc["kubeconfig"])
    else:
        print(kc)
    if mode_norm in _SSO_KUBECONFIG_MODES:
        # Sur stderr : `> ~/.kube/config` ne doit recevoir que le YAML.
        acces = (" " + tr("Private endpoint: reachable from the VPN or the VNet of the cluster.")
                 if mode_norm == "sso-private" else "")
        rprint(
            "[dim]" + tr("SSO kubeconfig: requires the kubelogin plugin "
                         "(`kubectl krew install oidc-login`). Without a (Cluster)RoleBinding "
                         "on your groups, the user has no rights.") + f"{acces}[/dim]",
            file=sys.stderr,
        )


@app.command(help=tr(
    "List the plans available for K8s node pools (CCKS).\n\n"
    "CCKS restriction: only plans large enough for kubelet + CNI are "
    "offered (the nano/micro variants are excluded by the backend)."
))
def plans() -> None:
    render_compute_plans(kind="k8s_node", title=tr("K8s node pool plans"))


@app.command(name="cluster-plans", help=tr(
    "List the cluster plans (control plane): starter, standard, pro.\n\n"
    "The plan sets the high availability, the maximum number of nodes (sum, "
    "per pool, of max(replicas, max)), the etcd volume and the price. Not to be "
    "confused with `cetic k8s plans` (node templates of the pools)."
))
def cluster_plans() -> None:
    data = _fetch_cluster_plans()
    if not _is_table():
        render_list(data, title=tr("K8s cluster plans"), columns=[])
        return
    rows = [
        {
            "key": _fmt_plan(p.get("key")),
            "price": _fmt_price(p),
            "max_nodes": p.get("max_nodes"),
            "cp": p.get("control_plane_replicas"),
            "etcd": f"{p.get('etcd_members', '?')} × {p.get('etcd_volume_gb', '?')} Gi",
            "ha": tr("yes") if p.get("high_availability") else tr("no"),
            "block": p.get("node_ip_block_size"),
            "vnet": f"/{p['recommended_vnet_prefix']}" if p.get("recommended_vnet_prefix") else "-",
        }
        for p in data
    ]
    render_list(rows, title=tr("K8s cluster plans ({n})").format(n=len(rows)),
                columns=[("key", "Plan"), ("price", tr("Price")),
                         ("max_nodes", tr("Max nodes")),
                         ("cp", tr("Control plane replicas")), ("etcd", "etcd"),
                         ("ha", tr("High avail.")), ("block", tr("Node IP block")),
                         ("vnet", tr("Recommended VNet"))])


@app.command(help=tr("List the available Kubernetes versions."))
def versions(
    region: str | None = typer.Option(None, "--region", "-r", help=tr("Filter by region")),
) -> None:
    try:
        data = client.get("/v1/k8s/templates", params={"region": region} if region else None)
    except client.APIError as e:
        _fail(e)
    # Une version peut exister sur plusieurs OS/régions ; on dédoublonne par
    # (version, région) et on agrège les OS proposés.
    seen: dict[tuple[str, str], dict] = {}
    for t in data:
        ver = t.get("k8s_version", "")
        reg = t.get("region", "-")
        key = (ver, reg)
        row = seen.setdefault(key, {"version": ver, "region": reg, "_os": set()})
        if t.get("os_label"):
            row["_os"].add(t["os_label"])
    rows = [
        {"version": r["version"], "region": r["region"], "os": ", ".join(sorted(r["_os"])) or "-"}
        for r in seen.values()
    ]
    rows.sort(key=lambda r: (r["region"], r["version"]))
    render_list(rows, title=tr("Kubernetes versions ({n})").format(n=len(rows)),
                columns=[("version", "Version"), ("region", tr("Region")), ("os", "OS")])


def _version_sort_key(version: str | None) -> tuple[int, ...]:
    """Clé de tri numérique pour une version `vX.Y.Z` / `X.Y.Z`.

    Retourne un tuple d'entiers (major, minor, patch, …) pour trier les versions
    par ordre **décroissant** (majeure en haut). Les segments non numériques ou
    absents valent 0 → toujours comparables."""
    raw = (version or "").lstrip("vV")
    parts: list[int] = []
    for seg in raw.split("."):
        num = "".join(ch for ch in seg if ch.isdigit())
        parts.append(int(num) if num else 0)
    return tuple(parts) if parts else (0,)


@app.command(help=tr(
    "List the available Kubernetes OS templates.\n\n"
    "The key (`--template` at creation) is the `os_key` (e.g. `kube-v1-34-6`). "
    "Results sorted by descending Kubernetes version (latest first)."
))
def templates(
    region: str | None = typer.Option(None, "--region", "-r", help=tr("Filter by region")),
    name: str | None = typer.Option(
        None, "--name", "-n",
        help=tr("Filter by name (substring, case insensitive, on the key "
                "or the display name)."),
    ),
    k8s_version: str | None = typer.Option(
        None, "--k8s-version", "-k",
        help=tr("Filter by Kubernetes version (prefix, e.g. `1.34` or `v1.34.6`)."),
    ),
) -> None:
    try:
        data = client.get("/v1/k8s/templates", params={"region": region} if region else None)
    except client.APIError as e:
        _fail(e)

    if name:
        needle = name.lower()
        data = [
            t for t in data
            if needle in (t.get("os_key") or "").lower()
            or needle in (t.get("display_name") or "").lower()
        ]
    if k8s_version:
        ver = k8s_version.lstrip("vV")
        data = [t for t in data if (t.get("k8s_version") or "").lstrip("vV").startswith(ver)]

    # Tri par défaut : **nom croissant** (clé primaire — regroupe par OS) puis
    # **version Kubernetes décroissante** (majeure en haut au sein de chaque OS).
    # Double passe stable : on trie d'abord par version (clé secondaire, desc),
    # puis par nom (clé primaire) — le tri stable préserve l'ordre des versions
    # au sein d'un même nom. Le « nom » = famille OS (`os_label`) pour ne pas
    # mélanger la version embarquée dans `display_name`.
    def _name(t: dict) -> str:
        return (t.get("os_label") or t.get("display_name") or "").lower()

    data = sorted(data, key=lambda t: _version_sort_key(t.get("k8s_version")),
                  reverse=True)
    data = sorted(data, key=_name)

    rows = [
        {
            # Un template est identifié par le COUPLE (version, OS) — `kube-v<ver>` n'est plus
            # unique depuis le multi-OS.
            "os_key": t.get("os_key", ""),                       # kube-v<ver>
            "os_tag": f"ccks-os-{t['os']}" if t.get("os") else "-",  # ccks-os-<slug>
            "display_name": t.get("display_name", ""),
            "k8s_version": t.get("k8s_version", "-"),
            "os": t.get("os_label", "-"),
            "region": t.get("region", "-"),
            "built_at": (t.get("built_at") or "")[:10],
        }
        for t in data
    ]
    render_list(rows, title=tr("Kubernetes templates ({n})").format(n=len(rows)),
                columns=[("os_key", tr("Key (version)")), ("os_tag", tr("Key (OS)")),
                         ("display_name", tr("Name")), ("k8s_version", "Version"),
                         ("os", "OS"), ("region", tr("Region")),
                         ("built_at", tr("Built on"))])


def vnet_egress_state(vnets: list[dict], vnet_id: str) -> bool | None:
    """Le VNet a-t-il une sortie internet ? `None` = inconnu.

    `None` quand le réseau n'est pas dans la liste (course, droits partiels) :
    l'inconnu ne doit jamais se lire comme « isolé », un avertissement faux
    apprend surtout à ignorer les avertissements.
    """
    for v in vnets:
        if str(v.get("id")) == vnet_id:
            return bool(v.get("snat"))
    return None


def _guard_isolated_vnet(vpc_id: str, vnet_id: str, *, wants_public_ip: bool) -> None:
    """Réseau isolé : rappel toujours, refus quand une IP publique est demandée.

    Un cluster se crée parfaitement dans un réseau sans sortie internet (images
    préchargées dans le template, relais DNS interne) : le CLI n'écarte aucun
    VNet, c'est tout l'objet de l'issue #48.

    ⚠️ **Le garde `snat` de la plateforme est sur `attach-ip`, PAS sur la
    création.** `POST /v1/k8s/clusters` valide propriété, région et statut de
    l'IP fournie, puis la passe à `ALLOCATED` — sans jamais regarder le `snat`
    du VNet (l'unique contrôle vit dans `k8s_clusters.attach_public_ip`).
    Annoncer « seront refusés » puis afficher « ✓ Cluster créé » était donc
    faux, et laissait une IP publique réservée — donc facturée — sur un cluster
    qui ne pourra jamais la porter. On refuse ici plutôt que d'annoncer un
    refus qui n'aura pas lieu : le coût pour l'utilisateur est de retirer un
    drapeau, celui de l'inverse est une IP immobilisée en silence.

    Le refus n'a lieu que sur un `snat=false` CONSTATÉ. Lecture inaccessible ou
    VNet absent de la liste → aucun blocage : un `except` large parce qu'une
    panne réseau (`httpx`) n'est pas une `APIError`, et qu'aucune des deux ne
    doit empêcher de créer un cluster.
    """
    try:
        vnets = client.get(f"/v1/vpcs/{vpc_id}/vnets")
    except Exception:  # noqa: BLE001 — lecture de confort, jamais bloquante
        return
    if vnet_egress_state(vnets, vnet_id) is not False:
        return
    rprint(
        "[yellow]⚠[/yellow] " + tr(
            "This network is isolated (no internet egress): "
            "the cluster is created normally, but no public IP can "
            "be attached to it (attaching requires a network with internet egress).")
    )
    if wants_public_ip:
        rprint(
            "[red]" + tr("--ingress-ip / --apiserver-ip are refused here: the creation "
                         "would reserve the IP while the cluster could never carry it.")
            + "[/red]\n"
            "[dim]" + tr("Remove the flag, or target a network with internet egress "
                         "(cetic vpc vnet list <VPC>, column « Egress »).") + "[/dim]"
        )
        raise typer.Exit(1)


def _resolve_os_template_key(
    templates: list[dict], *, region: str, k8s_version: str, os_slug: str
) -> str | None:
    """Sélectionne l'`os_key` du template qui matche région + version + OS.

    Retourne la clé du premier template dont (`os`, `k8s_version`, `region`)
    correspond exactement au triplet demandé, ou `None` si aucun ne matche
    (le backend re-validera de toute façon, 422 sinon)."""
    voulu = k8s_version.lstrip("vV")
    for t in templates:
        if (
            t.get("os") == os_slug
            and (t.get("k8s_version") or "").lstrip("vV") == voulu
            and (t.get("region") or "").upper() == region.upper()
        ):
            return t.get("os_key")
    return None


def _derniere_version(templates: list[dict], *, region: str, os_slug: str) -> str | None:
    """Version la plus récente buildée pour la région et l'OS : défaut de
    `--version`. L'ancien défaut figé (`v1.31.0`) ne correspondait à aucun
    build en service."""
    versions = [
        (t.get("k8s_version") or "").lstrip("vV")
        for t in templates
        if t.get("os") == os_slug and (t.get("region") or "").upper() == region.upper()
        and t.get("k8s_version")
    ]
    return max(versions, key=_version_sort_key) if versions else None


@app.command(help=tr("Create a K8s cluster (provisioning ~5-15 min, asynchronous)."))
def create(
    name: str = typer.Option(..., "--name", "-n"),
    region: str = typer.Option(..., "--region", "-r"),
    vpc_id: str = typer.Option(..., "--vpc"),
    vnet_id: str = typer.Option(
        ..., "--vnet",
        help=tr(
            "Subnet of the nodes. An isolated network (without internet egress) is "
            "accepted; no public IP can then be attached. "
            "See: cetic vpc vnet list <VPC>."
        ),
    ),
    k8s_version: str | None = typer.Option(
        None, "--version",
        help=tr("Kubernetes version of the CONTROL PLANE (e.g. 1.34.8). Omitted = the "
                "latest available in the region for the chosen OS."),
    ),
    pool_version: str | None = typer.Option(
        None, "--pool-version",
        help=tr(
            "Kubernetes version (workers) of the initial pool. Omitted = inherits the "
            "control plane one. Must be ≤ --version (the backend re-validates → 422)."
        ),
    ),
    os_image: str | None = typer.Option(
        None,
        "--os",
        help=tr("OS of the nodes of the initial pool, and default OS of new pools: "
                "flatcar (default) | ubuntu | rocky10. Can be changed later: "
                "cetic k8s update --os. With --template: the one of the template if it is "
                "the only OS of this key in the region, otherwise flatcar."),
        case_sensitive=False,
    ),
    os_template_key: str | None = typer.Option(
        None,
        "--template",
        help=tr(
            "OS template key (e.g. kube-v1-34-8). Optional: when omitted, "
            "resolved automatically from --version + --os."
        ),
    ),
    plan: str | None = typer.Option(
        None,
        "--plan",
        help=tr(
            "Cluster plan: starter (default, free, without high availability) | "
            "standard | pro (high availability). Limits and prices: "
            "cetic k8s cluster-plans."
        ),
        case_sensitive=False,
    ),
    tier: str | None = typer.Option(
        None,
        "--tier",
        help=tr("DEPRECATED, use --plan (dev = starter, prod = standard)."),
        case_sensitive=False,
    ),
    # Pool initial
    pool_name: str = typer.Option("default", "--pool-name"),
    pool_plan: str = typer.Option("small", "--pool-plan"),
    pool_replicas: int = typer.Option(1, "--pool-replicas"),
    pool_disk_gb: int | None = typer.Option(
        None, "--disk-gb",
        help=_DISK_HELP,
    ),
    pool_min: int | None = typer.Option(None, "--pool-min", help=tr("Enables the autoscaler")),
    pool_max: int | None = typer.Option(None, "--pool-max"),
    # Autoscaler timers
    scale_down_delay: str = typer.Option(
        "10m", "--scale-down-delay", help=tr("Delay before scale-down after a scale-up")),
    scale_down_unneeded: str = typer.Option(
        "10m", "--scale-down-unneeded", help=tr("Time before an unneeded node is removed")),
    # Ingress controller
    no_ingress: bool = typer.Option(
        False, "--no-ingress", help=tr("Disable the ingress controller")),
    ingress_scope: str = typer.Option("internal", "--ingress-scope", help="internal | external"),
    ingress_class: str = typer.Option("incluster", "--ingress-class", help="incluster | managed"),
    ingress_ip_id: str | None = typer.Option(
        None, "--ingress-ip", help=tr("UUID of a public IP reserved beforehand for the ingress")),
    ingress_internal_ip: str | None = typer.Option(None, "--ingress-internal-ip"),
    # API server
    apiserver_ip_id: str | None = typer.Option(
        None, "--apiserver-ip", help=tr("UUID of a public IP for the apiserver")),
    apiserver_internal_ip: str | None = typer.Option(None, "--apiserver-internal-ip"),
) -> None:
    plan_norm = _normalize_plan(plan) if plan is not None else None
    if tier is not None:
        tier_norm = tier.lower()
        if tier_norm not in VALID_TIERS:
            rprint("[red]" + tr("Invalid {option}: '{value}'. Allowed values: {values}.").format(
                option="--tier", value=tier, values=", ".join(VALID_TIERS)) + "[/red]")
            raise typer.Exit(1)
        if plan_norm is not None and _TIER_FROM_PLAN[plan_norm] != tier_norm:
            rprint("[red]" + tr("--plan {plan} and --tier {tier} (deprecated) "
                                "disagree: pass --plan only.").format(
                plan=plan_norm, tier=tier_norm) + "[/red]")
            raise typer.Exit(1)
        if plan_norm is None:
            plan_norm = _PLAN_FROM_TIER[tier_norm]
        _warn(tr("--tier is deprecated: use --plan {plan}.").format(plan=plan_norm))

    os_norm = _normalize_os(os_image) if os_image else None

    # Résolution du template : si --template n'est pas fourni, on cherche le
    # template buildé qui matche région + version + OS choisi et on envoie son
    # os_key. Le backend re-valide (os_image, version, région) → 422 sinon.
    if k8s_version is not None:
        _validate_k8s_version(k8s_version)
    resolved_template_key = os_template_key
    templates: list[dict] = []
    if not resolved_template_key or k8s_version is None or os_norm is None:
        try:
            templates = client.get("/v1/k8s/templates", params={"region": region})
        except client.APIError as e:
            if not os_template_key:
                _fail(e)
            # Avec `--template`, la liste ne sert qu'à lire la version et l'OS
            # du template : son échec (droit IAM manquant…) n'empêche pas une
            # création qui donne `--version`.
            templates = []
        if os_template_key:
            # `--template` fourni : sa version (pas la plus récente de la
            # région) et son OS. ⚠️ `os_key` (`kube-v1-34-8`) ne porte PAS
            # l'OS : flatcar, ubuntu et rocky10 en 1.34.8 partagent la même
            # clé. L'entrée se cherche donc sur le couple (clé, OS).
            entrees = [t for t in templates if t.get("os_key") == os_template_key]
            if os_norm is None:
                oses = {t.get("os") or "flatcar" for t in entrees}
                # Une seule famille pour cette clé : la sienne. Sinon, le
                # défaut `flatcar` (l'OS ne se déduit pas de la clé).
                os_norm = oses.pop() if len(oses) == 1 else "flatcar"
            entree = next((t for t in entrees if (t.get("os") or "flatcar") == os_norm), None)
            if entree is None and entrees:
                dispo = ", ".join(sorted(_fmt_os(t.get("os") or "flatcar") for t in entrees))
                rprint("[red]" + tr("Template {template} does not exist in {os} "
                                    "in region {region} (available: {available}). "
                                    "Choose --os accordingly.").format(
                    template=os_template_key, os=_fmt_os(os_norm), region=region,
                    available=dispo) + "[/red]")
                raise typer.Exit(1)
            if k8s_version is None:
                if entree is None:
                    # Liste vide (région sans prérequis CCKS, liste illisible)
                    # ou clé absente : la version ne peut pas être lue.
                    rprint("[red]" + tr("Unknown template in region {region}: {template}, "
                                        "its version cannot be read. Pass --version, or see: "
                                        "cetic k8s templates --region {region}.").format(
                        region=region, template=os_template_key) + "[/red]")
                    raise typer.Exit(1)
                k8s_version = (entree.get("k8s_version") or "").lstrip("vV") or None
                if k8s_version is None:
                    rprint("[red]" + tr("Template {template} does not state its version: "
                                        "pass --version.").format(
                        template=os_template_key) + "[/red]")
                    raise typer.Exit(1)
        if os_norm is None:
            os_norm = "flatcar"
        if k8s_version is None:
            k8s_version = _derniere_version(templates, region=region, os_slug=os_norm)
            if k8s_version is None:
                rprint("[red]" + tr("No {os} template available for region "
                                    "{region}. See: cetic k8s versions --region {region}.").format(
                    os=_fmt_os(os_norm), region=region) + "[/red]")
                raise typer.Exit(1)
    # L'API refuse le préfixe « v » à la création d'un cluster (422), alors que
    # les pools et `upgrade-version` le retirent.
    k8s_version = k8s_version.lstrip("vV")
    if not resolved_template_key:
        resolved_template_key = _resolve_os_template_key(
            templates, region=region, k8s_version=k8s_version, os_slug=os_norm
        )
        if not resolved_template_key:
            rprint("[red]" + tr("No {os} template in {version} "
                                "available for region {region}. "
                                "See: cetic k8s templates --region {region}.").format(
                os=_fmt_os(os_norm), version=k8s_version, region=region) + "[/red]")
            raise typer.Exit(1)

    if pool_version is not None:
        _validate_k8s_version(pool_version)

    # Un VNet sans sortie internet est accepté (rien ne le filtre ici) ; on dit
    # ce qu'il implique avant de lancer un provisioning de 5-15 min, et on
    # refuse la seule combinaison que la plateforme laisse passer en silence.
    _guard_isolated_vnet(
        vpc_id, vnet_id, wants_public_ip=bool(ingress_ip_id or apiserver_ip_id)
    )

    pool_body: dict = {"name": pool_name, "plan": pool_plan, "replicas": pool_replicas}
    if pool_min is not None:
        pool_body["min_size"] = pool_min
    if pool_max is not None:
        pool_body["max_size"] = pool_max
    if pool_version is not None:
        pool_body["k8s_version"] = pool_version
    if pool_disk_gb is not None:
        pool_body["disk_gb"] = pool_disk_gb

    body: dict = {
        "name": name,
        "region": region,
        "vpc_id": vpc_id,
        "vnet_id": vnet_id,
        "k8s_version": k8s_version,
        "os_image": os_norm,
        "os_template_key": resolved_template_key,
        "initial_pool": pool_body,
        "autoscaler_scale_down_delay_after_add": scale_down_delay,
        "autoscaler_scale_down_unneeded_time": scale_down_unneeded,
        "ingress_controller_enabled": not no_ingress,
        "ingress_controller_scope": ingress_scope,
        "ingress_controller_class": ingress_class,
    }
    # Ni --plan ni --tier : rien d'envoyé, le serveur applique son défaut
    # (starter). `tier` est transmis quand il est fourni : une API antérieure à
    # #2143 ignore `plan` et créerait sinon un cluster `dev` en silence.
    if plan_norm is not None:
        body["plan"] = plan_norm
        # `tier` cohérent toujours joint : une API antérieure à #2143 ne lit que lui.
        body["tier"] = tier.lower() if tier is not None else _TIER_FROM_PLAN[plan_norm]
    elif tier is not None:
        body["tier"] = tier.lower()
    if ingress_ip_id:
        body["ingress_public_ip_id"] = ingress_ip_id
    if ingress_internal_ip:
        body["ingress_internal_ip"] = ingress_internal_ip
    if apiserver_ip_id:
        body["apiserver_public_ip_id"] = apiserver_ip_id
    if apiserver_internal_ip:
        body["apiserver_internal_ip"] = apiserver_internal_ip

    try:
        c = client.post("/v1/k8s/clusters", json=body)
    except client.APIError as e:
        _fail(e)
    rprint(
        "[green]✓[/green] " + tr("Cluster created: [bold]{id}[/bold] "
                                 "(plan: {plan}, status: {status})").format(
            id=c["id"], plan=_cluster_plan(c) or plan_norm or "starter",
            status=c.get("status", "?"))
    )
    rprint("[dim]" + tr("Provisioning takes 5-15 min. Follow with: cetic k8s get <ID>")
           + "[/dim]")


@app.command(name="set-plan", help=tr(
    "Change the plan of the cluster.\n\n"
    "Standard ↔ Pro: live (the control plane goes from 2 to 3 replicas, or "
    "the reverse). Starter ↔ Standard/Pro: refused, the cluster must be recreated. "
    "A downgrade is refused if the nodes of the pools exceed the limit of the target "
    "plan. The price of the plan applies as soon as it changes."
))
def set_plan(
    cluster_id: str = typer.Argument(...),
    plan: str = typer.Option(
        ..., "--plan", "-p",
        help=tr("Target plan: starter | standard | pro (see cetic k8s cluster-plans)."),
        case_sensitive=False,
    ),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    plan_norm = _normalize_plan(plan)
    try:
        actuel = _cluster_plan(client.get(f"/v1/k8s/clusters/{cluster_id}"))
    except client.APIError as e:
        _fail(e)
    if actuel == plan_norm:
        rprint("[yellow]" + tr("The cluster is already on plan {plan}: nothing to "
                               "change.").format(plan=plan_norm) + "[/yellow]")
        raise typer.Exit(0)
    if actuel and (actuel == "starter") != (plan_norm == "starter"):
        # Même refus que l'API (409), avant toute confirmation.
        rprint("[red]" + tr("Moving from {current} to {plan} requires recreating the "
                            "cluster.").format(current=actuel, plan=plan_norm) + "[/red]",
               file=sys.stderr)
        rprint(f"[dim]{_recreation_hint(plan_norm)}[/dim]", file=sys.stderr)
        raise typer.Exit(1)
    if not yes and not typer.confirm(
        tr("Move cluster {cluster} from plan {current} to plan {plan}? "
           "The price of the plan applies as soon as it changes.").format(
            cluster=cluster_id, current=actuel or "?", plan=plan_norm),
        err=True,
    ):
        raise typer.Abort()
    try:
        c = client.patch(f"/v1/k8s/clusters/{cluster_id}", json={"plan": plan_norm})
    except client.APIError as e:
        _fail(e)
    rprint(
        "[green]✓[/green] " + tr("Cluster plan: [bold]{plan}[/bold] (status: {status})").format(
            plan=_cluster_plan(c) or plan_norm, status=c.get("status", "?"))
    )


@app.command(name="update", help=tr(
    "Modify a cluster: default OS of new pools (`--os`).\n\n"
    "A pool created without `--os` takes the default OS of the cluster. Changing it "
    "touches no node: the pools that inherited it are first pinned to "
    "their current OS. Refused (422) if the OS has no template for the version of the "
    "cluster in its region, or if the chart of the cluster does not render it."
))
def update_cluster(
    cluster_id: str = typer.Argument(...),
    os_image: str | None = typer.Option(
        None, "--os",
        help=tr("Default OS of new pools: flatcar | ubuntu | rocky10. The "
                "existing pools keep their OS."),
        case_sensitive=False,
    ),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if os_image is None:
        rprint("[yellow]" + tr("No parameter to modify (--os).") + "[/yellow]", file=sys.stderr)
        raise typer.Exit(0)
    os_norm = _normalize_os(os_image)
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    actuel = c.get("os_image")
    if actuel == os_norm:
        rprint("[yellow]" + tr("Default OS of new pools already {os}: "
                               "nothing to change.").format(os=_fmt_os(os_norm)) + "[/yellow]",
               file=sys.stderr)
        raise typer.Exit(0)
    heritiers = [p.get("name") or p.get("id") or "?" for p in c.get("node_pools") or []
                 if isinstance(p, dict) and not p.get("os_image")]
    rprint(tr("Default OS of new pools of cluster {cluster}: {current} → {new}.").format(
               cluster=c.get("name", cluster_id), current=_fmt_os(actuel), new=_fmt_os(os_norm)),
           file=sys.stderr)
    if heritiers:
        rprint(tr("Pools pinned to {os} (they inherited it): "
                  "{pools}. No node changes.").format(os=_fmt_os(actuel),
                                                      pools=", ".join(heritiers)),
               file=sys.stderr)
    else:
        rprint(tr("The existing pools keep their OS: no node changes."), file=sys.stderr)
    if not yes and not typer.confirm(tr("Apply?"), err=True):
        raise typer.Abort()
    try:
        c = client.patch(f"/v1/k8s/clusters/{cluster_id}", json={"os_image": os_norm})
    except client.APIError as e:
        _fail(e)
    # Une API antérieure à cetic-cloud-platform#2155 ignore `os_image` dans le
    # PATCH et renvoie l'OS inchangé : c'est un échec, pas un succès.
    if c.get("os_image") != os_norm:
        rprint("[red]" + tr("Error: the platform did not apply the change "
                            "(default OS still {os}). This "
                            "change requires the API of cetic-cloud-platform#2155.").format(
                   os=_fmt_os(c.get("os_image"))) + "[/red]",
               file=sys.stderr)
        raise typer.Exit(1)
    if _emit_machine(c):
        return
    rprint("[green]✓[/green] " + tr("Default OS of new pools: [bold]{os}[/bold]").format(
        os=_fmt_os(os_norm)))


@app.command(name="upgrade-version", help=tr(
    "Upgrade the CONTROL PLANE only (one minor at a time).\n\n"
    "The pools do not move: those that inherited the version of the control "
    "plane are pinned to the old one. Then upgrade them one by "
    "one (`cetic k8s pool upgrade`). For a simple patch, control plane and "
    "pools at once: `cetic k8s upgrade-patch`. Refused (422) if a pool "
    "would stay more than 3 minors behind."
))
def upgrade_version(
    cluster_id: str = typer.Argument(...),
    k8s_version: str = typer.Option(..., "--version", "-v", help=tr("E.g. v1.32.0")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    _validate_k8s_version(k8s_version)
    if not yes and not typer.confirm(
        tr("Upgrade the control plane of cluster {cluster} to "
           "{version} (the pools stay on their version)?").format(
            cluster=cluster_id, version=k8s_version),
        err=True,
    ):
        raise typer.Abort()
    try:
        c = client.post(f"/v1/k8s/clusters/{cluster_id}/upgrade-version",
                        json={"k8s_version": k8s_version})
    except client.APIError as e:
        _fail(e)
    rprint(
        "[green]✓[/green] " + tr("Control plane → {version} (status: {status})").format(
            version=c.get("k8s_version", k8s_version), status=c.get("status", "?"))
    )
    cible = c.get("k8s_version") or k8s_version
    restants = [
        p for p in c.get("node_pools") or []
        if _norm_version(p.get("k8s_version") or cible) != _norm_version(cible)
    ]
    if restants:
        rprint(tr("Pools left on their version, to upgrade one by one:"))
        for p in restants:
            rprint(
                f"  {p.get('name', p.get('id'))} ({p.get('k8s_version')}): "
                f"cetic k8s pool upgrade {cluster_id} {p.get('id')} --version {cible}"
            )


def _norm_version(v: str | None) -> str:
    return (v or "").lstrip("vV")


@app.command(name="upgrade", hidden=True, help=tr(
    "DEPRECATED: alias of `cetic k8s upgrade-version` (control plane only)."))
def upgrade_deprecated(
    cluster_id: str = typer.Argument(...),
    k8s_version: str = typer.Option(..., "--version", "-v"),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    _warn(tr("`cetic k8s upgrade` is deprecated: use `cetic k8s upgrade-version` "
             "(control plane only)."))
    upgrade_version(cluster_id=cluster_id, k8s_version=k8s_version, yes=yes)


@app.command(name="upgrade-patch", help=tr(
    "Apply the available patch in one go: control plane then pools.\n\n"
    "A PATCH upgrade that is paused (maintenance window over) is "
    "offered for immediate resumption. A paused upgrade of another type "
    "(control plane, pool, minor) is not resumed here: cancel it with "
    "`cetic k8s upgrade-cancel`.\n\n"
    "The target is the patch shown by `cetic k8s get` (`patch_disponible`): "
    "control plane first, then each pool of the same minor, one after "
    "the other (progressive replacement of the nodes, with drain). The pools of "
    "another minor are not touched. If the available patch changes between "
    "the display and the request, the API refuses (409): run the command again."
))
def upgrade_patch(
    cluster_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    op_courante = c.get("upgrade_en_cours")
    if op_courante and op_courante.get("statut") == "en_pause":
        if op_courante.get("type") != "patch":
            # L'API refuse (409) : seule une opération de patch se reprend ici.
            rprint("[red]" + tr("Paused upgrade of another type: {upgrade}.").format(
                       upgrade=_fmt_upgrade(op_courante)) + "[/red]", file=sys.stderr)
            rprint("[dim]" + tr("It is not resumed by the patch update: cancel it "
                                "first (cetic k8s upgrade-cancel {cluster}).").format(
                       cluster=cluster_id) + "[/dim]", file=sys.stderr)
            raise typer.Exit(1)
        if not yes and not typer.confirm(
            tr("Paused upgrade: {upgrade}. Resume it now?").format(
                upgrade=_fmt_upgrade(op_courante)),
            err=True,
        ):
            raise typer.Abort()
        try:
            # Sans `?version=` : l'API reprend l'opération en pause telle quelle.
            c = client.post(f"/v1/k8s/clusters/{cluster_id}/upgrade-patch")
        except client.APIError as e:
            _fail(e)
        if _emit_machine(c):
            return
        rprint("[green]✓[/green] " + tr("Upgrade resumed (status: {status}).").format(
            status=c.get("status", "?")))
        rprint("[dim]" + tr("Follow with: cetic k8s upgrades {cluster}").format(
            cluster=cluster_id) + "[/dim]")
        return
    patch = c.get("patch_disponible")
    if not patch:
        en_cours = _fmt_upgrade(c.get("upgrade_en_cours"))
        if en_cours:
            rprint("[yellow]" + tr("Upgrade already in progress: {upgrade}.").format(
                       upgrade=en_cours) + "[/yellow]",
                   file=sys.stderr)
        else:
            rprint("[yellow]" + tr("No patch available for this cluster.") + "[/yellow]",
                   file=sys.stderr)
        raise typer.Exit(0)
    version = patch.get("version")
    if not version or not _K8S_VERSION_RE.match(version):
        rprint("[red]" + tr("Unreadable available patch: {patch}.").format(
            patch=repr(patch)) + "[/red]", file=sys.stderr)
        raise typer.Exit(1)
    if patch.get("templates_ok") is False:
        _warn(tr("No {version} template is ready for the OS of at least one pool: "
                 "the API will refuse the upgrade.").format(version=version))
    if not yes and not typer.confirm(
        tr("Apply patch {patch} to cluster {cluster}?").format(
            patch=_fmt_patch_disponible(patch), cluster=cluster_id),
        err=True,
    ):
        raise typer.Abort()
    try:
        # `?version=` : l'API refuse (409) si le patch a changé depuis la lecture.
        c = client.post(f"/v1/k8s/clusters/{cluster_id}/upgrade-patch?version={version}")
    except client.APIError as e:
        _fail(e)
    if _emit_machine(c):
        return
    rprint("[green]✓[/green] " + tr("Patch {version} started (status: {status}).").format(
        version=version, status=c.get("status", "?")))
    op = _fmt_upgrade(c.get("upgrade_en_cours"))
    if op:
        rprint(f"[dim]{op}[/dim]")
        rprint("[dim]" + tr("Follow with: cetic k8s upgrades {cluster}").format(
            cluster=cluster_id) + "[/dim]")


def _emit_machine(c: dict) -> bool:
    """`-o json|yaml` : émet le cluster renvoyé sur stdout (sans les champs
    `proxy_*`, comme `get`) et rend True ; en table, ne fait rien."""
    if _is_table():
        return False
    render_one({k: v for k, v in (c or {}).items() if not k.startswith("proxy_")},
               title="Cluster")
    return True


@app.command(name="upgrade-cancel", help=tr(
    "Cancel the remaining steps of a PAUSED upgrade.\n\n"
    "The pending steps become « cancelled » and the version they were to "
    "set is restored; the steps already completed stay in place (no "
    "rollback). A step in progress always finishes: only a paused "
    "upgrade can be cancelled. A pool left on an older minor can "
    "no longer create a node until it is upgraded."
))
def upgrade_cancel(
    cluster_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    op = c.get("upgrade_en_cours")
    if not op or op.get("statut") != "en_pause":
        if op:
            statut = _UPGRADE_STATUT.get(op.get("statut", ""), op.get("statut") or "?")
            rprint("[red]" + tr("Upgrade {status}, not paused: {upgrade}.").format(
                       status=statut, upgrade=_fmt_upgrade(op)) + "[/red]",
                   file=sys.stderr)
            rprint("[dim]" + tr("A step in progress always finishes; only a paused "
                                "upgrade can be cancelled.") + "[/dim]", file=sys.stderr)
        else:
            rprint("[red]" + tr("No pending upgrade on this cluster.") + "[/red]",
                   file=sys.stderr)
        raise typer.Exit(1)
    restantes = [
        (e.get("pool_name") or e.get("pool_id") or "pool") if e.get("type") == "pool"
        else tr("control plane")
        for e in op.get("etapes") or [] if e.get("statut") == "en_attente"
    ]
    rprint(
        tr("Paused upgrade: {type} to {version} ({origin}).\n"
           "Cancelled steps: {steps}; the completed steps "
           "stay in place.").format(
            type=_UPGRADE_TYPE.get(op.get("type", ""), op.get("type") or "?"),
            version=op.get("version_cible", "?"), origin=op.get("origine") or "?",
            steps=", ".join(restantes) or tr("none")),
        file=sys.stderr,
    )
    if not yes and not typer.confirm(tr("Cancel this upgrade?"), err=True):
        raise typer.Abort()
    try:
        c = client.post(f"/v1/k8s/clusters/{cluster_id}/upgrade-cancel")
    except client.APIError as e:
        if e.status_code == 409:
            rprint("[red]" + tr("Error: {detail}").format(detail=e.detail) + "[/red]",
                   file=sys.stderr)
            rprint("[dim]" + tr("Only a paused upgrade can be cancelled; current state: "
                                "cetic k8s upgrades {cluster}.").format(cluster=cluster_id)
                   + "[/dim]", file=sys.stderr)
            raise typer.Exit(1) from None
        _fail(e)
    if _emit_machine(c):
        return
    rprint("[green]✓[/green] " + tr("Upgrade cancelled (control plane version: "
                                    "{version}, status: {status}).").format(
        version=c.get("k8s_version", "?"), status=c.get("status", "?")))
    rprint("[dim]" + tr("History: cetic k8s upgrades {cluster}").format(cluster=cluster_id)
           + "[/dim]")


@app.command(name="upgrades", help=tr(
    "Upgrade history of the cluster (manual and automatic)."))
def list_upgrades(
    cluster_id: str = typer.Argument(...),
    limit: int = typer.Option(50, "--limit", "-l", min=1, max=200),
) -> None:
    try:
        items = client.get(f"/v1/k8s/clusters/{cluster_id}/upgrades",
                           params={"limit": limit})
    except client.APIError as e:
        _fail(e)
    if not _is_table():
        render_list(items, title=tr("Upgrades"), columns=[])
        return
    rows = []
    for op in items:
        etapes = op.get("etapes") or []
        faites = sum(1 for e in etapes if e.get("statut") == "terminee")
        rows.append({
            "date": (op.get("created_at") or "")[:16].replace("T", " ") or "-",
            "type": _UPGRADE_TYPE.get(op.get("type", ""), op.get("type")),
            "origine": op.get("origine"),
            "versions": f"{op.get('version_depart') or '?'} → {op.get('version_cible', '?')}",
            "statut": _UPGRADE_STATUT.get(op.get("statut", ""), op.get("statut")),
            "etapes": (f"{faites}/{len(etapes)}"
                       + (" (" + tr("{n} cancelled").format(n=_etapes_annulees(etapes)) + ")"
                          if _etapes_annulees(etapes) else "")) if etapes else "-",
            "fin": (op.get("termine_at") or "")[:16].replace("T", " ") or "-",
            "erreur": op.get("error_message"),
        })
    render_list(rows, title=tr("Upgrades of cluster {cluster} ({n})").format(
                    cluster=cluster_id[:8], n=len(rows)),
                columns=[("date", "Date"), ("type", "Type"), ("origine", tr("Origin")),
                         ("versions", "Versions"), ("statut", tr("Status")),
                         ("etapes", tr("Steps")), ("fin", tr("End")), ("erreur", tr("Error"))])


# ── Maintenance (mise à jour automatique) ─────────────────────────────────

_JOURS = ("lun", "mar", "mer", "jeu", "ven", "sam", "dim")
_JOURS_COMPLETS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
# Abréviations exactes ou noms complets, rien d'autre (`jeuxyz` est refusé).
_JOURS_NOMS = {n: i + 1 for noms in (_JOURS, _JOURS_COMPLETS) for i, n in enumerate(noms)}
# Abréviations affichées (`maintenance get`), dans la langue de la CLI.
_JOURS_AFFICHES = (tr("Mon"), tr("Tue"), tr("Wed"), tr("Thu"), tr("Fri"), tr("Sat"), tr("Sun"))
_HEURE_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _parse_jours(raw: str) -> list[int]:
    """`2,3,4` | `mar,mer,jeu` | `2-4` → jours ISO triés (1 = lundi)."""
    jours: set[int] = set()
    for part in (x.strip().lower() for x in raw.split(",")):
        if not part:
            continue
        if re.fullmatch(r"[1-7]-[1-7]", part):
            a, b = (int(x) for x in part.split("-"))
            if a > b:
                raise typer.BadParameter(
                    tr("Reversed day range: '{range}'.").format(range=part))
            jours.update(range(a, b + 1))
        elif re.fullmatch(r"[1-7]", part):
            jours.add(int(part))
        elif part in _JOURS_NOMS:
            jours.add(_JOURS_NOMS[part])
        else:
            raise typer.BadParameter(
                tr("Invalid day: '{day}'. Expected 1-7 (1 = Monday), lun…dim or "
                   "lundi…dimanche.").format(day=part)
            )
    if not jours:
        raise typer.BadParameter(tr("--jours: at least one day."))
    return sorted(jours)


def _parse_gel(raw: str) -> dict[str, str]:
    """`AAAA-MM-JJ:AAAA-MM-JJ` → `{debut, fin}` (bornes incluses)."""
    debut_s, sep, fin_s = raw.partition(":")
    try:
        if not sep:
            raise ValueError
        debut, fin = date.fromisoformat(debut_s.strip()), date.fromisoformat(fin_s.strip())
    except ValueError:
        raise typer.BadParameter(
            tr("Invalid freeze period: '{period}'. Format: YYYY-MM-DD:YYYY-MM-DD.").format(
                period=raw)
        ) from None
    if fin < debut:
        raise typer.BadParameter(tr("Reversed freeze period: '{period}'.").format(period=raw))
    if (fin - debut).days + 1 > 31:
        raise typer.BadParameter(
            tr("Freeze period longer than 31 days: '{period}'.").format(period=raw))
    return {"debut": debut.isoformat(), "fin": fin.isoformat()}


def _fmt_fenetre(f: dict | None) -> str | None:
    if not f:
        return None
    jours = ", ".join(_JOURS_AFFICHES[j - 1] for j in f.get("jours") or [] if 1 <= j <= 7)
    return tr("{days} at {start}, {hours} h ({tz})").format(
        days=jours, start=f.get("heure_debut", "?"), hours=f.get("duree_heures", "?"),
        tz=f.get("fuseau", "?"))


def _fmt_prevue(p: dict | None) -> str | None:
    if not p:
        return None
    cibles = []
    if p.get("plan_de_controle"):
        cibles.append(tr("control plane"))
    if p.get("pools"):
        cibles.append(tr("{n} pool(s)").format(n=len(p["pools"])))
    txt = f"{p.get('type', '?')} {p.get('version', '?')}"
    if cibles:
        txt += f" ({' + '.join(cibles)})"
    if p.get("debut_prevu"):
        txt += tr(", planned on {date}").format(
            date=str(p["debut_prevu"])[:16].replace("T", " "))
    if p.get("force"):
        txt += tr(", forced")
    if p.get("motif"):
        txt += f": {p['motif']}"
    return txt


def _render_maintenance(m: dict, cluster_id: str) -> None:
    if not _is_table():
        render_one(m, title="Maintenance")
        return

    def _oui(v: Any) -> str:
        return tr("yes") if v else tr("no")

    gels = ", ".join(f"{g.get('debut')} → {g.get('fin')}" for g in m.get("dates_gel") or [])
    view = {
        "auto_patch": _oui(m.get("auto_patch")),
        "auto_mineure": _oui(m.get("auto_mineure")),
        "auto_majeure": _oui(m.get("auto_majeure")),
        "fenetre": _fmt_fenetre(m.get("fenetre")),
        "dates_gel": gels or None,
        "personnalise": _oui(m.get("personnalise")),
        "fenetre_plateforme": _fmt_fenetre(m.get("fenetre_plateforme")),
        "delai_stabilisation_jours": m.get("delai_stabilisation_jours"),
        "delai_patch_force_jours": m.get("delai_patch_force_jours"),
        "prochaine_execution": _fmt_prevue(m.get("prochaine_execution")),
        "reprise_prevue": m.get("reprise_prevue"),
        "upgrade_en_cours": _fmt_upgrade(m.get("upgrade_en_cours")),
        "notifications": len(m.get("notifications") or []),
    }
    render_one(view, title=tr("Maintenance of cluster {cluster}").format(
        cluster=cluster_id[:8]))


@maintenance_app.command(name="get", help=tr(
    "Show the automatic update settings and the next run.\n\n"
    "Defaults: automatic patch enabled, minor and major disabled, window "
    "Tuesday→Thursday 02:00 for 4 h (Europe/Paris). A patch is applied by force "
    "30 days after the release of its template, even without auto-patch."
))
def maintenance_get(cluster_id: str = typer.Argument(...)) -> None:
    try:
        m = client.get(f"/v1/k8s/clusters/{cluster_id}/maintenance")
    except client.APIError as e:
        _fail(e)
    _render_maintenance(m, cluster_id)


@maintenance_app.command(name="set", help=tr(
    "Modify the automatic update settings (omitted field = unchanged).\n\n"
    "The omitted window options keep the current window."
))
def maintenance_set(
    cluster_id: str = typer.Argument(...),
    auto_patch: bool | None = typer.Option(
        None, "--auto-patch/--no-auto-patch", help=tr("Patches applied automatically.")),
    auto_mineure: bool | None = typer.Option(
        None, "--auto-mineure/--no-auto-mineure",
        help=tr("Automatic minor upgrades (1.31 → 1.32).")),
    auto_majeure: bool | None = typer.Option(
        None, "--auto-majeure/--no-auto-majeure", help=tr("Automatic major upgrades.")),
    jours: str | None = typer.Option(
        None, "--jours",
        help=tr("Days of the window: 2,3,4 | 2-4 | mar,mer,jeu (1 = Monday).")),
    heure_debut: str | None = typer.Option(None, "--heure-debut", help=tr("Start, HH:MM.")),
    duree_heures: int | None = typer.Option(
        None, "--duree-heures", min=4, max=24, help=tr("Duration of the window (4 to 24 h).")),
    fuseau: str | None = typer.Option(
        None, "--fuseau", help=tr("IANA time zone (Europe/Paris).")),
    gels: list[str] | None = typer.Option(
        None, "--gel",
        help=tr("Period without updates YYYY-MM-DD:YYYY-MM-DD (repeatable, 31 days "
                "at most each, 12 at most). Replaces the existing list."),
    ),
    sans_gel: bool = typer.Option(
        False, "--sans-gel", help=tr("Empty the list of freeze periods.")),
) -> None:
    if gels and sans_gel:
        rprint("[red]" + tr("{a} and {b} are incompatible.").format(
            a="--gel", b="--sans-gel") + "[/red]")
        raise typer.Exit(1)
    if heure_debut is not None and not _HEURE_RE.match(heure_debut):
        rprint("[red]" + tr("Invalid --heure-debut: '{value}' (HH:MM expected).").format(
            value=heure_debut) + "[/red]")
        raise typer.Exit(1)
    body: dict[str, Any] = {}
    for key, val in (("auto_patch", auto_patch), ("auto_mineure", auto_mineure),
                     ("auto_majeure", auto_majeure)):
        if val is not None:
            body[key] = val
    if gels:
        if len(gels) > 12:
            rprint("[red]" + tr("12 freeze periods at most.") + "[/red]")
            raise typer.Exit(1)
        body["dates_gel"] = [_parse_gel(g) for g in gels]
    elif sans_gel:
        body["dates_gel"] = []
    fenetre_opts = (jours, heure_debut, duree_heures, fuseau)
    if any(v is not None for v in fenetre_opts):
        parsed_jours = _parse_jours(jours) if jours is not None else None
        # L'API attend la fenêtre complète : les morceaux omis viennent de
        # l'actuelle.
        actuelle: dict = {}
        if None in (parsed_jours, heure_debut, duree_heures, fuseau):
            try:
                actuelle = client.get(
                    f"/v1/k8s/clusters/{cluster_id}/maintenance").get("fenetre") or {}
            except client.APIError as e:
                _fail(e)
        body["fenetre"] = {
            "jours": parsed_jours if parsed_jours is not None else actuelle.get("jours"),
            "heure_debut": heure_debut if heure_debut is not None else actuelle.get("heure_debut"),
            "duree_heures": duree_heures if duree_heures is not None
            else actuelle.get("duree_heures"),
            "fuseau": fuseau if fuseau is not None else actuelle.get("fuseau"),
        }
    if not body:
        rprint("[yellow]" + tr("No parameter to modify.") + "[/yellow]")
        raise typer.Exit(0)
    try:
        m = client.put(f"/v1/k8s/clusters/{cluster_id}/maintenance", json=body)
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("Maintenance settings saved."), file=sys.stderr)
    _render_maintenance(m, cluster_id)


# ── SSO OIDC ──────────────────────────────────────────────────────────────


_OIDC_DEFAUTS: dict[str, Any] = {
    "username_claim": "email", "username_prefix": "oidc:", "groups_claim": "groups",
    "groups_prefix": "oidc:", "extra_scopes": [], "ca_pem": None,
}
_OIDC_CLES = ("issuer_url", "client_id", "username_claim", "username_prefix",
              "groups_claim", "groups_prefix", "extra_scopes", "ca_pem")
_CA_PEM_MAX = 65536


def _fmt_ca(pem: str | None) -> str | None:
    """CA abrégée pour la table : nombre de certificats et taille."""
    if not pem:
        return None
    n = pem.count("-----BEGIN CERTIFICATE-----")
    return tr("{n} PEM certificate(s), {size} characters").format(n=n, size=len(pem))


def _read_ca_file(path: Path) -> str:
    """Lit une CA PEM ; sortie propre (pas de trace) si illisible ou invalide."""
    try:
        pem = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        rprint("[red]" + tr("Unreadable --ca-file ({path}): {error}. "
                            "Expected a text PEM file (a DER certificate must be converted: "
                            "openssl x509 -inform der -in ca.der -out ca.pem).").format(
                   path=path, error=exc.__class__.__name__) + "[/red]", file=sys.stderr)
        raise typer.Exit(1) from None
    if "-----BEGIN CERTIFICATE-----" not in pem:
        rprint("[red]" + tr("--ca-file: {path} contains no PEM certificate "
                            "(-----BEGIN CERTIFICATE-----).").format(path=path) + "[/red]",
               file=sys.stderr)
        raise typer.Exit(1)
    if len(pem) > _CA_PEM_MAX:
        rprint("[red]" + tr("--ca-file: {size} characters, {max} at most.").format(
                   size=len(pem), max=_CA_PEM_MAX) + "[/red]",
               file=sys.stderr)
        raise typer.Exit(1)
    return pem


@oidc_app.command(name="get", help=tr("Show the SSO (OIDC) configuration of the cluster."))
def oidc_get(cluster_id: str = typer.Argument(...)) -> None:
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    o = c.get("oidc")
    if not _is_table():
        # JSON/YAML : `null` sans SSO, l'objet brut sinon.
        if config.get_output() == "yaml":
            import yaml
            print(yaml.safe_dump(o, allow_unicode=True, sort_keys=False), end="")
        else:
            print(json.dumps(o, ensure_ascii=False, indent=2))
        return
    if not o:
        rprint("[yellow]" + tr("SSO not configured on this cluster (cetic k8s oidc set).")
               + "[/yellow]")
        return
    vue = dict(o)
    vue["ca_pem"] = _fmt_ca(o.get("ca_pem"))
    render_one(vue, title=tr("SSO of cluster {cluster}").format(
        cluster=c.get("name", cluster_id)))


@oidc_app.command(name="set", help=tr(
    "Configure the SSO of the cluster on your identity provider (OIDC).\n\n"
    "The omitted options keep their current value (CA and scopes included), or "
    "their default if the SSO is not configured yet. The confirmation lists what "
    "changes. The apiserver restarts if the configuration changes (brief "
    "API outage on the Starter plan). Then: `cetic k8s kubeconfig <ID> "
    "--mode sso` (or `--mode sso-private` through the private endpoint), and "
    "(Cluster)RoleBinding on your prefixed groups (e.g. `oidc:admins`)."
))
def oidc_set(
    cluster_id: str = typer.Argument(...),
    issuer_url: str | None = typer.Option(
        None, "--issuer-url",
        help=tr("URL of the OIDC issuer (https, port 443, publicly reachable). "
                "Required if the SSO is not configured yet.")),
    client_id: str | None = typer.Option(
        None, "--client-id",
        help=tr("Identifier of the OIDC client. Required if the SSO is not configured yet.")),
    username_claim: str | None = typer.Option(None, "--username-claim",
                                              help=tr("Default: email.")),
    username_prefix: str | None = typer.Option(None, "--username-prefix",
                                               help=tr("Default: oidc:.")),
    groups_claim: str | None = typer.Option(
        None, "--groups-claim",
        help=tr("Claim of the groups (default: groups; see --no-groups).")),
    no_groups: bool = typer.Option(
        False, "--no-groups", help=tr("Read no groups claim.")),
    groups_prefix: str | None = typer.Option(None, "--groups-prefix",
                                             help=tr("Default: oidc:.")),
    extra_scopes: list[str] | None = typer.Option(
        None, "--scope",
        help=tr("Additional OIDC scope (repeatable, 10 at most). Replaces the list.")),
    no_scopes: bool = typer.Option(False, "--no-scopes", help=tr("Empty the list of scopes.")),
    ca_file: Path | None = typer.Option(
        None, "--ca-file", dir_okay=False,
        help=tr("CA (PEM) of the issuer if it is not signed by a public authority.")),
    no_ca: bool = typer.Option(False, "--no-ca", help=tr("Remove the configured CA.")),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    for a, b, opts in ((groups_claim, no_groups, ("--groups-claim", "--no-groups")),
                       (extra_scopes, no_scopes, ("--scope", "--no-scopes")),
                       (ca_file, no_ca, ("--ca-file", "--no-ca"))):
        if a and b:
            rprint("[red]" + tr("{a} and {b} are incompatible.").format(
                a=opts[0], b=opts[1]) + "[/red]", file=sys.stderr)
            raise typer.Exit(1)
    if issuer_url is not None:
        issuer_url = issuer_url.strip()
    if issuer_url is not None and not issuer_url.lower().startswith("https://"):
        rprint("[red]" + tr("--issuer-url must use https://.") + "[/red]", file=sys.stderr)
        raise typer.Exit(1)
    ca_pem = _read_ca_file(ca_file) if ca_file else None
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    actuelle = c.get("oidc") or None
    base = {k: (actuelle or {}).get(k, _OIDC_DEFAUTS.get(k)) for k in _OIDC_CLES}
    demandes: dict[str, Any] = {
        "issuer_url": issuer_url, "client_id": client_id,
        "username_claim": username_claim, "username_prefix": username_prefix,
        "groups_claim": groups_claim, "groups_prefix": groups_prefix,
        "extra_scopes": list(extra_scopes) if extra_scopes else None, "ca_pem": ca_pem,
    }
    body = {k: (demandes[k] if demandes[k] is not None else base[k]) for k in _OIDC_CLES}
    if no_groups:
        body["groups_claim"] = None
    if no_scopes:
        body["extra_scopes"] = []
    if no_ca:
        body["ca_pem"] = None
    body["extra_scopes"] = list(body["extra_scopes"] or [])
    manquants = [f"--{k.replace('_', '-')}" for k in ("issuer_url", "client_id")
                 if not body[k]]
    if manquants:
        rprint("[red]" + tr("SSO not configured: {options} required.").format(
                   options=tr(" and ").join(manquants)) + "[/red]",
               file=sys.stderr)
        raise typer.Exit(1)

    def _montre(k: str, v: Any) -> str:
        if k == "ca_pem":
            return _fmt_ca(v) or tr("none")
        if isinstance(v, list):
            return ", ".join(v) or tr("none")
        return tr("none") if v is None else str(v)

    if actuelle:
        changes = [f"  {k}: {_montre(k, base[k])} → {_montre(k, body[k])}"
                   for k in _OIDC_CLES if base[k] != body[k]]
        if not changes:
            rprint("[yellow]" + tr("Identical SSO configuration: nothing to change.")
                   + "[/yellow]")
            raise typer.Exit(0)
    else:
        changes = [f"  {k}: {_montre(k, body[k])}" for k in _OIDC_CLES]
    entete = (tr("SSO changes of cluster {cluster}:") if actuelle
              else tr("New SSO configuration of cluster {cluster}:")).format(cluster=cluster_id)
    rprint(entete + "\n" + "\n".join(changes), file=sys.stderr)
    if not yes and not typer.confirm(
        tr("Apply? The apiserver restarts."), err=True,
    ):
        raise typer.Abort()
    try:
        client.put(f"/v1/k8s/clusters/{cluster_id}/oidc", json=body)
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("SSO configured."))
    rprint("[dim]" + tr("Kubeconfig: cetic k8s kubeconfig {cluster} --mode sso "
                        "(or --mode sso-private from the VPN or the VNet)").format(
        cluster=cluster_id) + "[/dim]")
    rprint("[dim]" + tr("Rights: kubectl create clusterrolebinding … "
                        "--group={prefix}<group>").format(prefix=body["groups_prefix"])
           + "[/dim]")


@oidc_app.command(name="delete", help=tr(
    "Remove the SSO of the cluster (idempotent; the apiserver restarts if it was "
    "configured). The certificate kubeconfig remains the administrator access."))
def oidc_delete(
    cluster_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
        tr("Remove the SSO of cluster {cluster}?").format(cluster=cluster_id), err=True
    ):
        raise typer.Abort()
    try:
        client.delete(f"/v1/k8s/clusters/{cluster_id}/oidc")
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("SSO removed."))


# ── DNS personnalisé et DNS privé (cetic-cloud-platform#2181) ─────────────

#: 5 domaines au plus, 1 ou 2 serveurs chacun (API : `CUSTOM_DNS_MAX`).
CUSTOM_DNS_MAX = 5
_DNS_SERVEURS_MAX = 2
_DNS_LABEL = r"(?!-)[a-z0-9_-]{1,63}(?<!-)"
_DNS_FQDN_RE = re.compile(rf"^{_DNS_LABEL}(\.{_DNS_LABEL})*$")

_DNS_STATUTS = {
    "applied": tr("applied"),
    "pending": tr("pending"),
    "error": tr("error"),
    "unsupported": tr("not supported"),
}
_DNS_MOTIFS = {
    "resolver_not_ready": tr("VPC DNS resolver not ready yet"),
    "resolver_unavailable": tr("VPC DNS resolver unavailable"),
    "suspended": tr("suspended by the platform"),
    "nodes_outside_subnet": tr("nodes outside the subnet of the resolver"),
    "cluster_unreachable": tr("cluster unreachable"),
    "client_coredns_config_invalid": tr("invalid coredns-custom configuration"),
    "platform_render_suspended": tr("rendering suspended by the platform"),
    "resolver_address_invalid": tr("invalid resolver address"),
    "denylisted": tr("reserved domain"),
    "cluster_domain": tr("cluster domain"),
    "cluster_range": tr("cluster range"),
    "client_conflict": tr("declared in your coredns-custom"),
    "invalid_name": tr("invalid name"),
    "custom_dns_conflict": tr("handled by the custom DNS"),
    "invalid_server": tr("server refused"),
}


def _dns_statut(s: str | None) -> str:
    return _DNS_STATUTS.get(s or "", s or "-")


def _dns_motif(m: str | None) -> str:
    return _DNS_MOTIFS.get(m or "", m or "")


def _normaliser_domaine(d: str) -> str:
    """Comme l'API : espaces retirés, minuscules, sans point final."""
    return d.strip().lower().rstrip(".")


def _domaine_valide(d: str) -> bool:
    if not d or len(d) > 253 or not _DNS_FQDN_RE.match(d):
        return False
    # Dernier label tout numérique : CoreDNS le lirait comme une adresse.
    return not d.rsplit(".", 1)[-1].isdigit()


def _domaine_reserve(d: str) -> bool:
    return d in ("local", "cluster.local", "arpa", "in-addr.arpa") or d.endswith(
        ".cluster.local")


def _ipv4_unicast(ip: str) -> bool:
    import ipaddress

    try:
        a = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return not (a.is_unspecified or a.is_loopback or a.is_link_local or a.is_multicast
                or a.is_reserved or int(a) >> 24 == 0)


def _parse_custom_dns(valeurs: list[str]) -> list[dict[str, Any]]:
    """`DOMAINE=IP[,IP]` (répétable) → corps de `PUT …/custom-dns`.

    Contrôles locaux (forme seulement) ; l'API reste la référence : serveurs dans
    un sous-réseau du VPC, adresses réservées, zones DNS privées du VPC."""
    entrees: list[dict[str, Any]] = []
    vus: set[str] = set()
    for brut in valeurs:
        domaine, sep, serveurs = brut.partition("=")
        domaine = _normaliser_domaine(domaine)
        if not sep or not domaine:
            raise typer.BadParameter(
                tr("'{value}': expected form DOMAIN=IP[,IP] (e.g. "
                   "corp.example=10.0.1.10).").format(value=brut))
        if not _domaine_valide(domaine):
            raise typer.BadParameter(
                tr("'{domain}': invalid domain name.").format(domain=domaine))
        if _domaine_reserve(domaine):
            raise typer.BadParameter(
                tr("'{domain}': domain reserved for the cluster (cluster.local, local, "
                   "arpa).").format(domain=domaine))
        if domaine in vus:
            raise typer.BadParameter(
                tr("'{domain}': domain entered twice.").format(domain=domaine))
        ips = [s.strip() for s in serveurs.split(",") if s.strip()]
        if not 1 <= len(ips) <= _DNS_SERVEURS_MAX:
            raise typer.BadParameter(
                tr("'{domain}': give 1 or 2 DNS server addresses.").format(domain=domaine))
        if len(set(ips)) != len(ips):
            raise typer.BadParameter(
                tr("'{domain}': the same address is entered twice.").format(domain=domaine))
        for ip in ips:
            if not _ipv4_unicast(ip):
                raise typer.BadParameter(
                    tr("'{ip}': unicast IPv4 address expected.").format(ip=ip))
        vus.add(domaine)
        entrees.append({"domain": domaine, "servers": ips})
    if len(entrees) > CUSTOM_DNS_MAX:
        raise typer.BadParameter(tr("{max} domains at most ({n} entered).").format(
            max=CUSTOM_DNS_MAX, n=len(entrees)))
    return entrees


def _fmt_custom_dns(entrees: list[dict] | None) -> str | None:
    """`corp.example → 10.0.1.10, 10.0.1.11 ; …` (None : aucun)."""
    lignes = [f"{e.get('domain')} → {', '.join(e.get('servers') or [])}"
              for e in entrees or [] if isinstance(e, dict)]
    return " ; ".join(lignes) or None


def _fmt_private_dns(pd: dict | None) -> str | None:
    """Résumé d'une ligne de `private_dns` pour `k8s get` (None : aucun DNS
    privé ni personnalisé)."""
    if not pd:
        return None
    statut = _dns_statut(pd.get("status"))
    zones = pd.get("zones") or []
    domaines = pd.get("custom_domains") or []
    parts = [tr("{n} VPC zone(s)").format(n=len(zones))]
    if domaines:
        parts.append(tr("{n} custom domain(s)").format(n=len(domaines)))
    if pd.get("excluded"):
        parts.append(tr("{n} excluded").format(n=len(pd["excluded"])))
    detail = ""
    if pd.get("status") == "error":
        detail = f": {pd.get('error') or _dns_motif(pd.get('error_code')) or '?'}"
    elif pd.get("pending_reason"):
        detail = f" ({_dns_motif(pd['pending_reason'])})"
    return f"{statut}{detail}; {', '.join(parts)}"


def _private_dns_view(c: dict) -> dict[str, Any]:
    """Vue table de `dns get` : DNS personnalisé et état du DNS privé."""
    pd = c.get("private_dns") or {}
    etats = {d.get("domain"): d for d in pd.get("custom_domains") or []
             if isinstance(d, dict)}

    def _ligne(e: dict) -> str:
        txt = f"{e.get('domain')} → {', '.join(e.get('servers') or [])}"
        etat = etats.get(e.get("domain"))
        if etat:
            txt += f" ({_dns_statut(etat.get('status'))}"
            txt += f": {_dns_motif(etat['reason'])})" if etat.get("reason") else ")"
        return txt

    vue: dict[str, Any] = {
        tr("Custom DNS"): " ; ".join(_ligne(e) for e in c.get("custom_dns") or []) or None,
        tr("State"): (_dns_statut(pd.get("status")) if pd
                      else tr("no private or custom DNS")),
    }
    if pd.get("pending_reason"):
        vue[tr("Pending")] = _dns_motif(pd["pending_reason"])
    if pd.get("error") or pd.get("error_code"):
        vue[tr("Error")] = pd.get("error") or _dns_motif(pd.get("error_code"))
    if pd:
        vue[tr("VPC resolver")] = pd.get("resolver_ip")
        vue[tr("VPC zones")] = " ; ".join(
            f"{z.get('name')} ({_dns_statut(z.get('status'))})"
            for z in pd.get("zones") or []) or None
        if pd.get("excluded"):
            vue[tr("Excluded zones")] = " ; ".join(
                f"{x.get('zone')} ({_dns_motif(x.get('reason'))})" for x in pd["excluded"])
        vue[tr("Applied on")] = pd.get("applied_at")
        vue[tr("Checked on")] = pd.get("checked_at")
    return vue


def _render_dns(c: dict, cluster_id: str) -> None:
    if not _is_table():
        brut = {"custom_dns": c.get("custom_dns") or [], "private_dns": c.get("private_dns")}
        if config.get_output() == "yaml":
            import yaml
            print(yaml.safe_dump(brut, allow_unicode=True, sort_keys=False), end="")
        else:
            print(json.dumps(brut, ensure_ascii=False, indent=2, default=str))
        return
    render_one(_private_dns_view(c), title=tr("DNS of cluster {cluster}").format(
        cluster=c.get("name", cluster_id)))


@dns_app.command(name="get", help=tr(
    "Show the custom DNS and the state of the private DNS of the cluster.\n\n"
    "Private DNS: the private DNS zones of the VPC are added automatically to the CoreDNS "
    "of the cluster; the custom DNS forwards domains to your servers."))
def dns_get(cluster_id: str = typer.Argument(...)) -> None:
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    _render_dns(c, cluster_id)


def _put_custom_dns(cluster_id: str, entrees: list[dict[str, Any]]) -> dict:
    try:
        return client.put(f"/v1/k8s/clusters/{cluster_id}/custom-dns",
                          json={"custom_dns": entrees}) or {}
    except client.APIError as e:
        _fail(e)


@dns_app.command(name="set", help=tr(
    "Set the custom DNS of the cluster (replaces the whole list).\n\n"
    "Example: `cetic k8s dns set <ID> -d corp.example=10.0.1.10,10.0.1.11`. "
    "No restart: CoreDNS reloads its configuration, active within 2 minutes at "
    "most. To remove everything: `cetic k8s dns clear <ID>`."))
def dns_set(
    cluster_id: str = typer.Argument(...),
    domain: list[str] = typer.Option(
        ..., "--domain", "-d",
        help=tr("DOMAIN=IP[,IP]: domain resolved by 1 or 2 of your DNS servers (the "
                "second as a fallback), in a subnet of the VPC of the cluster, port 53. "
                "Repeatable, {max} at most.").format(max=CUSTOM_DNS_MAX)),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    entrees = _parse_custom_dns(domain)
    try:
        c = client.get(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    actuelle = c.get("custom_dns") or []
    if [{"domain": e.get("domain"), "servers": list(e.get("servers") or [])}
            for e in actuelle] == entrees:
        rprint("[yellow]" + tr("Identical custom DNS: nothing to change.") + "[/yellow]",
               file=sys.stderr)
        if not _is_table():
            _render_dns(c, cluster_id)
        raise typer.Exit(0)
    rprint(tr("Custom DNS of cluster {cluster}:\n"
              "  current: {current}\n"
              "  new    : {new}").format(cluster=cluster_id,
                                         current=_fmt_custom_dns(actuelle) or tr("none"),
                                         new=_fmt_custom_dns(entrees)), file=sys.stderr)
    if not yes and not typer.confirm(tr("Apply?"), err=True):
        raise typer.Abort()
    c = _put_custom_dns(cluster_id, entrees)
    if not _is_table():
        _render_dns(c, cluster_id)
        return
    rprint("[green]✓[/green] " + tr("Custom DNS saved (active within 2 minutes at most)."))
    rprint("[dim]" + tr("Follow-up: cetic k8s dns get {cluster}").format(cluster=cluster_id)
           + "[/dim]")


@dns_app.command(name="clear", help=tr(
    "Empty the custom DNS of the cluster (idempotent). The private DNS zones "
    "of the VPC, added automatically, stay in place."))
def dns_clear(
    cluster_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
        tr("Remove all the custom DNS of cluster {cluster}?").format(cluster=cluster_id),
        err=True
    ):
        raise typer.Abort()
    c = _put_custom_dns(cluster_id, [])
    if not _is_table():
        _render_dns(c, cluster_id)
        return
    rprint("[green]✓[/green] " + tr("Custom DNS removed."))


@app.command(name="attach-ip", help=tr("Attach a public IP to the apiserver of the cluster."))
def attach_ip(
    cluster_id: str = typer.Argument(...),
    public_ip_id: str = typer.Option(..., "--ip", help=tr("UUID of a public IP of the tenant")),
) -> None:
    try:
        c = client.post(f"/v1/k8s/clusters/{cluster_id}/attach-ip",
                        json={"public_ip_id": public_ip_id})
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("IP attached. Apiserver: {address}").format(
        address=c.get("public_ip_address", "?")))


@app.command(name="detach-ip", help=tr("Detach the public IP from the apiserver of the cluster."))
def detach_ip(
    cluster_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
            tr("Detach the public IP of cluster {cluster}?").format(cluster=cluster_id)):
        raise typer.Abort()
    try:
        client.post(f"/v1/k8s/clusters/{cluster_id}/detach-ip")
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("IP detached."))


@app.command(help=tr("Delete a cluster (cascade nodes + namespaces)."))
def delete(
    cluster_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(
            tr("Delete cluster {cluster} (CASCADE)?").format(cluster=cluster_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/k8s/clusters/{cluster_id}")
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("Cluster being deleted."))


# ── Node pools ────────────────────────────────────────────────────────────


@pool_app.command(name="list", help=tr("List the node pools of a cluster."))
def list_pools(cluster_id: str = typer.Argument(...)) -> None:
    try:
        items = client.get(f"/v1/k8s/clusters/{cluster_id}/node-pools")
    except client.APIError as e:
        _fail(e)
    # Version du control plane (pour expliciter les pools en version héritée).
    # Best-effort : on n'échoue pas la liste si le cluster n'est pas lisible.
    cp_version: str | None = None
    try:
        cp_version = client.get(f"/v1/k8s/clusters/{cluster_id}").get("k8s_version")
    except client.APIError:
        cp_version = None
    rows = [
        {"id": p["id"], "name": p["name"], "plan": p["plan"],
         "replicas": p["replicas"],
         # json/yaml : valeurs d'avant la traduction, lues par des scripts (#2540).
         "version": shown(_fmt_pool_version(p.get("k8s_version"), cp_version),
                          _legacy_pool_version(p.get("k8s_version"), cp_version)),
         "disk": (shown(tr("{size} GB").format(size=p["disk_gb"]),
                        f"{p['disk_gb']} Go")  # i18n: keep
                  if p.get("disk_gb") else "(plan)"),
         "min": p.get("min_size") or "-",
         "max": p.get("max_size") or "-",
         "status": p["status"]}
        for p in items
    ]
    render_list(rows, title=tr("Pools of cluster {cluster} ({n})").format(
                    cluster=cluster_id[:8], n=len(rows)),
                columns=[("id", "ID"), ("name", tr("Name")), ("plan", "Plan"),
                         ("replicas", "Replicas"), ("version", "Version"),
                         ("disk", tr("Disk")), ("min", "Min"), ("max", "Max"),
                         ("status", tr("Status"))])


@pool_app.command(help=tr("Create a node pool."))
def create(
    cluster_id: str = typer.Argument(...),
    name: str = typer.Option(..., "--name", "-n"),
    plan: str = typer.Option("small", "--plan", "-p"),
    replicas: int = typer.Option(1, "--replicas"),
    disk_gb: int | None = typer.Option(
        None, "--disk-gb",
        help=_DISK_HELP,
    ),
    k8s_version: str | None = typer.Option(
        None, "--version",
        help=tr(
            "Kubernetes version (workers) of the pool (e.g. 1.34.8). Omitted = inherits the "
            "control plane one. Must be ≤ the control plane one (the backend re-validates)."
        ),
    ),
    min_size: int | None = typer.Option(None, "--min", help=tr("Enables the autoscaler")),
    max_size: int | None = typer.Option(None, "--max"),
    labels: list[str] | None = typer.Option(
        None, "--label",
        help=tr("Node label in key=value format (repeatable). "
                "E.g. --label env=prod --label zone=fr")
    ),
    taints: list[str] | None = typer.Option(
        None, "--taint",
        help=tr(
            "Node taint in key=value:effect or key:effect format (repeatable). "
            "effect ∈ NoSchedule|PreferNoSchedule|NoExecute"
        ),
    ),
) -> None:
    if k8s_version is not None:
        _validate_k8s_version(k8s_version)
    body: dict = {"name": name, "plan": plan, "replicas": replicas}
    if k8s_version is not None:
        body["k8s_version"] = k8s_version
    if disk_gb is not None:
        body["disk_gb"] = disk_gb
    if min_size is not None:
        body["min_size"] = min_size
    if max_size is not None:
        body["max_size"] = max_size
    if labels:
        parsed_labels = [_parse_label_arg(lbl) for lbl in labels]
        body["labels"] = {k: v for k, v in parsed_labels}
    if taints:
        body["taints"] = [_parse_taint_arg(t) for t in taints]
    try:
        p = client.post(f"/v1/k8s/clusters/{cluster_id}/node-pools", json=body)
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("Pool created: [bold]{id}[/bold]").format(id=p["id"]))


@pool_app.command(help=tr("Modify a pool (replicas, autoscaler bounds, labels, taints)."))
def update(
    cluster_id: str = typer.Argument(...),
    pool_id: str = typer.Argument(...),
    replicas: int | None = typer.Option(None, "--replicas"),
    k8s_version: str | None = typer.Option(
        None, "--version",
        help=tr(
            "Pin/upgrade the Kubernetes version (workers) of the pool (e.g. 1.34.8). "
            "Must be ≤ the control plane one (the backend re-validates → 422). "
            "For a tracked upgrade: cetic k8s pool upgrade."
        ),
    ),
    min_size: int | None = typer.Option(None, "--min"),
    max_size: int | None = typer.Option(None, "--max"),
    labels: list[str] | None = typer.Option(
        None, "--label",
        help=tr(
            "Node label in key=value format (repeatable). "
            "Replaces all the existing labels if at least one is passed."
        ),
    ),
    taints: list[str] | None = typer.Option(
        None, "--taint",
        help=tr(
            "Node taint in key=value:effect or key:effect format (repeatable). "
            "Replaces all the existing taints if at least one is passed. "
            "effect ∈ NoSchedule|PreferNoSchedule|NoExecute"
        ),
    ),
    labels_clear: bool = typer.Option(
        False, "--labels-clear",
        help=tr("Empty all the labels of the pool (incompatible with --label)."),
    ),
    taints_clear: bool = typer.Option(
        False, "--taints-clear",
        help=tr("Empty all the taints of the pool (incompatible with --taint)."),
    ),
) -> None:
    if labels and labels_clear:
        rprint("[red]" + tr("{a} and {b} are incompatible.").format(
            a="--label", b="--labels-clear") + "[/red]")
        raise typer.Exit(1)
    if taints and taints_clear:
        rprint("[red]" + tr("{a} and {b} are incompatible.").format(
            a="--taint", b="--taints-clear") + "[/red]")
        raise typer.Exit(1)
    if k8s_version is not None:
        _validate_k8s_version(k8s_version)
    body: dict = {}
    if replicas is not None:
        body["replicas"] = replicas
    if k8s_version is not None:
        body["k8s_version"] = k8s_version
    if min_size is not None:
        body["min_size"] = min_size
    if max_size is not None:
        body["max_size"] = max_size
    if labels:
        parsed_labels = [_parse_label_arg(lbl) for lbl in labels]
        body["labels"] = {k: v for k, v in parsed_labels}
    elif labels_clear:
        body["labels"] = {}
    if taints:
        body["taints"] = [_parse_taint_arg(t) for t in taints]
    elif taints_clear:
        body["taints"] = []
    if not body:
        rprint("[yellow]" + tr("No parameter to modify.") + "[/yellow]")
        raise typer.Exit(0)
    try:
        p = client.patch(f"/v1/k8s/clusters/{cluster_id}/node-pools/{pool_id}", json=body)
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("Pool updated: {name} → replicas={replicas}").format(
        name=p.get("name", pool_id), replicas=p.get("replicas", "?")))


@pool_app.command(name="upgrade", help=tr(
    "Upgrade the nodes of ONE pool (progressive replacement with drain).\n\n"
    "To do after `cetic k8s upgrade-version`, pool by pool. Refused if another "
    "upgrade is active on the cluster or if the pool is not active."
))
def upgrade_pool(
    cluster_id: str = typer.Argument(...),
    pool_id: str = typer.Argument(...),
    k8s_version: str = typer.Option(
        ..., "--version", "-v",
        help=tr("Target version (e.g. v1.32.4): > version of the pool, ≤ control plane, "
                "same minor as the control plane."),
    ),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    _validate_k8s_version(k8s_version)
    if not yes and not typer.confirm(
        tr("Upgrade pool {pool} to {version}? "
           "Its nodes are replaced one by one (drain).").format(pool=pool_id,
                                                                version=k8s_version),
        err=True,
    ):
        raise typer.Abort()
    try:
        p = client.post(f"/v1/k8s/clusters/{cluster_id}/node-pools/{pool_id}/upgrade",
                        json={"k8s_version": k8s_version})
    except client.APIError as e:
        _fail(e)
    rprint(
        "[green]✓[/green] " + tr("Pool {name} → {version} (status: {status})").format(
            name=p.get("name", pool_id), version=p.get("k8s_version") or k8s_version,
            status=p.get("status", "?"))
    )


@pool_app.command(help=tr("Change the number of replicas of a pool."))
def scale(
    cluster_id: str = typer.Argument(...),
    pool_id: str = typer.Argument(...),
    replicas: int = typer.Option(..., "--replicas", "-n"),
) -> None:
    try:
        # Le backend n'expose pas de route /scale ; le scaling passe par le
        # PATCH du node pool avec `replicas` (cf. pool update).
        client.patch(f"/v1/k8s/clusters/{cluster_id}/node-pools/{pool_id}",
                     json={"replicas": replicas})
    except client.APIError as e:
        _fail(e)
    rprint(f"[green]✓[/green] Scale → {replicas}.")


@pool_app.command(help=tr("Delete a pool."))
def delete(
    cluster_id: str = typer.Argument(...),
    pool_id: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    if not yes and not typer.confirm(tr("Delete pool {pool}?").format(pool=pool_id)):
        raise typer.Abort()
    try:
        client.delete(f"/v1/k8s/clusters/{cluster_id}/node-pools/{pool_id}")
    except client.APIError as e:
        _fail(e)
    rprint("[green]✓[/green] " + tr("Pool deleted."))
