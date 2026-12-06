# Running the own sending engine (direct-to-MX)

The own engine delivers mail straight to each recipient's mail server, with no relay such as Resend in between.
It needs infrastructure a laptop or most home networks cannot provide. Keep the relay configured as a fallback.

## 1. Server requirements
- A VPS with a **dedicated static IPv4** and **outbound port 25 open** (many clouds block it by default; ask the host to unblock it).
- The `/api/v1/domains/readiness/direct` endpoint (the "Run checks" button on Sending Domains) tests all of the below.

## 2. DNS for the server
| Record | Value |
|---|---|
| `A` for `mx.yourdomain.com` | the server's IP |
| **Reverse DNS (PTR)** of the IP | `mx.yourdomain.com` (set at your VPS host, not your DNS provider) |
| `A`/`MX` for the bounce domain, e.g. `bounces.yourdomain.com` | MX -> `mx.yourdomain.com` |

## 3. Environment (`backend/.env`)
```
DIRECT_ENABLED=true
DIRECT_HELO_HOSTNAME=mx.yourdomain.com
DIRECT_SOURCE_IP=<server ip>
DIRECT_RETURN_PATH_DOMAIN=bounces.yourdomain.com
INBOUND_SMTP_HOST=0.0.0.0
INBOUND_SMTP_PORT=25          # or 2525 behind a port-25 forwarder
DIRECT_FALLBACK_TO_RELAY=true # relay (BULK_SMTP_*) takes over when delivery cannot connect
EMAIL_MODE=production
```
Bounce notices arrive at per-message addresses `b+<email id>@bounces.yourdomain.com`; the built-in receiver
(`app/inbound_smtp.py`, started with the API) records them and suppresses hard-bounced addresses.

## 4. Per customer domain
1. Add and verify the domain (SPF, DKIM, DMARC) under **Sending Domains**.
2. SPF must authorise the server: `v=spf1 ip4:<server ip> ~all` (merge with any existing record).
3. Set **Delivery engine** to *Own engine* and press **Start warm-up**.

## 5. Warm-up
A new IP/domain has no reputation. Daily volume per domain ramps automatically (20, 40, 200, 500, 1k, 2k, 5k, 10k, 25k, 50k per day
over about six weeks). OTPs and other transactional mail are never held back. Watch bounce and complaint rates on **Email Logs**; the platform
pauses a workspace's campaigns if bounces climb too high. Keep complaint rate under 0.3% and bounce rate under 5%.

## 6. Before sending real mail
- Send a test to a Gmail and an Outlook address and check "Show original": SPF, DKIM and DMARC should all say PASS.
- Check the IP on https://mxtoolbox.com/blacklists.aspx.
- Never send to purchased lists. Include a working unsubscribe (added automatically to bulk mail).
