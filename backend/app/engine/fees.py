"""官费、代理费、费减。金额为元，整数。"""

from datetime import date

APP_FEE = {"发明": 900, "实用新型": 500, "外观设计": 500}
DEFAULT_FEES = {
    "app_发明": 900,
    "app_其他": 500,
    "exam_发明": 2500,
    "print_发明": 50,
    "claim_extra": 150,
    "priority_fee": 80,
    "agency_发明": 5800,
    "agency_实用新型": 3200,
    "agency_外观设计": 1800,
    "agency_priority": 120,
    "design_step": 1200,
    "service": 40,
    "annuity_发明_1_3": 900,
    "annuity_发明_4_6": 1200,
    "annuity_发明_7_9": 2000,
    "annuity_发明_10_12": 4000,
    "annuity_发明_13_15": 6000,
    "annuity_发明_16_20": 8000,
    "annuity_实用新型_1_3": 600,
    "annuity_实用新型_4_5": 900,
    "annuity_实用新型_6_8": 1200,
    "annuity_实用新型_9_10": 2000,
    "annuity_外观_1_3": 600,
    "annuity_外观_4_5": 900,
    "annuity_外观_6_8": 1200,
    "annuity_外观_9_10": 2000,
    "annuity_外观_11_15": 3000,
}
EXAM_FEE = {"发明": 2500, "实用新型": 0, "外观设计": 0}
PRINT_FEE = {"发明": 50, "实用新型": 0, "外观设计": 0}
AGENCY = {"发明": 5800, "实用新型": 3200, "外观设计": 1800}

DESIGN_TERM_CUTOFF = date(2021, 6, 1)
QUALIFIED_RULES = {"减缓85%", "减缓70%"}


def reduction_ratio(rule: str | None, applicant_count: int) -> int:
    if rule not in QUALIFIED_RULES:
        return 0
    if applicant_count <= 0:
        return 0
    if applicant_count == 1:
        return 85
    return 70


def reduce(amount: int, ratio: int) -> int:
    if ratio <= 0 or amount <= 0:
        return amount
    return amount * (100 - ratio) // 100


def spec_surcharge(pages: int | None) -> int:
    if not pages or pages <= 30:
        return 0
    first = min(pages, 300) - 30
    second = max(0, pages - 300)
    return first * 50 + second * 100


def _fee(fees: dict | None, key: str, default: int) -> int:
    if not fees or fees.get(key) is None:
        return default
    return int(fees[key])


def claim_surcharge(patent_type: str, claims: int | None, fees: dict | None = None) -> int:
    if patent_type == "外观设计" or not claims or claims <= 10:
        return 0
    return (claims - 10) * _fee(fees, "claim_extra", 150)


def term_years(patent_type: str, filing: date) -> int:
    if patent_type == "发明":
        return 20
    if patent_type == "实用新型":
        return 10
    if filing >= DESIGN_TERM_CUTOFF:
        return 15
    return 10


def annuity_standard(patent_type: str, year: int, filing: date, fees: dict | None = None) -> int | None:
    if year < 1:
        return None
    if patent_type == "发明":
        if year <= 3:
            return _fee(fees, "annuity_发明_1_3", 900)
        if year <= 6:
            return _fee(fees, "annuity_发明_4_6", 1200)
        if year <= 9:
            return _fee(fees, "annuity_发明_7_9", 2000)
        if year <= 12:
            return _fee(fees, "annuity_发明_10_12", 4000)
        if year <= 15:
            return _fee(fees, "annuity_发明_13_15", 6000)
        if year <= 20:
            return _fee(fees, "annuity_发明_16_20", 8000)
        return None
    if patent_type == "实用新型":
        if year <= 3:
            return _fee(fees, "annuity_实用新型_1_3", 600)
        if year <= 5:
            return _fee(fees, "annuity_实用新型_4_5", 900)
        if year <= 8:
            return _fee(fees, "annuity_实用新型_6_8", 1200)
        if year <= 10:
            return _fee(fees, "annuity_实用新型_9_10", 2000)
        return None
    if year <= 3:
        return _fee(fees, "annuity_外观_1_3", 600)
    if year <= 5:
        return _fee(fees, "annuity_外观_4_5", 900)
    if year <= 8:
        return _fee(fees, "annuity_外观_6_8", 1200)
    if year <= 10:
        return _fee(fees, "annuity_外观_9_10", 2000)
    if year <= 15 and filing >= DESIGN_TERM_CUTOFF:
        return _fee(fees, "annuity_外观_11_15", 3000)
    return None


def application_parts(
    patent_type: str,
    ratio: int,
    *,
    claims: int | None,
    pages: int | None,
    design_items: int | None,
    priority_count: int,
    statutory_only: bool,
    fees: dict | None = None,
) -> dict:
    app = _fee(fees, "app_发明" if patent_type == "发明" else "app_其他", APP_FEE[patent_type])
    exam = _fee(fees, "exam_发明", EXAM_FEE[patent_type]) if patent_type == "发明" else 0
    printing = _fee(fees, "print_发明", PRINT_FEE[patent_type]) if patent_type == "发明" else 0
    extra = 0
    agency = _fee(fees, f"agency_{patent_type}", AGENCY[patent_type])
    if patent_type == "外观设计":
        items = 1 if statutory_only or not design_items or design_items < 1 else design_items
        agency += _fee(fees, "design_step", 1200) * (items - 1)
    if not statutory_only:
        extra = claim_surcharge(patent_type, claims, fees) + spec_surcharge(pages)
        extra += _fee(fees, "priority_fee", 80) * priority_count
        agency += _fee(fees, "agency_priority", 120) * priority_count
    saved = (app - reduce(app, ratio)) + (exam - reduce(exam, ratio))
    gross = app + exam + printing + extra
    return {
        "app": app,
        "exam": exam,
        "print": printing,
        "extra": extra,
        "saved": saved,
        "gross": gross,
        "official": gross - saved,
        "agency": agency,
    }


def application_amounts(
    patent_type: str,
    ratio: int,
    *,
    claims: int | None,
    pages: int | None,
    design_items: int | None,
    priority_count: int,
    statutory_only: bool,
    fees: dict | None = None,
) -> tuple[int, int]:
    parts = application_parts(
        patent_type,
        ratio,
        claims=claims,
        pages=pages,
        design_items=design_items,
        priority_count=priority_count,
        statutory_only=statutory_only,
        fees=fees,
    )
    return parts["official"], parts["agency"]
