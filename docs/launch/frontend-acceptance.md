# Customer frontend acceptance

Retain the existing approved interface while repairing actual workflow
failures. A rendered button or a passing frontend build is not proof
that its complete backend workflow works on the deployed server.

## Account flows

- [ ] Register, sign in, reload, restore the session and sign out.
- [ ] Request an email verification and deliver a real one-time link.
- [ ] Complete verification, confirm updated account state, and reject
  expired or reused links.
- [ ] Request and complete a password reset; test invalid and expired tokens.
- [ ] Verify rate limits, cooldown behavior and appropriate messages.

Verification already calls the backend. Its production SMTP delivery
and resend behavior still need acceptance; do not replace that endpoint
with a decorative notification or a false success message.

## Recruiter workspace

- [ ] Exercise job requirements and single and bulk PDF/DOCX uploads.
- [ ] Verify invalid-document and partial-failure feedback.
- [ ] Observe queued progress, completion and credit settlement.
- [ ] Move candidates between review folders, save and remove records.
- [ ] Download originals and verify history, retention and deletion.
- [ ] Verify navigation, empty/loading/error states and mobile browsers.

## Customer services

- [ ] Submit a support ticket, verify persistence and authorized replies.
- [ ] Test credit purchases using the isolated Stripe sandbox.
- [ ] Verify honest disabled states while payment and support delivery
  are feature-gated; never enable live payments merely to test a button.

Use synthetic documents and test accounts. Record acceptance in private
operating notes and repeat affected cases after deployment.
