"""The single place that knows how items are laid out in the DynamoDB table.

Table contract (fixed by the assignment, you create it in Level 1):
  * primary key: PK (string), SK (string)
  * global secondary index named GSI1: GSI1PK (string), GSI1SK (string)

What goes INTO those four attributes is YOUR design. Derive it from the access patterns
you wrote down first (deploy/dynamodb/access-patterns.template.md). Handlers never build
keys themselves; they call the functions below, so a change of design touches only this file.

Rules of thumb for your design:
  * Every access pattern must be answered by GetItem or Query. Never Scan.
  * Items that are read together share a PK (an event and its registrations).
  * Use a prefix such as "EVENT#" so different kinds of item can never collide.
  * A GSI lets you read the same items by a different key ("my registrations").
"""


def event_key(event_id):
    """Primary key of an event's META item, for GetItem / UpdateItem. Return {"PK": ..., "SK": ...}."""
    raise NotImplementedError("TODO (Level 1): implement event_key() from your access patterns")


def event_item_keys(event_id, date):
    """All four key attributes of an event META item; `date` is 'YYYY-MM-DD'.

    Return {"PK", "SK", "GSI1PK", "GSI1SK"}. Hint: the GSI must let you list events and
    cut off the ones in the past in a single Query.
    """
    raise NotImplementedError("TODO (Level 1): implement event_item_keys()")


def upcoming_events_query(today):
    """kwargs for table.query(): events whose date is `today` or later, soonest first.

    Return a dict such as {"IndexName": ..., "KeyConditionExpression": ...}; use
    boto3.dynamodb.conditions.Key.
    """
    raise NotImplementedError("TODO (Level 1): implement upcoming_events_query()")


def registration_key(event_id, user_id):
    """Primary key of one participant's registration in one event."""
    raise NotImplementedError("TODO (Level 2): implement registration_key()")


def registration_item_keys(event_id, user_id):
    """All four key attributes of a registration item.

    Hint: the same GSI that lists events can also answer "which events did I join?"
    if registrations use a different GSI1PK.
    """
    raise NotImplementedError("TODO (Level 2): implement registration_item_keys()")


def user_registrations_query(user_id):
    """kwargs for table.query(): every registration of one participant."""
    raise NotImplementedError("TODO (Level 2): implement user_registrations_query()")


def event_registrations_query(event_id):
    """kwargs for table.query(): every registration of one event (the reminder uses it).

    Hint: registrations of an event live under the event's partition; select them with
    a begins_with condition on the sort key.
    """
    raise NotImplementedError("TODO (Level 3): implement event_registrations_query()")


def notification_marker_key(event_id, user_id):
    """Primary key of the 'confirmation already sent' marker item (idempotency, Level 3)."""
    raise NotImplementedError("TODO (Level 3): implement notification_marker_key()")
