import json
from concurrent.futures import ThreadPoolExecutor

import boto3

from lambdas import events, register
from tests.helpers import api_event, body_of


def sign_up(event_id, user):
    return register.handler(api_event("POST /events/{id}/register", {"id": event_id}, sub=user), None)


def seats_taken(event_id):
    res = events.handler(api_event("GET /events/{id}", {"id": event_id}), None)
    return body_of(res)["registered"]


def test_register_takes_a_seat(make_event):
    ev = make_event(quota=5)
    res = sign_up(ev["event_id"], "u1")
    assert res["statusCode"] == 201
    assert seats_taken(ev["event_id"]) == 1


def test_register_requires_login(make_event):
    ev = make_event()
    res = register.handler(api_event("POST /events/{id}/register", {"id": ev["event_id"]}), None)
    assert res["statusCode"] == 401


def test_register_unknown_event_is_404(table):
    assert sign_up("e-nope", "u1")["statusCode"] == 404


def test_same_user_cannot_register_twice(make_event):
    ev = make_event(quota=5)
    assert sign_up(ev["event_id"], "u1")["statusCode"] == 201
    second = sign_up(ev["event_id"], "u1")
    assert second["statusCode"] == 409
    assert body_of(second)["error"] == "already_registered"
    assert seats_taken(ev["event_id"]) == 1, "a duplicate must not consume a seat"


def test_full_event_rejects_with_quota_full(make_event):
    ev = make_event(quota=2)
    assert sign_up(ev["event_id"], "u1")["statusCode"] == 201
    assert sign_up(ev["event_id"], "u2")["statusCode"] == 201
    third = sign_up(ev["event_id"], "u3")
    assert third["statusCode"] == 409
    assert body_of(third)["error"] == "quota_full"
    assert seats_taken(ev["event_id"]) == 2


def test_quota_full_is_logged_for_a_metric_filter(make_event, capsys):
    ev = make_event(quota=1)
    sign_up(ev["event_id"], "u1")
    capsys.readouterr()
    sign_up(ev["event_id"], "u2")
    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines() if l.startswith("{")]
    assert any(l["message"] == "registration_rejected_quota" and l["request_id"] for l in lines)


def test_many_users_at_once_never_oversell(make_event):
    """The core lesson: 30 people, 10 seats -> exactly 10 succeed, however they interleave."""
    ev = make_event(quota=10)
    with ThreadPoolExecutor(max_workers=15) as pool:
        results = list(pool.map(lambda n: sign_up(ev["event_id"], f"user-{n}"), range(30)))
    codes = [r["statusCode"] for r in results]
    assert codes.count(201) == 10
    assert codes.count(409) == 20
    assert seats_taken(ev["event_id"]) == 10


def test_my_registrations_lists_only_my_events(make_event):
    a, b = make_event(title="A", date="2099-03-01"), make_event(title="B", date="2099-03-02")
    sign_up(a["event_id"], "u1")
    sign_up(b["event_id"], "u1")
    sign_up(a["event_id"], "u2")
    res = register.handler(api_event("GET /me/registrations", sub="u1"), None)
    titles = sorted(r["title"] for r in body_of(res)["registrations"])
    assert titles == ["A", "B"]
    assert register.handler(api_event("GET /me/registrations"), None)["statusCode"] == 401


def test_my_registrations_never_scans(make_event, ops):
    ev = make_event()
    sign_up(ev["event_id"], "u1")
    register.handler(api_event("GET /me/registrations", sub="u1"), None)
    assert "Scan" not in ops


# ---------------------------------------------------------------- Level 3: queue


def test_registration_sends_one_queue_message(make_event, queue):
    ev = make_event(title="Workshop")
    assert sign_up(ev["event_id"], "u1")["statusCode"] == 201
    msgs = boto3.client("sqs").receive_message(QueueUrl=queue, MaxNumberOfMessages=10).get("Messages", [])
    assert len(msgs) == 1
    body = json.loads(msgs[0]["Body"])
    assert body["event_id"] == ev["event_id"] and body["user_id"] == "u1" and body["title"] == "Workshop"


def test_rejected_registration_sends_no_message(make_event, queue):
    ev = make_event(quota=1)
    sign_up(ev["event_id"], "u1")
    sign_up(ev["event_id"], "u2")  # quota full
    sign_up(ev["event_id"], "u1")  # duplicate
    msgs = boto3.client("sqs").receive_message(QueueUrl=queue, MaxNumberOfMessages=10).get("Messages", [])
    assert len(msgs) == 1


def test_queue_failure_does_not_fail_the_registration(make_event, monkeypatch, capsys):
    ev = make_event()
    monkeypatch.setenv("QUEUE_URL", "https://sqs.ap-southeast-3.amazonaws.com/123456789012/does-not-exist")
    res = sign_up(ev["event_id"], "u1")
    assert res["statusCode"] == 201, "the seat is booked; an unreachable queue must not undo it"
    assert seats_taken(ev["event_id"]) == 1
    assert "queue_send_failed" in capsys.readouterr().out
