"""Lambda `ce-<kelompok>-events`: list, read, and create events.

Routes (HTTP API payload v2.0, `event["routeKey"]`):
  GET  /events        public: upcoming events, soonest first
  GET  /events/{id}   public: one event
  POST /events        Level 1: anyone. Level 2: only the Cognito group `panitia`.
"""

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
    """Only these fields may leave the API. Never return the raw DynamoDB item."""
    return {k: item[k] for k in PUBLIC_FIELDS if k in item}


def validate(body):
    """Return (clean_dict, None) or (None, message). Provided: input validation is not the lesson here."""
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


def list_events():
    # TODO (Level 1): Query the index from keys.upcoming_events_query(today_wib()) (Limit 50),
    # map each item through public(), log an INFO line, return response(200, {"events": [...]}).
    raise NotImplementedError("TODO (Level 1): implement list_events()")


def get_event(event):
    # TODO (Level 1): read path parameter "id", GetItem with keys.event_key(...).
    # Not found -> error(404, "event_not_found", ...). Found -> response(200, public(item)).
    raise NotImplementedError("TODO (Level 1): implement get_event()")


def create_event(event):
    # TODO (Level 1): validate(parse_body(event)); on a problem return error(400, "invalid_request", problem).
    #   Build the item: keys.event_item_keys(...) + event_id ("e-" + 8 hex chars) + the clean fields
    #   + "registered": 0 + created_by + created_at. Put it with ConditionExpression
    #   "attribute_not_exists(PK)", log an INFO line, return response(201, public(item)).
    #
    # TODO (Level 2): when os.environ["REQUIRE_AUTH"] == "true", check BEFORE anything else:
    #   no user_id(event)  -> error(401, "unauthorized", ...)
    #   "panitia" not in groups(event) -> error(403, "forbidden", ...) and log a WARN.
    #   (The API Gateway authorizer already rejects bad tokens; this is the second lock.)
    raise NotImplementedError("TODO (Level 1/2): implement create_event()")
