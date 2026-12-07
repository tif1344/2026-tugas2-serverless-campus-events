"""The single place that knows how items are laid out in the DynamoDB table.

Table contract (fixed by the assignment, created in Level 1):
  * primary key: PK (string), SK (string)
  * global secondary index named GSI1: GSI1PK (string), GSI1SK (string)

Everything else (what goes into those four attributes) is the provided key design. Read it,
then fill in deploy/dynamodb/access-patterns.template.md from it and explain why it works.
Handlers never build keys themselves; they call the functions below.
"""

EVENTS_PARTITION = "EVENTS"


def event_key(event_id):
    """Primary key of an event's META item (for GetItem / UpdateItem)."""
    return {"PK": f"EVENT#{event_id}", "SK": "META"}


def event_item_keys(event_id, date):
    """All four key attributes of an event META item. `date` is 'YYYY-MM-DD'."""
    return {**event_key(event_id), "GSI1PK": EVENTS_PARTITION, "GSI1SK": f"{date}#{event_id}"}


def registration_key(event_id, user_id):
    """Primary key of one participant's registration in one event."""
    return {"PK": f"EVENT#{event_id}", "SK": f"REG#{user_id}"}


def registration_item_keys(event_id, user_id):
    """All four key attributes of a registration item (GSI1 = 'my registrations')."""
    return {
        **registration_key(event_id, user_id),
        "GSI1PK": f"USER#{user_id}",
        "GSI1SK": f"EVENT#{event_id}",
    }


def notification_marker_key(event_id, user_id):
    """Primary key of the 'confirmation already sent' marker (idempotency, Level 3)."""
    return {"PK": f"EVENT#{event_id}", "SK": f"NOTIF#{user_id}"}


def upcoming_events_query(today):
    """kwargs for table.query(): events whose date is today or later, soonest first."""
    from boto3.dynamodb.conditions import Key

    return {
        "IndexName": "GSI1",
        "KeyConditionExpression": Key("GSI1PK").eq(EVENTS_PARTITION) & Key("GSI1SK").gte(today),
    }


def user_registrations_query(user_id):
    """kwargs for table.query(): every registration of one participant."""
    from boto3.dynamodb.conditions import Key

    return {
        "IndexName": "GSI1",
        "KeyConditionExpression": Key("GSI1PK").eq(f"USER#{user_id}"),
    }


def event_registrations_query(event_id):
    """kwargs for table.query(): every registration of one event (used by the reminder)."""
    from boto3.dynamodb.conditions import Key

    return {
        "KeyConditionExpression": Key("PK").eq(f"EVENT#{event_id}") & Key("SK").begins_with("REG#"),
    }
