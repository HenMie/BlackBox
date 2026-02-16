"""Festival service using borax for accurate Chinese lunar/solar calendar support.

Provides festival date calculation for the anniversary calendar module.
Uses borax's LunarFestival and SolarFestival for accurate date resolution,
including proper lunar-to-Gregorian conversion with year boundary handling.
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass

from borax.calendars.festivals2 import LunarFestival, SolarFestival, WrappedDate
from borax.calendars.lunardate import LunarDate, TermUtils


@dataclass(frozen=True)
class FestivalInfo:
    """A resolved festival with its Gregorian date."""
    code: str
    title: str
    date: datetime.date
    is_lunar: bool


# ── Festival Catalog ────────────────────────────────────────────────

_LUNAR_FESTIVALS: list[tuple[str, str, LunarFestival]] = [
    ("spring_festival", "春节", LunarFestival(month=1, day=1)),
    ("lantern", "元宵节", LunarFestival(month=1, day=15)),
    ("dragon_boat", "端午节", LunarFestival(month=5, day=5)),
    ("qixi", "七夕", LunarFestival(month=7, day=7)),
    ("mid_autumn", "中秋节", LunarFestival(month=8, day=15)),
    ("double_ninth", "重阳节", LunarFestival(month=9, day=9)),
    ("laba", "腊八节", LunarFestival(month=12, day=8)),
    ("new_years_eve", "除夕", LunarFestival(month=12, day=-1)),
]

_SOLAR_FESTIVALS: list[tuple[str, str, SolarFestival]] = [
    ("new_year", "元旦", SolarFestival(month=1, day=1)),
    ("valentines_day", "情人节", SolarFestival(month=2, day=14)),
    ("womens_day", "妇女节", SolarFestival(month=3, day=8)),
    ("labor_day", "劳动节", SolarFestival(month=5, day=1)),
    ("childrens_day", "儿童节", SolarFestival(month=6, day=1)),
    ("ccp_anniversary", "建党节", SolarFestival(month=7, day=1)),
    ("army_day", "建军节", SolarFestival(month=8, day=1)),
    ("teachers_day", "教师节", SolarFestival(month=9, day=10)),
    ("national_day", "国庆节", SolarFestival(month=10, day=1)),
    ("christmas", "圣诞节", SolarFestival(month=12, day=25)),
]


def _resolve_lunar_date(festival: LunarFestival, year: int) -> datetime.date | None:
    """Resolve a LunarFestival to a Gregorian date, returning None on failure."""
    try:
        result: WrappedDate = festival.at(year=year)
        if isinstance(result, LunarDate):
            return result.to_solar_date()
        if isinstance(result, datetime.date):
            return result
        return None
    except Exception:
        return None


def _get_qingming_date(year: int) -> datetime.date | None:
    """Get the Qingming (清明) solar term date for the given year."""
    try:
        # TermUtils.nth_term_day returns the date of the nth solar term
        # Qingming is term index 5 (0-indexed from 小寒)
        # In borax, term names can be used to look up dates
        terms = LunarDate.leap_month_info  # noqa: just checking availability
        # Use TermUtils to get Qingming date
        # Qingming is around April 4-5 each year
        # borax TermUtils: term_name -> (month, day)
        qingming_date = TermUtils.term_to_date(year, "清明")
        if isinstance(qingming_date, datetime.date):
            return qingming_date
        return None
    except Exception:
        return None


def get_festivals_for_month(year: int, month: int) -> list[FestivalInfo]:
    """Return all festivals whose Gregorian date falls in the given year/month.

    For lunar festivals, checks both `year` and `year-1` to handle the
    lunar/Gregorian year boundary (e.g., 腊八 of lunar 2026 falls in
    Gregorian January 2027).
    """
    results: list[FestivalInfo] = []

    # ── Solar festivals (fixed Gregorian dates) ──
    for code, title, festival in _SOLAR_FESTIVALS:
        try:
            resolved: WrappedDate = festival.at(year=year)
            if isinstance(resolved, datetime.date) and resolved.month == month:
                results.append(FestivalInfo(
                    code=code, title=title, date=resolved, is_lunar=False,
                ))
        except Exception:
            continue

    # ── Lunar festivals (must check year AND year-1) ──
    for code, title, festival in _LUNAR_FESTIVALS:
        seen_dates: set[datetime.date] = set()
        for check_year in (year, year - 1):
            resolved_date = _resolve_lunar_date(festival, check_year)
            if (
                resolved_date is not None
                and resolved_date.year == year
                and resolved_date.month == month
                and resolved_date not in seen_dates
            ):
                seen_dates.add(resolved_date)
                results.append(FestivalInfo(
                    code=code, title=title, date=resolved_date, is_lunar=True,
                ))

    # ── Qingming (solar term based) ──
    if month in (4, 5):  # Qingming is always in April (rarely early May)
        qingming = _get_qingming_date(year)
        if qingming is not None and qingming.month == month:
            results.append(FestivalInfo(
                code="qingming", title="清明节", date=qingming, is_lunar=False,
            ))

    results.sort(key=lambda f: (f.date, f.code))
    return results
