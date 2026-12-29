# SMTP notification configuration

Notifications are persisted with the decision; authenticated SMTP is attempted only after commit. Email failure never reverses approval. SMTP acceptance is not proof of inbox delivery. No live email test was performed in this release.

## Gmail local demonstration

1. Use a demonstration Gmail account you control and enable Google Account **2-Step Verification**.
2. In Account security, create an **App password** for VendorGuard. Use the generated app password, not your normal password. Availability depends on account/admin policy. Do not disable account security if unavailable.
3. Privately configure the ignored root `.env`:

```dotenv
EMAIL_ENABLED=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=your-demo-account@gmail.com
SMTP_PASSWORD=YOUR_PRIVATE_APP_PASSWORD
EMAIL_FROM=your-demo-account@gmail.com
PROCUREMENT_CONTACT_EMAIL=your-demo-account@gmail.com
PUBLIC_APP_URL=http://localhost:8501
SMTP_TIMEOUT_SECONDS=10
```

4. Obtain explicit approval for the exact test recipient before enabling email. Then set EMAIL_ENABLED=true, restart the server, and submit using that approved recipient. Reserved example/test addresses are deliberately not mailed. Launch tasks can override EMAIL_ENABLED=false; environment values take precedence over `.env`. Set `$env:EMAIL_ENABLED='true'` only for the approved session if necessary.
5. Check authorized procurement email audit, then independently confirm receipt and check spam. Do not repeatedly create vendor applications as an email retry mechanism.
6. Known failed delivery: correct configuration and use Procurement dashboard -> Email delivery audit and retries. Maximum three transport attempts per notification. Accepted, sending and uncertain sends are not resent automatically or through this retry control.

SSL alternative: SMTP_PORT=465 and SMTP_SECURITY=ssl. SMTP_FROM and VENDORGUARD_URL remain legacy fallback aliases; prefer EMAIL_FROM and PUBLIC_APP_URL.

Save the private resume token from the portal; it is no longer emailed. Tracking URLs contain no token/query credentials. Never put actual passwords in chat, screenshots or Git.

Primary references: [Google App passwords](https://support.google.com/accounts/answer/185833), [Gmail SMTP TLS/ports](https://developers.google.com/workspace/gmail/imap/imap-smtp), [Workspace app configuration](https://knowledge.workspace.google.com/admin/gmail/send-email-from-a-printer-scanner-or-app).

## Render

Use a **paid web service** for SMTP on 465/587. Render blocks these outbound ports on free web services: [official outbound restrictions](https://render.com/docs/outbound-connections). Free SMTP deployment is not supported by this integration.

After deployment approval, set the same variables in Render Environment. PUBLIC_APP_URL must be the actual HTTPS application URL. Store SMTP_PASSWORD privately, not in render.yaml. The Blueprint defaults EMAIL_ENABLED=false; enable only after recipient approval. Restart/redeploy for configuration changes. Keep the paid persistent disk for outbox, notifications and attempt history; ephemeral storage provides no persistence guarantee.

## Docker

Compose defaults email off independently of local configuration. Set DEPLOY_EMAIL_ENABLED=true only for an approved test. Supply SMTP settings privately; no credentials are embedded in the image.

## Reliability limits

One synchronous bounded SMTP attempt follows each committed run. Persistent claims and stable Message-ID prevent ordinary rerun/replay duplicates. In-app notifications survive failure. Every actual attempt is audited. A crash during sending remains uncertain and is not resent, avoiding potential duplicates. SMTP does not guarantee exactly-once inbox delivery.

There is no background worker, scheduled retry, bounce processing, delivery webhook or inbox confirmation. Procurement can explicitly retry failed/not-configured notifications, at most three actual attempts. Existing historical outbox entries retain their original template; revised safe templates apply to new events.
