# Level 1 — DynamoDB + Lambda + API Gateway

> 🇮🇩 Versi Bahasa Indonesia: [../id/level-1-dynamodb-lambda-apigw.md](../id/level-1-dynamodb-lambda-apigw.md)

**Prerequisites:** [Level 0](level-0-domain.md) has been started (the domain may still be waiting for propagation), `uv` is installed, and your IAM user works on your laptop (`aws configure` or `aws login`).

**Goal:** a public events API: `GET /events`, `GET /events/{id}`, `POST /events`, and `GET /status`. The data lives in DynamoDB, the logic in Lambda, and the front door is API Gateway. Every function has **its own IAM role** with the smallest possible permissions, and every step is recorded as a JSON log in CloudWatch.

```
   Browser / curl ──HTTPS──▶ API Gateway (HTTP API)
                                  │ GET /events, GET /events/{id}, POST /events
                                  ├────────────▶ Lambda events ──▶ DynamoDB
                                  │ GET /status
                                  └────────────▶ Lambda status

   Every Lambda ──JSON logs──▶ CloudWatch Logs
```

The order of work in this level is deliberately **design first, code second, clicking third**. Do not open the AWS console before Steps 1 and 2 are done.

---

## Step 1 — Read the key design and fill in the access patterns (on paper)

Open [`app/lambdas/keys.py`](../../app/lambdas/keys.py). It is the **only place** that knows how items are laid out in the table; handlers just call its functions. Copy [`deploy/dynamodb/access-patterns.template.md`](../../deploy/dynamodb/access-patterns.template.md) into your report and fill the empty columns for all six patterns **by reading `keys.py`**: the operation (`GetItem` or `Query`), the contents of PK and SK, and the index used. Pattern 6 is one extra pattern of your own.

The rule: **every pattern is answered by `GetItem` or `Query`. A `Scan` means the design is wrong.** The table contract is fixed: primary key `PK` + `SK`, and one index `GSI1` with `GSI1PK` + `GSI1SK` (all String). The provided code uses that contract; you must be able to explain *why* its contents were chosen (the questions under the template).

## Step 2 — Understand the code and run the tests

Open the [`app/lambdas/`](../../app/lambdas) folder and read, in order:

1. [`keys.py`](../../app/lambdas/keys.py): the table design expressed as code.
2. [`events.py`](../../app/lambdas/events.py): `list_events`, `get_event`, and `create_event`. Notice that the event list uses a `Query` on `GSI1`, not a `Scan`.
3. [`common.py`](../../app/lambdas/common.py): JSON logs, responses, and JWT claims.

Run the tests **before** you deploy anything:

```bash
cd app
uv sync
uv run pytest -m level1
```

All `level1` tests must pass **without you changing any code**. Notice the test `test_list_never_uses_scan`: it records the DynamoDB operations that are called and fails if any is a `Scan`. If a test fails, the cause is most likely your environment (Python version, `uv sync` not run), not the code.

> Understanding `common.py` is mandatory. Read how `log()` works and why it drops fields named `token` or `password`. You will be asked.

## Step 3 — Create the DynamoDB table

**DynamoDB → Tables → Create table**:

- Table name: `ce-<kelompok>-table`
- Partition key: `PK` (String). Sort key: `SK` (String).
- **Table settings → Customize settings**, then *Capacity mode*: **On-demand**. (The default settings use *provisioned* capacity and will bill you for capacity you do not use.)
- Tags: `project = ce-<kelompok>`. Create table.

Once the status is *Active*: open the table → **Indexes** tab → **Create index**:

- Partition key: `GSI1PK` (String). Sort key: `GSI1SK` (String).
- Index name: `GSI1`. Attribute projections: **All**.

Wait until the index status is *Active*. Why projection *All*? Think of the answer for your report: what happens with `Keys only`?

## Step 4 — One IAM role per function

Create two roles (different Lambda functions must not share a role):

**IAM → Roles → Create role** → *AWS service* → use case **Lambda** → Next:

1. Add the managed policy **`AWSLambdaBasicExecutionRole`** (permission to write logs) → name the role `ce-<kelompok>-events-role`. Create.
2. Open the role → *Add permissions → Create inline policy* → JSON → paste [`deploy/iam/events-role-policy.json`](../../deploy/iam/events-role-policy.json). Replace `ACCOUNT_ID` (the 12-digit account ID, in the console's top-right menu) and `GROUP` (your group name). Name it `ce-dynamodb-access`.
3. Repeat for `ce-<kelompok>-status-role` with **only** `AWSLambdaBasicExecutionRole` (the status function does not read the database, so it gets no DynamoDB permissions).

In your report, explain each *statement* of the `events` policy and why `Resource` contains **two** ARNs (the table and the index). Compare it with [`BAD-example-do-not-use.json`](../../deploy/iam/BAD-example-do-not-use.json): name at least three things that make it dangerous.

## Step 5 — Create the Lambda functions

Package the application code:

```bash
bash scripts/package.sh       # produces build/ce-lambdas.zip
```

**Lambda → Create function → Author from scratch**, twice:

| Function | Role | Handler | Environment variables |
|---|---|---|---|
| `ce-<kelompok>-events` | `ce-<kelompok>-events-role` | `lambdas.events.handler` | `TABLE_NAME=ce-<kelompok>-table`, `GROUP_NAME=<kelompok>` |
| `ce-<kelompok>-status` | `ce-<kelompok>-status-role` | `lambdas.status.handler` | `GROUP_NAME=<kelompok>` |

For both: Runtime **Python 3.12**, *Change default execution role → Use an existing role*. After creating them:

1. **Code → Upload from → .zip file** → choose `build/ce-lambdas.zip`.
2. **Code → Runtime settings → Edit** → set the *Handler* from the table (the default `lambda_function.lambda_handler` is wrong for this project).
3. **Configuration → General configuration** → Timeout **10 seconds**.
4. **Configuration → Environment variables** → fill in as in the table.
5. Add the tag `project = ce-<kelompok>`.

**Test in the console:** the *Test* tab → create a *test event* with the following JSON for the `events` function, then Test:

```json
{ "routeKey": "GET /events", "requestContext": { "requestId": "console-test" } }
```

The result is `statusCode: 200` with `events: []` (the table is still empty). If you get `No module named 'lambdas'`, the zip structure is wrong: the `lambdas/` folder must be **at the root** of the zip.

## Step 6 — Log retention

Logs flow to CloudWatch Logs automatically, but **with no retention limit**, so they pile up and cost money. For each function:

**CloudWatch → Logs → Log groups → `/aws/lambda/ce-<kelompok>-events` → Actions → Edit retention setting → 1 week**. Repeat for `status` (and for the other functions in later levels).

## Step 7 — API Gateway (HTTP API)

**API Gateway → Create API → HTTP API → Build**:

1. Integrations: **Add integration → Lambda** → choose `ce-<kelompok>-events`. API name: `ce-<kelompok>-api`.
2. Routes: delete the default route, then add four routes (choose the matching integration for each):
   - `GET /events` → `ce-<kelompok>-events`
   - `GET /events/{id}` → `ce-<kelompok>-events`
   - `POST /events` → `ce-<kelompok>-events`
   - `GET /status` → `ce-<kelompok>-status`
3. Stages: keep `$default` with **auto-deploy** on. Create.

The console automatically gives the API permission to invoke your Lambda (a *resource-based policy*). Note the **Invoke URL**, for example `https://abc123.execute-api.ap-southeast-3.amazonaws.com`.

**CORS** (so the frontend on your laptop can call the API): API → **CORS → Configure**: *Access-Control-Allow-Origin* `http://127.0.0.1:8080`, *Allow-Methods* `GET, POST, OPTIONS`, *Allow-Headers* `content-type, authorization`. Save. In Levels 2 and 4 this origin is replaced with `https://app.<domain>`.

## Step 8 — Load data and test

From your laptop (your IAM user's credentials), fill the table with the fictional sample data:

```bash
uv run --project app python scripts/seed.py --table ce-<kelompok>-table --region ap-southeast-3
```

Then test with `curl` (replace `$API` with the Invoke URL):

```bash
API=https://abc123.execute-api.ap-southeast-3.amazonaws.com
curl -s $API/status
curl -s $API/events
curl -s $API/events/e-102
curl -s -o /dev/null -w "%{http_code}\n" $API/events/e-does-not-exist        # must be 404
curl -s -X POST $API/events -H 'content-type: application/json' \
     -d '{"title":"Level 1 test","date":"2027-05-01","quota":20,"location":"Aula"}'
curl -s -X POST $API/events -H 'content-type: application/json' -d '{"title":""}'   # must be 400
```

Optional: open the frontend on your laptop (`cd app/frontend && python3 -m http.server 8080`), set `API_BASE` in `config.js`, and watch the event list appear.

`/status` must show `"api_level": 1` and your group name.

## Step 9 — Read your logs

Open **CloudWatch → Log groups → `/aws/lambda/ce-<kelompok>-events` → Log streams**. Find the `events_listed` and `event_created` lines. Notice that every line is JSON with a `request_id`. Then open **Logs Insights**, select that log group, and run:

```
fields @timestamp, level, message, request_id
| sort @timestamp desc
| limit 20
```

Logs Insights recognises the JSON fields automatically. That is why we do not write logs as free-form sentences.

## Break-it drill

1. In the role `ce-<kelompok>-events-role`, **remove** the `dynamodb:Query` action from the policy. Call `GET /events`.
2. The response is `{"message":"Internal Server Error"}`. You cannot tell the cause from that response alone. Find the cause **from the CloudWatch logs only** (hint: `AccessDeniedException`).
3. Restore the permission and confirm the API recovers. In your report, write: the error message you found, in which log group, and how many minutes it took.

---

## Evidence (for the report)

- [ ] The filled-in access-pattern document (6 patterns)
- [ ] The DynamoDB table: settings (on-demand), the `GSI1` index, and some sample items (*Explore items* tab)
- [ ] Both IAM roles with their inline policies
- [ ] The `events` function configuration (handler, environment variables, role) and the output of `uv run pytest -m level1`
- [ ] The API Gateway routes and the Invoke URL (blur if needed)
- [ ] `curl` results for 200, 201, 400, and 404, and the `/status` page
- [ ] JSON logs in CloudWatch and a Logs Insights query result; the 1 week retention setting
- [ ] The break-it drill: the error message in the log and the fix

## Questions

1. Why does the table use generic `PK`/`SK` and not just `event_id`? What do you gain from a prefix such as `EVENT#`?
2. `Scan` and `Query` both return items. Explain the difference in cost when the table holds 1 million items, and why `Scan` only starts to feel "slow" after the data has grown.
3. Why is one role per function better than one role for all functions? What is the worst outcome if the `status` function turns out to have a vulnerability and its role allows `dynamodb:*`?
4. Why does Lambda write logs to `stdout`, and what is the difference between a JSON-formatted log and `print("an error happened")` when you must find one request among 100,000 lines?

➡️ Next: [Level 2 — Cognito + secure registration](level-2-cognito-register.md)
