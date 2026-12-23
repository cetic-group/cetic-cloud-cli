"""Tests de la commande `cetic schedule` — parsing fenêtres + CRUD + erreurs contrat."""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from cetic.commands.schedule import _fmt_window, _parse_off_window, _parse_off_windows
from cetic.main import app

SID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
VM = "11111111-1111-1111-1111-111111111111"


# --- parsing des fenêtres -------------------------------------------------


def test_parse_off_window_names() -> None:
    assert _parse_off_window("fri:20-mon:08") == {
        "start_day": 4,
        "start_hour": 20,
        "end_day": 0,
        "end_hour": 8,
    }


def test_parse_off_window_numeric_days() -> None:
    assert _parse_off_window("4:20-0:8") == {
        "start_day": 4,
        "start_hour": 20,
        "end_day": 0,
        "end_hour": 8,
    }


def test_parse_off_window_hour_24_and_whitespace() -> None:
    assert _parse_off_window(" mon:0 - mon:24 ") == {
        "start_day": 0,
        "start_hour": 0,
        "end_day": 0,
        "end_hour": 24,
    }


def test_parse_off_windows_multiple() -> None:
    out = _parse_off_windows(["mon:22-tue:07", "sat:00-mon:00"])
    assert len(out) == 2
    assert out[1]["start_day"] == 5


@pytest.mark.parametrize(
    "bad",
    ["", "fri-mon", "fri:20", "xyz:20-mon:08", "fri:25-mon:08", "fri:20:mon:08"],
)
def test_parse_off_window_invalid(bad: str) -> None:
    import typer

    with pytest.raises(typer.BadParameter):
        _parse_off_window(bad)


def test_fmt_window_roundtrip() -> None:
    assert (
        _fmt_window({"start_day": 4, "start_hour": 20, "end_day": 0, "end_hour": 8})
        == "fri:20→mon:08"
    )


# --- CRUD / body ----------------------------------------------------------


def _capture(captured: dict, status: int = 200, resp: dict | None = None):
    def _h(request: httpx.Request) -> httpx.Response:
        if request.content:
            captured.update(json.loads(request.content))
        return httpx.Response(status, json=resp or {"id": SID, "name": "weekend"})

    return _h


def test_create_vm_body(runner, mock_api) -> None:
    cap: dict[str, Any] = {}
    mock_api.post("/v1/schedules").mock(side_effect=_capture(cap, status=201))
    r = runner.invoke(
        app,
        ["schedule", "create", "weekend", "--vm", VM, "--off", "fri:20-mon:08"],
    )
    assert r.exit_code == 0, r.output
    assert cap == {
        "name": "weekend",
        "resource_type": "vm",
        "resource_id": VM,
        "windows": [{"start_day": 4, "start_hour": 20, "end_day": 0, "end_hour": 8}],
        "enabled": True,
    }


def test_create_vm_scale_set_with_tz_and_multi_off(runner, mock_api) -> None:
    cap: dict[str, Any] = {}
    mock_api.post("/v1/schedules").mock(side_effect=_capture(cap, status=201))
    r = runner.invoke(
        app,
        [
            "schedule", "create", "nuits", "--vm-scale-set", VM,
            "--off", "mon:22-tue:07", "--off", "tue:22-wed:07",
            "--timezone", "Europe/Paris",
        ],
    )
    assert r.exit_code == 0, r.output
    assert cap["resource_type"] == "vm_scale_set"
    assert cap["timezone"] == "Europe/Paris"
    assert len(cap["windows"]) == 2


def test_create_ccks_node_pool(runner, mock_api) -> None:
    cap: dict[str, Any] = {}
    mock_api.post("/v1/schedules").mock(side_effect=_capture(cap, status=201))
    pool_id = "22222222-2222-2222-2222-222222222222"
    r = runner.invoke(
        app,
        ["schedule", "create", "p", "--ccks-node-pool", VM, pool_id, "--off", "mon:20-tue:08"],
    )
    assert r.exit_code == 0, r.output
    assert cap["resource_type"] == "ccks_node_pool"
    assert cap["resource_id"] == pool_id


def test_create_rejects_two_targets(runner, mock_api) -> None:
    r = runner.invoke(
        app,
        ["schedule", "create", "x", "--vm", VM, "--container", VM, "--off", "fri:20-mon:08"],
    )
    assert r.exit_code == 1
    assert "single resource" in r.output.lower() or "several targets" in r.output.lower()


def test_create_requires_a_target(runner, mock_api) -> None:
    r = runner.invoke(app, ["schedule", "create", "x", "--off", "fri:20-mon:08"])
    assert r.exit_code == 1
    assert "no target" in r.output.lower()


def test_create_disabled_flag(runner, mock_api) -> None:
    cap: dict[str, Any] = {}
    mock_api.post("/v1/schedules").mock(side_effect=_capture(cap, status=201))
    r = runner.invoke(
        app,
        ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08", "--disabled"],
    )
    assert r.exit_code == 0, r.output
    assert cap["enabled"] is False


def test_422_flapping_message_shown_verbatim(runner, mock_api) -> None:
    msg = "L'économie est facturée à l'heure : espacez vos fenêtres d'au moins 1 heure."
    mock_api.post("/v1/schedules").mock(
        return_value=httpx.Response(
            422, json={"detail": {"code": "schedule_too_frequent", "message": msg}}
        )
    )
    r = runner.invoke(
        app,
        ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08"],
    )
    assert r.exit_code == 1
    # Rich peut replier (fold) la ligne au rendu ; on compare sans les sauts.
    assert msg in " ".join(r.output.split())


def test_429_quota_message(runner, mock_api) -> None:
    mock_api.post("/v1/schedules").mock(
        return_value=httpx.Response(
            429, json={"detail": {"code": "quota_exceeded", "message": "Quota de plannings atteint."}}
        )
    )
    r = runner.invoke(
        app,
        ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08"],
    )
    assert r.exit_code == 1
    assert "Quota de plannings atteint." in r.output


def test_update_replaces_windows(runner, mock_api) -> None:
    cap: dict[str, Any] = {}
    mock_api.patch(f"/v1/schedules/{SID}").mock(side_effect=_capture(cap))
    r = runner.invoke(
        app,
        ["schedule", "update", SID, "--name", "w2", "--off", "fri:19-mon:09"],
    )
    assert r.exit_code == 0, r.output
    assert cap == {
        "name": "w2",
        "windows": [{"start_day": 4, "start_hour": 19, "end_day": 0, "end_hour": 9}],
    }


def test_update_nothing(runner, mock_api) -> None:
    r = runner.invoke(app, ["schedule", "update", SID])
    assert r.exit_code == 0
    assert "Nothing to change" in r.output


def test_enable_disable(runner, mock_api) -> None:
    mock_api.post(f"/v1/schedules/{SID}/enable").mock(
        return_value=httpx.Response(200, json={"id": SID, "name": "w"})
    )
    mock_api.post(f"/v1/schedules/{SID}/disable").mock(
        return_value=httpx.Response(200, json={"id": SID, "name": "w"})
    )
    assert runner.invoke(app, ["schedule", "enable", SID]).exit_code == 0
    assert runner.invoke(app, ["schedule", "disable", SID]).exit_code == 0


def test_delete_yes(runner, mock_api) -> None:
    mock_api.delete(f"/v1/schedules/{SID}").mock(return_value=httpx.Response(204))
    r = runner.invoke(app, ["schedule", "delete", SID, "--yes"])
    assert r.exit_code == 0, r.output
    assert "deleted" in r.output.lower()


def test_list_renders_state_and_fee(runner, mock_api) -> None:
    mock_api.get("/v1/schedules").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": SID,
                    "name": "weekend",
                    "resource_type": "vm",
                    "resource_id": VM,
                    "current_state": "off",
                    "enabled": True,
                    "windows": [{"start_day": 4, "start_hour": 20, "end_day": 0, "end_hour": 8}],
                    "estimated_monthly_fee_cents": 39,
                }
            ],
        )
    )
    r = runner.invoke(app, ["schedule", "list"])
    assert r.exit_code == 0, r.output
    assert "OFF" in r.output
    assert "0.39" in r.output


# --- période de validité --------------------------------------------------

from datetime import date  # noqa: E402

from cetic.commands.schedule import _period_end  # noqa: E402


def _echo(status: int = 201, extra: dict | None = None):
    """Plateforme qui renvoie le corps reçu (période prise en compte)."""

    def _h(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        return httpx.Response(status, json={"id": SID, "name": "p", **body, **(extra or {})})

    return _h


@pytest.mark.parametrize(
    ("start", "count", "unit", "end"),
    [
        (date(2026, 10, 20), 4, "m", date(2027, 2, 19)),
        (date(2026, 10, 19), 2, "w", date(2026, 11, 1)),
        (date(2027, 1, 31), 1, "m", date(2027, 2, 27)),
        (date(2026, 11, 30), 3, "m", date(2027, 2, 27)),
    ],
)
def test_period_end(start, count, unit, end) -> None:
    assert _period_end(start, count, unit) == end


def test_create_with_for_sends_inclusive_dates(runner, mock_api) -> None:
    route = mock_api.post("/v1/schedules").mock(side_effect=_echo())
    r = runner.invoke(app, ["schedule", "create", "lundis", "--vm", VM, "--off", "mon:08-mon:20",
                            "--starts-on", "2026-10-20", "--for", "4m"])
    assert r.exit_code == 0, r.output
    sent = json.loads(route.calls.last.request.content)
    assert (sent["starts_on"], sent["ends_on"]) == ("2026-10-20", "2027-02-19")


def test_create_without_period_sends_no_bounds(runner, mock_api) -> None:
    route = mock_api.post("/v1/schedules").mock(side_effect=_echo())
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08"])
    assert r.exit_code == 0, r.output
    sent = json.loads(route.calls.last.request.content)
    assert "starts_on" not in sent and "ends_on" not in sent


def test_create_period_ignored_by_platform_rolls_back(runner, mock_api) -> None:
    """Plateforme qui ignore la période : le planning, qui s'appliquerait sans
    limite, est supprimé et la commande échoue."""
    mock_api.post("/v1/schedules").mock(
        return_value=httpx.Response(201, json={"id": SID, "name": "x", "enabled": True})
    )
    delete = mock_api.delete(f"/v1/schedules/{SID}").mock(return_value=httpx.Response(204))
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08",
                            "--ends-on", "2027-02-19"])
    assert r.exit_code == 1
    assert delete.called
    assert "period" in " ".join(r.output.split())


@pytest.mark.parametrize(
    "args",
    [
        ["--for", "4m", "--ends-on", "2027-01-01"],
        ["--starts-on", "2027-03-01", "--ends-on", "2027-02-01"],
        ["--for", "4j"],
        ["--ends-on", "19/02/2027"],
    ],
)
def test_create_invalid_period(runner, mock_api, args) -> None:
    route = mock_api.post("/v1/schedules").mock(side_effect=_echo())
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08", *args])
    assert r.exit_code != 0
    assert not route.called


def test_update_no_end_sends_null(runner, mock_api) -> None:
    route = mock_api.patch(f"/v1/schedules/{SID}").mock(side_effect=_echo(200))
    r = runner.invoke(app, ["schedule", "update", SID, "--no-end"])
    assert r.exit_code == 0, r.output
    assert json.loads(route.calls.last.request.content) == {"ends_on": None}


def test_update_period_ignored_by_platform_fails(runner, mock_api) -> None:
    mock_api.patch(f"/v1/schedules/{SID}").mock(
        return_value=httpx.Response(200, json={"id": SID, "name": "w2"})
    )
    r = runner.invoke(app, ["schedule", "update", SID, "--name", "w2", "--ends-on", "2027-02-19"])
    assert r.exit_code == 1
    assert "other changes" in " ".join(r.output.split())


def test_period_error_code_shown(runner, mock_api) -> None:
    msg = "La date de fin est déjà passée."
    mock_api.post("/v1/schedules").mock(return_value=httpx.Response(
        422, json={"detail": {"code": "schedule_period_past", "message": msg}}))
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08",
                            "--ends-on", "2020-01-01"])
    assert r.exit_code == 1
    assert msg in " ".join(r.output.split())


def test_list_shows_period_and_ended(runner, mock_api) -> None:
    mock_api.get("/v1/schedules").mock(return_value=httpx.Response(200, json=[
        {"id": SID, "name": "a", "resource_type": "vm", "resource_id": VM, "current_state": "on",
         "enabled": False, "windows": [], "starts_on": "2026-10-20", "ends_on": "2027-02-19",
         "ended_at": "2027-02-20T00:01:00Z"},
        {"id": VM, "name": "b", "resource_type": "vm", "resource_id": VM, "current_state": "on",
         "enabled": True, "windows": [], "starts_on": "2026-10-20", "ends_on": None},
    ]))
    r = runner.invoke(app, ["schedule", "list"], env={"CCP_OUTPUT": "json"})
    assert r.exit_code == 0, r.output
    rows = json.loads(r.output)
    assert rows[0]["period"] == "terminé (2027-02-19)"
    assert rows[1]["period"] == "à partir du 2026-10-20"


def test_update_for_starts_from_stored_start(runner, mock_api) -> None:
    """Comme la console : la durée part de la date de début enregistrée."""
    mock_api.get(f"/v1/schedules/{SID}").mock(return_value=httpx.Response(
        200, json={"id": SID, "name": "p", "timezone": "Europe/Paris", "starts_on": "2026-12-01"}))
    route = mock_api.patch(f"/v1/schedules/{SID}").mock(side_effect=_echo(200))
    r = runner.invoke(app, ["schedule", "update", SID, "--for", "4m"])
    assert r.exit_code == 0, r.output
    assert json.loads(route.calls.last.request.content) == {"ends_on": "2027-03-31"}
    assert "2027-03-31" in r.output


def test_create_for_without_start_uses_today_in_tz(runner, mock_api, monkeypatch) -> None:
    import cetic.commands.schedule as sched

    seen: list[str | None] = []
    monkeypatch.setattr(sched, "_today_in", lambda tz: seen.append(tz) or date(2030, 1, 31))
    route = mock_api.post("/v1/schedules").mock(side_effect=_echo())
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08",
                            "--for", "1m", "--tz", "Africa/Abidjan"])
    assert r.exit_code == 0, r.output
    assert seen == ["Africa/Abidjan"]
    sent = json.loads(route.calls.last.request.content)
    assert sent["ends_on"] == "2030-02-27" and "starts_on" not in sent


def test_create_for_counts_from_given_start(runner, mock_api) -> None:
    route = mock_api.post("/v1/schedules").mock(side_effect=_echo())
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08",
                            "--starts-on", "2027-01-10", "--for", "2w"])
    assert r.exit_code == 0, r.output
    assert json.loads(route.calls.last.request.content)["ends_on"] == "2027-01-23"


def test_today_in_reads_the_schedule_timezone() -> None:
    from cetic.commands.schedule import _today_in

    # Kiritimati (UTC+14) et Pago Pago (UTC-11) n'ont jamais la même date.
    assert _today_in("Pacific/Kiritimati") > _today_in("Pacific/Pago_Pago")


@pytest.mark.parametrize(
    "resp_extra",
    [
        {"starts_on": None},                               # ends_on absent
        {"starts_on": None, "ends_on": "2027-12-31"},       # valeur différente
    ],
)
def test_update_period_not_recorded_fails(runner, mock_api, resp_extra) -> None:
    mock_api.patch(f"/v1/schedules/{SID}").mock(
        return_value=httpx.Response(200, json={"id": SID, "name": "p", **resp_extra}))
    r = runner.invoke(app, ["schedule", "update", SID, "--ends-on", "2027-02-19"])
    assert r.exit_code == 1


def test_update_no_start_sends_null(runner, mock_api) -> None:
    route = mock_api.patch(f"/v1/schedules/{SID}").mock(side_effect=_echo(200))
    r = runner.invoke(app, ["schedule", "update", SID, "--no-start"])
    assert r.exit_code == 0, r.output
    assert json.loads(route.calls.last.request.content) == {"starts_on": None}


@pytest.mark.parametrize(
    "args",
    [
        ["--no-start", "--starts-on", "2027-01-01"],
        ["--no-end", "--ends-on", "2027-01-01"],
        ["--no-end", "--for", "4m"],
    ],
)
def test_update_invalid_period_options_no_call(runner, mock_api, args) -> None:
    route = mock_api.patch(f"/v1/schedules/{SID}").mock(side_effect=_echo(200))
    r = runner.invoke(app, ["schedule", "update", SID, *args])
    assert r.exit_code != 0
    assert not route.called


def test_get_shows_period(runner, mock_api) -> None:
    mock_api.get(f"/v1/schedules/{SID}").mock(return_value=httpx.Response(200, json={
        "id": SID, "name": "p", "windows": [], "starts_on": "2026-10-20", "ends_on": "2027-02-19"}))
    r = runner.invoke(app, ["schedule", "get", SID], env={"CCP_OUTPUT": "json"})
    assert r.exit_code == 0, r.output
    assert json.loads(r.output)["period"] == "2026-10-20 → 2027-02-19"


def test_list_json_exposes_raw_period_fields(runner, mock_api) -> None:
    mock_api.get("/v1/schedules").mock(return_value=httpx.Response(200, json=[
        {"id": SID, "name": "a", "windows": [], "starts_on": "2026-10-20", "ends_on": "2027-02-19",
         "ended_at": None}]))
    r = runner.invoke(app, ["schedule", "list"], env={"CCP_OUTPUT": "json"})
    row = json.loads(r.output)[0]
    assert (row["starts_on"], row["ends_on"], row["ended_at"]) == ("2026-10-20", "2027-02-19", None)


@pytest.mark.parametrize("dur", ["0m", "0w"])
def test_create_for_zero_refused(runner, mock_api, dur) -> None:
    route = mock_api.post("/v1/schedules").mock(side_effect=_echo())
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08", "--for", dur])
    assert r.exit_code != 0
    assert not route.called


def test_update_no_start_for_counts_from_today_in_stored_tz(runner, mock_api, monkeypatch) -> None:
    import cetic.commands.schedule as sched

    seen: list[str | None] = []
    monkeypatch.setattr(sched, "_today_in", lambda tz: seen.append(tz) or date(2030, 3, 10))
    mock_api.get(f"/v1/schedules/{SID}").mock(return_value=httpx.Response(
        200, json={"id": SID, "name": "p", "timezone": "Africa/Abidjan", "starts_on": "2026-12-01"}))
    route = mock_api.patch(f"/v1/schedules/{SID}").mock(side_effect=_echo(200))
    r = runner.invoke(app, ["schedule", "update", SID, "--no-start", "--for", "2w"])
    assert r.exit_code == 0, r.output
    assert seen == ["Africa/Abidjan"]
    assert json.loads(route.calls.last.request.content) == {"starts_on": None, "ends_on": "2030-03-23"}


def test_create_prints_recorded_period(runner, mock_api) -> None:
    mock_api.post("/v1/schedules").mock(side_effect=_echo())
    r = runner.invoke(app, ["schedule", "create", "x", "--vm", VM, "--off", "fri:20-mon:08",
                            "--starts-on", "2027-01-10", "--for", "2w"])
    assert r.exit_code == 0, r.output
    assert "2027-01-10 → 2027-01-23" in r.output


def test_list_json_ended_at_set(runner, mock_api) -> None:
    mock_api.get("/v1/schedules").mock(return_value=httpx.Response(200, json=[
        {"id": SID, "name": "a", "windows": [], "ends_on": "2027-02-19", "ended_at": "2027-02-20T00:01:00Z"}]))
    r = runner.invoke(app, ["schedule", "list"], env={"CCP_OUTPUT": "json"})
    row = json.loads(r.output)[0]
    assert row["ended_at"] == "2027-02-20T00:01:00Z" and row["period"] == "terminé (2027-02-19)"


def test_update_invalid_option_checked_before_name_lookup(runner, mock_api) -> None:
    lookup = mock_api.get("/v1/schedules").mock(return_value=httpx.Response(200, json=[]))
    r = runner.invoke(app, ["schedule", "update", "mon-planning", "--no-end", "--ends-on", "2027-01-01"])
    assert r.exit_code != 0
    assert not lookup.called



@pytest.mark.parametrize("lang", ["fr", "en"])
def test_list_json_is_not_translated(runner, mock_api, monkeypatch, lang) -> None:
    """`-o json` : valeurs d'avant #2540, quelle que soit la langue (cetic-cloud-platform#2540)."""
    from cetic import i18n

    mock_api.get("/v1/schedules").mock(return_value=httpx.Response(200, json=[
        {"id": SID, "name": "a", "windows": [], "enabled": False, "ends_on": "2027-02-19",
         "ended_at": "2027-02-20T00:01:00Z", "estimated_monthly_fee_cents": 1250}]))
    monkeypatch.setenv("CCP_LANG", lang)
    i18n.reset()
    try:
        r = runner.invoke(app, ["schedule", "list"], env={"CCP_OUTPUT": "json"})
    finally:
        monkeypatch.setenv("CCP_LANG", "en")
        i18n.reset()
    row = json.loads(r.output)[0]
    assert row["period"] == "terminé (2027-02-19)"
    assert row["enabled"] == "non"
    assert row["fee"] == "12.50 €/mois"
    assert row["windows"] == "-"
