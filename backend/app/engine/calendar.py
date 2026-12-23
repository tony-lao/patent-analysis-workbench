from datetime import date, timedelta


def add_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def patent_year_index(anchor: date, on: date) -> int:
    if on < anchor:
        return 0
    years = on.year - anchor.year
    if on < add_years(anchor, years):
        years -= 1
    return years + 1


def quarter_of(month: int) -> int:
    if month <= 2:
        return 1
    return (month - 1) // 3 + 1


def shift_days(day: date, days: int) -> date:
    return day + timedelta(days=days)
