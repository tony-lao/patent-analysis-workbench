from datetime import date

from app.engine.forecast import project
from app.engine.types import CaseRecord, Rules

AS_OF = date(2026, 12, 18)
RULES = Rules(as_of=AS_OF)


def test_maintain_case_has_current_year_annuity():
    case = CaseRecord(
        case_no="CC-2022-0841",
        patent_type="发明",
        status="维持",
        company="智造",
        filing_date=date(2022, 4, 18),
        grant_date=date(2024, 8, 1),
        notice_date=date(2024, 6, 1),
        applicant_count=1,
        reduction_rule="不减缓",
        annuity_paid_year=4,
    )
    _, annuities = project([case], RULES)
    current = [line for line in annuities if line.year == 2026]
    assert current
    assert current[0].official == 1200
    assert current[0].service == 40


def test_draft_application_falls_in_as_of_quarter():
    case = CaseRecord(
        case_no="CC-2026-0048",
        patent_type="发明",
        status="撰写",
        company="软件",
        applicant_count=1,
        reduction_rule="不减缓",
    )
    apps, annuities = project([case], RULES)
    assert len(apps) == 1
    assert apps[0].kind == "draft"
    assert apps[0].year == 2026 and apps[0].quarter == 4
    assert apps[0].official == 3450
    assert annuities == []


def test_expired_case_has_no_annuity():
    case = CaseRecord(
        case_no="CC-2016-0229",
        patent_type="发明",
        status="届满",
        company="电子",
        filing_date=date(2016, 3, 28),
        applicant_count=1,
        reduction_rule="不减缓",
    )
    _, annuities = project([case], RULES)
    assert annuities == []
