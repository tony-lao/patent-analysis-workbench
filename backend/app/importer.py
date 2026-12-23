import json
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook

from app.db import Case, Entity, ImportBatch, get_session, set_setting

MAPPING_PATH = Path(__file__).resolve().parents[1] / "config" / "mapping.json"


def load_mapping() -> dict:
    return json.loads(MAPPING_PATH.read_text(encoding="utf-8"))


def _as_date(value) -> date | None:
    if value in (None, "", "—"):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value)[:10]
    return date.fromisoformat(text)


def _as_int(value) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def entity_of(department: str | None, mapping: dict, shorts: set[str]) -> str:
    text = department or ""
    for prefix, short in mapping.get("entity_prefix", {}).items():
        if prefix in text and short in shorts:
            return short
    return "未归属"


def import_ledger(path: str, source_name: str) -> dict:
    mapping = load_mapping()
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError("台账为空")
    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    index = {name: i for i, name in enumerate(header)}
    session = get_session()
    issues = []
    accepted = 0
    try:
        shorts = {row.short for row in session.query(Entity).all()}
        as_of = date.today()
        for n, raw in enumerate(rows[1:], start=2):
            def col(key):
                label = mapping[key]
                if label not in index:
                    return None
                return raw[index[label]]

            case_no = str(col("case_no") or "").strip()
            if not case_no:
                issues.append({"row": n, "case_no": "", "problem": "缺少案件编号"})
                continue
            status = str(col("status") or "").strip()
            patent_type = str(col("patent_type") or "").strip()
            if not status or not patent_type:
                issues.append({"row": n, "case_no": case_no, "problem": "缺少类型或状态"})
                continue
            current = session.get(Case, case_no) or Case(case_no=case_no)
            current.app_no = str(col("app_no") or "") or None
            current.patent_type = patent_type
            current.status = status
            current.department = str(col("department") or "") or None
            current.entity_short = entity_of(current.department, mapping, shorts)
            current.filing_date = _as_date(col("filing_date"))
            current.submit_date = _as_date(col("submit_date"))
            current.grant_date = _as_date(col("grant_date"))
            current.notice_date = _as_date(col("notice_date"))
            current.applicant_count = _as_int(col("applicant_count")) or 1
            current.reduction_rule = str(col("reduction_rule") or "不减缓")
            current.claim_count = _as_int(col("claim_count"))
            current.spec_pages = _as_int(col("spec_pages"))
            current.design_items = _as_int(col("design_items"))
            current.priority_count = _as_int(col("priority_count")) or 0
            current.annuity_paid_year = _as_int(col("annuity_paid_year"))
            current.annuity_eval = str(col("annuity_eval") or "") or None
            session.add(current)
            accepted += 1
        batch = ImportBatch(
            kind="ledger",
            source_name=source_name,
            as_of=as_of,
            row_count=max(0, len(rows) - 1),
            accepted=accepted,
            issues=json.dumps(issues, ensure_ascii=False),
        )
        session.add(batch)
        set_setting(session, "as_of", as_of.isoformat())
        session.commit()
        return {"accepted": accepted, "issues": issues, "as_of": as_of.isoformat(), "batch_id": batch.id}
    finally:
        session.close()


def import_bills(path: str, source_name: str) -> dict:
    from app.db import Bill

    wb = load_workbook(path, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError("账单为空")
    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    index = {name: i for i, name in enumerate(header)}
    required = ["批次", "类型", "账单号", "所属期", "明细", "官费", "代理或服务费"]
    missing = [name for name in required if name not in index]
    if missing:
        raise ValueError("账单列缺失：" + "、".join(missing))
    session = get_session()
    accepted = 0
    try:
        for raw in rows[1:]:
            bill_id = str(raw[index["批次"]] or "").strip()
            if not bill_id:
                continue
            current = session.get(Bill, bill_id) or Bill(id=bill_id)
            current.kind = str(raw[index["类型"]] or "")
            current.bill_no = str(raw[index["账单号"]] or "")
            current.period = str(raw[index["所属期"]] or "")
            current.rows = int(raw[index["明细"]] or 0)
            current.official = int(raw[index["官费"]] or 0)
            current.agency = int(raw[index["代理或服务费"]] or 0)
            current.matched = str(raw[index["匹配"]] or "") if "匹配" in index else ""
            current.status = str(raw[index["状态"]] or "生效") if "状态" in index else "生效"
            session.add(current)
            accepted += 1
        session.commit()
        return {"accepted": accepted, "source_name": source_name}
    finally:
        session.close()


def export_cases_xlsx(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "案件明细"
    headers = ["案件编号", "申请号", "类型", "申请日", "状态", "主体", "费减", "当前年度", "下次应缴", "预计金额", "归属季度"]
    ws.append(headers)
    for row in rows:
        ws.append([
            row.get("case_no"),
            row.get("app_no") or "—",
            row.get("patent_type"),
            row.get("filing_date") or "—",
            row.get("status"),
            row.get("entity"),
            row.get("reduction_rule"),
            row.get("current_year") or "—",
            row.get("next_due") or "—",
            row.get("next_amount") or 0,
            row.get("quarter") or "—",
        ])
    from io import BytesIO
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
