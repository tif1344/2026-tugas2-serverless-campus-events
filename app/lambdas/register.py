"""Lambda `ce-<kelompok>-register`: sign up for an event and list my registrations."""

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
    uid = user_id(event)
    if not uid:
        return error(401, "unauthorized", "login diperlukan")
    event_id = (event.get("pathParameters") or {}).get("id", "")

    meta = table().get_item(Key=keys.event_key(event_id)).get("Item")
    if not meta:
        return error(404, "event_not_found", "kegiatan tidak ditemukan")

    registered_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    reg_item = {
        **keys.registration_item_keys(event_id, uid),
        "event_id": event_id,
        "user_id": uid,
        "title": meta["title"],
        "date": meta["date"],
        "registered_at": registered_at,
    }
    name = os.environ["TABLE_NAME"]
    try:
        # One atomic transaction: take a seat (only if quota allows) AND record the
        # registration (only if this user is not registered yet). Both or neither.
        table().meta.client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": name,
                        "Key": keys.event_key(event_id),
                        "UpdateExpression": "SET #reg = #reg + :one",
                        "ConditionExpression": "attribute_exists(PK) AND #reg < #quota",
                        "ExpressionAttributeNames": {"#reg": "registered", "#quota": "quota"},
                        "ExpressionAttributeValues": {":one": 1},
                    }
                },
                {
                    "Put": {
                        "TableName": name,
                        "Item": reg_item,
                        "ConditionExpression": "attribute_not_exists(PK)",
                    }
                },
            ]
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "TransactionCanceledException":
            raise
        reasons = exc.response.get("CancellationReasons", [])
        codes = [r.get("Code") for r in reasons]
        if len(codes) > 1 and codes[1] == "ConditionalCheckFailed":
            log("INFO", "registration_rejected_duplicate", event_id=event_id, user_id=uid)
            return error(409, "already_registered", "Anda sudah terdaftar di kegiatan ini")
        if codes and codes[0] == "ConditionalCheckFailed":
            log("INFO", "registration_rejected_quota", event_id=event_id, user_id=uid)
            return error(409, "quota_full", "kuota kegiatan sudah penuh")
        raise

    log("INFO", "registration_created", event_id=event_id, user_id=uid)
    send_registration_message(reg_item)
    return response(201, {"event_id": event_id, "registered_at": registered_at})


def send_registration_message(reg_item):
    """Level 3: tell the notifier a registration happened. Never fails the registration."""
    queue_url = os.environ.get("QUEUE_URL")
    if not queue_url:
        return
    body = {k: reg_item[k] for k in ("event_id", "user_id", "title", "date", "registered_at")}
    try:
        sqs().send_message(QueueUrl=queue_url, MessageBody=json.dumps(body))
    except Exception as exc:  # the seat is already booked; do not undo it for an e-mail
        log("ERROR", "queue_send_failed", event_id=reg_item["event_id"], error=type(exc).__name__)


def my_registrations(event):
    uid = user_id(event)
    if not uid:
        return error(401, "unauthorized", "login diperlukan")
    items = table().query(**keys.user_registrations_query(uid)).get("Items", [])
    mine = [
        {k: i[k] for k in ("event_id", "title", "date", "registered_at") if k in i} for i in items
    ]
    return response(200, {"registrations": mine})
