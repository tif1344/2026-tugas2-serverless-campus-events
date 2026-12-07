# Level 0 — Domain, Route 53, and an ACM certificate

> 🇮🇩 Versi Bahasa Indonesia: [../id/level-0-domain.md](../id/level-0-domain.md)

**Prerequisites:** the group's AWS account with an IAM user per member, the Jakarta region enabled, an AWS Budget in place, and one member willing to pay for the domain (the cost can be split).

**Goal:** the group owns a domain whose DNS is managed by Route 53, with a public TLS certificate (ACM) in the *Issued* state for `<domain>` and `*.<domain>`. This level earns no points, but Levels 2 and 4 depend on it. **Do it in the first week**: nameserver changes and certificate validation can take hours.

```
   Registrar (where you bought the domain)
        │  nameservers changed to Route 53's 4 NS
        ▼
   Route 53 hosted zone  <domain>
        ├── ACM validation CNAME   (created automatically, do not delete)
        ├── app.<domain>   → ALB            (Level 4)
        └── api.<domain>   → API Gateway    (Level 2)

   ACM (ap-southeast-3): certificate  <domain>  and  *.<domain>
```

---

## Step 1 — Choose and buy a domain

1. Pick a short name that is easy to spell, using lowercase letters and hyphens only. A cheap TLD such as `.my.id` is enough for this assignment.
2. Buy it from any registrar you trust (check the **renewal** price, not only the first-year price). One member buys it in their own name; keep the registrar account secured with MFA.
3. Enable *WHOIS privacy* if it is free. Decline unnecessary extras (hosting, email, paid SSL, "website builder"): none of them are used.

> The domain belongs to the group. After grades are published you may renew it or let it go.

## Step 2 — Create a hosted zone in Route 53

1. **Route 53 → Hosted zones → Create hosted zone**.
2. Domain name: `<domain>` (no `www`, no `https://`). Type: **Public hosted zone**.
3. Add the tag `project = ce-<kelompok>`. Create.
4. Open the hosted zone and note the **four nameservers** in the **NS** record (they look like `ns-123.awsdns-45.org`).

## Step 3 — Point the domain at Route 53

In the registrar's panel, find the **nameserver / DNS** settings for your domain, switch to "custom nameservers", and enter the four NS values from Step 2 (without the trailing dot if the registrar rejects it).

Check from your laptop:

```bash
dig NS <domain> +short            # macOS/Linux
nslookup -type=NS <domain>        # Windows
```

The result must be the four Route 53 nameservers. Propagation usually takes a few minutes to a few hours, sometimes longer. Wait; do not tinker.

> ⚠️ **Do not delete and re-create the hosted zone.** Every new hosted zone gets a different set of nameservers, so your domain "breaks" until you change the nameservers at the registrar again.

## Step 4 — Request an ACM certificate

Make sure the **Jakarta (`ap-southeast-3`)** region is selected. ACM certificates are tied to a region, and the ALB and API Gateway in this assignment are in Jakarta.

1. **Certificate Manager → Request → Request a public certificate**.
2. Domain names: `<domain>` and `*.<domain>`. Validation method: **DNS validation**.
3. After it is created, open the certificate → **Create records in Route 53** in the *Domains* section → Create records.
4. Wait until the status becomes **Issued** (usually a few minutes after the NS change has taken effect).

**Do not delete** the validation CNAME records in Route 53. ACM uses them to renew the certificate automatically. If they disappear, renewal will fail and your HTTPS will break a few months later.

## Step 5 — Test DNS with a temporary record

1. In the hosted zone, **Create record** → name `uji`, type **TXT**, value `"hello from <kelompok>"`, TTL 60.
2. From your laptop: `dig TXT uji.<domain> +short` must show the value.
3. Delete the `uji` record once it works.

---

## Evidence (for the report)

- [ ] The hosted zone with its NS and SOA records
- [ ] The nameserver settings at the registrar (blur login and personal details)
- [ ] `dig NS` / `nslookup` output showing the Route 53 nameservers
- [ ] The ACM certificate with status **Issued** for `<domain>` and `*.<domain>`
- [ ] The result of the temporary TXT record test

## Questions

1. What is the difference between a *registrar* and *DNS hosting*? In this assignment, who runs each?
2. Why does deleting and re-creating the hosted zone break your domain?
3. ACM uses a CNAME record for DNS validation. What does that record prove, and what happens if it is deleted?
4. Why does `app.<domain>` point to the ALB with an *alias* record rather than a CNAME? (Hint: think about the *zone apex* and query cost.)

➡️ Next: [Level 1 — DynamoDB + Lambda + API Gateway](level-1-dynamodb-lambda-apigw.md). Level 2 uses this domain for `api.<domain>`.
