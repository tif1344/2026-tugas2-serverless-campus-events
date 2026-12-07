# Report template

> 🇮🇩 Versi Bahasa Indonesia: [../id/report-template.md](../id/report-template.md)

Copy this structure into your document (Word, Google Docs, or LaTeX) and export it to **PDF**. Remove the instructions in square brackets. Sections for levels you did not do may be removed.

---

## Cover

- Group name: `kelompok-?`
- Domain: `<domain>`
- Members (name and student ID): …
- AWS account (only the last 4 digits of the account ID, never all of it): …

## Contribution table

| Member | The component they **own** and built themselves | Other parts they helped with | Estimated hours |
|---|---|---|---|
| | e.g. the `register` function + the race-test drill | e.g. helped write the ADR | |

> Every member owns **one** component (e.g. one Lambda function, the ALB, or one set of alarms). The lecturer may ask a member to explain or modify that component live.

## Level 0 — Domain *(no points, mandatory)*

[A short diagram: registrar → Route 53 → ACM.] The evidence from [Level 0](level-0-domain.md#evidence-for-the-report) and the answers to Questions 1–4.

## Level 1 — DynamoDB + Lambda + API Gateway

1. **The Level 1 architecture diagram** (draw.io or similar).
2. **The access-pattern table** (6 patterns, completely filled in).
3. **An explanation of the key design**: why the provided PK/SK/GSI1 are designed the way they are.
4. **An IAM explanation**: each *statement* of the `events` policy, and the comparison with the bad example.
5. **The evidence** from [Level 1](level-1-dynamodb-lambda-apigw.md#evidence-for-the-report) and the **break-it drill** (the error, where you found it, how long it took).
6. **Answers to Questions 1–4** (in your own words).

## Level 2 — Cognito + secure registration + API domain

1. **The Level 2 architecture diagram** (add Cognito, the authorizer, the custom domain).
2. **An explanation of the registration transaction**: write the conditions used and why the seat count cannot exceed the quota.
3. **The evidence** from [Level 2](level-2-cognito-register.md#evidence-for-the-report), including the `race_test.py` result.
4. **The break-it drill**: two scenarios and an explanation.
5. **Answers to Questions 1–4.**

## Level 3 — SQS + SNS + EventBridge

1. **The Level 3 architecture diagram.**
2. **The evidence** from [Level 3](level-3-sqs-sns-eventbridge.md#evidence-for-the-report), including the DLQ/redrive drill stage by stage.
3. **Answers to Questions 1–4.**

## Level 4 — ALB + frontend domain

1. **The Level 4 architecture diagram** (VPC, subnets, SGs, ALB, target group).
2. **The evidence** from [Level 4](level-4-alb-domain.md#evidence-for-the-report), including the failover timeline (time stopped, time *unhealthy*, time *healthy* again, number of non-200 responses).
3. **Answers to Questions 1–4.**

## Level 5 — Observability

1. **The dashboard** and the list of alarms (name, metric, condition, why you chose that threshold).
2. **The four Logs Insights queries** and their results.
3. **Incidents** (at least two): timeline, a one-paragraph postmortem (Detection, Cause, Recovery, Prevention).
4. **The one-page runbook.**
5. **Answers to Questions 1–4.**

---

## Architecture report *(3–4 pages)*

### A. ADR — Architecture Decision Record *(one page)*

| | |
|---|---|
| **Title** | ADR-001: [the decision, e.g. "Use SQS for the confirmation e-mail"] |
| **Status** | Accepted |
| **Context** | What problem did you face, and what constraints (cost, time, reliability)? |
| **Options considered** | Option 1 … Option 2 … Option 3 … (the pros and cons of each) |
| **Decision** | What you chose, and why. |
| **Consequences** | What became better, and what became harder or more expensive (be honest about the downsides). |

### B. Monthly cost estimate

Assumptions (number of requests, item size, read/write ratio, number of users):

| Service | 1,000 registrations/mo | 100,000 registrations/mo | 5,000,000 registrations/mo | Notes |
|---|---|---|---|---|
| Lambda | | | | |
| API Gateway | | | | |
| DynamoDB | | | | |
| SQS + SNS + EventBridge | | | | |
| Cognito | | | | |
| ALB + EC2 (2 × t3.micro) | | | | |
| CloudWatch (logs, metrics, alarms) | | | | |
| Route 53 + domain | | | | |
| **Total** | | | | |

The most expensive service at each scale and why: …

### C. Well-Architected review

| Pillar | What is already good (with evidence) | One concrete improvement for production |
|---|---|---|
| Operational Excellence | | |
| Security | | |
| Reliability | | |
| Performance Efficiency | | |
| Cost Optimization | | |
| Sustainability | | |

### D. Multicloud equivalents *(at least 8 services)*

| AWS service | Google Cloud equivalent | Azure equivalent | **One important difference** (pricing, limits, semantics, or how it works) |
|---|---|---|---|
| Lambda | | | |
| API Gateway (HTTP API) | | | |
| DynamoDB | | | |
| SQS | | | |
| SNS | | | |
| EventBridge Scheduler | | | |
| Cognito | | | |
| Application Load Balancer | | | |
| CloudWatch (Logs + Metrics + Alarms) | | | |
| Route 53 | | | |
| ACM | | | |

> A name alone is not enough. The last column is graded: explain what is **different** if you moved this part to another cloud.
