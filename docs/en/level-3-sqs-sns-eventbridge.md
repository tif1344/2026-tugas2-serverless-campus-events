# Level 3 — SQS, SNS, and EventBridge: asynchronous work

> 🇮🇩 Versi Bahasa Indonesia: [../id/level-3-sqs-sns-eventbridge.md](../id/level-3-sqs-sns-eventbridge.md)

**Prerequisites:** Level 2 works and passes `race_test.py`.

**Goal:** a successful registration triggers a confirmation email **without making the participant wait**, and a failure to send the email **does not cancel the registration**. The day before the event, EventBridge Scheduler triggers a reminder.

```
   Participant ──▶ API ──▶ Lambda register ──▶ DynamoDB      (seat booked: 201 returned to the participant)
                            │ send_message
                            ▼
                      SQS registrations ──trigger──▶ Lambda notifier ──▶ SNS notifications ──▶ email
                            │ fails 3x                      │
                            ▼                               └─ idempotency marker in DynamoDB
                        SQS DLQ  (alarm in Level 5)

   EventBridge Scheduler ── D-1, one-time ──▶ Lambda reminder ──▶ SNS notifications ──▶ email
```

Why a queue? Imagine SNS or the network being slow for 5 seconds just as 500 people register. Without a queue, everyone waits, or fails. With a queue, registration stays fast and the email follows.

---

## Step 1 — Read the code and run the tests

The code is provided. Read:

1. [`keys.py`](../../app/lambdas/keys.py): `event_registrations_query` and `notification_marker_key`.
2. [`register.py`](../../app/lambdas/register.py): `send_registration_message` (it does not fail the registration if sending fails; it only runs when `QUEUE_URL` is set).
3. [`notifier.py`](../../app/lambdas/notifier.py): `process` with **idempotency** (a marker in DynamoDB).
4. [`reminder.py`](../../app/lambdas/reminder.py): the handler, including reading every page of the `Query` result.

```bash
cd app && uv run pytest        # every test must pass, including -m level3
```

Read the tests `test_same_message_twice_sends_one_email` and `test_failed_publish_can_be_retried_and_then_sends`. They describe two opposite failures: a duplicate email and a lost email. You must be able to explain how the idempotency marker in `notifier.py` prevents the first without causing the second.

## Step 2 — The SQS queue and DLQ

**SQS → Create queue** (Standard), **twice, DLQ first**:

1. `ce-<kelompok>-registrations-dlq`: default settings.
2. `ce-<kelompok>-registrations`: **Visibility timeout 60 seconds** (must be ≥ the notifier function's timeout). **Dead-letter queue → Enabled**, choose the DLQ above, **Maximum receives = 3**. Tag `project = ce-<kelompok>`.

Note the main queue's **URL**.

## Step 3 — The SNS topic and e-mail subscriptions

**SNS → Topics → Create topic** → Type **Standard** → name `ce-<kelompok>-notifications`. Then **Create subscription** for each group member: Protocol **Email**, Endpoint each member's address.

Every address owner must **click the "Confirm subscription" link** in the e-mail from AWS (check spam). Until confirmed, the status is *Pending confirmation* and **no e-mail will be sent**. This is the number one source of confusion in this level.

> SNS sends to *all* subscribers of a topic, not to one specific participant. For this assignment your group members play the "participants". A production system that e-mails thousands of participants uses an e-mail service (for example Amazon SES), not SNS. Explain this in your answer to Question 4.

## Step 4 — The `notifier` and `reminder` functions

Create two roles (`AWSLambdaBasicExecutionRole` + the inline policy from [`deploy/iam/`](../../deploy/iam)), replacing `ACCOUNT_ID` and `GROUP`:

| Function | Role | Handler | Environment | Note |
|---|---|---|---|---|
| `ce-<kelompok>-notifier` | `…-notifier-role` ← `notifier-role-policy.json` | `lambdas.notifier.handler` | `TABLE_NAME`, `TOPIC_ARN` (the SNS topic ARN), `GROUP_NAME` | timeout **10 seconds** |
| `ce-<kelompok>-reminder` | `…-reminder-role` ← `reminder-role-policy.json` | `lambdas.reminder.handler` | `TABLE_NAME`, `TOPIC_ARN`, `GROUP_NAME` | timeout 10 seconds |

Upload the latest `build/ce-lambdas.zip` (`bash scripts/package.sh`) to **all** functions, and set log retention to 1 week for the two new functions.

**The SQS trigger for the notifier:** function `notifier` → **Add trigger → SQS** → choose the queue `ce-<kelompok>-registrations`, *Batch size* **5**, and **tick "Report batch item failures"**. Without this option, one failed message makes the whole *batch* retry, so messages that already succeeded are sent again. That is why `notifier.py` returns `batchItemFailures`.

## Step 5 — Connect `register` to the queue

1. Role `ce-<kelompok>-register-role`: add back the `LEVEL3_SendRegistrationMessage` statement from [`register-role-policy.json`](../../deploy/iam/register-role-policy.json) (the `sqs:SendMessage` permission on this queue only).
2. Function `ce-<kelompok>-register` → environment: add `QUEUE_URL=<queue URL>`. Upload the new zip.
3. Function `ce-<kelompok>-status` → environment: add the same `QUEUE_URL` so `/status` shows `"api_level": 3`.

## Step 6 — Test the whole flow

Register the user `peserta1` for an event (token from Level 2). Within about a minute:

- a "Pendaftaran dikonfirmasi" e-mail arrives at every SNS subscriber,
- a `registration_created` log appears in the `register` log group, and `notification_sent` in the `notifier` log group,
- repeat the same registration: the response is 409 and **no** second e-mail arrives.

## Step 7 — A scheduled reminder (EventBridge Scheduler)

**EventBridge → Scheduler → Schedules → Create schedule**:

- Name: `ce-<kelompok>-reminder-e-102`. Schedule pattern: **One-time schedule**, date and time **about 10 minutes from now**, time zone **Asia/Jakarta**. Flexible time window: **Off**.
- Target: **AWS Lambda → Invoke** → the function `ce-<kelompok>-reminder`. Payload: `{"event_id": "e-102"}`.
- Settings: *Action after schedule completion* **DELETE**. Permissions: **Create new role for this schedule** (the console creates a role allowing `lambda:InvokeFunction` on this function only). You may instead use your own role built from [`scheduler-trust-policy.json`](../../deploy/iam/scheduler-trust-policy.json) and [`scheduler-role-policy.json`](../../deploy/iam/scheduler-role-policy.json).

When the time arrives, the reminder e-mail comes in and a `reminder_sent` log appears. In your report, explain how a *real* system should create the D-1 schedule (hint: who creates it, and when?).

## Break-it drill: DLQ and redrive

1. Function `notifier` → Environment: `SIMULATE_FAILURE=true`. (This is a drill switch in the code.)
2. Register a participant for an event. The registration still returns **201**: the participant is unaffected.
3. Watch the main queue: the message is visible, then *in flight*, then reappears every 60 seconds. After **three** failures the message moves to `…-registrations-dlq`. See the `notification_failed` log on every attempt.
4. Set `SIMULATE_FAILURE=false`.
5. **SQS → DLQ → Start DLQ redrive** → *Redrive to source queue*. The message is processed again and the e-mail arrives.

Capture a screenshot of every stage. In Level 5 you will create an alarm so that stage 3 raises an alert.

---

## Evidence (for the report)

- [ ] The output of `uv run pytest` (all pass)
- [ ] The main queue (visibility timeout, DLQ, max receives 3) and the DLQ
- [ ] The SNS topic with subscriptions in *Confirmed* status
- [ ] The SQS trigger on the `notifier` function with *Report batch item failures* on
- [ ] The notifier and reminder IAM policies, and the added `sqs:SendMessage` on the `register` role
- [ ] The confirmation e-mail (blur the address) and the `registration_created` + `notification_sent` logs with different `request_id`s
- [ ] Proof that there is no duplicate e-mail for a repeated registration
- [ ] The EventBridge schedule (before and after it ran), the reminder e-mail, the `reminder_sent` log
- [ ] The DLQ drill: the message in the DLQ, the `notification_failed` logs, and the redrive result

## Questions

1. When do you use SQS, when SNS, and when EventBridge? Give one example from this system for each, and explain why the D-1 reminder is not a good fit for SQS alone.
2. Standard SQS guarantees *at-least-once*, not *exactly-once*. What does that mean for `notifier`, and how does your idempotency marker deal with it? Which scenario can still cause an e-mail to be sent twice?
3. Why must the *visibility timeout* be ≥ the function timeout? What happens if the function timeout is 30 seconds but the visibility timeout is 10 seconds?
4. Why is the registration not cancelled when the queue fails to accept the message? Name one risk of this decision and how you would detect it. Also state why SNS alone is not enough to e-mail real participants.

➡️ Next: [Level 4 — Load balancing + the frontend domain](level-4-alb-domain.md)
