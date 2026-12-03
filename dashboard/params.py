"""Pure dashboard filter state and transitions (spec 018, data-model sections 4 and 6).

No Streamlit, no database: every function takes a State and returns a new one.
Values outside the closed lists raise ValueError.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

WINDOW_HOURS = (24, 168, 720)
MIN_MAGS = (None, 2.5, 4.0)
NO_COUNTRY = "__none__"  # "Sin país asignado"
OTHER_COUNTRIES = "__other__"  # the "Otros países" bar: not selectable
BIN_WIDTH = 0.5
FIRST_DAY = datetime(2025, 1, 1, tzinfo=timezone.utc)

_HOUR = timedelta(hours=1)
_DAY = timedelta(days=1)


@dataclass(frozen=True)
class State:
    """Immutable dashboard state; window_end None means the default end."""

    window_hours: int = 24
    window_end: datetime | None = None
    min_mag: float | None = None
    country: str | None = None
    sel: tuple | None = None  # (kind "hour"|"day", start, end)
    interval: tuple | None = None  # (lo, hi)


def _utc(value: datetime, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError(f"{name} must be a timezone-aware datetime")
    return value.astimezone(timezone.utc)


def _check_window(hours) -> int:
    if isinstance(hours, bool) or hours not in WINDOW_HOURS:
        raise ValueError(f"window_hours must be one of {WINDOW_HOURS}: {hours!r}")
    return int(hours)


def default_end(reference_time: datetime, window_hours: int) -> datetime:
    """Default window end: current hour (24 h) or current UTC day (7 and 30 days)."""
    ref = _utc(reference_time, "reference_time")
    hours = _check_window(window_hours)
    if hours == 24:
        return ref.replace(minute=0, second=0, microsecond=0)
    return ref.replace(hour=0, minute=0, second=0, microsecond=0)


def end_positions(
    reference_time: datetime, window_hours: int, first_day: datetime = FIRST_DAY
) -> list[datetime]:
    """Ascending ends for the time control: each UTC midnight from first_day + window,
    plus the reference hour (only with 24 h)."""
    ref = _utc(reference_time, "reference_time")
    hours = _check_window(window_hours)
    first = _utc(first_day, "first_day").replace(hour=0, minute=0, second=0, microsecond=0)
    current = first + timedelta(hours=hours)
    positions = []
    while current <= ref:
        positions.append(current)
        current += _DAY
    if hours == 24:
        last_hour = default_end(ref, 24)
        if not positions or positions[-1] < last_hour:
            positions.append(last_hour)
    return positions


def set_window(state: State, window_hours: int) -> State:
    """Change the window: end back to default and selection dropped."""
    return replace(state, window_hours=_check_window(window_hours), window_end=None, sel=None)


def set_end(state: State, window_end: datetime) -> State:
    """Move the time control: set the end and drop the selection."""
    return replace(state, window_end=_utc(window_end, "window_end"), sel=None)


def set_min_mag(state: State, min_mag) -> State:
    """Set the minimum magnitude (None, 2.5 or 4)."""
    if min_mag is not None:
        if isinstance(min_mag, bool) or min_mag not in MIN_MAGS:
            raise ValueError(f"min_mag must be one of {MIN_MAGS}: {min_mag!r}")
        min_mag = float(min_mag)
    return replace(state, min_mag=min_mag)


def set_country(state: State, country, countries=None) -> State:
    """Set the country: None, NO_COUNTRY or an id (checked against countries if given)."""
    if country is not None:
        if not isinstance(country, str) or not country or country == OTHER_COUNTRIES:
            raise ValueError(f"invalid country: {country!r}")
        if country != NO_COUNTRY and countries is not None and country not in countries:
            raise ValueError(f"country not in the list: {country!r}")
    return replace(state, country=country)


def clear_filters(state: State) -> State:
    """Clear country, selection and interval; window, end and min magnitude stay."""
    return replace(state, country=None, sel=None, interval=None)


def _check_sel(state: State, payload) -> tuple:
    try:
        kind, start, end = payload
    except (TypeError, ValueError):
        raise ValueError(f"invalid window selection: {payload!r}") from None
    start, end = _utc(start, "start"), _utc(end, "end")
    expected_kind, span = ("hour", _HOUR) if state.window_hours == 24 else ("day", _DAY)
    if kind != expected_kind or end - start != span:
        raise ValueError(f"selection {payload!r} does not fit a {state.window_hours} h window")
    return (kind, start, end)


def _check_interval(payload) -> tuple:
    try:
        lo, hi = payload
        lo, hi = float(lo), float(hi)
    except (TypeError, ValueError):
        raise ValueError(f"invalid magnitude interval: {payload!r}") from None
    if abs((hi - lo) - BIN_WIDTH) > 1e-9 or abs(lo / BIN_WIDTH - round(lo / BIN_WIDTH)) > 1e-9:
        raise ValueError(f"interval must be a {BIN_WIDTH} step: {payload!r}")
    return (lo, hi)


def apply_click(state: State, chart: str, payload, countries=None) -> tuple[State, str | None]:
    """Translate a chart click into a new state and an optional notice.

    chart: "country" (payload country id, NO_COUNTRY or OTHER_COUNTRIES),
    "window" (payload (kind, start, end)) or "interval" (payload (lo, hi)).
    A repeated click on the same bar removes the filter.
    """
    if chart == "country":
        if payload == OTHER_COUNTRIES:
            return state, "«Otros países» agrupa varios países y no se puede seleccionar"
        if payload == state.country:
            return replace(state, country=None), None
        return set_country(state, payload, countries), None
    if chart == "window":
        sel = _check_sel(state, payload)
        return replace(state, sel=None if sel == state.sel else sel), None
    if chart == "interval":
        interval = _check_interval(payload)
        return replace(state, interval=None if interval == state.interval else interval), None
    raise ValueError(f"unknown chart: {chart!r}")


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _num(value: float) -> str:
    return format(value, "g")


def to_settings(state: State) -> dict[str, str]:
    """Map the state to the dash.* session variables ('' means no filter)."""
    sel = state.sel
    interval = state.interval
    return {
        "dash.window_hours": str(_check_window(state.window_hours)),
        "dash.window_end": "" if state.window_end is None else _iso(state.window_end),
        "dash.min_mag": "" if state.min_mag is None else _num(state.min_mag),
        "dash.country": state.country or "",
        "dash.sel_start": "" if sel is None else _iso(sel[1]),
        "dash.sel_end": "" if sel is None else _iso(sel[2]),
        "dash.mag_lo": "" if interval is None else _num(interval[0]),
        "dash.mag_hi": "" if interval is None else _num(interval[1]),
    }
