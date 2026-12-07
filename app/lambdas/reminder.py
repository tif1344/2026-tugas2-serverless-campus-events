"""Lambda `ce-<kelompok>-reminder`: called by EventBridge Scheduler the day before an event.

The schedule's payload (its "input") is {"event_id": "e-101"}; it arrives as the Lambda event.
"""

import os

from . import keys
from .common import init_request, log, sns, table


def handler(event, context):
    """TODO (Level 3):
      1. event_id = event.get("event_id"); GetItem the event. Missing -> log a WARN
         "reminder_event_not_found" and return {"event_id": ..., "registrants": 0, "sent": False}.
      2. Count the registrants with table().query(**keys.event_registrations_query(event_id)).
         A Query returns at most 1 MB per page: follow LastEvaluatedKey until it is absent.
      3. sns().publish(TopicArn=os.environ["TOPIC_ARN"], Subject=..., Message=...) ONE message
         saying the event is tomorrow and how many people registered.
      4. Log "reminder_sent"; return {"event_id": ..., "registrants": n, "sent": True}.
    """
    init_request(event, context)
    raise NotImplementedError("TODO (Level 3): implement the reminder handler")
