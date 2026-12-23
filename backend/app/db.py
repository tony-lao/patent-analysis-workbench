from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Boolean, Date, DateTime, Float, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "workbench.db"

engine = create_engine(f"sqlite:///{DB_PATH}", future=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False, future=True)


class Base(DeclarativeBase):
    pass


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


class Entity(Base):
    __tablename__ = "entities"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    short: Mapped[str] = mapped_column(String(40), unique=True)
    reduction: Mapped[str] = mapped_column(String(20), default="不减缓")
    locked: Mapped[bool] = mapped_column(Boolean, default=False)


class Case(Base):
    __tablename__ = "cases"
    case_no: Mapped[str] = mapped_column(String(64), primary_key=True)
    app_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    patent_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(40))
    entity_short: Mapped[str] = mapped_column(String(40), default="未归属")
    department: Mapped[str | None] = mapped_column(String(200), nullable=True)
    filing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    submit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    grant_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    applicant_count: Mapped[int] = mapped_column(Integer, default=1)
    reduction_rule: Mapped[str] = mapped_column(String(20), default="不减缓")
    claim_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spec_pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    design_items: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority_count: Mapped[int] = mapped_column(Integer, default=0)
    annuity_paid_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    annuity_eval: Mapped[str | None] = mapped_column(String(20), nullable=True)


class Budget(Base):
    __tablename__ = "budgets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_short: Mapped[str] = mapped_column(String(40))
    year: Mapped[int] = mapped_column(Integer)
    amount_wan: Mapped[str] = mapped_column(String(20), default="")


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_short: Mapped[str] = mapped_column(String(40))
    year: Mapped[int] = mapped_column(Integer)
    quarter: Mapped[int] = mapped_column(Integer)
    patent_type: Mapped[str] = mapped_column(String(20))
    qty: Mapped[int] = mapped_column(Integer, default=0)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(20))
    source_name: Mapped[str] = mapped_column(String(200))
    as_of: Mapped[date] = mapped_column(Date)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    accepted: Mapped[int] = mapped_column(Integer, default=0)
    issues: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Bill(Base):
    __tablename__ = "bills"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    bill_no: Mapped[str] = mapped_column(String(80))
    period: Mapped[str] = mapped_column(String(40))
    rows: Mapped[int] = mapped_column(Integer, default=0)
    official: Mapped[int] = mapped_column(Integer, default=0)
    agency: Mapped[int] = mapped_column(Integer, default=0)
    matched: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="生效")
    payload: Mapped[str] = mapped_column(Text, default="[]")


def get_session():
    return SessionLocal()


def init_db() -> None:
    Base.metadata.create_all(engine)


def setting(session, key: str, default: str = "") -> str:
    row = session.get(Setting, key)
    return row.value if row else default


def set_setting(session, key: str, value: str) -> None:
    row = session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
