from fastapi.testclient import TestClient

from app.main import app
from app.seed import seed_if_empty

seed_if_empty()
client = TestClient(app)


def test_health_and_overview():
    assert client.get("/api/v1/health").json()["status"] == "ok"
    data = client.get("/api/v1/overview", params={"year": 2026}).json()
    assert data["case_count"] >= 1000
    assert data["forecast_wan"] > 0
    assert "remain_wan" in data
    assert data["org_name"] == "澄川科技集团有限公司"


def test_chart_slice_and_export():
    rows = client.get("/api/v1/cases", params={"slice": "type:发明", "year": 2026}).json()
    assert rows["count"] > 0
    assert all(item["patent_type"] == "发明" for item in rows["items"])
    exported = client.get("/api/v1/cases/export", params={"slice": "type:发明", "year": 2026})
    assert exported.status_code == 200
    assert int(exported.headers["X-Case-Count"]) == rows["count"]


def test_entity_add_and_delete():
    created = client.post("/api/v1/entities", json={"name": "澄川装备有限公司", "short": "装备", "reduction": "不减缓"})
    assert created.status_code == 200
    deleted = client.delete(f"/api/v1/entities/{created.json()['id']}")
    assert deleted.status_code == 200
