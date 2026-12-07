#!/usr/bin/env python3
"""Prove that your registration can never oversell: N people grab a quota of Q seats at once.

It creates a throw-away event with quota Q, fires N *parallel* registrations from N different
fake users, and checks that EXACTLY Q succeeded and the stored seat counter equals Q.

  Against your deployed Lambda (needs lambda:InvokeFunction + DynamoDB access for your IAM user):
    uv run --project app python scripts/race_test.py \\
        --function ce-kelompok-a-register --table ce-kelompok-a-table --region ap-southeast-3

  Dry run on your laptop against an in-memory fake AWS (no account needed):
    uv run --project app python scripts/race_test.py --local

The deployed mode calls the `register` function directly with synthetic identities. That skips
API Gateway and Cognito on purpose: creating 50 real users would test Cognito, not your
conditional write. Run it BEFORE you turn on Level 3 (otherwise each success queues an e-mail),
or accept that Q confirmation e-mails will arrive.
"""

import argparse
import json
import os
import sys
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))


def build_event(event_id, user):
    return {
        "version": "2.0",
        "routeKey": "POST /events/{id}/register",
        "pathParameters": {"id": event_id},
        "requestContext": {
            "requestId": f"race-{user}",
            "authorizer": {"jwt": {"claims": {"sub": user}}},
        },
    }


def run(invoke, table, users, quota, keep):
    from boto3.dynamodb.conditions import Key  # noqa: F401  (kept for clarity)
    from lambdas import keys

    event_id = "e-race-" + uuid.uuid4().hex[:6]
    table.put_item(Item={
        **keys.event_item_keys(event_id, "2099-12-31"),
        "event_id": event_id, "title": "RACE TEST (hapus)", "date": "2099-12-31",
        "location": "-", "quota": quota, "registered": 0, "created_by": "race_test",
    })
    print(f"event {event_id}: quota {quota}, {users} people register at the same time ...")

    def one(n):
        res = invoke(build_event(event_id, f"race-user-{n}"))
        body = json.loads(res.get("body") or "{}")
        return res["statusCode"], body.get("error")

    try:
        with ThreadPoolExecutor(max_workers=users) as pool:
            results = list(pool.map(one, range(users)))
        outcome = Counter(results)
        stored = int(table.get_item(Key=keys.event_key(event_id))["Item"]["registered"])
    finally:
        if not keep:
            items = table.query(**keys.event_registrations_query(event_id)).get("Items", [])
            for it in items:
                table.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
            table.delete_item(Key=keys.event_key(event_id))

    ok = outcome.get((201, None), 0)
    print("results:", dict(outcome))
    print(f"succeeded: {ok}   stored seat counter: {stored}   expected: {quota}")
    if ok == quota and stored == quota:
        print("PASS: not a single seat oversold.")
        return 0
    print("FAIL: " + ("oversold!" if ok > quota or stored > quota else "seats lost or other errors (see results above)."))
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--function", help="name of your register Lambda function")
    ap.add_argument("--table", help="name of your DynamoDB table")
    ap.add_argument("--region", default="ap-southeast-3")
    ap.add_argument("--users", type=int, default=50)
    ap.add_argument("--quota", type=int, default=10)
    ap.add_argument("--keep", action="store_true", help="do not delete the test event afterwards")
    ap.add_argument("--local", action="store_true", help="run against moto (in-memory fake AWS)")
    args = ap.parse_args()

    if not 1 <= args.users <= 200 or not 1 <= args.quota < args.users:
        ap.error("need 1 <= quota < users <= 200")

    import boto3

    if args.local:
        for k, v in {"AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
                     "AWS_DEFAULT_REGION": args.region, "AWS_REGION": args.region,
                     "TABLE_NAME": "ce-local-table"}.items():
            os.environ[k] = v
        os.environ.pop("QUEUE_URL", None)
        from moto import mock_aws

        with mock_aws():
            boto3.setup_default_session()
            names = ("PK", "SK", "GSI1PK", "GSI1SK")
            table = boto3.resource("dynamodb").create_table(
                TableName="ce-local-table", BillingMode="PAY_PER_REQUEST",
                AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"} for n in names],
                KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
                GlobalSecondaryIndexes=[{
                    "IndexName": "GSI1",
                    "KeySchema": [{"AttributeName": "GSI1PK", "KeyType": "HASH"}, {"AttributeName": "GSI1SK", "KeyType": "RANGE"}],
                    "Projection": {"ProjectionType": "ALL"},
                }],
            )
            from lambdas import register

            return run(lambda ev: register.handler(ev, None), table, args.users, args.quota, args.keep)

    if not (args.function and args.table):
        ap.error("--function and --table are required unless you use --local")
    lam = boto3.client("lambda", region_name=args.region)
    table = boto3.resource("dynamodb", region_name=args.region).Table(args.table)

    def invoke(ev):
        out = lam.invoke(FunctionName=args.function, Payload=json.dumps(ev).encode())
        payload = json.loads(out["Payload"].read())
        if "FunctionError" in out:
            return {"statusCode": 500, "body": json.dumps({"error": payload.get("errorType", "FunctionError")})}
        return payload

    return run(invoke, table, args.users, args.quota, args.keep)


if __name__ == "__main__":
    sys.exit(main())
