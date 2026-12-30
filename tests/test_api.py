"""Inspection endpoints, against a fake PostgreSQL connection."""
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from api import main


class FakePg:
    def __init__(self, customers):
        self.customers, self.planned = customers, []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params):
        self.row = (1,) if params[0] in self.customers else None
        if sql.startswith("INSERT INTO inspections"):
            self.planned.append(params[0])
        return self

    def fetchone(self):
        return self.row


@pytest.fixture
def pg(monkeypatch):
    fake = FakePg({"C-00000A"})
    monkeypatch.setattr(main.STORE, "pg", lambda: fake)
    return fake


client = TestClient(main.app)  # not used as a context manager: the background threads stay off


def test_plan_known_customer(pg):
    assert client.post("/api/inspections/C-00000A/plan").status_code == 200
    assert pg.planned == ["C-00000A"]


def test_plan_unknown_or_erased_customer_writes_nothing(pg):
    assert client.post("/api/inspections/C-FFFFFF/plan").status_code == 404
    assert pg.planned == []


def test_only_the_inspector_records_a_result(pg):
    r = client.post("/api/inspections/C-00000A/result", json={"outcome": "fraude"}, headers={"X-Role": quote("Analyste")})
    assert r.status_code == 403


def test_invalid_outcome_and_unknown_role(pg):
    url = "/api/inspections/C-00000A/result"
    assert client.post(url, json={"outcome": "peut-être"}, headers={"X-Role": quote("Enquêteur")}).status_code == 400
    assert client.post(url, json={"outcome": "fraude"}, headers={"X-Role": "Pirate"}).status_code == 400
