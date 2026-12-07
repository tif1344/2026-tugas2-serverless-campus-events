# Level 2 — Cognito, secure registration, and the API domain

> 🇮🇩 Versi Bahasa Indonesia: [../id/level-2-cognito-register.md](../id/level-2-cognito-register.md)

**Prerequisites:** Level 1 works, and [Level 0](level-0-domain.md) is done: the hosted zone is active and the ACM certificate is *Issued*.

**Goal:** only logged-in users can register, only `panitia` can create events, and the **quota is never exceeded** even when 50 people press the register button at the same time. The API is now served at `https://api.<domain>`.

```
   Browser ──login──▶ Cognito user pool ──JWT (ID token)──▶ Browser
      │
      └─ Authorization: Bearer <JWT> ─▶ API Gateway ──JWT authorizer (checks signature,
                                            │          issuer, audience, expiry)
                                            ├─▶ Lambda events    (POST /events: group panitia required)
                                            └─▶ Lambda register ─▶ DynamoDB
                                                  TransactWriteItems:
                                                    ① seat +1  if registered < quota
                                                    ② store registration if not yet present
   https://api.<domain> ──Route 53 alias──▶ API Gateway custom domain (ACM certificate)
```

---

## Step 1 — Read the registration code and prove it with tests

The code is provided. Read:

1. [`keys.py`](../../app/lambdas/keys.py): `registration_key`, `registration_item_keys`, `user_registrations_query`.
2. [`register.py`](../../app/lambdas/register.py): `register()` and `my_registrations()`. The key part is **one transaction** that protects two things at once (the quota and duplicate prevention). You must be able to write both conditions in your report and explain why the seat count cannot exceed the quota.
3. [`events.py`](../../app/lambdas/events.py): the group check in `create_event` when `REQUIRE_AUTH=true`.

```bash
cd app && uv run pytest -m "level1 or level2" && cd ..
uv run --project app python scripts/race_test.py --local      # must print PASS
```

`race_test.py --local` fires 50 parallel registrations at an event with a quota of 10.

**Experiment (recommended, 5 minutes):** in `register.py`, temporarily change the condition `"attribute_exists(PK) AND #reg < #quota"` to `"attribute_exists(PK) AND (#reg < #quota OR #reg >= #quota)"` (meaning: the quota is no longer checked), then run `race_test.py --local` again. You will see `FAIL: oversold!`. Undo the change, run it again until it prints `PASS`, and note in your report why a check inside the *database* works while "read the count first, then compare in Python" does not.

## Step 2 — Cognito user pool

**Cognito → User pools → Create user pool**:

- Application type: **Single-page application (SPA)**. Name your application: `ce-<kelompok>-web`.
- Options for sign-in identifiers: **Email**. Self-registration: enabled.
- Required attributes: `email`. MFA: **No MFA** (for this assignment only; production should use MFA).
- Email delivery: Cognito default (enough here; there is a daily sending limit).
- User pool name: `ce-<kelompok>-users`. Tag `project = ce-<kelompok>`.

After it is created:

1. **App clients → `ce-<kelompok>-web` → Edit**: under *Authentication flows* make sure **`ALLOW_USER_PASSWORD_AUTH`** is ticked (this frontend calls Cognito directly without an SDK, so it needs that flow). Make sure the app client has **no client secret**. Note the **Client ID**.
2. **Groups → Create group**: `panitia` and `peserta`.
3. Note the **User pool ID** (it looks like `ap-southeast-3_AbCdEf123`).

## Step 3 — JWT authorizer in API Gateway

**API Gateway → your API → Authorization → Manage authorizers → Create**:

- Authorizer type: **JWT**. Name: `ce-<kelompok>-cognito`.
- Identity source: `$request.header.Authorization`
- Issuer URL: `https://cognito-idp.ap-southeast-3.amazonaws.com/<USER_POOL_ID>`
- Audience: the Client ID from Step 2.

Then **Attach authorizer to routes**: attach it to `POST /events`. (The other routes that need login are created in Step 4.) `GET /events`, `GET /events/{id}`, and `GET /status` **stay public**.

## Step 4 — The `register` function and the new routes

1. A new role `ce-<kelompok>-register-role`: `AWSLambdaBasicExecutionRole` + the inline policy [`register-role-policy.json`](../../deploy/iam/register-role-policy.json). **Remove the `LEVEL3_SendRegistrationMessage` statement for now** (the queue does not exist yet; that permission is added in Level 3).
2. The function `ce-<kelompok>-register`: Python 3.12, handler `lambdas.register.handler`, timeout 10 seconds, environment `TABLE_NAME` and `GROUP_NAME`. Upload `build/ce-lambdas.zip` again (run `bash scripts/package.sh` again). Set log retention to 1 week.
3. Update the other functions (upload the new zip to all of them):
   - `ce-<kelompok>-events`: add the environment variable `REQUIRE_AUTH=true`.
   - `ce-<kelompok>-status`: add the environment variable `USER_POOL_ID=<USER_POOL_ID>` (so `/status` shows Level 2).
4. Add routes to the API, both **with the authorizer** `ce-<kelompok>-cognito`:
   - `POST /events/{id}/register` → `ce-<kelompok>-register`
   - `GET /me/registrations` → `ce-<kelompok>-register`

## Step 5 — Test with real tokens

Create two test users: one `peserta`, one `panitia`. Using the AWS CLI from your laptop:

```bash
POOL=ap-southeast-3_AbCdEf123 ; CLIENT=xxxxxxxxxxxxxxxxxxxxxxxxxx ; R=ap-southeast-3
for U in panitia1@example.id peserta1@example.id; do
  aws cognito-idp sign-up --region $R --client-id $CLIENT --username $U --password 'Example-Passw0rd!' \
      --user-attributes Name=email,Value=$U
  aws cognito-idp admin-confirm-sign-up --region $R --user-pool-id $POOL --username $U
done
aws cognito-idp admin-add-user-to-group --region $R --user-pool-id $POOL --username panitia1@example.id --group-name panitia
aws cognito-idp admin-add-user-to-group --region $R --user-pool-id $POOL --username peserta1@example.id --group-name peserta
```

Get tokens (**never paste a token into the report or a screenshot**; it is a temporary access key):

```bash
token() { aws cognito-idp initiate-auth --region $R --client-id $CLIENT --auth-flow USER_PASSWORD_AUTH \
          --auth-parameters USERNAME=$1,PASSWORD='Example-Passw0rd!' --query 'AuthenticationResult.IdToken' --output text; }
PANITIA=$(token panitia1@example.id) ; PESERTA=$(token peserta1@example.id)
```

The result table you must reproduce:

| Command | Result |
|---|---|
| `POST /events` with no token | 401 |
| `POST /events` with `$PESERTA` | 403 (from your Lambda) |
| `POST /events` with `$PANITIA` | 201 |
| `POST /events/e-102/register` with `$PESERTA` | 201 |
| repeat the command above | 409 `already_registered` |
| `GET /me/registrations` with `$PESERTA` | a list with one event |

Example: `curl -s -X POST $API/events/e-102/register -H "authorization: Bearer $PESERTA"`.

> If `panitia` still gets 403: the token was issued **before** the user was added to the group, so it does not yet carry the `cognito:groups` claim. Get a new token after adding the user to the group.

Also try it from the frontend: set `COGNITO_CLIENT_ID` in `config.js`, run the local server, sign up (a verification code is e-mailed), log in, and register for an event.

## Step 6 — Race test on AWS

You already passed `race_test.py --local`. Now test the real function, from your laptop. **Run it before Level 3 is switched on**:

```bash
uv run --project app python scripts/race_test.py \
    --function ce-<kelompok>-register --table ce-<kelompok>-table --region ap-southeast-3
```

The script creates a temporary event with a quota of 10, calls the `register` function 50 times **in parallel** with 50 fake identities (this bypasses API Gateway and Cognito on purpose, so that your *conditional write* is what gets tested), then checks that exactly 10 succeeded. The output must end with `PASS`. Also note the `registration_rejected_quota` log lines in CloudWatch: 40 of them for one run.

## Step 7 — API domain: `api.<domain>`

1. **API Gateway → Custom domain names → Create**: Domain name `api.<domain>`; TLS 1.2; **ACM certificate**: choose the Level 0 certificate (it must be in the Jakarta region and *Issued*). Create.
2. On that custom domain → **API mappings → Configure API mappings → Add new mapping**: API `ce-<kelompok>-api`, Stage `$default`, Path empty. Save.
3. Note the **API Gateway domain name** (it looks like `d-xxxx.execute-api.ap-southeast-3.amazonaws.com`).
4. **Route 53 → your hosted zone → Create record**: name `api`, type **A**, **Alias** on → *Alias to API Gateway API* → Jakarta region → choose the domain above.
5. Test: `curl -s https://api.<domain>/status`.

Once it works:

- **CORS:** change *Allow-Origin* to `https://app.<domain>` (remove `http://127.0.0.1:8080` if you no longer use it).
- **Throttling:** API → **Stages → `$default` → Edit**: *Default route throttling* rate **50** (requests/second), burst **100**. For the route `POST /events/{id}/register` (*Route-level throttling*): rate **20**, burst **40**.
- Optional (recommended): **API → Settings → Disable default endpoint** so the API can only be reached through your domain.
- Update `API_BASE` in `config.js` to `https://api.<domain>`.

`https://api.<domain>/status` must show `"api_level": 2`.

## Break-it drill

1. In API Gateway, change the authorizer **Audience** to an arbitrary value. Call `POST /events/e-102/register` with a token that was valid a moment ago. What is the response, and how do you know the cause? (Hint: this time the cause is **not** in the Lambda logs. Why?)
2. Restore it, then open the frontend with wrong CORS (remove `Authorization` from *Allow-Headers*) and look at the browser console. Explain in your report why `curl` works but the browser fails.

---

## Evidence (for the report)

- [ ] The output of `uv run pytest -m "level1 or level2"` and `race_test.py --local` (PASS)
- [ ] The user pool, the app client (no secret, `USER_PASSWORD_AUTH` flow), and both groups
- [ ] The JWT authorizer configuration (issuer and audience) and the protected routes
- [ ] The result table of the 401 / 403 / 201 / 409 / `me/registrations` tests (**no token visible**)
- [ ] The result of `race_test.py` against the function on AWS (PASS) and the `registration_rejected_quota` log lines
- [ ] The event item in DynamoDB with `registered` equal to `quota`
- [ ] The custom domain, API mapping, Route 53 record, and the `curl https://api.<domain>/status` result
- [ ] The CORS and throttling settings

## Questions

1. Why is checking the quota with `if registered < quota:` in Python code unsafe, even if your local tests pass one by one? Describe the sequence of events for two requests that run at the same time.
2. The JWT authorizer checks the signature, issuer, audience, and expiry. What does it **not** check, so that Lambda must still verify the `panitia` group itself?
3. What is the difference between an ID token and an access token in Cognito, and why does this frontend send the ID token? What is the risk of keeping the token in `sessionStorage`?
4. `TransactWriteItems` writes two items at once. What happens to the seat counter if the registration `Put` fails because of a duplicate? Why is this different from two separate calls, `UpdateItem` then `PutItem`?

➡️ Next: [Level 3 — SQS, SNS, and EventBridge](level-3-sqs-sns-eventbridge.md)
