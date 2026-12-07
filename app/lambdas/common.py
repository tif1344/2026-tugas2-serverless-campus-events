"""Shared helpers for every CampusEvent Lambda function. Provided complete; you do not need to change it, but you must understand it.

What is here:
  * structured JSON logging that never writes tokens or passwords,
  * API Gateway (HTTP API, payload v2.0) request/response helpers,
  * reading the caller's identity from the JWT claims that the authorizer validated,
  * thin boto3 accessors (created per call, so tests can mock AWS).
"""

import decimal
import json
import os
import re
from datetime import datetime, timedelta, timezone

import boto3

WIB = timezone(timedelta(hours=7))  # Asia/Jakarta, no DST

# ---------------------------------------------------------------- logging

_SENSITIVE = re.compile(r"token|authorization|password|secret|cookie", re.IGNORECASE)
_request_id = "-"


def init_request(event, context):
    """Call first in every handler. Remembers the request id so every log line carries it."""
    global _request_id
    ctx = (event or {}).get("requestContext") or {}
    _request_id = (
        ctx.get("requestId")
        or getattr(context, "aws_request_id", None)
        or "-"
    )


def log(level, message, **fields):
    """Write one JSON log line to stdout (Lambda ships stdout to CloudWatch Logs).

    Fields whose name looks sensitive (token, authorization, password, ...) are dropped.
    Never pass full e-mail addresses or JWTs as field values: the rubric deducts points.
    """
    line = {"level": level, "message": message, "request_id": _request_id}
    for key, value in fields.items():
        if not _SENSITIVE.search(key):
            line[key] = value
    print(json.dumps(line, default=_json_default))


# ---------------------------------------------------------------- HTTP helpers


def _json_default(value):
    if isinstance(value, decimal.Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"not JSON serialisable: {type(value).__name__}")


def response(status, body):
    """Build a payload-v2.0 response. CORS headers come from API Gateway, not from here."""
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body, default=_json_default),
    }


def error(status, code, message):
    return response(status, {"error": code, "message": message})


def parse_body(event):
    """Return the JSON body as a dict, or None if it is missing or not a JSON object."""
    raw = event.get("body")
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


# ---------------------------------------------------------------- identity


def claims(event):
    """JWT claims validated by the API Gateway authorizer ({} when the route is public)."""
    return (
        (event.get("requestContext") or {})
        .get("authorizer", {})
        .get("jwt", {})
        .get("claims", {})
    ) or {}


def user_id(event):
    """The caller's stable id (`sub` claim), or None when not authenticated."""
    return claims(event).get("sub")


def groups(event):
    """Cognito groups of the caller as a list of strings.

    Gotcha: with an HTTP API JWT authorizer, an array claim arrives as a *string* such as
    "[panitia peserta]", not as a list. Handle both shapes.
    """
    raw = claims(event).get("cognito:groups", [])
    if isinstance(raw, list):
        return [str(g) for g in raw]
    return [g for g in re.split(r"[\s,\[\]]+", str(raw)) if g]


# ---------------------------------------------------------------- AWS clients


def table():
    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def sqs():
    return boto3.client("sqs")


def sns():
    return boto3.client("sns")


def today_wib():
    """Today's date in Jakarta as 'YYYY-MM-DD'."""
    return datetime.now(WIB).date().isoformat()
