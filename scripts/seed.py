#!/usr/bin/env python3
"""Load the fictional sample events into your DynamoDB table.

Uses app/lambdas/keys.py (event_item_keys), so the stored items always match what the Lambdas query.
Run from the repository root with your own IAM user credentials on your laptop:

    uv run --project app python scripts/seed.py --table ce-kelompok-a-table --region ap-southeast-3
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import boto3  # noqa: E402
from botocore.exceptions import ClientError  # noqa: E402

from lambdas import keys  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True)
    ap.add_argument("--region", default="ap-southeast-3")
    ap.add_argument("--file", default=str(ROOT / "deploy/dynamodb/seed-events.json"))
    args = ap.parse_args()

    table = boto3.resource("dynamodb", region_name=args.region).Table(args.table)
    for ev in json.loads(Path(args.file).read_text())["events"]:
        item = {
            **keys.event_item_keys(ev["event_id"], ev["date"]),
            **ev,
            "registered": 0,
            "created_by": "seed",
        }
        try:
            table.put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
            print(f"created  {ev['event_id']}  {ev['title']}")
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            print(f"exists   {ev['event_id']}  (left untouched)")


if __name__ == "__main__":
    main()
