# Grading rubric

> 🇮🇩 Versi Bahasa Indonesia: [../id/rubric.md](../id/rubric.md)

Levels are graded in order. A level only counts if the previous level works completely. The maximum final grade is **100**. Level 0 (domain) earns no points itself, but it is a precondition for the domain points in Levels 2 and 4.

## Level 1 — DynamoDB + Lambda + API Gateway (max 30)

| Criterion | Points | Full marks if |
|---|---|---|
| Table design | 8 | The access-pattern table is filled in correctly for all six patterns from `keys.py` (`Query`/`GetItem`, not `Scan`; PK, SK, index) and the key-design explanation is right; the table follows the contract (PK/SK, one GSI named `GSI1`, on-demand); sample items stored with `seed.py` |
| Lambda + IAM | 9 | The `events` function is deployed from `scripts/package.sh` (correct handler and environment variables), and `uv run pytest -m level1` passes on your laptop; **one IAM role per function**, DynamoDB permissions limited to `GetItem`/`Query`/`PutItem` as that function needs, `Resource` is the table/index ARN (not `*`) |
| API Gateway | 6 | HTTP API with routes `GET /events`, `GET /events/{id}`, `POST /events`, `GET /status`; correct Lambda integrations; correct status codes (200/201/400/404) |
| Logs + status | 3 | Structured JSON logs containing `request_id` and log level, with no personal data or tokens; log retention 7 days; `/status` shows Level 1 and the group name |
| Report & questions | 4 | Correct diagram, complete evidence, answers show understanding |

## Level 2 — Cognito + secure registration (+20, max 50)

| Criterion | Points | Full marks if |
|---|---|---|
| Cognito & authorizer | 6 | User pool with `panitia` and `peserta` groups; app client without a secret; JWT authorizer attached; `POST /events` succeeds only for `panitia` (participants get 403, no token gets 401); CORS allows only `https://app.<domain>` on authorised routes |
| Conditional write | 7 | the `register` function is deployed; the report writes down both transaction conditions (`ConditionExpression`/`TransactWriteItems`) and correctly explains why the quota cannot be exceeded; `scripts/race_test.py` (50 parallel requests, quota 10) yields **exactly 10** successes; 409 responses distinguish "quota full" from "already registered" |
| API domain | 4 | `https://api.<domain>` works with a valid ACM certificate, correct custom domain and API mapping, and a Route 53 record pointing at API Gateway; the frontend calls the API through this domain |
| Report & questions | 3 | Updated diagram, evidence, answers |

## Level 3 — SQS + SNS + EventBridge (+20, max 70)

| Criterion | Points | Full marks if |
|---|---|---|
| SQS + DLQ | 6 | Main queue and DLQ with `maxReceiveCount` 3; the `register` Lambda sends a message after the item is stored; the registration still succeeds (201) if sending to the queue fails, and that failure is logged |
| Idempotent notifier + SNS | 7 | The notifier Lambda is triggered by SQS, uses `ReportBatchItemFailures`, does not send duplicate emails for the same message (shown by a test, and you explain how the idempotency marker works), and sends the confirmation email through SNS; its role has only the permissions it needs |
| EventBridge Scheduler | 3 | A one-time schedule triggers the reminder Lambda; the reminder email arrives; the scheduler role has limited permissions |
| DLQ/redrive drill | 2 | The notifier is made to fail on purpose, the message is shown to land in the DLQ after 3 attempts, then is redriven to the main queue and processed successfully |
| Report & questions | 2 | Updated diagram, evidence, answers |

## Level 4 — ALB + frontend domain (+15, max 85)

| Criterion | Points | Full marks if |
|---|---|---|
| Network + security groups | 4 | Own VPC with 2 public subnets in 2 AZs and an IGW; `alb-sg` accepts 80/443 from anywhere; `web-sg` accepts HTTP **only from `alb-sg`**; no port 22 open to `0.0.0.0/0`; no NAT Gateway |
| ALB + health check | 4 | ALB with a target group of 2 instances in 2 AZs, green `/healthz` health check, working path rule/fixed response |
| Domain + HTTPS | 4 | `https://app.<domain>/` uses a valid ACM certificate through a Route 53 alias; HTTP 80 *redirects* to HTTPS; the frontend loads without *mixed content* and calls `api.<domain>` |
| Failover test | 2 | One instance is stopped while the site is being accessed; the site keeps serving; the target status changes to *unhealthy* and recovers; shown in a screenshot |
| Report & questions | 1 | Updated diagram, evidence, answers |

## Level 5 — Observability + architecture (+15, max 100)

| Criterion | Points | Full marks if |
|---|---|---|
| Dashboard + alarms | 5 | The `ce-<kelompok>-dashboard` dashboard shows Lambda, API Gateway, ALB, DynamoDB, and SQS metrics; ≥4 alarms going to SNS email, **including a DLQ > 0 alarm** and an alarm built on a log metric filter; alarm email shown to arrive |
| Logs Insights + load test | 3 | The three required Logs Insights queries work; `scripts/loadtest.py` triggers an alarm on purpose and the cause is analysed from the logs |
| Architecture report | 7 | A one-page ADR with considerations and alternatives; a monthly cost estimate for three traffic levels from the AWS Pricing Calculator (including domain, hosted zone, ALB); a reflection on the six Well-Architected pillars with one concrete improvement per pillar; a multicloud equivalents table of ≥8 services with one important difference per row |

## Bonus (max +10, the final grade is still capped at 100)

| Task | Points |
|---|---|
| Auto Scaling Group replacing the two manual EC2 instances, with evidence of scale-out/scale-in and the ALB as target | +4 |
| AWS X-Ray tracing enabled from API Gateway to DynamoDB, with a service map screenshot | +3 |
| AWS WAF on API Gateway or the ALB with one managed rule and one rate-based rule, with evidence of a blocked request | +3 |
| EventBridge custom bus and a rule for a `RegistrationCreated` event that triggers the notifier | +3 |
| DynamoDB TTL or PITR, with a restore exercise or evidence that expired items are deleted | +2 |
| Cognito with a custom domain under `<domain>` (for example `auth.<domain>`) | +2 |

## Deductions

| Issue | Points |
|---|---|
| An AWS access key found on a server, in code, in a config file, or visible in the report | −10 |
| SSH (22) open to `0.0.0.0/0` | −5 |
| Resource names do not contain the group name | −5 |
| Group members share the root account login instead of their own IAM users | −5 |
| A password, JWT token, or secret visible in the report | −5 |
| `Action: *` or `Resource: *` in a Lambda function's IAM policy (except where genuinely required) | −5 |
| A token or personal data (full email address, password) printed in logs | −5 |
| `Scan` used on a main path (listing events or registrations) | −3 |
| An SQS queue without a DLQ | −3 |
| HTTP without a *redirect* to HTTPS, or an invalid certificate | −3 |
| Using a default AWS URL instead of the group's own domain in Levels 2 and 4 | that level's domain points are 0 |
| Late submission | per course policy |
| ARNs, resource IDs, or report content identical to another group's | score 0 for both groups |
| A member with no recorded contribution or unable to explain their component | that member's grade is reduced at the lecturer's discretion |
