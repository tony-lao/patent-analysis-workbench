from datetime import date, timedelta

from app.db import Bill, Budget, Case, Entity, ImportBatch, Plan, Setting, get_session, init_db, set_setting

AS_OF = date(2026, 12, 18)
TYPES = ["发明", "实用新型", "外观设计"]
ENTITIES = [
    ("zhizao", "澄川智造有限公司", "智造", "不减缓"),
    ("dianzi", "澄川电子有限公司", "电子", "减缓85%"),
    ("cailiao", "澄川新材料有限公司", "材料", "不减缓"),
    ("ruanjian", "澄川软件有限公司", "软件", "不减缓"),
    ("none", "未归属", "未归属", "不减缓"),
]
STATUS_POOL = [
    "维持", "维持", "维持", "维持", "实审", "受理", "办登", "维持待终止",
    "届满", "撰写", "未缴年费", "驳回", "复审", "初审合格",
]


def seed_if_empty() -> None:
    init_db()
    session = get_session()
    try:
        if session.get(Setting, "org_name"):
            return
        set_setting(session, "org_name", "澄川科技集团有限公司")
        set_setting(session, "as_of", AS_OF.isoformat())
        set_setting(session, "default_year", "2026")
        for eid, name, short, reduction in ENTITIES:
            session.add(Entity(id=eid, name=name, short=short, reduction=reduction, locked=(eid == "none")))
        budgets = {"智造": "90", "电子": "70", "材料": "50", "软件": "40"}
        for short, amount in budgets.items():
            for year, bump in ((2026, 0), (2027, 16), (2028, 30)):
                session.add(Budget(entity_short=short, year=year, amount_wan=str(int(amount) + bump if amount else "")))
            session.add(Budget(entity_short=short, year=2029, amount_wan=""))
        for patent_type, qty in (("发明", 12), ("实用新型", 16), ("外观设计", 6)):
            session.add(Plan(entity_short="智造", year=2026, quarter=4, patent_type=patent_type, qty=qty))

        for i in range(1200):
            year = 2016 + (i % 11)
            month = (i % 12) + 1
            day = (i % 27) + 1
            patent_type = TYPES[i % 3]
            status = STATUS_POOL[i % len(STATUS_POOL)]
            short = ENTITIES[i % 4][2] if i % 37 else "未归属"
            filing = None if status == "撰写" else date(year, month, min(day, 28))
            grant = None
            notice = None
            paid = None
            if status in {"维持", "维持待终止", "届满"} and filing:
                grant = filing + timedelta(days=700)
                notice = grant - timedelta(days=40)
                paid = max(1, 2026 - filing.year)
            if status == "办登" and filing:
                notice = date(2026, 11, 10)
            session.add(
                Case(
                    case_no=f"CC-{year}-{1000 + i:04d}",
                    app_no=None if status == "撰写" else f"{year}{1 if patent_type == '发明' else 2 if patent_type == '实用新型' else 3}{1000000 + i}",
                    patent_type=patent_type,
                    status=status,
                    entity_short=short,
                    department=f"{short}研发部",
                    filing_date=filing,
                    grant_date=grant,
                    notice_date=notice,
                    applicant_count=1 if i % 9 else 2,
                    reduction_rule="减缓85%" if i % 11 == 0 else "不减缓",
                    claim_count=12 if patent_type != "外观设计" else None,
                    spec_pages=28,
                    design_items=1 if patent_type == "外观设计" else None,
                    priority_count=1 if i % 13 == 0 else 0,
                    annuity_paid_year=paid,
                    annuity_eval="放弃" if status == "未缴年费" else None,
                )
            )
        session.add(
            ImportBatch(
                kind="ledger",
                source_name="模拟台账_20261218.xlsx",
                as_of=AS_OF,
                row_count=1200,
                accepted=1200,
                issues="[]",
            )
        )
        session.add(Bill(id="B-2611-03", kind="申请费用账单", bill_no="SIM-APP-2026Q3-018", period="2026 Q3", rows=18, official=28640, agency=81200, matched="17 / 未匹配 1", status="生效"))
        session.add(Bill(id="B-2611-04", kind="维持费用账单", bill_no="SIM-ANN-2026Q3-006", period="2026 Q3", rows=42, official=51200, agency=1680, matched="40 / 未匹配 2", status="生效"))
        session.commit()
    finally:
        session.close()
