# Identity and customer data

Authentication, resource ownership checks and private storage work together
to protect uploaded resumes. Do not rely on a hidden frontend element as
an authorization control: the API must independently check the caller.

Keep service credentials, session tokens, applicant documents, extracted
text, backups and private operating notes out of the public repository.
Do not put Stripe or OpenAI secret keys in browser configuration or
frontend bundles. Store server secrets outside the checkout with restricted
filesystem access.

## Acceptance cases

- Anonymous callers cannot access protected analysis or saved documents.
- A signed-in user cannot read or delete a different user's files.
- Invalidated or expired sessions are denied.
- Logs and support diagnostics omit credentials and resume contents.
- Production configuration does not enable any test authentication bypass.

Retention and deletion behavior must be stated accurately to customers.
Verify how temporary files, saved originals, queued deletions and backups
are handled; deleting a database entry alone does not establish that every
copy of a document has been removed.

## Account email readiness

Verification and password recovery screens and backend routes exist, but
production delivery is a separate dependency. Configure the authorized
server-side SMTP service, canonical HTTPS URL and sender authentication.
Test delivery, link routing, expiration, reuse prevention and request
cooldown with synthetic accounts. Failed delivery must not be reported as
successful verification.

Do not use browser-side credentials for account recovery. Keep account
tokens out of diagnostics, and ensure password recovery and support
messages do not disclose account existence or applicant information
unnecessarily. See [frontend acceptance](frontend-acceptance.md).
