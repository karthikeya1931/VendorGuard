# Transactional application email

An email is queued in the same transaction as the completed run and eligible
vendor write, then dispatched by SMTP after commit. Email failure does not change
the decision. The message includes outcome, application reference, version,
correction instructions and a private resume token for portal submissions.
The token is supplied in memory, never saved in the outbox body. No attachments,
bank details or other vendors' identities are emailed.

## Configure locally

Set these in ignored .env and restart the app:

~~~dotenv
EMAIL_ENABLED=true
SMTP_HOST=
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_FROM=
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_TIMEOUT_SECONDS=10
VENDORGUARD_URL=http://127.0.0.1:8504/
~~~

Use settings and SMTP credentials authorized by your provider. Do not paste
passwords into chat. TLS uses certificate validation; security supports starttls
or ssl (normally port 465). OAuth-only SMTP is not implemented. A localhost link
works only on the demo computer; remote users need an approved deployed URL.

Use a recipient address you control for a real test, retaining fictional company
documents. Reserved .example/.invalid/.test and example.com/org/net addresses are
deliberately not sent to. No live email has been verified yet.

## Status and reliability

- pending/not_configured: no attempt; configuration is required.
- demo_address: reserved synthetic address, deliberately no attempt.
- sending: attempt claimed; after a process crash acceptance may be uncertain.
- accepted: SMTP server accepted it, not proof of inbox delivery.
- failed: connection, authentication or explicit SMTP rejection failed.
- unknown: connection interrupted during send; do not automatically resend.

One bounded attempt is made. Repeated clicks do not resend accepted, failed or
uncertain messages. An unconfigured queued message can be attempted after setup
when its original submission is retried. The database claim prevents concurrent
duplicate sends. SMTP does not guarantee exactly-once delivery; uncertain sends
require operator investigation. In-app messages and the on-screen application
reference remain available independently.
