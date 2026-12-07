"""Small builders for API Gateway HTTP API (payload v2.0) and SQS events."""

import json


def api_event(route, path_params=None, body=None, sub=None, groups=None):
    """Build the event an HTTP API passes to Lambda. Pass `sub` to simulate a logged-in user."""
    event = {
        "version": "2.0",
        "routeKey": route,
        "pathParameters": path_params or {},
        "requestContext": {"requestId": "test-request-id"},
    }
    if body is not None:
        event["body"] = body if isinstance(body, str) else json.dumps(body)
    if sub:
        claims = {"sub": sub}
        if groups is not None:
            # An HTTP API delivers array claims as a string like "[panitia peserta]".
            claims["cognito:groups"] = "[" + " ".join(groups) + "]"
        event["requestContext"]["authorizer"] = {"jwt": {"claims": claims}}
    return event


def sqs_event(*bodies):
    """Build an SQS -> Lambda event; message ids are m1, m2, ..."""
    return {
        "Records": [
            {"messageId": f"m{i}", "body": b if isinstance(b, str) else json.dumps(b)}
            for i, b in enumerate(bodies, start=1)
        ]
    }


def body_of(response):
    return json.loads(response["body"])
