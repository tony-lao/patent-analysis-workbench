from datetime import date

from app.engine.fees import annuity_standard, application_amounts, reduction_ratio


def test_official_annuity_steps():
    filing = date(2022, 4, 18)
    assert annuity_standard("发明", 5, filing) == 1200
    assert annuity_standard("实用新型", 7, filing) == 1200
    assert annuity_standard("外观设计", 11, date(2021, 6, 1)) == 3000
    assert annuity_standard("外观设计", 11, date(2021, 5, 31)) is None


def test_reduction_ratio_depends_on_applicants():
    assert reduction_ratio("减缓85%", 1) == 85
    assert reduction_ratio("减缓85%", 2) == 70
    assert reduction_ratio("不减缓", 1) == 0


def test_draft_application_uses_statutory_fee_only():
    official, agency = application_amounts(
        "实用新型",
        85,
        claims=20,
        pages=40,
        design_items=3,
        priority_count=2,
        statutory_only=True,
    )
    assert official == 75
    assert agency == 3200


def test_simulated_agency_defaults():
    official, agency = application_amounts(
        "发明",
        0,
        claims=10,
        pages=20,
        design_items=1,
        priority_count=0,
        statutory_only=False,
    )
    assert official == 3450
    assert agency == 5800
