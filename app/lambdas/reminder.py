"""Lambda `ce-<kelompok>-reminder`: called by EventBridge Scheduler the day before an event.

Scheduler payload: {"event_id": "e-101"}
"""

import os

from . import keys
from .common import init_request, log, sns, table


def handler(event, context):
    init_request(event, context)
    event_id = event.get("event_id")
    meta = table().get_item(Key=keys.event_key(event_id)).get("Item") if event_id else None
    if not meta:
        log("WARN", "reminder_event_not_found", event_id=event_id)
        return {"event_id": event_id, "registrants": 0, "sent": False}

    query = keys.event_registrations_query(event_id)
    count, start_key = 0, None
    while True:
        page = table().query(**query, **({"ExclusiveStartKey": start_key} if start_key else {}))
        count += len(page.get("Items", []))
        start_key = page.get("LastEvaluatedKey")
        if not start_key:
            break

    sns().publish(
        TopicArn=os.environ["TOPIC_ARN"],
        Subject=f"Pengingat besok: {meta['title']}"[:100],
        Message=f"Pengingat: \"{meta['title']}\" berlangsung besok ({meta['date']}). Peserta terdaftar: {count}.",
    )
    log("INFO", "reminder_sent", event_id=event_id, registrants=count)
    return {"event_id": event_id, "registrants": count, "sent": True}
