# Request protection (staging preparation)

The optional RequestBodyLimit ASGI wrapper is not installed in the application yet. Test it with the actual multipart parser and middleware stack before activation. A reverse proxy must enforce body limits before forwarding, including chunked requests. The legacy 30-file endpoint may need up to 320 MiB including multipart overhead; bulk chunks should have a separate smaller limit (32 MiB payload plus overhead). Logical batches are not single HTTP requests.

Before launch configure proxy request rate and concurrency limits, authenticated account quotas, upload timeouts, trusted proxy configuration, and shared limits across workers. Return 429 for rate exhaustion and 413 for excessive bodies. Exempt payment webhooks from inappropriate user limits while retaining signature verification and body caps. Do not log tokens or resume contents. Test concurrent users and interrupted uploads. No rate limiter is activated by this batch.
