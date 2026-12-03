"""Behaviour of the pure dashboard filter state (spec 018, data-model section 6)."""

from datetime import datetime, timedelta, timezone

import pytest

from dashboard import params

State = params.State

UTC = timezone.utc
REF = datetime(2026, 11, 20, 13, 45, tzinfo=UTC)
H0 = datetime(2026, 11, 20, 10, tzinfo=UTC)
D0 = datetime(2026, 11, 19, tzinfo=UTC)


def test_defaults_all_empty():
    s = State()
    assert (s.window_hours, s.window_end, s.min_mag, s.country, s.sel, s.interval) == (
        24, None, None, None, None, None)
    assert set(params.to_settings(s).values()) == {"", "24"}


def test_set_window_resets_end_and_selection_keeps_filters():
    s = State(window_hours=24, window_end=H0, min_mag=4.0, country="ES",
              sel=("hour", H0, H0 + timedelta(hours=1)), interval=(5.0, 5.5))
    n = params.set_window(s, 168)
    assert n.window_hours == 168 and n.window_end is None and n.sel is None
    assert (n.min_mag, n.country, n.interval) == (4.0, "ES", (5.0, 5.5))
    assert s.window_hours == 24  # immutable


@pytest.mark.parametrize("bad", [0, 12, 48, "24", None, True])
def test_set_window_rejects(bad):
    with pytest.raises(ValueError):
        params.set_window(State(), bad)


def test_set_end_fixes_end_and_drops_selection():
    s = State(window_hours=168, sel=("day", D0, D0 + timedelta(days=1)), country="ES")
    n = params.set_end(s, D0)
    assert n.window_end == D0 and n.sel is None and n.country == "ES"


def test_set_end_rejects_naive():
    with pytest.raises(ValueError):
        params.set_end(State(), datetime(2026, 1, 1))


def test_set_min_mag_values_and_no_side_effects():
    s = State(country="ES", sel=("hour", H0, H0 + timedelta(hours=1)), interval=(5.0, 5.5))
    for v, expected in [(None, None), (2.5, 2.5), (4, 4.0), (4.0, 4.0)]:
        n = params.set_min_mag(s, v)
        assert n.min_mag == expected
        assert (n.country, n.sel, n.interval) == (s.country, s.sel, s.interval)


@pytest.mark.parametrize("bad", [0, 3, 5.0, -1, "4", True])
def test_set_min_mag_rejects(bad):
    with pytest.raises(ValueError):
        params.set_min_mag(State(), bad)


def test_set_country_values():
    assert params.set_country(State(), "ES").country == "ES"
    assert params.set_country(State(country="ES"), None).country is None
    assert params.set_country(State(), params.NO_COUNTRY, ["ES"]).country == "__none__"


@pytest.mark.parametrize("bad", ["", 5, "__other__"])
def test_set_country_rejects_invalid(bad):
    with pytest.raises(ValueError):
        params.set_country(State(), bad)


def test_set_country_rejects_unknown_when_list_given():
    with pytest.raises(ValueError):
        params.set_country(State(), "XX", ["ES", "FR"])
    assert params.set_country(State(), "ES", ["ES", "FR"]).country == "ES"


def test_click_country_sets_toggles_and_replaces():
    s, notice = params.apply_click(State(), "country", "ES")
    assert s.country == "ES" and notice is None
    s2, _ = params.apply_click(s, "country", "ES")
    assert s2.country is None
    s3, _ = params.apply_click(s, "country", "FR")
    assert s3.country == "FR"
    s4, _ = params.apply_click(State(), "country", params.NO_COUNTRY)
    assert s4.country == "__none__"


def test_click_other_countries_changes_nothing_and_warns():
    s = State(country="ES", min_mag=2.5)
    n, notice = params.apply_click(s, "country", params.OTHER_COUNTRIES)
    assert n == s and notice


def test_click_country_unknown_rejected_when_list_given():
    with pytest.raises(ValueError):
        params.apply_click(State(), "country", "XX", countries=["ES"])


def test_click_window_hour_toggle_and_replace():
    h1 = H0 + timedelta(hours=1)
    s, _ = params.apply_click(State(), "window", ("hour", H0, h1))
    assert s.sel == ("hour", H0, h1)
    s2, _ = params.apply_click(s, "window", ("hour", H0, h1))
    assert s2.sel is None
    s3, _ = params.apply_click(s, "window", ("hour", h1, h1 + timedelta(hours=1)))
    assert s3.sel[1] == h1


def test_click_window_day_with_long_window():
    s, _ = params.apply_click(State(window_hours=720), "window", ("day", D0, D0 + timedelta(days=1)))
    assert s.sel == ("day", D0, D0 + timedelta(days=1))


def test_click_window_rejects_kind_or_span_mismatch():
    with pytest.raises(ValueError):  # day bar with a 24 h window
        params.apply_click(State(), "window", ("day", D0, D0 + timedelta(days=1)))
    with pytest.raises(ValueError):  # hour bar with a 7 day window
        params.apply_click(State(window_hours=168), "window", ("hour", H0, H0 + timedelta(hours=1)))
    with pytest.raises(ValueError):  # wrong span
        params.apply_click(State(), "window", ("hour", H0, H0 + timedelta(hours=2)))
    with pytest.raises(ValueError):  # malformed
        params.apply_click(State(), "window", "nope")


def test_click_interval_toggle_replace_and_rejects():
    s, _ = params.apply_click(State(), "interval", (5.0, 5.5))
    assert s.interval == (5.0, 5.5)
    s2, _ = params.apply_click(s, "interval", (5.0, 5.5))
    assert s2.interval is None
    s3, _ = params.apply_click(s, "interval", (4.5, 5.0))
    assert s3.interval == (4.5, 5.0)
    for bad in [(5.0, 6.0), (5.2, 5.7), (5.5, 5.0), "x", None]:
        with pytest.raises(ValueError):
            params.apply_click(State(), "interval", bad)


def test_click_unknown_chart_rejected():
    with pytest.raises(ValueError):
        params.apply_click(State(), "map", "ES")


def test_filters_accumulate_by_intersection():
    s, _ = params.apply_click(State(), "country", "ES")
    s, _ = params.apply_click(s, "interval", (5.0, 5.5))
    s, _ = params.apply_click(s, "window", ("hour", H0, H0 + timedelta(hours=1)))
    assert s.country == "ES" and s.interval == (5.0, 5.5) and s.sel is not None


def test_clear_filters_keeps_window_end_and_min_mag():
    s = State(window_hours=168, window_end=D0, min_mag=4.0, country="ES",
              sel=("day", D0, D0 + timedelta(days=1)), interval=(5.0, 5.5))
    n = params.clear_filters(s)
    assert (n.country, n.sel, n.interval) == (None, None, None)
    assert (n.window_hours, n.window_end, n.min_mag) == (168, D0, 4.0)


def test_default_end_per_window():
    assert params.default_end(REF, 24) == datetime(2026, 11, 20, 13, tzinfo=UTC)
    assert params.default_end(REF, 168) == datetime(2026, 11, 20, tzinfo=UTC)
    assert params.default_end(REF, 720) == datetime(2026, 11, 20, tzinfo=UTC)
    with pytest.raises(ValueError):
        params.default_end(REF, 12)


def test_end_positions_24h_midnights_then_reference_hour():
    ref = datetime(2025, 1, 4, 5, 30, tzinfo=UTC)
    pos = params.end_positions(ref, 24)
    assert pos == [datetime(2025, 1, 2, tzinfo=UTC), datetime(2025, 1, 3, tzinfo=UTC),
                   datetime(2025, 1, 4, tzinfo=UTC), datetime(2025, 1, 4, 5, tzinfo=UTC)]
    assert pos == sorted(pos)


def test_end_positions_24h_reference_on_midnight_not_duplicated():
    ref = datetime(2025, 1, 3, tzinfo=UTC)
    assert params.end_positions(ref, 24) == [datetime(2025, 1, 2, tzinfo=UTC), ref]


def test_end_positions_long_windows_only_midnights_from_start_plus_window():
    ref = datetime(2025, 1, 12, 9, tzinfo=UTC)
    pos = params.end_positions(ref, 168)
    assert pos[0] == datetime(2025, 1, 8, tzinfo=UTC)
    assert pos[-1] == datetime(2025, 1, 12, tzinfo=UTC)
    assert all(p.hour == 0 for p in pos) and len(pos) == 5
    assert params.end_positions(datetime(2025, 1, 30, tzinfo=UTC), 720) == []
    assert params.end_positions(datetime(2025, 1, 31, 7, tzinfo=UTC), 720) == [
        datetime(2025, 1, 31, tzinfo=UTC)]


def test_end_positions_include_default_end():
    for hours in params.WINDOW_HOURS:
        assert params.default_end(REF, hours) in params.end_positions(REF, hours)


def test_end_positions_reject_bad_window():
    with pytest.raises(ValueError):
        params.end_positions(REF, 100)


def test_to_settings_full_state():
    s = State(window_hours=168, window_end=D0, min_mag=2.5, country="__none__",
              sel=("day", D0, D0 + timedelta(days=1)), interval=(5.0, 5.5))
    assert params.to_settings(s) == {
        "dash.window_hours": "168",
        "dash.window_end": "2026-11-19T00:00:00+00:00",
        "dash.min_mag": "2.5",
        "dash.country": "__none__",
        "dash.sel_start": "2026-11-19T00:00:00+00:00",
        "dash.sel_end": "2026-11-20T00:00:00+00:00",
        "dash.mag_lo": "5",
        "dash.mag_hi": "5.5",
    }


def test_to_settings_converts_offsets_to_utc_and_min_mag_4():
    plus2 = timezone(timedelta(hours=2))
    s = params.set_end(State(min_mag=4.0), datetime(2026, 11, 20, 2, tzinfo=plus2))
    out = params.to_settings(s)
    assert out["dash.window_end"] == "2026-11-20T00:00:00+00:00"
    assert out["dash.min_mag"] == "4"
    assert out["dash.sel_start"] == "" and out["dash.mag_lo"] == ""


def test_to_settings_keys_are_accepted_by_queries_run():
    """to_settings returns dash.* keys; queries.run must take them as they are."""
    from dashboard import queries
    from dashboard.schema import SETTING_NAMES

    keys = {key.removeprefix("dash.") for key in params.to_settings(State())}
    assert keys == set(SETTING_NAMES)

    class Conn:  # records what run would execute, no database needed
        def transaction(self):
            import contextlib

            return contextlib.nullcontext()

        def execute(self, sql, args=None):
            raise RuntimeError("stop")

    try:
        queries.run(Conn(), {"q": "SELECT 1"}, "q", params.to_settings(State()))
    except queries.QueryError as exc:  # an unknown-key error would be this type
        raise AssertionError(str(exc))
    except RuntimeError:
        pass
