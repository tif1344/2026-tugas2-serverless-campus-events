"""Lambda `ce-<kelompok>-notifier`: SQS -> SNS confirmation e-mail, idempotent."""

import json
import os

from botocore.exceptions import ClientError

from . import keys
from .common import init_request, log, sns, table


def handler(event, context):
    init_request(event, context)
    failures = []
    for record in event.get("Records", []):
        try:
            process(json.loads(record["body"]))
        except Exception as exc:
            log("ERROR", "notification_failed", message_id=record.get("messageId"), error=type(exc).__name__)
            failures.append({"itemIdentifier": record["messageId"]})
    # Only the failed messages go back to the queue (ReportBatchItemFailures).
    return {"batchItemFailures": failures}


def process(msg):
    # Drill hook: set SIMULATE_FAILURE=true on the function to push messages to the DLQ.
    if os.environ.get("SIMULATE_FAILURE", "false").lower() == "true":
        raise RuntimeError("simulated failure")

    marker = keys.notification_marker_key(msg["event_id"], msg["user_id"])
    try:
        table().put_item(Item=marker, ConditionExpression="attribute_not_exists(PK)")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            log("INFO", "notification_duplicate_skipped", event_id=msg["event_id"], user_id=msg["user_id"])
            return
        raise

    try:
        sns().publish(
            TopicArn=os.environ["TOPIC_ARN"],
            Subject=f"Pendaftaran dikonfirmasi: {msg['title']}"[:100],
            Message=(
                f"Pendaftaran Anda untuk \"{msg['title']}\" ({msg['date']}) sudah dikonfirmasi.\n"
                f"Waktu pendaftaran: {msg['registered_at']}"
            ),
        )
    except Exception:
        # Not sent: remove the marker so the retry may try again, then let SQS retry.
        table().delete_item(Key=marker)
        raise
    log("INFO", "notification_sent", event_id=msg["event_id"], user_id=msg["user_id"])
