# Level 5 — Observability and the architecture report

> 🇮🇩 Versi Bahasa Indonesia: [../id/level-5-observability.md](../id/level-5-observability.md)

**Prerequisites:** Level 4 works: `https://app.<domain>` serves the frontend through the ALB, and Levels 1–3 work on top of it.

**Goal:** your system **tells you itself** when something is wrong, and you can answer "what happened?" from data, not from guesses. The level ends with an architecture report: design decisions, cost, and a Well-Architected review.

```
   Lambda x5, API Gateway, ALB, DynamoDB, SQS
        │ JSON logs               │ built-in metrics
        ▼                         ▼
   CloudWatch Logs ──metric filter──▶ CloudWatch Metrics ──▶ Dashboard
        │                                   │
        └─ Logs Insights (queries)          └─ Alarm ──▶ SNS ce-<kelompok>-alarms ──▶ email
```

Levels 1–4 already produced logs. Here you **use** them.

---

## Step 1 — An SNS topic for alarms

**SNS → Create topic** (Standard): `ce-<kelompok>-alarms`. Create Email subscriptions for every member and **confirm** them (see Level 3). This topic is separate from `…-notifications` so that technical alerts are not mixed with participants' e-mail.

## Step 2 — Metric filters from the logs

Your logs are JSON, so one log line can become a metric. Open **CloudWatch → Log groups → `/aws/lambda/ce-<kelompok>-register` → Metric filters → Create metric filter**:

- Filter pattern: `{ $.message = "registration_rejected_quota" }` (test it first with *Test pattern* on real logs)
- Filter name: `quota-rejections`
- Metric namespace: `CampusEvent`; Metric name: `RegistrationRejectedQuota`; Metric value: `1`; Unit: Count.

This is why the application code writes `registration_rejected_quota` as a fixed `message` instead of a free-form sentence. Create one more metric filter on the `notifier` log group for `{ $.level = "ERROR" }`, with the metric name `NotifierErrors`.

## Step 3 — Alarms (at least four)

**CloudWatch → Alarms → Create alarm**. For all of them: *Notification → In alarm →* the topic `ce-<kelompok>-alarms`. Under *Additional configuration → Missing data treatment*, choose **Treat missing data as good (not breaching)** for metrics that appear rarely.

| Alarm | Metric | Condition |
|---|---|---|
| `ce-<kelompok>-dlq-not-empty` **(required)** | SQS → `ApproximateNumberOfMessagesVisible`, the DLQ | Maximum ≥ 1, period 1 minute |
| `ce-<kelompok>-quota-rejections` **(required)** | `CampusEvent` → `RegistrationRejectedQuota` | Sum ≥ 5 in 1 minute |
| `ce-<kelompok>-register-errors` | Lambda → `Errors`, function `register` | Sum ≥ 1 in 1 minute |
| `ce-<kelompok>-api-5xx` | ApiGateway → `5xx` (dimension `ApiId`) | Sum ≥ 1 in 1 minute |
| `ce-<kelompok>-alb-healthy-hosts` | ApplicationELB → `HealthyHostCount` (dimensions `TargetGroup` and `LoadBalancer`) | Minimum < 2 for 1 of 1 periods (1 minute) |

Create at least four, including the two marked **required**. Tag every alarm with `project = ce-<kelompok>`.

## Step 4 — The dashboard

**CloudWatch → Dashboards → Create dashboard** `ce-<kelompok>-dashboard`. Add *Line* or *Number* widgets for **at least one metric from each of the following groups**:

- **Lambda:** `Invocations`, `Errors`, and `Duration` (p95 statistic) for `register`.
- **API Gateway:** `Count`, `4xx`, `5xx`, `Latency`.
- **ALB:** `RequestCount`, `HealthyHostCount`, `TargetResponseTime`.
- **DynamoDB:** `ConsumedReadCapacityUnits`, `ConsumedWriteCapacityUnits`, `ThrottledRequests`.
- **SQS:** `ApproximateAgeOfOldestMessage` of the main queue, and `ApproximateNumberOfMessagesVisible` of the DLQ.
- One **Alarm status** widget containing all your alarms.

Arrange them so that one glance answers: *is the system healthy right now?* Save the dashboard.

## Step 5 — The three required Logs Insights queries

**CloudWatch → Logs Insights.** Choose a time range that covers your activity. For query 1 select **all** the Lambda log groups `ce-<kelompok>-*`; for the others, select the relevant log group.

1. **Most frequent errors:**
   ```
   fields @timestamp, message
   | filter level = "ERROR"
   | stats count(*) as total by message
   | sort total desc
   ```
2. **Slowest requests** (the `REPORT` lines are written by Lambda itself):
   ```
   filter @type = "REPORT"
   | fields @requestId, @duration, @billedDuration, @maxMemoryUsed
   | sort @duration desc
   | limit 10
   ```
3. **Registrations per event:**
   ```
   filter message = "registration_created"
   | stats count(*) as registrants by event_id
   | sort registrants desc
   ```

Write a 4th query **of your own**: follow one `request_id` from start to finish across several log groups. Explain what it answers.

## Step 6 — Deliberate incidents

Make your system "have a problem" **on purpose**, and watch whether you are told. Do **at least two** of the following scenarios and keep **timestamps** (start time, time the alarm e-mail arrived):

| Scenario | How to trigger it | Expected alarm |
|---|---|---|
| A. Quota exhausted | `race_test.py` with `--keep` (40 rejections within seconds; because Level 3 is active, **10 confirmation e-mails** are also sent to group members) | `quota-rejections` |
| B. E-mail stuck | The Level 3 DLQ drill (`SIMULATE_FAILURE=true`) | `dlq-not-empty` |
| C. A server dies | Stop one instance (the Level 4 drill) | `alb-healthy-hosts` |
| D. Heavy load | Lower the `GET /events` *route throttling* to rate 5/burst 5 and run `loadtest.py`, or raise the load to watch latency | `api-5xx`, or a spike of 4xx (429) on the dashboard |

An example load (only at your own endpoints):

```bash
python3 scripts/loadtest.py https://api.<domain>/events -d 60 -c 30
```

For **every** incident you record, write a one-paragraph *postmortem*: **Detection** (which alarm, how long after the event), **Cause** (proved from logs or metrics; include the query), **Recovery** (what you did), and **Prevention** (what you would change).

Finally, write a **one-page runbook**: "If the alarm `dlq-not-empty` fires, what do I check, in order?" Assume the reader is a colleague who just joined and was woken up at 3 a.m.

## Step 7 — The architecture report (3–4 pages)

Use the *Architecture report* part of the [report template](report-template.md). It contains:

1. **An ADR (Architecture Decision Record), one page.** Choose one real decision from your system, for example *HTTP API vs REST API*, *DynamoDB vs RDS*, or *synchronous e-mail vs SQS*. Write the context, the options considered, the decision, and the **consequences (including the bad ones)**.
2. **A monthly cost estimate** with the [AWS Pricing Calculator](https://calculator.aws/) for three scales (for example 1,000, 100,000, and 5,000,000 registrations per month). State your assumptions (number of requests, item size, read/write ratio). Include the domain, the Route 53 hosted zone, and the ALB. Which service is the most expensive at each scale, and why?
3. **A Well-Architected review.** For each of the six pillars (Operational Excellence, Security, Reliability, Performance Efficiency, Cost Optimization, Sustainability): one thing your system already does well (with evidence) and **one concrete improvement** you would make if this were a production system.
4. **Multicloud equivalents.** Complete the table in the template: for every AWS service you used, write its equivalent on Google Cloud and Azure, plus **one important difference** (pricing model, limits, semantics, or how it works), not just the name. At least 8 services.

---

## Evidence (for the report)

- [ ] Two metric filters with their *test pattern*
- [ ] At least four alarms (including `dlq-not-empty` and `quota-rejections`) and the SNS topic with confirmed subscriptions
- [ ] The dashboard `ce-<kelompok>-dashboard` covering Lambda, API Gateway, ALB, DynamoDB, and SQS
- [ ] The results of all four Logs Insights queries (three required + one of your own)
- [ ] At least two incidents: the alarm *History*, the alarm e-mail (blur the address), and evidence from the logs
- [ ] A postmortem for each incident and the one-page runbook
- [ ] The architecture report: ADR, cost estimate (screenshot or calculator export), six-pillar review, multicloud table

## Questions

1. What is the difference between a *log*, a *metric*, and an *alarm*? Why do you turn logs into metrics with a metric filter instead of checking logs by hand?
2. The `dlq-not-empty` alarm uses the *Maximum* statistic and "not breaching" missing-data handling. What happens if you choose *Treat missing data as missing*? When can an alarm stay "quiet" while the system is broken?
3. From the incidents you recorded: how long was it between the event and the alarm e-mail arriving? What determines that delay (the metric period, the number of data points, e-mail delivery), and how would you shorten it without making the alarm too noisy?
4. Pick the most expensive service in your estimate at the largest scale. What would you change in the design to lower it, and what does that change cost you on another pillar (reliability, performance, or security)?

🎉 Done. After grades are published, follow the [cleanup](troubleshooting.md#cleanup) so no charges remain.
