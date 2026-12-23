from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.importer import import_bills, import_ledger, load_mapping
from app.seed import seed_if_empty
from app.service import (
    add_entity,
    alloc_state,
    case_detail,
    delete_entity,
    export_slice,
    list_bills,
    list_cases,
    list_entities,
    list_imports,
    overview,
    save_alloc,
    save_fees,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    seed_if_empty()
    yield


app = FastAPI(title="专利分析工作台", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Case-Count"],
)


class EntityIn(BaseModel):
    name: str
    short: str
    reduction: str = "不减缓"


class AllocIn(BaseModel):
    org_name: str | None = None
    entities: list[dict] = []
    budgets: list[dict] = []
    plans: list[dict] = []


class FeesIn(BaseModel):
    fees: dict[str, int] = {}
    registration_offset_days: int | None = Field(default=None, ge=0)
    registration_year_offset_days: int | None = Field(default=None, ge=0)
    early_buffer_days: int | None = Field(default=None, ge=0)


def _quarters(text: str) -> set[int]:
    picked = {int(part) for part in text.split(",") if part.strip().isdigit()}
    return picked or {1, 2, 3, 4}


@app.get("/api/v1/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/v1/overview")
def get_overview(
    entity: str | None = None,
    year: int = 2026,
    quarters: str = "1,2,3,4",
) -> dict:
    return overview(entity, year, _quarters(quarters))


@app.get("/api/v1/cases")
def get_cases(
    entity: str | None = None,
    patent_type: str | None = None,
    status: str | None = None,
    q: str | None = None,
    slice: str | None = Query(default=None),
    year: int = 2026,
) -> dict:
    rows = list_cases(entity, patent_type, status, q, slice, year)
    return {"items": rows, "count": len(rows)}


@app.get("/api/v1/cases/export")
def export_cases(
    slice: str | None = None,
    year: int = 2026,
    entity: str | None = None,
) -> Response:
    content, filename, count = export_slice(slice, year, entity)
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "X-Case-Count": str(count),
        },
    )


@app.get("/api/v1/cases/{case_no}")
def get_case(case_no: str) -> dict:
    found = case_detail(case_no)
    if found is None:
        raise HTTPException(404, "案件不存在")
    return found


@app.get("/api/v1/entities")
def get_entities() -> dict:
    return {"items": list_entities()}


@app.post("/api/v1/entities")
def post_entity(body: EntityIn) -> dict:
    try:
        return add_entity(body.name, body.short, body.reduction)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/api/v1/entities/{entity_id}")
def remove_entity(entity_id: str) -> dict:
    try:
        delete_entity(entity_id)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/v1/alloc")
def get_alloc() -> dict:
    return alloc_state()


@app.put("/api/v1/alloc")
def put_alloc(body: AllocIn) -> dict:
    return save_alloc(body.model_dump())


@app.put("/api/v1/rules")
def put_rules(body: FeesIn) -> dict:
    offsets = {
        "registration_offset_days": body.registration_offset_days,
        "registration_year_offset_days": body.registration_year_offset_days,
        "early_buffer_days": body.early_buffer_days,
    }
    return {"fees": save_fees(body.fees, offsets)}


@app.get("/api/v1/mapping")
def get_mapping() -> dict:
    return load_mapping()


@app.get("/api/v1/imports")
def get_imports() -> dict:
    return {"items": list_imports()}


@app.post("/api/v1/imports/ledger")
async def post_ledger(file: UploadFile = File()) -> dict:
    suffix = Path(file.filename or "upload.xlsx").suffix.lower() or ".xlsx"
    target = Path(__file__).resolve().parents[1] / "data" / f"upload{suffix}"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(await file.read())
    try:
        return import_ledger(str(target), file.filename or target.name)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/v1/imports/bills")
async def post_bills(file: UploadFile = File()) -> dict:
    suffix = Path(file.filename or "upload.xlsx").suffix.lower() or ".xlsx"
    target = Path(__file__).resolve().parents[1] / "data" / f"bill{suffix}"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(await file.read())
    try:
        return import_bills(str(target), file.filename or target.name)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/v1/bills")
def get_bills() -> dict:
    return {"items": list_bills()}
