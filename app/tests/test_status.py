from lambdas import status
from tests.helpers import api_event, body_of


def test_status_reports_level_from_configuration(monkeypatch):
    def level():
        return body_of(status.handler(api_event("GET /status"), None))["api_level"]

    assert level() == 1
    monkeypatch.setenv("USER_POOL_ID", "ap-southeast-3_abc")
    assert level() == 2
    monkeypatch.setenv("QUEUE_URL", "https://sqs.example/q")
    assert level() == 3


def test_status_names_the_group():
    assert body_of(status.handler(api_event("GET /status"), None))["group"] == "kelompok-test"
