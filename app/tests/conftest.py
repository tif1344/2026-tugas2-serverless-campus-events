import boto3
import pytest
from moto import mock_aws

from tests.helpers import api_event, body_of

OPTIONAL_ENV = ("QUEUE_URL", "TOPIC_ARN", "USER_POOL_ID", "REQUIRE_AUTH", "SIMULATE_FAILURE")


@pytest.fixture(autouse=True)
def aws_env(monkeypatch):
    """Fake credentials and a clean environment so tests never touch a real AWS account."""
    for key, value in {
        "AWS_ACCESS_KEY_ID": "testing",
        "AWS_SECRET_ACCESS_KEY": "testing",
        "AWS_DEFAULT_REGION": "ap-southeast-3",
        "AWS_REGION": "ap-southeast-3",
        "TABLE_NAME": "ce-test-table",
        "GROUP_NAME": "kelompok-test",
    }.items():
        monkeypatch.setenv(key, value)
    for key in OPTIONAL_ENV:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def aws():
    """Everything below runs against moto's in-memory AWS."""
    with mock_aws():
        boto3.setup_default_session()
        yield


@pytest.fixture
def ops(aws):
    """List of DynamoDB operation names called so far (to prove `Scan` is never used)."""
    calls = []
    boto3.DEFAULT_SESSION.events.register(
        "before-call.dynamodb.*", lambda model, **kw: calls.append(model.name)
    )
    return calls


@pytest.fixture
def table(aws):
    """The table contract from the assignment: PK/SK plus GSI1 (GSI1PK/GSI1SK)."""
    ddb = boto3.resource("dynamodb")
    return ddb.create_table(
        TableName="ce-test-table",
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": n, "AttributeType": "S"} for n in ("PK", "SK", "GSI1PK", "GSI1SK")
        ],
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
    )


@pytest.fixture
def queue(aws, monkeypatch):
    url = boto3.client("sqs").create_queue(QueueName="ce-test-registrations")["QueueUrl"]
    monkeypatch.setenv("QUEUE_URL", url)
    return url


@pytest.fixture
def topic(aws, monkeypatch):
    """An SNS topic whose messages land in an SQS queue, so tests can read what was 'e-mailed'."""
    sns, sqs = boto3.client("sns"), boto3.client("sqs")
    arn = sns.create_topic(Name="ce-test-notifications")["TopicArn"]
    inbox = sqs.create_queue(QueueName="ce-test-inbox")["QueueUrl"]
    inbox_arn = sqs.get_queue_attributes(QueueUrl=inbox, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    sns.subscribe(TopicArn=arn, Protocol="sqs", Endpoint=inbox_arn)
    monkeypatch.setenv("TOPIC_ARN", arn)

    def emails():
        out = []
        while True:
            got = sqs.receive_message(QueueUrl=inbox, MaxNumberOfMessages=10).get("Messages", [])
            if not got:
                return out
            out.extend(got)
            for m in got:
                sqs.delete_message(QueueUrl=inbox, ReceiptHandle=m["ReceiptHandle"])

    return emails


@pytest.fixture
def make_event(table):
    """Create an event through the real handler and return its public dict."""
    from lambdas import events

    def _make(title="Workshop Lambda", date="2099-01-01", quota=30, location="Aula"):
        res = events.handler(
            api_event("POST /events", body={"title": title, "date": date, "quota": quota, "location": location}),
            None,
        )
        assert res["statusCode"] == 201, res
        return body_of(res)

    return _make


def pytest_collection_modifyitems(items):
    """Tag every test with the level whose code it exercises, so you can run one level at a time."""
    import pytest

    for item in items:
        needs = set(item.fixturenames)
        node = item.nodeid
        if needs & {"queue", "topic"} or "test_notifier" in node or "test_reminder" in node:
            level = "level3"
        elif "test_register" in node or "TestAuthRequired" in node:
            level = "level2"
        else:
            level = "level1"
        item.add_marker(getattr(pytest.mark, level))
