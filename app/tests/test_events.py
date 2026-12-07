import pytest

from lambdas import events
from tests.helpers import api_event, body_of


def test_create_then_get(make_event):
    created = make_event(title="Seminar Cloud", quota=200)
    assert created["event_id"].startswith("e-")
    assert created["registered"] == 0

    res = events.handler(api_event("GET /events/{id}", {"id": created["event_id"]}), None)
    assert res["statusCode"] == 200
    assert body_of(res)["title"] == "Seminar Cloud"


def test_get_unknown_event_is_404(table):
    res = events.handler(api_event("GET /events/{id}", {"id": "e-nope"}), None)
    assert res["statusCode"] == 404


def test_list_returns_upcoming_events_soonest_first(make_event):
    make_event(title="Akhir", date="2099-12-31")
    make_event(title="Awal", date="2099-01-05")
    make_event(title="Sudah lewat", date="2000-01-01")
    res = events.handler(api_event("GET /events"), None)
    titles = [e["title"] for e in body_of(res)["events"]]
    assert titles == ["Awal", "Akhir"]


def test_list_never_uses_scan(make_event, ops):
    make_event()
    events.handler(api_event("GET /events"), None)
    assert "Scan" not in ops, "GET /events must Query an index, not Scan the table"
    assert "Query" in ops


def test_public_fields_only(make_event):
    make_event()
    item = body_of(events.handler(api_event("GET /events"), None))["events"][0]
    assert set(item) <= {"event_id", "title", "date", "location", "quota", "registered"}


@pytest.mark.parametrize(
    "body",
    [
        None,
        "bukan json",
        {"date": "2099-01-01", "quota": 10},
        {"title": "", "date": "2099-01-01", "quota": 10},
        {"title": "X", "date": "01-01-2099", "quota": 10},
        {"title": "X", "date": "2099-13-45", "quota": 10},
        {"title": "X", "date": "2099-01-01", "quota": 0},
        {"title": "X", "date": "2099-01-01", "quota": "10"},
        {"title": "X", "date": "2099-01-01", "quota": True},
    ],
)
def test_create_validates_input(table, body):
    res = events.handler(api_event("POST /events", body=body), None)
    assert res["statusCode"] == 400
    assert body_of(res)["error"] == "invalid_request"


def test_unknown_route_is_404(table):
    assert events.handler(api_event("DELETE /events"), None)["statusCode"] == 404


class TestAuthRequired:
    """Level 2: with REQUIRE_AUTH=true only the `panitia` group may create events."""

    @pytest.fixture(autouse=True)
    def _auth(self, monkeypatch, table):
        monkeypatch.setenv("REQUIRE_AUTH", "true")

    body = {"title": "Lomba", "date": "2099-02-02", "quota": 5}

    def test_anonymous_is_401(self):
        assert events.handler(api_event("POST /events", body=self.body), None)["statusCode"] == 401

    def test_participant_is_403(self):
        ev = api_event("POST /events", body=self.body, sub="u1", groups=["peserta"])
        assert events.handler(ev, None)["statusCode"] == 403

    def test_organiser_is_201(self):
        ev = api_event("POST /events", body=self.body, sub="u2", groups=["panitia", "peserta"])
        res = events.handler(ev, None)
        assert res["statusCode"] == 201

    def test_listing_stays_public(self):
        assert events.handler(api_event("GET /events"), None)["statusCode"] == 200
