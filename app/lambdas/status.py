"""Lambda `ce-<kelompok>-status`: tells graders which level this API has reached."""

import os

from .common import init_request, response


def detect_level():
    level = 1
    if os.environ.get("USER_POOL_ID"):
        level = 2
    if level == 2 and os.environ.get("QUEUE_URL"):
        level = 3
    return level


def handler(event, context):
    init_request(event, context)
    return response(
        200,
        {
            "service": "campusevent",
            "group": os.environ.get("GROUP_NAME", "unknown"),
            "region": os.environ.get("AWS_REGION", "unknown"),
            "api_level": detect_level(),
            "features": {
                "auth": bool(os.environ.get("USER_POOL_ID")),
                "queue": bool(os.environ.get("QUEUE_URL")),
            },
        },
    )
