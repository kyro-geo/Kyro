# Email sending domain (Resend, SPF, DKIM, DMARC)

Kyro sends billing emails (D-079) and the weekly email (D-083, D-084) through Resend. Nothing is sent until the team does the steps below and stores the values by name (Q-019). Never paste a key or secret in chat, an issue or a pull request.

## 1. Verify the sending domain in Resend
Use a subdomain, so that a sending problem never touches the team's own mailboxes. For example, use `mail.<domain>`.

1. In Resend, open Domains > Add domain and enter the subdomain.
2. Add the DNS records Resend shows at the domain's DNS host, exactly as shown:
   - **SPF:** a `TXT` record on the bounce subdomain Resend names, which includes Resend's servers, and its `MX` record for bounces.
   - **DKIM:** the `TXT` record(s) with Resend's public key, on the selector Resend names.
3. Wait until Resend shows the domain as **Verified**. DNS can take up to 48 hours.

## 2. Add DMARC
Add a `TXT` record on `_dmarc.<domain>`. Start in monitoring mode:

```
v=DMARC1; p=none; rua=mailto:<team address for reports>; adkim=r; aspf=r
```

After two weeks of clean reports with no failures from Kyro's mail, change `p=none` to `p=quarantine`. Gmail and Yahoo require SPF, DKIM, DMARC and one-click unsubscribe for bulk senders; Kyro sends the `List-Unsubscribe` and `List-Unsubscribe-Post` headers on every weekly email.

## 3. Store the values (server and staging environments only)
| Name | Value |
|---|---|
| `RESEND_API_KEY` | A Resend API key with **sending access** only, limited to the verified domain. |
| `EMAIL_FROM` | An address on the verified domain, for example `Kyro <hello@mail.<domain>>`. |
| `EMAIL_TOKEN_KEY` | A long random string, for example from `python -c "import secrets; print(secrets.token_urlsafe(48))"`. It signs the unsubscribe links. Changing it voids every link already sent, so change it only if it leaked. |
| `RESEND_WEBHOOK_SECRET` | The signing secret of the webhook in step 4 (`whsec_...`). |
| `SITE_URL` | The public address of the web app. The links in emails point there. |

Use different keys for staging and production.

## 4. Bounces and complaints webhook
In Resend, open Webhooks > Add endpoint:
- **URL:** `<API_URL>/api/webhooks/resend`.
- **Events:** `email.bounced` and `email.complained`.

Copy the signing secret into `RESEND_WEBHOOK_SECRET`. A permanent bounce or a spam complaint stops every non-billing email to that address until the customer changes it. A temporary bounce changes nothing.

## 5. Check it works
1. Sign in on staging with a test account on a paid plan or the trial.
2. Confirm the email: a payment in Stripe test mode sends a receipt.
3. Look at the received email's headers: `spf=pass`, `dkim=pass` and `dmarc=pass` must be shown.
4. In Resend, send a test to `bounced@resend.dev`. The webhook must answer 200, and the account's Settings > Notifications must show the bounce notice.

## When something goes wrong
- **An alert `billing_email_failed` or `weekly_email_failed`:** the email gave up after its retries. The alert's code says why, for example `resend_403` (key or domain) or `resend_422` (sender address). Fix the setting. The next emails are sent normally; the failed one is not sent again.
- **Emails stopped for every customer:** check that the domain is still verified in Resend and that the DNS records were not removed.
- **A customer says they are no longer getting emails:** Settings > Notifications shows whether their address bounced or complained. Changing the email address clears it.
