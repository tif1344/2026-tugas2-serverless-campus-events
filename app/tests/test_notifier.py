import json

from lambdas import notifier
from tests.helpers import sqs_event

MSG = {
    "event_id": "e-101",
    "user_id": "u1",
    "title": "Workshop Lambda",
    "date": "2099-01-01",
    "registered_at": "2099-01-01T00:00:00+00:00",
}


def test_sends_one_confirmation(table, topic):
    out = notifier.handler(sqs_event(MSG), None)
    assert out == {"batchItemFailures": []}
    emails = topic()
    assert len(emails) == 1
    assert "Workshop Lambda" in json.loads(emails[0]["Body"])["Message"]


def test_same_message_twice_sends_one_email(table, topic):
    """SQS is at-least-once: a duplicate delivery must not mean a duplicate e-mail."""
    notifier.handler(sqs_event(MSG), None)
    notifier.handler(sqs_event(MSG), None)
    assert len(topic()) == 1


def test_duplicate_inside_one_batch_sends_one_email(table, topic):
    out = notifier.handler(sqs_event(MSG, MSG), None)
    assert out["batchItemFailures"] == []
    assert len(topic()) == 1


def test_different_users_each_get_an_email(table, topic):
    notifier.handler(sqs_event(MSG, {**MSG, "user_id": "u2"}), None)
    assert len(topic()) == 2


def test_only_the_failed_message_is_reported(table, topic):
    out = notifier.handler(sqs_event(MSG, "{ini bukan json", {**MSG, "user_id": "u2"}), None)
    assert out["batchItemFailures"] == [{"itemIdentifier": "m2"}]
    assert len(topic()) == 2


def test_simulated_failure_reports_every_message(table, topic, monkeypatch):
    monkeypatch.setenv("SIMULATE_FAILURE", "true")
    out = notifier.handler(sqs_event(MSG, {**MSG, "user_id": "u2"}), None)
    assert {f["itemIdentifier"] for f in out["batchItemFailures"]} == {"m1", "m2"}
    assert topic() == []


def test_failed_publish_can_be_retried_and_then_sends(table, topic, monkeypatch):
    good_arn = __import__("os").environ["TOPIC_ARN"]
    monkeypatch.setenv("TOPIC_ARN", good_arn + "-missing")
    out = notifier.handler(sqs_event(MSG), None)
    assert out["batchItemFailures"] == [{"itemIdentifier": "m1"}]
    assert topic() == []

    monkeypatch.setenv("TOPIC_ARN", good_arn)  # the retry: topic is back
    assert notifier.handler(sqs_event(MSG), None)["batchItemFailures"] == []
    assert len(topic()) == 1, "a failed attempt must not block the retry (marker rolled back)"
