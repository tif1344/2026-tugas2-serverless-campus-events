"""Lambda `ce-<kelompok>-events`: list, read, and create events."""

import os
import re
import uuid
from datetime import date as _date, datetime, timezone

from . import keys
from .common import (
    error, groups, init_request, log, parse_body, response, table, today_wib, user_id,
)

PUBLIC_FIELDS = ("event_id", "title", "date", "location", "quota", "registered")


def handler(event, context):
    init_request(event, context)
    route = event.get("routeKey")
    if route == "GET /events":
        return list_events()
    if route == "GET /events/{id}":
        return get_event(event)
    if route == "POST /events":
        return create_event(event)
    return error(404, "not_found", f"no handler for {route}")


def public(item):
    return {k: item[k] for k in PUBLIC_FIELDS if k in item}


def list_events():
    result = table().query(**keys.upcoming_events_query(today_wib()), Limit=50)
    items = [public(i) for i in result.get("Items", [])]
    log("INFO", "events_listed", count=len(items))
    return response(200, {"events": items})


def get_event(event):
    event_id = (event.get("pathParameters") or {}).get("id", "")
    item = table().get_item(Key=keys.event_key(event_id)).get("Item")
    if not item:
        log("INFO", "event_not_found", event_id=event_id)
        return error(404, "event_not_found", "kegiatan tidak ditemukan")
    return response(200, public(item))


def validate(body):
    """Return (clean_dict, None) or (None, message)."""
    if body is None:
        return None, "body harus berupa JSON object"
    title = body.get("title")
    if not isinstance(title, str) or not (1 <= len(title.strip()) <= 120):
        return None, "title wajib diisi (1-120 karakter)"
    date = body.get("date")
    if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        return None, "date wajib berformat YYYY-MM-DD"
    try:
        _date.fromisoformat(date)
    except ValueError:
        return None, "date bukan tanggal yang valid"
    quota = body.get("quota")
    if isinstance(quota, bool) or not isinstance(quota, int) or not (1 <= quota <= 10000):
        return None, "quota wajib bilangan bulat 1-10000"
    location = body.get("location", "")
    if not isinstance(location, str) or len(location) > 120:
        return None, "location maksimal 120 karakter"
    return {"title": title.strip(), "date": date, "quota": quota, "location": location.strip()}, None


def create_event(event):
    if os.environ.get("REQUIRE_AUTH", "false").lower() == "true":
        uid = user_id(event)
        if not uid:
            return error(401, "unauthorized", "login diperlukan")
        if "panitia" not in groups(event):
            log("WARN", "create_event_forbidden", user_id=uid)
            return error(403, "forbidden", "hanya panitia yang boleh membuat kegiatan")
    else:
        uid = user_id(event) or "anonymous"

    clean, problem = validate(parse_body(event))
    if problem:
        return error(400, "invalid_request", problem)

    event_id = "e-" + uuid.uuid4().hex[:8]
    item = {
        **keys.event_item_keys(event_id, clean["date"]),
        "event_id": event_id,
        **clean,
        "registered": 0,
        "created_by": uid,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
    log("INFO", "event_created", event_id=event_id, quota=clean["quota"])
    return response(201, public(item))
