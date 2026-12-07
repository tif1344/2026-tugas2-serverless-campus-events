"""Lambda `ce-<kelompok>-notifier`: SQS -> SNS confirmation e-mail.

Triggered by the SQS queue with a batch of records. SQS delivers AT LEAST ONCE, so the same
message can arrive twice; the participant must still get exactly one e-mail.
"""

import json
import os

from botocore.exceptions import ClientError

from . import keys
from .common import init_request, log, sns, table


def handler(event, context):
    """Process every record; report only the failed ones so only they return to the queue."""
    init_request(event, context)
    failures = []
    for record in event.get("Records", []):
        try:
            process(json.loads(record["body"]))
        except Exception as exc:
            log("ERROR", "notification_failed", message_id=record.get("messageId"), error=type(exc).__name__)
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}  # needs "Report batch item failures" on the trigger


def process(msg):
    """TODO (Level 3). `msg` has event_id, user_id, title, date, registered_at.

      0. Drill hook (keep it): if os.environ.get("SIMULATE_FAILURE") == "true": raise RuntimeError.
      1. Idempotency: put keys.notification_marker_key(event_id, user_id) with
         ConditionExpression "attribute_not_exists(PK)". If that fails with
         ConditionalCheckFailedException, the e-mail was already handled: log
         "notification_duplicate_skipped" and return.
      2. sns().publish(TopicArn=os.environ["TOPIC_ARN"], Subject=..., Message=...)
         (Subject: max 100 characters, a single line).
      3. If publish fails, delete the marker (so the retry can try again) and re-raise.
      4. Log "notification_sent".
    """
    raise NotImplementedError("TODO (Level 3): implement process()")
