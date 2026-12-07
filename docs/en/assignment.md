# Assignment 2 — CampusEvent: A Serverless Event Registration System on AWS

**Course:** Cloud Computing (TIF1344) ·  **Type:** group or individual (1–2 people)

> 🇮🇩 Versi Bahasa Indonesia: [../id/assignment.md](../id/assignment.md)

## Scenario

A university wants an event registration system (seminars, workshops, competitions) that does not fall over when registration opens. Organisers create events with a limited quota, participants log in and register, and every successful registration produces a confirmation email. The day before the event, participants receive a reminder.

Your task is to build that system on AWS. Unlike Assignment 1, this time you **write part of the code** (the Lambda handlers and the table design) and you **prove** that your system is correct, holds up under load, and can be observed through its logs.

The starter code is in the [`app/`](../../app) folder: a ready-made static frontend, plus Lambda handler skeletons with `TODO` parts you must complete. Every group builds the same system, with fictional sample data.

The problems this system faces are real industry problems:

- A limited quota and many people registering at once make **overbooking** likely.
- There are two kinds of users (participants and organisers) with different permissions.
- Sending email must not slow down or fail a registration.
- One server dying must not take the site down.
- When something goes wrong, you must be able to answer "what happened?" from the logs, not by guessing.

## Learning outcomes

After completing this assignment, you can:

1. Design a DynamoDB table from *access patterns*, not from a list of entities.
2. Build a serverless API with API Gateway and Lambda, using IAM *least privilege*.
3. Secure an API with Cognito and JWT, and prevent overbooking with a *conditional write*.
4. Decouple slow work with SQS, SNS, and EventBridge, including *retries* and a *dead-letter queue*.
5. Place a web application behind an Application Load Balancer across two Availability Zones, with a domain and HTTPS.
6. Observe and diagnose a system with CloudWatch (logs, metrics, alarms, dashboards).
7. Explain the cost, reliability, and security *trade-offs* (Well-Architected), and map AWS services to their equivalents on other clouds.

## Domain name (Level 0)

Every group **must own a domain** and use it throughout the assignment: `app.<domain>` for the frontend and `api.<domain>` for the API. The group buys the domain (a few USD per year for a cheap TLD such as `.my.id`; you may split the cost). The setup earns no points on its own, but **without a domain you cannot finish Levels 2 and 4**. Do [Level 0](level-0-domain.md) in the first week, because nameserver changes and certificate validation can take hours.

## Five levels

Each level builds on the previous one. Do them in order.

| Level | Services | What you build | Max score |
|---|---|---|---|
| [0](level-0-domain.md) | Route 53, ACM | A group-owned domain, hosted zone, TLS certificate (no points, mandatory) | — |
| [1](level-1-dynamodb-lambda-apigw.md) | DynamoDB, Lambda, API Gateway, CloudWatch Logs | Table from access patterns, events API, per-function IAM, JSON logs | 30 |
| [2](level-2-cognito-register.md) | + Cognito | Participant/organiser login, JWT authorizer, registration with a conditional write, `api.<domain>` | 50 |
| [3](level-3-sqs-sns-eventbridge.md) | + SQS, SNS, EventBridge | Asynchronous confirmation email with retry + DLQ, scheduled D-1 reminder | 70 |
| [4](level-4-alb-domain.md) | + VPC, EC2, ALB | Two web servers in two AZs behind an ALB, `app.<domain>` with HTTPS | 85 |
| [5](level-5-observability.md) | + advanced CloudWatch | Dashboard, alarms, Logs Insights, load test, cost and architecture report | 100 |

You may stop at any level. Your grade is capped at that level's maximum. See the [rubric](rubric.md) for details and bonus tasks.

```
                  Route 53: app.<domain>            api.<domain>
                                │                        │
                                ▼                        ▼
Browser ──HTTPS──▶ ALB (2 AZ) ──▶ EC2 web x2      API Gateway ◀── JWT from Cognito
                                                         │
                                                         ▼
                                                   Lambda API ──▶ DynamoDB
                                                         │
                                                         ▼
                                  SQS ──▶ Lambda notifier ──▶ SNS ──▶ email
                                   │
                                   ▼ fails 3x
                                  DLQ          EventBridge Scheduler ──▶ Lambda reminder

                      Every component ──▶ CloudWatch (logs, metrics, alarms, dashboard)
```

## AWS account

Use the same group and the **same AWS account as Assignment 1** (Free Tier / *free plan*), unless the lecturer says otherwise. If your Assignment 1 resources are still running and your grade has been published, delete them first ([Assignment 1 cleanup](../../../tugas1_django_deployement_with_aws/docs/en/troubleshooting.md#cleanup)) to avoid paying twice.

**Check your account before you start** (Billing console → *Free Tier* / *Credits*):

- A **Free Plan** account lasts at most **6 months from creation, or until the credits run out**, whichever comes first. After that the account is **suspended** and its data is permanently deleted after 90 days. Note the expiry date and make sure it still covers this whole assignment. If it does not, upgrade to the *Paid Plan* (one click, but from then on the bills are real) or talk to the lecturer.
- Note your **remaining credits**. Assignment 1 resources (especially RDS and Elastic IPs) draw on the same credits.
- **Do not** join AWS Organizations: a Free Plan account automatically becomes a Paid Plan account.
- Credits **cannot** be used to buy a domain; the group pays the registrar directly.

- The account owner enables **MFA on the root user**, then stops using root for day-to-day work.
- Every member uses their own **IAM user**. Members must not share the root login.
- Create all resources in **Asia Pacific (Jakarta)**, `ap-southeast-3`. This region is *opt-in*, so make sure it is enabled. Before every step, check that the region selector at the top right of the console shows **Jakarta**. Exceptions: Route 53 and IAM are global.

> ⚠️ **Cost.** Some things are billed even on a free-tier account:
>
> - **Application Load Balancer** and **two EC2 instances**: billed per hour while they exist (deducted from your credits; the Free Plan has no dedicated free ALB allowance). If Level 4 is left running, a rough **USD 50 per month** (ALB + 2 EC2 + public IPv4 addresses). Therefore Level 4 is switched on only during the grading window ([cleanup](troubleshooting.md#cleanup)).
> - **Route 53 hosted zone**: about USD 0.50/month.
> - Public IPv4 addresses (including those of EC2 instances and the ALB).
> - **Domain**: paid by the group to the registrar.
>
> Lambda, API Gateway, DynamoDB (on-demand), SQS, SNS, EventBridge Scheduler, Cognito, and CloudWatch are usually nearly free at this assignment's scale, **unless** you run a load test continuously or leave logs with no retention limit. Set log retention to 7 days.
>
> Set an **AWS Budget** alert (e.g. USD 5) before you start. Never create a NAT Gateway: it is not needed and costs about USD 32/month.

## Naming rules (mandatory)

Every resource name must contain the **group name**. Group names are `kelompok-a`, `kelompok-b`, and so on, always lowercase with hyphens. Wherever the guides write `<kelompok>`, use this name; for example, group A's table is `ce-kelompok-a-table`. Wherever the guides write `<domain>`, use your group's domain.

| Resource | Name |
|---|---|
| DynamoDB table | `ce-<kelompok>-table` |
| Lambda functions | `ce-<kelompok>-events`, `ce-<kelompok>-register`, `ce-<kelompok>-status`, `ce-<kelompok>-notifier`, `ce-<kelompok>-reminder` |
| API Gateway | `ce-<kelompok>-api` |
| Cognito user pool | `ce-<kelompok>-users` |
| SQS queues | `ce-<kelompok>-registrations` and `ce-<kelompok>-registrations-dlq` |
| SNS topics | `ce-<kelompok>-notifications` (participant email) and `ce-<kelompok>-alarms` (alarm email) |
| VPC and subnets | `ce-<kelompok>-vpc`, `ce-<kelompok>-public-a`, `ce-<kelompok>-public-b` |
| EC2 web servers | `ce-<kelompok>-web-1`, `ce-<kelompok>-web-2` |
| Security groups | `ce-<kelompok>-alb-sg`, `ce-<kelompok>-web-sg` |
| ALB and target group | `ce-<kelompok>-alb`, `ce-<kelompok>-web-tg` |
| CloudWatch dashboard | `ce-<kelompok>-dashboard` |

Add the **tag** `project = ce-<kelompok>` to every resource that supports tags. Also set `GROUP_NAME` to your group name in two places: the Lambda functions' environment variable (returned by `/status`) and `frontend/config.js` (shown in the site header).

## What to submit

Submit through Google Classroom before **week 14, 28 December 2026** (grading takes place in week 14):

1. **Report (PDF)**, using the [report template](report-template.md), containing:
   - on the cover: the group name, the domain, and each member's name and student ID (NIM),
   - a contribution table: **the component each member owns and built** (see Rules),

   and, for every level you complete:
   - the architecture diagram of what you built (draw.io or similar; photos of hand drawings are not accepted),
   - the screenshots listed under **Evidence** for that level,
   - short answers to the **Questions** for that level (in your own words).

   For Level 5, add a 3–4 page **architecture report**: one ADR, a cost estimate, a Well-Architected reflection, and a multicloud equivalents table.
2. **Demo video** (8–12 minutes, YouTube *unlisted* or Google Drive link). **Every member** presents a part. The video shows:
   - `https://app.<domain>/` and `https://api.<domain>/status` online,
   - one complete flow: an organiser creates an event, a participant registers, the confirmation email arrives,
   - the AWS console for each key resource and the CloudWatch logs from that flow,
   - one *break-it drill* for the last level you completed.
3. **Public URL** `https://app.<domain>/`. Because the ALB and EC2 are billed per hour, this URL **only has to be up during the grading window** announced by the lecturer (about 3 days, starting **week 14, 28 December 2026**). Outside that window, **delete the ALB and both EC2 instances** ([cleanup](troubleshooting.md#cleanup)); the Level 4 part is then graded from your demo video and report. Do not switch Level 4 on earlier than you need to build and record it.

Never show passwords, JWT tokens, or AWS access keys in the report or video. Blur them if they appear on screen by accident.

## Rules

- This is group work. Every member **owns one component** (e.g. one Lambda function or one alarm) that they build themselves and that is recorded in the contribution table. Every member must also be able to explain any step, not only their own component. The lecturer may ask for a live demo or Q&A, for example one small change request ("add a `lokasi` field") to a randomly chosen member.
- Discussing problems with other groups is fine; sharing screenshots, reports, answer code, or AWS accounts is not. If two groups' reports contain the same ARNs, IDs, or content, both get 0.
- Do not put AWS access keys on a server or in any file. All permissions go through IAM roles.
- You may use an AI assistant to understand errors, but you must be able to explain every line of code and every step during the demo or Q&A.

## Where to start

1. Read this page and the [rubric](rubric.md).
2. First week: do [Level 0](level-0-domain.md) (domain), then start [Level 1](level-1-dynamodb-lambda-apigw.md).
3. Optional: run the local tests on your laptop before deploying (see the [README](../../README.md#running-the-tests-on-your-laptop)).
4. If something breaks, see [Troubleshooting](troubleshooting.md).
