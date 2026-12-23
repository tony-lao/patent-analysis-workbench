import json
from collections import Counter, defaultdict
from datetime import date

from app.db import Bill, Budget, Case, Entity, ImportBatch, Plan, get_session, setting
from app.engine.calendar import patent_year_index, quarter_of
from app.engine.fees import DEFAULT_FEES
from app.engine.forecast import NO_ANNUITY_STATUSES, project
from app.engine.stages import stage_of
from app.engine.types import CaseRecord, PlanItem, Rules
from app.importer import export_cases_xlsx


def _fees(session) -> dict:
    raw = setting(session, "fees_json", "")
    fees = dict(DEFAULT_FEES)
    if raw:
        fees.update(json.loads(raw))
    return fees


def _rules(session) -> Rules:
    as_of = date.fromisoformat(setting(session, "as_of", "2026-12-18"))
    fees = _fees(session)
    return Rules(
        as_of=as_of,
        registration_offset_days=int(setting(session, "registration_offset_days", "30")),
        registration_year_offset_days=int(setting(session, "registration_year_offset_days", "150")),
        early_buffer_days=int(setting(session, "early_buffer_days", "0")),
        service_fee=int(fees.get("service", 40)),
    )


def _to_record(row: Case) -> CaseRecord:
    return CaseRecord(
        case_no=row.case_no,
        patent_type=row.patent_type,
        status=row.status,
        company=row.entity_short,
        filing_date=row.filing_date,
        submit_date=row.submit_date,
        grant_date=row.grant_date,
        notice_date=row.notice_date,
        applicant_count=row.applicant_count,
        reduction_rule=row.reduction_rule,
        claim_count=row.claim_count,
        spec_pages=row.spec_pages,
        design_items=row.design_items,
        priority_count=row.priority_count,
        annuity_paid_year=row.annuity_paid_year,
        annuity_eval=row.annuity_eval,
        app_no=row.app_no,
        department=row.department,
    )


def load_world(session):
    cases = [_to_record(row) for row in session.query(Case).all()]
    entities = session.query(Entity).all()
    plans = [
        PlanItem(company=row.entity_short, year=row.year, quarter=row.quarter, patent_type=row.patent_type, qty=row.qty, reduction=next((e.reduction for e in entities if e.short == row.entity_short), "不减缓"))
        for row in session.query(Plan).all()
    ]
    rules = _rules(session)
    fees = _fees(session)
    apps, annuities = project(cases, rules, plans, fees)
    return cases, entities, plans, rules, fees, apps, annuities


def _match_filters(case: CaseRecord, entity: str | None, patent_type: str | None, status: str | None, query: str | None) -> bool:
    if entity and entity not in {"", "全部主体"} and case.company != entity:
        return False
    if patent_type and patent_type not in {"", "全部类型"} and case.patent_type != patent_type:
        return False
    if status and status not in {"", "全部状态"} and case.status != status:
        return False
    if query:
        blob = f"{case.case_no} {case.app_no or ''}"
        if query not in blob:
            return False
    return True


def _case_view(case: CaseRecord, annuities, rules: Rules) -> dict:
    lines = [line for line in annuities if line.case_no == case.case_no]
    future = [line for line in lines if not line.occurred]
    nxt = min(future, key=lambda x: x.due) if future else None
    current = 0
    if case.status not in NO_ANNUITY_STATUSES and case.filing_date:
        current = patent_year_index(case.filing_date, rules.as_of)
    return {
        "case_no": case.case_no,
        "app_no": case.app_no,
        "patent_type": case.patent_type,
        "status": case.status,
        "stage": stage_of(case.status),
        "entity": case.company,
        "reduction_rule": case.reduction_rule,
        "filing_date": case.filing_date.isoformat() if case.filing_date else None,
        "current_year": current,
        "next_due": nxt.due.isoformat() if nxt else "",
        "next_amount": nxt.official if nxt else 0,
        "quarter": f"{nxt.year} Q{nxt.quarter}" if nxt else "",
        "timeline": [
            {
                "year": line.year,
                "due": line.due.isoformat(),
                "official": line.official,
                "kind": line.kind,
                "occurred": line.occurred,
                "patent_year": line.patent_year,
            }
            for line in lines
        ],
    }


def overview(entity: str | None, year: int, quarters: set[int]) -> dict:
    session = get_session()
    try:
        cases, entities, plans, rules, fees, apps, annuities = load_world(session)
        scoped = [c for c in cases if _match_filters(c, entity, None, None, None)]
        scoped_nos = {c.case_no for c in scoped}
        year_apps = [a for a in apps if a.year == year and a.company in {c.company for c in scoped} | {a.company for a in apps}]
        if entity and entity not in {"", "全部主体"}:
            year_apps = [a for a in apps if a.year == year and a.company == entity]
            year_ann = [a for a in annuities if a.year == year and a.company == entity]
        else:
            year_apps = [a for a in apps if a.year == year]
            year_ann = [a for a in annuities if a.year == year]
        selected = quarters or {1, 2, 3, 4}
        year_apps = [a for a in year_apps if a.quarter in selected]
        year_ann = [a for a in year_ann if a.quarter in selected]
        apply_official = sum(a.official for a in year_apps)
        apply_agency = sum(a.agency for a in year_apps)
        maint_official = sum(a.official for a in year_ann)
        maint_service = sum(a.service for a in year_ann)
        occurred = sum(a.official + a.agency for a in year_apps if a.kind != "plan" and (a.kind == "draft" or True) and a.quarter <= quarter_of(rules.as_of.month) and year == rules.as_of.year)
        # 申请费：截至日前季度视为已发生；撰写计入当年当前季度。
        apply_occurred = 0
        apply_pending = 0
        for line in year_apps:
            amount = line.official + line.agency
            happened = line.kind != "plan" and (line.year < rules.as_of.year or (line.year == rules.as_of.year and line.quarter < quarter_of(rules.as_of.month)) or (line.kind != "plan" and line.year == rules.as_of.year and line.quarter == quarter_of(rules.as_of.month) and line.kind != "plan" and rules.as_of.day >= 1 and line.kind == "actual" and False))
            # 简化：申请日所在季度早于截至日季度，或同季且为实际/撰写，记已发生；计划与未来季度记待发生。
            if line.kind == "plan" or line.year > rules.as_of.year or (line.year == rules.as_of.year and line.quarter > quarter_of(rules.as_of.month)):
                apply_pending += amount
            else:
                apply_occurred += amount
        maint_occurred = sum(a.official + a.service for a in year_ann if a.occurred)
        maint_pending = sum(a.official + a.service for a in year_ann if not a.occurred)
        forecast = apply_official + apply_agency + maint_official + maint_service
        budgets = session.query(Budget).filter(Budget.year == year).all()
        budget_wan = 0.0
        for row in budgets:
            if entity and entity not in {"", "全部主体"} and row.entity_short != entity:
                continue
            if row.amount_wan:
                budget_wan += float(row.amount_wan)
        forecast_wan = round(forecast / 10000, 1)
        remain_wan = round(budget_wan - forecast_wan, 1)
        cash_remain = round(budget_wan - (apply_occurred + maint_occurred) / 10000, 1)
        type_counts = Counter(c.patent_type for c in scoped)
        entity_counts = Counter(c.company for c in scoped)
        stage_counts = Counter(stage_of(c.status) for c in scoped)
        status_counts = Counter(c.status for c in scoped)
        trend = []
        for y in range(year - 3, year + 1):
            n = sum(1 for c in scoped if (c.filing_date and c.filing_date.year == y) or (c.status == "撰写" and y == rules.as_of.year))
            trend.append({"year": y, "count": n})
        apply_q = []
        maint_q = []
        for q in (1, 2, 3, 4):
            q_apps = [a for a in (apps if not entity or entity in {"", "全部主体"} else [x for x in apps if x.company == entity]) if a.year == year and a.quarter == q]
            q_ann_all = [a for a in (annuities if not entity or entity in {"", "全部主体"} else [x for x in annuities if x.company == entity]) if a.year == year and a.quarter == q]
            actual = sum(a.count for a in q_apps if a.kind != "plan")
            plan = sum(a.count for a in q_apps if a.kind == "plan")
            apply_q.append({
                "quarter": q,
                "actual": actual,
                "plan": plan,
                "forecast": actual + plan,
                "official": sum(a.official for a in q_apps),
                "agency": sum(a.agency for a in q_apps),
                "actual_official": sum(a.official for a in q_apps if a.kind != "plan"),
                "actual_agency": sum(a.agency for a in q_apps if a.kind != "plan"),
            })
            maint_q.append({
                "quarter": q,
                "occurred": sum(1 for a in q_ann_all if a.occurred),
                "pending": sum(1 for a in q_ann_all if not a.occurred),
                "official": sum(a.official for a in q_ann_all),
                "regular": sum(a.official for a in q_ann_all if a.kind == "常规"),
                "grant": sum(a.official for a in q_ann_all if a.kind == "办登"),
                "service": sum(a.service for a in q_ann_all),
                "count": len(q_ann_all),
            })
        by_entity = []
        for ent in entities:
            rows = [c for c in cases if c.company == ent.short]
            e_apps = [a for a in apps if a.year == year and a.company == ent.short and a.quarter in selected]
            e_ann = [a for a in annuities if a.year == year and a.company == ent.short and a.quarter in selected]
            by_entity.append({
                "id": ent.id,
                "name": ent.name,
                "short": ent.short,
                "locked": ent.locked,
                "reduction": ent.reduction,
                "cases": len(rows),
                "inv": sum(1 for c in rows if c.patent_type == "发明"),
                "um": sum(1 for c in rows if c.patent_type == "实用新型"),
                "des": sum(1 for c in rows if c.patent_type == "外观设计"),
                "fee_app": round(sum(a.official + a.agency for a in e_apps) / 10000, 1),
                "fee_maint": round(sum(a.official + a.service for a in e_ann) / 10000, 1),
                "forecast": round((sum(a.official + a.agency for a in e_apps) + sum(a.official + a.service for a in e_ann)) / 10000, 1),
                "budget": next((b.amount_wan for b in budgets if b.entity_short == ent.short), ""),
            })
        pending_q4 = [a for a in year_ann if a.quarter == 4 and not a.occurred]
        grant_q4 = [a for a in pending_q4 if a.kind == "办登"]
        next_year = year + 1
        if entity and entity not in {"", "全部主体"}:
            next_q1 = [a for a in annuities if a.year == next_year and a.quarter == 1 and a.company == entity]
        else:
            next_q1 = [a for a in annuities if a.year == next_year and a.quarter == 1]
        bands = [("1–3 年", 1, 3), ("4–6 年", 4, 6), ("7–9 年", 7, 9), ("10–12 年", 10, 12), ("13 年以上", 13, 20)]
        annuity_bands = []
        regular = [a for a in year_ann if a.kind == "常规"]
        for label, lo, hi in bands:
            rows = [a for a in regular if lo <= a.patent_year <= hi]
            annuity_bands.append({
                "band": label,
                "inv": sum(1 for a in rows if a.patent_type == "发明"),
                "um": sum(1 for a in rows if a.patent_type == "实用新型"),
                "des": sum(1 for a in rows if a.patent_type == "外观设计"),
                "official_wan": round(sum(a.official for a in rows) / 10000, 1),
            })
        apply_actual = [a for a in year_apps if a.kind != "plan"]
        apply_plan = [a for a in year_apps if a.kind == "plan"]
        return {
            "org_name": setting(session, "org_name", "澄川科技集团有限公司"),
            "as_of": rules.as_of.isoformat(),
            "year": year,
            "case_count": len(scoped),
            "types": dict(type_counts),
            "entities": dict(entity_counts),
            "stages": dict(stage_counts),
            "statuses": dict(status_counts),
            "trend": trend,
            "forecast_yuan": forecast,
            "forecast_wan": forecast_wan,
            "occurred_wan": round((apply_occurred + maint_occurred) / 10000, 1),
            "pending_wan": round((apply_pending + maint_pending) / 10000, 1),
            "budget_wan": budget_wan,
            "remain_wan": remain_wan,
            "cash_remain_wan": cash_remain,
            "execution": round(forecast_wan / budget_wan * 100, 1) if budget_wan else None,
            "apply_official_wan": round(apply_official / 10000, 1),
            "apply_agency_wan": round(apply_agency / 10000, 1),
            "maint_official_wan": round(maint_official / 10000, 1),
            "maint_service_wan": round(maint_service / 10000, 1),
            "saved_wan": round(sum(a.saved for a in year_apps) / 10000, 1),
            "in_review": sum(1 for c in scoped if stage_of(c.status) == "在审"),
            "grant_pending": sum(1 for c in scoped if stage_of(c.status) == "办登"),
            "maintain": sum(1 for c in scoped if c.status == "维持"),
            "maintain_stop": sum(1 for c in scoped if c.status == "维持待终止"),
            "abandon": sum(1 for c in scoped if c.status == "未缴年费"),
            "expired": sum(1 for c in scoped if c.status == "届满"),
            "draft": sum(1 for c in scoped if c.status == "撰写"),
            "next_due_wan": round(sum(a.official for a in pending_q4) / 10000, 1),
            "next_due_count": len(pending_q4),
            "grant_q4_count": len(grant_q4),
            "grant_q4_wan": round(sum(a.official for a in grant_q4) / 10000, 1),
            "next_q1_count": len(next_q1),
            "next_q1_wan": round(sum(a.official for a in next_q1) / 10000, 1),
            "apply_actual_count": sum(a.count for a in apply_actual),
            "apply_plan_count": sum(a.count for a in apply_plan),
            "apply_actual_official_wan": round(sum(a.official for a in apply_actual) / 10000, 1),
            "apply_actual_agency_wan": round(sum(a.agency for a in apply_actual) / 10000, 1),
            "apply_actual_saved_wan": round(sum(a.saved for a in apply_actual) / 10000, 1),
            "maint_occurred_official_wan": round(sum(a.official for a in year_ann if a.occurred) / 10000, 1),
            "maint_pending_official_wan": round(sum(a.official for a in year_ann if not a.occurred) / 10000, 1),
            "maint_regular_wan": round(sum(a.official for a in year_ann if a.kind == "常规") / 10000, 1),
            "maint_grant_wan": round(sum(a.official for a in year_ann if a.kind == "办登") / 10000, 1),
            "annuity_bands": annuity_bands,
            "quarters": sorted(selected),
            "apply_quarters": apply_q,
            "maintain_quarters": maint_q,
            "by_entity": by_entity,
            "fees": fees,
        }
    finally:
        session.close()


def list_cases(entity=None, patent_type=None, status=None, query=None, slice_key: str | None = None, year: int = 2026) -> list[dict]:
    session = get_session()
    try:
        cases, _, _, rules, _, apps, annuities = load_world(session)
        rows = []
        for case in cases:
            if not _match_filters(case, entity, patent_type, status, query):
                continue
            view = _case_view(case, annuities, rules)
            if slice_key and not _in_slice(case, view, slice_key, year, apps, annuities, rules):
                continue
            rows.append(view)
        rows.sort(key=lambda r: r["case_no"])
        return rows
    finally:
        session.close()


def _in_slice(case, view, slice_key: str, year: int, apps, annuities, rules) -> bool:
    kind, _, value = slice_key.partition(":")
    if kind == "type":
        return case.patent_type == value
    if kind == "entity":
        return case.company == value
    if kind == "stage":
        return stage_of(case.status) == value
    if kind == "status":
        return case.status == value
    if kind == "trend":
        y = int(value)
        return (case.filing_date and case.filing_date.year == y) or (case.status == "撰写" and y == rules.as_of.year)
    if kind == "applyq":
        q = int(value.replace("Q", ""))
        return any(a.case_no == case.case_no and a.year == year and a.quarter == q for a in apps)
    if kind in {"maintq", "feeq"}:
        q = int(value.replace("Q", ""))
        return any(a.case_no == case.case_no and a.year == year and a.quarter == q for a in annuities) or (
            kind == "feeq" and any(a.case_no == case.case_no and a.year == year and a.quarter == q for a in apps)
        )
    if kind == "fee":
        if value in {"申请官费净额", "申请代理费"}:
            return any(a.case_no == case.case_no and a.year == year for a in apps)
        if value == "维持官费":
            return any(a.case_no == case.case_no and a.year == year for a in annuities)
        if value == "年费服务费":
            return case.status == "维持"
    if kind == "forecast":
        if value == "已发生":
            return any(a.case_no == case.case_no and a.year == year and a.occurred for a in annuities)
        if value == "待发生":
            return any(a.case_no == case.case_no and a.year == year and not a.occurred for a in annuities) or case.status in {"撰写", "办登"}
        return True
    if kind == "remain":
        return any(a.case_no == case.case_no and a.year == year and not a.occurred for a in annuities) or case.status in {"办登", "撰写", "实审"}
    return True


def case_detail(case_no: str) -> dict | None:
    session = get_session()
    try:
        cases, _, _, rules, _, _, annuities = load_world(session)
        for case in cases:
            if case.case_no == case_no:
                return _case_view(case, annuities, rules)
        return None
    finally:
        session.close()


def export_slice(slice_key: str | None, year: int, entity: str | None = None) -> tuple[bytes, str, int]:
    rows = list_cases(entity=entity, slice_key=slice_key, year=year)
    name = f"案件明细_{slice_key or '全部'}.xlsx".replace(":", "_")
    return export_cases_xlsx(rows), name, len(rows)


def list_entities() -> list[dict]:
    session = get_session()
    try:
        return [
            {"id": e.id, "name": e.name, "short": e.short, "reduction": e.reduction, "locked": e.locked}
            for e in session.query(Entity).all()
        ]
    finally:
        session.close()


def add_entity(name: str, short: str, reduction: str) -> dict:
    session = get_session()
    try:
        if short in {"全部主体", "未归属"} or session.query(Entity).filter((Entity.short == short) | (Entity.name == name)).first():
            raise ValueError("主体全称或简称已存在，或使用了保留名称")
        eid = f"ent-{short}"
        session.add(Entity(id=eid, name=name, short=short, reduction=reduction, locked=False))
        session.commit()
        return {"id": eid, "name": name, "short": short, "reduction": reduction, "locked": False}
    finally:
        session.close()


def delete_entity(entity_id: str) -> None:
    session = get_session()
    try:
        ent = session.get(Entity, entity_id)
        if ent is None:
            raise ValueError("主体不存在")
        if ent.locked:
            raise ValueError("未归属不可删除")
        unlocked = session.query(Entity).filter(Entity.locked.is_(False)).count()
        if unlocked <= 1:
            raise ValueError("至少保留一个主体")
        for case in session.query(Case).filter(Case.entity_short == ent.short):
            case.entity_short = "未归属"
        session.delete(ent)
        session.commit()
    finally:
        session.close()


def save_alloc(payload: dict) -> dict:
    session = get_session()
    try:
        if payload.get("org_name"):
            from app.db import set_setting
            set_setting(session, "org_name", payload["org_name"])
        for item in payload.get("entities", []):
            ent = session.get(Entity, item["id"])
            if not ent or ent.locked:
                continue
            old = ent.short
            ent.name = item.get("name", ent.name)
            ent.short = item.get("short", ent.short)
            ent.reduction = item.get("reduction", ent.reduction)
            if old != ent.short:
                for case in session.query(Case).filter(Case.entity_short == old):
                    case.entity_short = ent.short
        session.query(Budget).delete()
        for item in payload.get("budgets", []):
            session.add(Budget(entity_short=item["entity_short"], year=int(item["year"]), amount_wan=str(item.get("amount_wan") or "")))
        session.query(Plan).delete()
        for item in payload.get("plans", []):
            session.add(Plan(entity_short=item["entity_short"], year=int(item["year"]), quarter=int(item["quarter"]), patent_type=item["patent_type"], qty=int(item.get("qty") or 0)))
        session.commit()
        return {"ok": True}
    finally:
        session.close()


def save_fees(fees: dict, offsets: dict) -> dict:
    session = get_session()
    try:
        from app.db import set_setting
        current = _fees(session)
        current.update({k: int(v) for k, v in fees.items()})
        set_setting(session, "fees_json", json.dumps(current, ensure_ascii=False))
        for key in ("registration_offset_days", "registration_year_offset_days", "early_buffer_days"):
            if key in offsets and offsets[key] is not None:
                set_setting(session, key, str(int(offsets[key])))
        session.commit()
        return current
    finally:
        session.close()


def list_imports() -> list[dict]:
    session = get_session()
    try:
        rows = session.query(ImportBatch).order_by(ImportBatch.id.desc()).all()
        return [
            {
                "id": row.id,
                "kind": row.kind,
                "source_name": row.source_name,
                "as_of": row.as_of.isoformat(),
                "row_count": row.row_count,
                "accepted": row.accepted,
                "issues": json.loads(row.issues or "[]"),
            }
            for row in rows
        ]
    finally:
        session.close()


def list_bills() -> list[dict]:
    session = get_session()
    try:
        return [
            {
                "id": b.id,
                "kind": b.kind,
                "bill_no": b.bill_no,
                "period": b.period,
                "rows": b.rows,
                "official": b.official,
                "agency": b.agency,
                "matched": b.matched,
                "status": b.status,
            }
            for b in session.query(Bill).all()
        ]
    finally:
        session.close()


def alloc_state() -> dict:
    session = get_session()
    try:
        return {
            "org_name": setting(session, "org_name", ""),
            "entities": list_entities(),
            "budgets": [
                {"entity_short": b.entity_short, "year": b.year, "amount_wan": b.amount_wan}
                for b in session.query(Budget).all()
            ],
            "plans": [
                {"entity_short": p.entity_short, "year": p.year, "quarter": p.quarter, "patent_type": p.patent_type, "qty": p.qty}
                for p in session.query(Plan).all()
            ],
            "fees": _fees(session),
            "offsets": {
                "registration_offset_days": int(setting(session, "registration_offset_days", "30")),
                "registration_year_offset_days": int(setting(session, "registration_year_offset_days", "150")),
                "early_buffer_days": int(setting(session, "early_buffer_days", "0")),
            },
        }
    finally:
        session.close()
