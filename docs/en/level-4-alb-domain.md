# Level 4 — Load balancing and the frontend domain

> 🇮🇩 Versi Bahasa Indonesia: [../id/level-4-alb-domain.md](../id/level-4-alb-domain.md)

**Prerequisites:** Level 3 works. `https://api.<domain>` is live and the ACM certificate is *Issued*.

**Goal:** the frontend is served by **two web servers in two Availability Zones** behind an **Application Load Balancer**, at `https://app.<domain>`. One server may die without the site dying. The servers have no open SSH port; you manage them through SSM Session Manager.

```
   Browser ──HTTPS──▶ app.<domain> (Route 53 alias)
                              │
                              ▼
                ┌──────── VPC ce-<kelompok>-vpc (10.0.0.0/16) ───────────────┐
                │      ALB  ce-<kelompok>-alb  (alb-sg: 80, 443 from world)  │
                │      │  HTTP→HTTPS redirect; HTTPS uses the ACM certificate│
                │  ┌───┴──────────────────┬──────────────────────┐           │
                │  ▼ subnet public-a (3a) │  ▼ subnet public-b (3b)          │
                │  web-1 (Nginx)          │  web-2 (Nginx)                   │
                │  web-sg: 80 only from alb-sg                               │
                └────────────────────────────────────────────────────────────┘
   The loaded page ──fetch──▶ https://api.<domain>  (Level 2, outside the VPC)
```

The frontend is only static files (HTML, JS, CSS). All business logic stays in Lambda. The web servers act as the *origin*; the ALB is the entry point, terminates TLS, and checks the servers' health.

---

## Step 1 — VPC and networking

You built a VPC in Assignment 1; repeat it with new names, this time **public subnets only** (no private subnets, **no NAT Gateway**):

1. **VPC → Create VPC → VPC only**: `ce-<kelompok>-vpc`, IPv4 CIDR `10.0.0.0/16`. Enable **DNS hostnames** (Actions → Edit VPC settings).
2. **Internet gateways → Create** `ce-<kelompok>-igw` → Attach to the VPC.
3. **Subnets → Create** (in that VPC):
   - `ce-<kelompok>-public-a`: AZ `ap-southeast-3a`, `10.0.1.0/24`
   - `ce-<kelompok>-public-b`: AZ `ap-southeast-3b`, `10.0.2.0/24`
   - For both: Actions → **Edit subnet settings → Enable auto-assign public IPv4 address** (the servers need a public address to download packages without a NAT).
4. **Route tables → Create** `ce-<kelompok>-public-rt`; add the route `0.0.0.0/0 → ce-<kelompok>-igw`; **Subnet associations**: both public subnets.

Tag everything with `project = ce-<kelompok>`.

## Step 2 — Security groups (the ALB → web chain)

**VPC → Security groups → Create**, both in your VPC:

| Name | Inbound | Outbound |
|---|---|---|
| `ce-<kelompok>-alb-sg` | HTTP 80 and HTTPS 443 from `0.0.0.0/0` | default (all) |
| `ce-<kelompok>-web-sg` | HTTP 80 from **source = security group `ce-<kelompok>-alb-sg`** (not an IP address) | default (all) |

**There is no port 22 rule.** `web-sg` accepts no traffic directly from the internet, even though the servers have public IPs: the only way in is through the ALB.

## Step 3 — A role for SSM (access without SSH)

**IAM → Roles → Create role** → *AWS service* → **EC2** → managed policy **`AmazonSSMManagedInstanceCore`** → name `ce-<kelompok>-web-role`. (The console automatically creates an *instance profile* with the same name.) This role only allows Systems Manager to manage the instance; it has no permissions on DynamoDB, S3, or any other service.

## Step 4 — Two identical web servers

Open [`deploy/ec2/user-data.sh`](../../deploy/ec2/user-data.sh) and fill in the four variables at the top: `GROUP_NAME`, `API_BASE` (`https://api.<domain>`), `COGNITO_CLIENT_ID`, and `REPO_URL` (the public repository that contains the `app/frontend` folder).

**EC2 → Launch instances**, **twice**:

| | web-1 | web-2 |
|---|---|---|
| Name | `ce-<kelompok>-web-1` | `ce-<kelompok>-web-2` |
| AMI | Ubuntu Server 24.04 LTS | same |
| Instance type | `t3.micro` | same |
| Key pair | **Proceed without a key pair** | same |
| Subnet | `ce-<kelompok>-public-a` | `ce-<kelompok>-public-b` |
| Auto-assign public IP | Enable | Enable |
| Security group | `ce-<kelompok>-web-sg` (select existing) | same |
| Advanced → IAM instance profile | `ce-<kelompok>-web-role` | same |
| Advanced → **User data** | paste the entire `user-data.sh` | **exactly the same** |

Identical servers are an important requirement: the ALB may send a request to either. That is why you use the **same script** rather than typing commands by hand on each server.

Wait about 2 minutes. Check through **Systems Manager → Session Manager → Start session** → choose the instance → *Start session* (if the instance does not appear, wait a few minutes for the SSM agent to register). Then:

```bash
curl -s localhost/healthz -i          # must be 200, with an X-Served-By header
sudo tail -n 30 /var/log/cloud-init-output.log     # if something went wrong
```

## Step 5 — The target group and the ALB

**EC2 → Target groups → Create target group**:

- Target type **Instances**; name `ce-<kelompok>-web-tg`; protocol HTTP, port 80; your VPC.
- Health checks: path **`/healthz`**; **Advanced**: Healthy threshold 2, Unhealthy threshold 2, Timeout 5, Interval **10** seconds.
- Register targets: both instances (*Include as pending below*). Create.

**EC2 → Load balancers → Create → Application Load Balancer**:

- Name `ce-<kelompok>-alb`; **Internet-facing**; IPv4.
- Network mapping: your VPC, **tick both AZs** with subnets `public-a` and `public-b`.
- Security group: **only** `ce-<kelompok>-alb-sg` (remove the default one).
- Listeners:
  - **HTTPS : 443** → Forward to `ce-<kelompok>-web-tg`; *Default SSL/TLS server certificate*: **From ACM** → the Level 0 certificate.
  - **HTTP : 80** → add this listener with *Add listener* and set its action to **Redirect to URL** → HTTPS, port 443 (status 301).
- Tag `project = ce-<kelompok>`. Create.

Wait for the ALB status to be *Active* and both targets in the target group to become **healthy**. If they do not, see [Troubleshooting](troubleshooting.md#level-4).

**A listener rule:** on the **HTTPS:443** listener → *Manage rules → Add rule*: condition **Path** `/maintenance`; action **Return fixed response**, code 503, content type `text/plain`, body `Under maintenance`. Open `https://app.<domain>/maintenance` to test it. This is how the industry shows a maintenance page without touching the servers.

## Step 6 — The domain name `app.<domain>`

**Route 53 → your hosted zone → Create record**: name `app`, type **A**, **Alias** on → *Alias to Application and Classic Load Balancer* → Jakarta region → choose `ce-<kelompok>-alb`.

Open `https://app.<domain>/`. The HTTPS padlock must be valid. Open `http://app.<domain>/` and confirm you are redirected to HTTPS.

Make sure **CORS** in API Gateway allows `https://app.<domain>` (done in Level 2) and that `API_BASE` points at `https://api.<domain>` (https, not http: browsers block *mixed content*).

## Step 7 — Prove the load is shared

The page footer reads the `X-Served-By` header from `/healthz` and shows the server's name. Reload a few times, or from a terminal:

```bash
for i in 1 2 3 4 5 6 7 8; do curl -sI https://app.<domain>/healthz | grep -i x-served-by; done
```

You must see **two different host names** alternating. Then the full flow from the browser: log in, register for an event, and make sure the confirmation e-mail arrives (all of Levels 1–3 work on top of the ALB).

## Break-it drill: failover

1. In a terminal, keep this running:
   ```bash
   while true; do curl -s -o /dev/null -w "%{http_code} " https://app.<domain>/; sleep 1; done
   ```
2. **Stop** (not terminate) the instance `web-1` in the EC2 console.
3. Watch **Target group → Targets**: `web-1` turns **unhealthy** within about 20–30 seconds, and the ALB stops sending traffic to it. During that time, count how many non-200 responses you see in the terminal. The footer now always shows `web-2`.
4. **Start** `web-1` again. Watch it become **healthy** again and the footer alternate again. (Its public IP address changes; that does not matter because you never use it.)

Record the timeline (what time you stopped it, when it went *unhealthy*, when it was *healthy* again) in your report.

> ⚠️ **ALB and EC2 cost.** Both are billed per hour for as long as they exist and are deducted from your account credits. **Plan Level 4 as one short session**: prepare every written step first, build, take all the evidence and record the video, then delete. If you stop working for more than a day, or outside the lecturer's grading window, **delete the ALB and both EC2 instances** following the order in [cleanup](troubleshooting.md#cleanup). You may rebuild them later: Levels 0–3 (domain, API, Cognito, queue) are not deleted with them and cost almost nothing.

---

## Evidence (for the report)

- [ ] A VPC diagram: two public subnets in two AZs, the IGW, the route table
- [ ] The inbound rules of `alb-sg` and `web-sg` (the source of `web-sg` = `alb-sg`); **no port 22**
- [ ] Two EC2 instances in different AZs and the `user-data` (blur values as needed)
- [ ] The target group with two **healthy** targets and the health check configuration
- [ ] The ALB: listener 80 (redirect) and 443 (ACM certificate), and the `/maintenance` listener rule
- [ ] The Route 53 record `app.<domain>`, the HTTPS padlock in the browser, and the HTTP → HTTPS redirect
- [ ] The `curl` loop output showing two different host names
- [ ] The failover drill: target *unhealthy*, the `curl` loop during the outage, target *healthy* again
- [ ] The full flow through `https://app.<domain>`: log in, register, confirmation e-mail

## Questions

1. What is the difference between an ALB and an NLB, and between an ALB and API Gateway? Why does the frontend here use an ALB while the API uses API Gateway? Name one thing API Gateway can do that an ALB cannot, and the reverse.
2. Why must the ALB be placed in **two** AZs, and what happens to your site if one AZ fails completely? What does *cross-zone load balancing* do?
3. Why does `web-sg` use the security group `alb-sg` as its source rather than `0.0.0.0/0` or the ALB's IP range? Although the servers have public IPs, why can outsiders not reach them directly?
4. What happens if the ACM certificate expires, or its validation CNAME record is deleted? What is the difference between an *alias* and a CNAME in Route 53, and why does `app.<domain>` use an alias?

➡️ Next: [Level 5 — Observability + architecture](level-5-observability.md)
