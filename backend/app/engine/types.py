from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Rules:
    as_of: date
    registration_offset_days: int = 30
    registration_year_offset_days: int = 150
    early_buffer_days: int = 0
    service_fee: int = 40
    reduce_unpaid: bool = True


@dataclass
class CaseRecord:
    case_no: str
    patent_type: str
    status: str
    company: str
    filing_date: date | None = None
    submit_date: date | None = None
    parent_filing_date: date | None = None
    is_divisional: bool = False
    grant_date: date | None = None
    notice_date: date | None = None
    applicant_count: int = 1
    reduction_rule: str | None = None
    claim_count: int | None = None
    spec_pages: int | None = None
    design_items: int | None = None
    priority_count: int = 0
    lapse_date: date | None = None
    rights_expiry: date | None = None
    annuity_paid_year: int | None = None
    annuity_eval: str | None = None
    app_no: str | None = None
    department: str | None = None


@dataclass
class AppLine:
    case_no: str
    company: str
    patent_type: str
    year: int
    quarter: int
    kind: str
    official: int
    agency: int
    count: int = 1
    gross: int = 0
    saved: int = 0


@dataclass
class AnnuityLine:
    case_no: str
    company: str
    patent_type: str
    patent_year: int
    year: int
    quarter: int
    official: int
    service: int
    occurred: bool
    kind: str
    due: date


@dataclass
class PlanItem:
    company: str
    year: int
    quarter: int
    patent_type: str
    qty: int
    reduction: str = "不减缓"
