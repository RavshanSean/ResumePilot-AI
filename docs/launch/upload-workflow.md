# Resume upload workflow

Resume processing involves untrusted documents. The application validates
file structure and configured limits, scans uploads, and delegates text
extraction to the parser. Analysis proceeds using extracted evidence rather
than executable document contents.

Bulk sessions allow a client to submit chunks instead of relying on an
unbounded single upload. The server determines readiness before scheduling
jobs. Original files and their metadata must stay associated with the
correct owner and job even when filenames repeat.

## Operator acceptance

Use synthetic document fixtures rather than real applicant resumes.

- Verify valid PDF and DOCX uploads and an unsupported file.
- Verify a malformed document, duplicate filenames and an oversized upload.
- Verify that a failed chunk does not create a falsely ready session.
- Confirm the scanner has current signatures before allowing customer work.
- Verify parser isolation and that an unauthorized user cannot fetch
  another user's original.
- Run an isolated bulk regression with many inputs to exercise scheduling.

A large synthetic batch is a correctness check, not a guarantee of sustained
production throughput. Inspect the deployed resource and storage limits
before advertising a maximum customer batch size.
