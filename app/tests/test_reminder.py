import json

from lambdas import reminder, register
from tests.helpers import api_event


def test_reminder_counts_registrants_and_sends_one_email(make_event, topic):
    ev = make_event(title="Open House", quota=10)
    for user in ("u1", "u2", "u3"):
        register.handler(api_event("POST /events/{id}/register", {"id": ev["event_id"]}, sub=user), None)
    out = reminder.handler({"event_id": ev["event_id"]}, None)
    assert out == {"event_id": ev["event_id"], "registrants": 3, "sent": True}
    emails = topic()
    assert len(emails) == 1
    assert "Open House" in json.loads(emails[0]["Body"])["Message"]


def test_reminder_for_unknown_event_sends_nothing(table, topic):
    assert reminder.handler({"event_id": "e-nope"}, None)["sent"] is False
    assert topic() == []
