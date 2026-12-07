"""Lambda `ce-<kelompok>-register`: sign up for an event and list my registrations.

Routes:
  POST /events/{id}/register   logged-in users only
  GET  /me/registrations       logged-in users only
"""

import json
import os
from datetime import datetime, timezone

from botocore.exceptions import ClientError

from . import keys
from .common import error, init_request, log, response, sqs, table, user_id


def handler(event, context):
    init_request(event, context)
    route = event.get("routeKey")
    if route == "POST /events/{id}/register":
        return register(event)
    if route == "GET /me/registrations":
        return my_registrations(event)
    return error(404, "not_found", f"no handler for {route}")


def register(event):
    """Take one seat, exactly once per user, never beyond the quota.

    TODO (Level 2). Steps:
      1. uid = user_id(event); none -> error(401, "unauthorized", ...).
      2. Read the event (GetItem, keys.event_key). Missing -> error(404, "event_not_found", ...).
      3. Build the registration item: keys.registration_item_keys(...) plus event_id, user_id,
         title, date (copied from the event so "my registrations" needs no second read),
         registered_at.
      4. ONE call: table().meta.client.transact_write_items(TransactItems=[...]) with
         a) Update on the event: SET registered = registered + 1
            ConditionExpression: the item exists AND registered < quota
         b) Put of the registration with ConditionExpression attribute_not_exists(PK)
         Use ExpressionAttributeNames for "registered" and "quota".
         Do NOT read the count and compare it in Python: two requests would both pass.
      5. On ClientError with code TransactionCanceledException, e.response["CancellationReasons"]
         lists one entry per TransactItem, in order. Index 1 failing -> 409 "already_registered";
         index 0 failing -> 409 "quota_full". Log "registration_rejected_duplicate" /
         "registration_rejected_quota" (a CloudWatch metric filter will count them in Level 5).
         Any other error: re-raise.
      6. Success: log "registration_created", call send_registration_message(item) (Level 3),
         return response(201, {"event_id": ..., "registered_at": ...}).
    """
    raise NotImplementedError("TODO (Level 2): implement register()")


def send_registration_message(reg_item):
    """Level 3: tell the notifier that a registration happened.

    TODO (Level 3):
      * If os.environ has no QUEUE_URL, do nothing (Levels 1-2 run without a queue).
      * Otherwise sqs().send_message(QueueUrl=..., MessageBody=json.dumps({...})) with
        event_id, user_id, title, date, registered_at.
      * A failure to send must NOT fail the registration: the seat is already booked. Catch
        the exception, log an ERROR "queue_send_failed" (no secrets), and return normally.
    """
    return None  # replace with your implementation; until then no message is sent


def my_registrations(event):
    """TODO (Level 2): Query keys.user_registrations_query(uid); no user -> 401;
    return response(200, {"registrations": [{event_id, title, date, registered_at}, ...]})."""
    raise NotImplementedError("TODO (Level 2): implement my_registrations()")
