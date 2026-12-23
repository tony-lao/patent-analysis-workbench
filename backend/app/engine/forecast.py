"""逐件生成申请费和年费。"""

from datetime import date

from app.engine.calendar import add_years, patent_year_index, quarter_of, shift_days
from app.engine.fees import (
    AGENCY,
    APP_FEE,
    EXAM_FEE,
    PRINT_FEE,
    _fee,
    annuity_standard,
    application_parts,
    claim_surcharge,
    reduce,
    reduction_ratio,
    spec_surcharge,
    term_years,
)
from app.engine.types import AnnuityLine, AppLine, CaseRecord, PlanItem, Rules

ANNUITY_STATUSES = {"办登", "待领证", "待生效", "维持"}
NO_ANNUITY_STATUSES = {
    "未缴年费",
    "放弃复审结案",
    "维持待终止",
    "届满",
    "撤回",
    "权利终止",
    "驳回",
    "结案",
    "撤案",
    "避重授权",
    "主动撤回",
    "视为撤回",
}
SKIP_APP_WITHOUT_FILING = {"结案", "撤案", "撰写"}


def anchor_date(case: CaseRecord) -> date | None:
    if case.is_divisional and case.parent_filing_date:
        return case.parent_filing_date
    return case.filing_date


def _app_quarter(case: CaseRecord, rules: Rules) -> tuple[int, int] | None:
    if case.status == "撰写":
        return rules.as_of.year, quarter_of(rules.as_of.month)
    if case.filing_date:
        return case.filing_date.year, quarter_of(case.filing_date.month)
    if case.status == "已递交":
        day = case.submit_date or rules.as_of
        return day.year, quarter_of(day.month)
    if case.status in SKIP_APP_WITHOUT_FILING or case.filing_date is None:
        return None
    return None


def application_lines(cases: list[CaseRecord], rules: Rules, fees: dict | None = None) -> list[AppLine]:
    lines: list[AppLine] = []
    for case in cases:
        slot = _app_quarter(case, rules)
        if slot is None:
            continue
        year, quarter = slot
        ratio = reduction_ratio(case.reduction_rule, case.applicant_count)
        draft = case.status == "撰写"
        parts = application_parts(
            case.patent_type,
            ratio,
            claims=case.claim_count,
            pages=case.spec_pages,
            design_items=case.design_items,
            priority_count=case.priority_count,
            statutory_only=draft,
            fees=fees,
        )
        lines.append(
            AppLine(
                case_no=case.case_no,
                company=case.company,
                patent_type=case.patent_type,
                year=year,
                quarter=quarter,
                kind="draft" if draft else "actual",
                official=parts["official"],
                agency=parts["agency"],
                gross=parts["gross"],
                saved=parts["saved"],
            )
        )
    return lines


def _unit_extras(actual: list[AppLine], cases_by_no: dict[str, CaseRecord], fees: dict | None = None) -> dict[str, tuple[int, int]]:
    buckets: dict[str, list[int]] = {}
    agency: dict[str, list[int]] = {}
    for line in actual:
        if line.kind != "actual" or line.year != 2026:
            continue
        case = cases_by_no.get(line.case_no)
        if case is None:
            continue
        extra = claim_surcharge(case.patent_type, case.claim_count, fees)
        extra += spec_surcharge(case.spec_pages)
        extra += _fee(fees, "priority_fee", 80) * case.priority_count
        buckets.setdefault(case.patent_type, []).append(extra)
        agency.setdefault(case.patent_type, []).append(line.agency)
    out: dict[str, tuple[int, int]] = {}
    for patent_type in APP_FEE:
        extras = buckets.get(patent_type) or [0]
        agencies = agency.get(patent_type) or [_fee(fees, f"agency_{patent_type}", AGENCY[patent_type])]
        out[patent_type] = (round(sum(extras) / len(extras)), round(sum(agencies) / len(agencies)))
    return out


def plan_lines(plans: list[PlanItem], units: dict[str, tuple[int, int]], fees: dict | None = None) -> list[AppLine]:
    lines: list[AppLine] = []
    for plan in plans:
        if plan.qty <= 0:
            continue
        ratio = {"减缓85%": 85, "减缓70%": 70}.get(plan.reduction, 0)
        app_gross = _fee(fees, "app_发明" if plan.patent_type == "发明" else "app_其他", APP_FEE[plan.patent_type])
        exam_gross = _fee(fees, "exam_发明", EXAM_FEE[plan.patent_type]) if plan.patent_type == "发明" else 0
        printing = _fee(fees, "print_发明", PRINT_FEE[plan.patent_type]) if plan.patent_type == "发明" else 0
        app = reduce(app_gross, ratio)
        exam = reduce(exam_gross, ratio)
        extra, agency = units.get(plan.patent_type, (0, _fee(fees, f"agency_{plan.patent_type}", AGENCY[plan.patent_type])))
        official = (app + exam + printing + extra) * plan.qty
        saved = (app_gross - app + exam_gross - exam) * plan.qty
        lines.append(
            AppLine(
                case_no="",
                company=plan.company,
                patent_type=plan.patent_type,
                year=plan.year,
                quarter=plan.quarter,
                kind="plan",
                official=official,
                agency=agency * plan.qty,
                count=plan.qty,
                gross=(app_gross + exam_gross + printing + extra) * plan.qty,
                saved=saved,
            )
        )
    return lines


def _pay_slot(anniv: date, early_days: int) -> tuple[date, int, int]:
    due = shift_days(anniv, -early_days)
    return due, due.year, quarter_of(due.month)


def _window_start(case: CaseRecord, anchor: date, grant_year: int | None) -> int | None:
    if case.grant_date and case.grant_date >= anchor:
        return patent_year_index(anchor, case.grant_date)
    if grant_year:
        return grant_year
    return None


def annuity_lines(cases: list[CaseRecord], rules: Rules, fees: dict | None = None) -> list[AnnuityLine]:
    lines: list[AnnuityLine] = []
    service = _fee(fees, "service", rules.service_fee)
    for case in cases:
        if case.status not in ANNUITY_STATUSES or case.lapse_date is not None:
            continue
        anchor = anchor_date(case)
        if anchor is None:
            continue
        filing_for_term = case.filing_date or anchor
        last = term_years(case.patent_type, filing_for_term)
        current = patent_year_index(anchor, rules.as_of)
        stop_after_current = case.annuity_eval == "放弃"
        grant_year = None
        grant_due = None
        if case.notice_date:
            located = shift_days(case.notice_date, rules.registration_year_offset_days)
            grant_year = patent_year_index(anchor, located)
            grant_due = shift_days(case.notice_date, rules.registration_offset_days)
        window = _window_start(case, anchor, grant_year)
        for year in range(1, last + 1):
            if stop_after_current and year > current:
                continue
            if grant_year and year < grant_year:
                continue
            if case.status == "办登" and year != grant_year:
                continue
            if case.status in {"待领证", "待生效"} and grant_year and year <= grant_year:
                continue
            start = add_years(anchor, year - 1)
            if case.rights_expiry and start >= case.rights_expiry:
                continue
            standard = annuity_standard(case.patent_type, year, filing_for_term, fees)
            if standard is None:
                continue
            is_grant = case.status == "办登" and grant_year == year and grant_due is not None
            if is_grant:
                due = grant_due
                pay_year = due.year
                quarter = quarter_of(due.month)
                kind = "办登"
            else:
                due, pay_year, quarter = _pay_slot(start, rules.early_buffer_days)
                kind = "常规"
            if pay_year < rules.as_of.year:
                continue
            in_window = window is not None and window <= year <= window + 9
            ratio = reduction_ratio(case.reduction_rule, case.applicant_count)
            occurred = due <= rules.as_of or (
                case.annuity_paid_year is not None and case.annuity_paid_year >= year
            )
            apply_cut = in_window and ratio > 0 and (occurred or rules.reduce_unpaid)
            official = reduce(standard, ratio) if apply_cut else standard
            lines.append(
                AnnuityLine(
                    case_no=case.case_no,
                    company=case.company,
                    patent_type=case.patent_type,
                    patent_year=year,
                    year=pay_year,
                    quarter=quarter,
                    official=official,
                    service=service,
                    occurred=occurred,
                    kind=kind,
                    due=due,
                )
            )
    return lines


def project(
    cases: list[CaseRecord],
    rules: Rules,
    plans: list[PlanItem] | None = None,
    fees: dict | None = None,
) -> tuple[list[AppLine], list[AnnuityLine]]:
    apps = application_lines(cases, rules, fees)
    units = _unit_extras(apps, {case.case_no: case for case in cases}, fees)
    apps.extend(plan_lines(plans or [], units, fees))
    return apps, annuity_lines(cases, rules, fees)
