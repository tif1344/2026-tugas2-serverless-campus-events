# Troubleshooting and cleanup

> 🇮🇩 Versi Bahasa Indonesia: [../id/troubleshooting.md](../id/troubleshooting.md)

The first habit when something goes wrong: **read the logs first, guess later.** Almost every answer is in CloudWatch Logs (`/aws/lambda/ce-<kelompok>-…`). A response of `{"message":"Internal Server Error"}` from API Gateway means Lambda raised an error; the cause is only in the logs.

## General

| Symptom | Cause | Fix |
|---|---|---|
| A resource does not show up in the console | The console region is not Jakarta | Choose **Asia Pacific (Jakarta) `ap-southeast-3`** at the top right. Route 53 and IAM are global |
| `AccessDenied` / `not authorized to perform` when using the CLI on your laptop | The IAM user lacks permission, or the CLI profile/region is wrong | Check `aws sts get-caller-identity` and `AWS_DEFAULT_REGION`; ask the account owner for the permission |
| `uv: command not found` | uv is not installed or the terminal was not reopened | Install uv (see the README), open a new terminal |
| An unexpected bill | An ALB, a hosted zone, or logs without retention were left running | Check **Billing → Cost Explorer**, set an AWS Budget, follow [Cleanup](#cleanup) |

## Level 1

| Symptom | Cause | Fix |
|---|---|---|
| `Runtime.ImportModuleError: No module named 'lambdas'` | The zip structure is wrong, or the handler is wrong | The `lambdas/` folder must be **at the root** of the zip (use `scripts/package.sh`); handler `lambdas.events.handler` |
| `Handler 'lambda_handler' missing on module 'lambda_function'` | The handler is still the default | *Code → Runtime settings → Edit* → set the handler as in the guide |
| Log: `KeyError: 'TABLE_NAME'` | The function's environment variable is not set | *Configuration → Environment variables* → set `TABLE_NAME` (and `GROUP_NAME`) as in the guide |
| `{"message":"Internal Server Error"}` | Lambda raised an error | Open the function's log group and find the latest `ERROR`/traceback line |
| Log: `AccessDeniedException … not authorized to perform: dynamodb:Query` | The role policy lacks the action, or `Resource` does not include the **index ARN** | Add the action, and make sure the ARN `…/table/ce-GROUP-table/index/GSI1` is present |
| Log: `ValidationException: The table does not have the specified index: GSI1` | The index name is wrong, or the index is still *Creating* | Check the name (capital `GSI1`) and wait for the *Active* status |
| Log: `ResourceNotFoundException` | `TABLE_NAME` is wrong, or the table is in another region | Check the environment variable and the function's region |
| `GET /events` returns `[]` although there is data | The seed dates have passed (only upcoming events show), or you typed items by hand that do not use the keys from `keys.py` | Check the items in *Explore items*; load data with `seed.py` (it uses `keys.py`) instead of typing items yourself |
| `{"message":"Not Found"}` | The route does not exist, or the stage is wrong | Check the route list; make sure you call the `$default` stage URL (no stage-name prefix) |
| `{"message":"Forbidden"}` on a public route | An authorizer was attached to that route by mistake | Detach the authorizer from `GET /events`, `GET /events/{id}`, `GET /status` |
| Browser: *blocked by CORS policy* | The page's origin is not allowed | Set the API CORS origin exactly as in the address bar (including the port) |

## Level 2

| Symptom | Cause | Fix |
|---|---|---|
| `USER_PASSWORD_AUTH flow not enabled for this client` | The flow is not ticked on the app client | *App client → Edit → Authentication flows* → `ALLOW_USER_PASSWORD_AUTH` |
| `Unauthorized` (401) with a fresh token | The issuer URL is wrong, the audience is not the Client ID, or the token expired (about 1 hour) | Issuer: `https://cognito-idp.ap-southeast-3.amazonaws.com/<USER_POOL_ID>` (no trailing `/`); audience = Client ID; get a new token |
| 401 only on the new routes | The authorizer is not attached to that route | *Authorization → Attach authorizer to routes* |
| 403 from Lambda for a `panitia` member | The token was issued before the user joined the group | Log out and in again (a new token carries `cognito:groups`) |
| 403 `Forbidden` from API Gateway on an authorised route | The `Authorization` header was not sent | `curl -H "authorization: Bearer $TOKEN"`; in the browser, make sure CORS allows the `authorization` header |
| Local tests pass but on AWS you keep getting `TransactionCanceledException` | A transaction condition is wrong (e.g. the `quota` attribute is missing on an event created by hand) | See `CancellationReasons` in the log; check the event item |
| `race_test.py`: `FAIL: oversold!` | The quota is checked in Python, not in a `ConditionExpression` | Move the check inside the transaction |
| `race_test.py`: many `500`/`ProvisionedThroughput…`/`AccessDenied` | The `register` IAM role is incomplete, or the table uses provisioned mode | See the log; switch the table to on-demand |
| `curl https://api.<domain>` → `Could not resolve host` | The DNS record does not exist yet or has not propagated | Check the `api` record (type A alias) and `dig api.<domain>` |
| `api.<domain>` → `{"message":"Forbidden"}` or `Not Found` | The API mapping is missing / the stage is wrong | Custom domain → *API mappings* → the API and the `$default` stage |
| The custom domain cannot be created: the certificate does not appear | The ACM certificate is in another region, or is not *Issued* | Request the certificate in **Jakarta**; finish the DNS validation (Level 0) |

## Level 3

| Symptom | Cause | Fix |
|---|---|---|
| No e-mail arrives | The SNS subscription is still *Pending confirmation* | Click the confirmation link in the AWS e-mail (check spam); see the status in SNS → Subscriptions |
| No e-mail, subscription already *Confirmed* | The notifier is failing, or the SQS trigger is disabled | Check the notifier log and the trigger status (*Enabled*); see whether messages pile up in the queue |
| Notifier: `AccessDenied … sqs:ReceiveMessage` | The notifier role lacks SQS permissions | Use the complete [`notifier-role-policy.json`](../../deploy/iam/notifier-role-policy.json) |
| `register` log: `queue_send_failed` + `AccessDenied` | The `register` role lacks `sqs:SendMessage` | Add the `LEVEL3_SendRegistrationMessage` statement and update `QUEUE_URL` |
| Messages keep coming back although the notifier "succeeds" | *Report batch item failures* is off while the handler returns a failure list, or the handler raises | Enable the option on the trigger; check the log |
| Creating the trigger fails: *visibility timeout must be ≥ function timeout* | The queue's visibility timeout is smaller than the function's timeout | Set the queue visibility timeout ≥ the function timeout (60 s vs 10 s) |
| One registration produces two e-mails | The same e-mail is subscribed twice to the SNS topic, or the notifier has two SQS triggers, or the notifier's `TABLE_NAME` points at another table (the marker is never found) | Check the topic's *Subscriptions*, the function's *Triggers* list, and the `TABLE_NAME` environment variable; run `pytest -m level3` to make sure the code is unchanged |
| The EventBridge schedule did not run | The time zone is wrong, or the scheduler role may not invoke the function | Check the time and zone (Asia/Jakarta), and *Schedule → Permissions*; look at the `InvocationAttempts` metric |
| `reminder` log: `reminder_event_not_found` | The schedule payload is wrong | The payload must be valid JSON: `{"event_id": "e-102"}` |
| Messages go straight to the DLQ | The notifier raises on every attempt | Check the log, or `SIMULATE_FAILURE` is still `true` |

## Level 4

| Symptom | Cause | Fix |
|---|---|---|
| Target `unhealthy` | `web-sg` does not allow HTTP from `alb-sg`; Nginx is not running; the health check path is wrong | Check that the `web-sg` inbound source = `alb-sg`; on the instance: `curl -i localhost/healthz`; the path must be `/healthz` |
| `curl localhost/healthz` fails: *connection refused* | `user-data` failed or has not finished | `sudo tail -n 50 /var/log/cloud-init-output.log`; `sudo nginx -t` |
| `user-data` did not run after being edited | User data runs only **once**, on first boot | Run the commands by hand through SSM, or launch a new instance with the correct user data |
| `git clone` fails in the boot log | `REPO_URL` is wrong or the repo is private | Use a public repo; check the URL |
| The instance does not appear in Session Manager | The instance profile role is not attached, or the SSM agent is not yet active | Attach `ce-<kelompok>-web-role` (Actions → Security → Modify IAM role); wait a few minutes; make sure the instance has a public IP |
| ALB: **502 Bad Gateway** | The server closed the connection or Nginx is down | Check Nginx on the server; the ALB access logs |
| ALB: **503 Service Unavailable** | There are no healthy targets | Fix the health check (see above) |
| ALB: **504 Gateway Timeout** | `web-sg` blocks, or the server does not respond | Check the SG and Nginx |
| The certificate does not appear in the HTTPS listener choices | The ACM certificate is in another region or not *Issued* | Request the certificate in **Jakarta** and complete the validation |
| `app.<domain>` → `Could not resolve host` | The alias record is missing, in the wrong hosted zone, or DNS has not propagated | Check the `app` record (A alias → ALB) and `dig app.<domain>` |
| The page opens but the event list is empty, browser console: *Mixed Content* | `API_BASE` uses `http://` | Use `https://api.<domain>` in `config.js` (change it in the user data, then relaunch the instance) |
| The page opens but the console says *CORS* | The origin `https://app.<domain>` is not allowed on the API | Update the API Gateway CORS |
| The footer is empty (no "Dilayani oleh") | `/healthz` does not send an `X-Served-By` header, or a listener rule intercepts `/healthz` | Check the active `ce.conf` on the server (`sudo nginx -T \| grep Served`) |
| The footer always shows one server | One target is unhealthy, or the browser reuses one connection | Check the target group; try the `curl` loop |

## Level 5

| Symptom | Cause | Fix |
|---|---|---|
| The metric filter produces no data | The pattern does not match the log lines | Use *Test pattern* with real logs; JSON: `{ $.message = "registration_rejected_quota" }` |
| Alarm in `INSUFFICIENT_DATA` | The metric appears rarely | Set *Missing data treatment* to *not breaching* |
| The alarm e-mail does not arrive | The alarm SNS subscription is not confirmed, or the alarm does not use that topic | Confirm the subscription; check the alarm's *Actions* |
| Logs Insights: no results | The wrong time range or log group | Widen the time range; select the correct log group |
| ALB or API Gateway metrics are missing | Wrong dimensions, or no traffic yet | Choose the metric through *Browse* and generate traffic |
| `loadtest.py` is almost all 429s | The stage throttling is too low | Restore the throttling to the Level 2 values after the drill |
| CloudWatch cost goes up | Logs without retention, or too many custom dashboards/alarms | Set retention to 1 week; delete what you do not use |

---

## Cleanup

Do this after **grades are published**. The ALB, both EC2 instances, and the hosted zone are billed for as long as they exist. **Steps 3–5 (ALB, EC2, VPC) can and should be done right after the Level 4 grading window ends**, without waiting for grades; the rest costs almost nothing. The order matters, because many resources depend on each other: something still in use cannot be deleted.

1. **EventBridge Scheduler**: delete any remaining schedules.
2. **Route 53**: delete the `app` and `api` records (and any test records).
3. **Load balancer**: delete the **ALB** (its listeners go with it), then the **target group**.
4. **EC2**: *Terminate* both instances.
5. **VPC**: delete the security groups `web-sg` then `alb-sg`; detach and delete the internet gateway; delete the subnets, the route table, then the **VPC**.
6. **API Gateway**: delete the **API mapping** and the **custom domain name**, then delete the API.
7. **Lambda**: delete the **SQS trigger** on the notifier, then all functions `ce-<kelompok>-*`.
8. **SQS**: delete the main queue and the DLQ. **SNS**: delete the `notifications` and `alarms` topics (subscriptions go with them).
9. **Cognito**: delete the user pool.
10. **DynamoDB**: delete the table `ce-<kelompok>-table`.
11. **CloudWatch**: delete the dashboard, the alarms, and the **log groups** `/aws/lambda/ce-<kelompok>-*`. Metric filters are deleted with their log group.
12. **ACM**: delete the certificate (only possible once the ALB/API custom domain no longer uses it). Then delete the validation CNAME records in the hosted zone.
13. **Route 53**: delete every record except NS and SOA, then delete the **hosted zone**.
14. **IAM**: delete the roles `ce-<kelompok>-*` (including the instance profile and the scheduler role).
15. Check **Billing** over the next 1–2 days to make sure there are no new charges. As for your domain: renew it or let it expire at the registrar.

Use **Resource Groups & Tag Editor** with the tag `project = ce-<kelompok>` to find any leftover resources you missed.
