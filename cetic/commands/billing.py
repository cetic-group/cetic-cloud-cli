"""cetic billing — crédits, usage, pricing, free-tier, budget, engagement, promo, estimateur."""

from typing import Optional

import typer
from rich import print as rprint

from cetic import client, config
from cetic.commands._render import render_list
from cetic.i18n import tr

app = typer.Typer(help=tr("Credits, usage, pricing, budgets, commitments, promo codes"))


def _structured() -> bool:
    """Sortie json/yaml : valeurs figées d'avant la traduction (scripts)."""
    return config.get_output() != "table"


def _missing() -> str:
    return "-"


def _shown(label: str, legacy: str) -> str:
    """Libellé traduit en table ; valeur historique en json/yaml."""
    return legacy if _structured() else label


# Libellés historiques de json/yaml (avant la traduction), jamais traduits.
_LEGACY_COMMIT_TYPES = {
    "monthly": "Mensuel (-10%)",
    "yearly": "Annuel (-20%)",
    "two_years": "2 ans (-25%)",
    "three_years": "3 ans (-30%)",
}


def _eur(cents: int) -> str:
    return f"{cents / 100:.2f} €"


def _unit_price(hourly_price_cents: float, *, legacy: bool) -> str:
    """Prix de l'unité consommée, sans arrondir un tarif sub-centime à zéro.

    Les tarifs à l'unité descendent sous le centime (le stockage est en
    `NUMERIC(10,4)` pour ça) : un `:.2f` afficherait « 0.00 € » pour un prix
    bien réel. On garde donc quatre décimales, et on retire la queue de zéros
    quand elle ne porte rien.
    """
    value = hourly_price_cents / 100
    text = f"{value:.6f}".rstrip("0").rstrip(".") or "0"
    if "." not in text:
        text = f"{value:.2f}"
    if legacy:
        return f"{text} € / unité"  # i18n: keep
    return tr("{price} € / unit").format(price=text)


def _price_or_unit(item: dict, field: str, *, rows: bool = True) -> str:
    """Prix périodique, ou prix unitaire quand la dimension facture à l'unité.

    `monthly_price_eur` / `yearly_price_eur` / `effective_monthly_price_eur`
    valent `None` pour les dimensions facturées à l'unité consommée (un Go
    sorti, une requête RPC) : il n'y a pas de prix mensuel, et l'API a cessé
    d'en inventer un en multipliant par 730 — elle annonçait 7,30 € le Go
    d'egress facturé 0,01 €.

    On affiche alors le prix de l'unité plutôt qu'un tiret : un tiret ferait
    disparaître une information qui existe et que l'utilisateur cherche. Le
    rendu s'aligne sur le back-office (`formatPeriodEur`).
    """
    value = item.get(field)
    if value is None:
        # `rows` : valeur d'une ligne de tableau, qui part aussi en json/yaml.
        return _unit_price(float(item.get("hourly_price_cents") or 0),
                           legacy=rows and _structured())
    return f"{value:.2f} €"


#: Les quatre durées d'engagement que l'API accepte, et leur remise.
#: Aucun repli binaire : un type inconnu s'affiche tel quel plutôt que de se
#: déguiser en mensuel — un engagement de trois ans annoncé « Mensuel » est une
#: information fausse que rien dans l'affichage ne permet de rattraper.
COMMIT_TYPES: dict[str, str] = {
    "monthly": tr("Monthly (-10%)"),
    "yearly": tr("Yearly (-20%)"),
    "two_years": tr("2 years (-25%)"),
    "three_years": tr("3 years (-30%)"),
}


def _error(detail: object) -> None:
    rprint("[red]" + tr("Error: {detail}").format(detail=detail) + "[/red]")


def _commit_label(commit_type: str) -> str:
    if _structured():
        return _LEGACY_COMMIT_TYPES.get(commit_type, commit_type)
    return COMMIT_TYPES.get(commit_type, commit_type)


@app.command(help=tr("Show the credit balance and transactions."))
def credits() -> None:
    try:
        c = client.get("/v1/billing/credits")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[bold green]" + tr("Balance: {amount}").format(amount=_eur(c["balance_cents"]))
           + "[/bold green]")
    if c.get("next_expiry"):
        rprint("[dim]" + tr("Expires on {date}").format(date=c["next_expiry"][:10]) + "[/dim]")
    rows = [
        {
            "type": t["credit_type"],
            "montant": _eur(t["amount_cents"]),
            "description": (t.get("description") or _missing()),
            "date": t["created_at"][:10],
        }
        for t in c.get("transactions", [])[:20]
    ]
    if rows:
        render_list(rows, title=tr("Latest transactions"),
                    columns=[("date", tr("Date")), ("type", tr("Type")),
                             ("montant", tr("Amount")), ("description", tr("Description"))])


@app.command(help=tr("Show the aggregated usage of the tenant."))
def usage(
    period: str = typer.Option("current_month", "--period", "-p",
                               help="current_month | last_month | last_7d | last_30d"),
) -> None:
    try:
        u = client.get(f"/v1/billing/usage?period={period}")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint(tr("[bold]Period:[/bold] {start} → {end}").format(
        start=u["period_start"][:10], end=u["period_end"][:10]))
    rprint(tr("[bold]Total:[/bold] {amount}").format(amount=_eur(u["total_cents"])))
    rprint("  • " + tr("Credit used: {amount}").format(amount=_eur(u["credit_applied_cents"])))
    rprint("  • " + tr("Billed by Stripe: {amount}").format(
        amount=_eur(u["stripe_billed_cents"])))
    rows = [
        {
            "categorie": r["resource_type"] + (f" · {r['plan']}" if r["plan"] else ""),
            "heures": f"{r['hours_total']:.1f}",
            "montant": _eur(r["total_cents"]),
        }
        for r in u.get("by_category", [])
    ]
    if rows:
        render_list(rows, title=tr("Usage by category"),
                    columns=[("categorie", tr("Category")), ("heures", tr("Hours")),
                             ("montant", tr("Amount"))])


@app.command(help=tr("List the public price list."))
def pricing(
    v2: bool = typer.Option(
        False, "--v2", help=tr("Show the extended price list (free, dimension, stopped disk)")),
) -> None:
    try:
        endpoint = "/v1/billing/pricing-v2" if v2 else "/v1/billing/pricing"
        items = client.get(endpoint)
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    if v2:
        rows = [
            {
                "type": p["resource_type"],
                "plan": p.get("plan") or _missing(),
                "replica_count": p.get("replica_count"),
                "horaire": _shown(tr("Free"), "Gratuit") if p.get("is_free") else f"{p['hourly_price_cents']} cts/h",
                "mensuel": _missing() if p.get("is_free") else _price_or_unit(p, "monthly_price_eur"),
                "annuel": _missing() if p.get("is_free") else _price_or_unit(p, "yearly_price_eur"),
                "dimension": p.get("billing_dimension", "flat_hourly"),
                "stopped_disk": str(p.get("stopped_disk_price_cents_per_gb_hour") or _missing()),
            }
            for p in items
        ]
        render_list(rows, title=tr("Pricing v2 ({count} entries)").format(count=len(rows)),
                    columns=[("type", tr("Type")), ("plan", "Plan"),
                             ("replica_count", tr("Instances")), ("dimension", "Dim"),
                             ("horaire", tr("Hourly")), ("mensuel", tr("≈ Month")),
                             ("annuel", tr("≈ Year")), ("stopped_disk", "Stopped/GB/h")])
    else:
        rows = [
            {
                "type": p["resource_type"],
                "plan": p.get("plan") or _missing(),
                "replica_count": p.get("replica_count"),
                "horaire": f"{p['hourly_price_cents']} cts/h",
                "mensuel": _price_or_unit(p, "monthly_price_eur"),
                "description": (p.get("description") or _missing()),
            }
            for p in items
        ]
        render_list(rows, title=tr("CETIC Cloud pricing ({count} entries)").format(
                        count=len(rows)),
                    columns=[("type", tr("Type")), ("plan", "Plan"),
                             ("replica_count", tr("Instances")), ("horaire", tr("Hourly")),
                             ("mensuel", tr("≈ Month")), ("description", tr("Description"))])


# ─── Free tier ──────────────────────────────────────────────────────────────


@app.command("free-tier", help=tr("Show the state of the always-free tier this month."))
def free_tier() -> None:
    try:
        items = client.get("/v1/billing/free-tier")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        {
            "ressource": r["resource_type"] + (f" · {r['plan']}" if r.get("plan") else ""),
            "inclus": str(r["included_quantity"]),
            "consomme": f"{r['consumed_quantity']:.2f}",
            "restant": f"{r['remaining_quantity']:.2f}",
            "description": (r.get("description") or _missing()),
        }
        for r in items
    ]
    render_list(rows, title=tr("Always-Free tier ({count} resources)").format(count=len(rows)),
                columns=[("ressource", tr("Resource")), ("inclus", tr("Included/month")),
                         ("consomme", tr("Used")), ("restant", tr("Remaining")),
                         ("description", tr("Description"))])


# ─── Budgets ────────────────────────────────────────────────────────────────

budget_app = typer.Typer(help=tr("Monthly budget and 50/80/100% alerts"))
app.add_typer(budget_app, name="budget")


@budget_app.command("list", help=tr("List the configured budgets."))
def budget_list() -> None:
    try:
        items = client.get("/v1/billing/budgets")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        {
            "id": b["id"],
            "plafond": _eur(b["monthly_budget_cents"]),
            "seuils": ", ".join(str(t) + "%" for t in b["alert_thresholds_pct"]),
            "hard_stop": "✓" if b.get("hard_stop_at_100") else _missing(),
            "dernier_alert": str(b.get("last_alert_threshold_pct") or _missing()),
            "actif": "✓" if b.get("active") else _missing(),
        }
        for b in items
    ]
    render_list(rows, title=tr("Budgets ({count})").format(count=len(rows)),
                columns=[("id", "ID"), ("plafond", tr("Cap/month")),
                         ("seuils", tr("Thresholds")), ("hard_stop", "Hard stop"),
                         ("dernier_alert", tr("Last alert")), ("actif", tr("Active"))])


@budget_app.command("create", help=tr("Create a new monthly budget."))
def budget_create(
    amount: float = typer.Option(..., "--amount", "-a", help=tr("Monthly cap in euros")),
    thresholds: str = typer.Option("50,80,100", "--thresholds", "-t",
                                   help=tr("Alert thresholds in %, comma separated")),
    emails: str = typer.Option("", "--emails", "-e",
                               help=tr("Recipient emails (empty = account email)")),
    hard_stop: bool = typer.Option(False, "--hard-stop",
                                   help=tr("Block resource creation at 100% of the budget")),
) -> None:
    body = {
        "monthly_budget_cents": int(amount * 100),
        "alert_thresholds_pct": [int(s.strip()) for s in thresholds.split(",") if s.strip()],
        "notify_emails": [e.strip() for e in emails.split(",") if e.strip()] if emails else [],
        "hard_stop_at_100": hard_stop,
    }
    try:
        b = client.post("/v1/billing/budgets", json=body)
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[bold green]" + tr("Budget created: {amount}/month").format(
        amount=_eur(b["monthly_budget_cents"])) + "[/bold green]")
    rprint("  " + tr("ID: {id}").format(id=b["id"]))
    rprint("  " + tr("Thresholds: {thresholds}").format(thresholds=b["alert_thresholds_pct"]))


@budget_app.command("delete", help=tr("Delete a budget."))
def budget_delete(budget_id: str = typer.Argument(...)) -> None:
    try:
        client.delete(f"/v1/billing/budgets/{budget_id}")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]" + tr("Budget {id} deleted").format(id=budget_id) + "[/green]")


# ─── Engagement (commits) ───────────────────────────────────────────────────

commit_app = typer.Typer(
    help=tr("Commitment: -10% monthly, -20% yearly, -25% over 2 years, -30% over 3 years"),
)
app.add_typer(commit_app, name="commit")


@commit_app.command("list", help=tr("List the commitments (active and history)."))
def commit_list() -> None:
    try:
        items = client.get("/v1/billing/commits")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        {
            "id": c["id"],
            "type": _commit_label(c["commit_type"]),
            "remise": f"-{c['discount_pct']}%",
            "debut": c["start_at"][:10],
            "fin": c["end_at"][:10],
            "etat": (_shown(tr("Canceled"), "Annulé") if c.get("canceled_at")  # i18n: keep
                     else _shown(tr("Active"), "Actif")),
        }
        for c in items
    ]
    render_list(rows, title=tr("Commitments"),
                columns=[("id", "ID"), ("type", tr("Type")), ("remise", tr("Discount")),
                         ("debut", tr("Start")), ("fin", tr("End")), ("etat", tr("State"))])


@commit_app.command("create", help=tr("Subscribe to a commitment (monthly, yearly, 2 or 3 years)."))
def commit_create(
    commit_type: str = typer.Argument(
        ..., help=tr("monthly (-10%), yearly (-20%), two_years (-25%) or three_years (-30%)"),
    ),
    no_auto_renew: bool = typer.Option(
        False, "--no-auto-renew",
        help=tr("Stored, but without effect: the platform does not renew any commitment yet."),
    ),
) -> None:
    if commit_type not in COMMIT_TYPES:
        rprint("[red]" + tr("Invalid commitment type: use {types}").format(
            types=", ".join(COMMIT_TYPES)) + "[/red]")
        raise typer.Exit(1)
    try:
        c = client.post("/v1/billing/commits", json={
            "commit_type": commit_type,
            "auto_renew": not no_auto_renew,
        })
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    label = COMMIT_TYPES[commit_type]
    rprint("[bold green]" + tr("Commitment {label} activated").format(label=label)
           + "[/bold green]")
    rprint("  " + tr("Valid until {date}").format(date=c["end_at"][:10]))


# L'aide annonçait une remise maintenue jusqu'à l'échéance : l'API l'arrête
# dès l'annulation.
@commit_app.command("cancel", help=tr("Cancel a commitment. The discount stops at once."))
def commit_cancel(commit_id: str = typer.Argument(...)) -> None:
    try:
        client.post(f"/v1/billing/commits/{commit_id}/cancel")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[green]" + tr("Commitment {id} canceled").format(id=commit_id) + "[/green]")


# ─── Codes promo ────────────────────────────────────────────────────────────

promo_app = typer.Typer(help=tr("Promo codes"))
app.add_typer(promo_app, name="promo")


@promo_app.command("available", help=tr("List the public promo codes active now."))
def promo_available() -> None:
    try:
        items = client.get("/v1/billing/promo-codes/available")
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rows = [
        {
            "code": p["code"],
            "remise": f"-{p['discount_pct']}%",
            "duree": _shown(tr("{months} months"), "{months} mois").format(
                months=p["duration_months"]),
            "description": (p.get("description") or _missing()),
        }
        for p in items
    ]
    render_list(rows, title=tr("Available promo codes ({count})").format(count=len(rows)),
                columns=[("code", "Code"), ("remise", tr("Discount")),
                         ("duree", tr("Duration")), ("description", tr("Description"))])


@promo_app.command("apply", help=tr("Apply a promo code to your account (once per code)."))
def promo_apply(code: str = typer.Argument(..., help=tr("Promo code (e.g. LAUNCH2026)"))) -> None:
    try:
        p = client.post("/v1/billing/promo-codes/apply", json={"code": code.upper()})
    except client.APIError as e:
        _error(e.detail)
        raise typer.Exit(1)
    rprint("[bold green]" + tr("Code {code} applied!").format(code=p["code"]) + "[/bold green]")
    rprint("  " + tr("Discount: -{pct}% for {months} months").format(
        pct=p["discount_pct"], months=p["duration_months"]))


# ─── Estimateur prix ────────────────────────────────────────────────────────


@app.command(help=tr("Estimate the price of a resource with commitment/promo discount and "
                     "remaining free tier."))
def estimate(
    resource_type: str = typer.Argument(..., help=tr("e.g. container, vm, k8s_node, db_instance")),
    plan: Optional[str] = typer.Option(None, "--plan", "-p",
                                       help=tr("Plan (e.g. small, dev:nano)")),
    replica_count: int | None = typer.Option(
        None, "--replica-count", min=1, max=2,
        help=tr("Number of AppGW/LB instances: 1 or 2 (server default: 2)."),
    ),
    cache_enabled: bool | None = typer.Option(
        None, "--cache-enabled/--no-cache-enabled",
        help=tr("Include or exclude the paid AppGW cache option (default: disabled)."),
    ),
) -> None:
    params: dict[str, str | int] = {"resource_type": resource_type}
    if plan:
        params["plan"] = plan
    if replica_count is not None:
        params["replica_count"] = replica_count
    if cache_enabled is not None:
        params["cache_enabled"] = str(cache_enabled).lower()
    try:
        e = client.get("/v1/billing/estimate", params=params)
    except client.APIError as exc:
        _error(exc.detail)
        raise typer.Exit(1)

    if resource_type in ("appgw", "load_balancer"):
        wanted_count = 2 if replica_count is None else replica_count
        wanted_cache = bool(cache_enabled)
        # Une ancienne API ignore les nouvelles query params : ne jamais
        # présenter son prix historique HA comme un devis single/cache ON.
        observed_count = e.get("replica_count", 2)
        observed_cache = e.get("cache_enabled", False)
        if observed_count != wanted_count or observed_cache != wanted_cache:
            rprint("[red]" + tr("The server did not confirm the requested mode. "
                                "Update the platform before using this estimate.") + "[/red]")
            raise typer.Exit(1)
    rprint(f"[bold]{e['resource_type']}[/bold]" + (f" · {e['plan']}" if e.get("plan") else ""))
    if resource_type in ("appgw", "load_balancer"):
        rprint("  " + tr("Instances: {count}").format(count=observed_count))
        if resource_type == "appgw":
            rprint("  " + (tr("Cache option: enabled") if observed_cache
                           else tr("Cache option: disabled")))
    for key, label in (("base_monthly_price_eur", tr("Base")),
                       ("cache_monthly_price_eur", tr("Cache option"))):
        if key in e and e[key] is not None:
            rprint("  " + tr("{label}: {price} €/month").format(label=label, price=f"{e[key]:.2f}"))

    if e["is_free"]:
        rprint("[green]" + tr("This resource is free.") + "[/green]")
        return
    rprint("  " + tr("Hourly: {price} cts/h").format(price=e["hourly_price_cents"]))
    monthly = _price_or_unit(e, "monthly_price_eur", rows=False)
    yearly = _price_or_unit(e, "yearly_price_eur", rows=False)
    rprint("  " + tr("Monthly: {price}").format(price=monthly))
    rprint("  " + tr("Yearly: {price}").format(price=yearly))
    if e["commit_discount_pct"] > 0:
        rprint("[dim]  " + tr("Active commitment:") + " [/dim]"
               f"[green]-{e['commit_discount_pct']}%[/green]")
    if e["promo_discount_pct"] > 0:
        rprint("[dim]  " + tr("Active promo code:") + " [/dim]"
               f"[magenta]-{e['promo_discount_pct']}%[/magenta]")
    # `None != None` est `False`, donc la comparaison se comportait déjà
    # correctement par accident — autant l'écrire.
    effectif = e.get("effective_monthly_price_eur")
    if effectif is not None and effectif != e.get("monthly_price_eur"):
        rprint("[bold yellow]  " + tr("Effective: {price} €/month").format(price=f"{effectif:.2f}")
               + "[/bold yellow]")
    if e["free_tier_units_remaining"] > 0:
        rprint("[green]  " + tr("Free tier: {units} unit(s) left this month").format(
            units=e["free_tier_units_remaining"]) + "[/green]")
