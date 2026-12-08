# Local bulk integration

Start with `docker compose -f compose.staging.yaml -f compose.integration.yaml up --build -d`.
Use synthetic resumes only. The existing trial balance is five credits. Upload and schedule, then inspect progress. No paid worker is started. The normal Analyze button remains the legacy workflow.

To run a bounded live worker later, configure an approved model, API key and daily attempt cap in your shell (never commit secrets). Run only after reviewing the provider privacy terms and obtaining explicit approval for paid processing:

```bash
export RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT=5
# Set OPENAI_API_KEY and RESUMEPILOT_OPENAI_MODEL privately first.
docker compose -f compose.staging.yaml -f compose.integration.yaml exec \
  -e OPENAI_API_KEY -e RESUMEPILOT_OPENAI_MODEL -e RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT \
  -e RESUMEPILOT_ENABLE_OPENAI=1 -e RESUMEPILOT_ENABLE_AI_WORKER=1 \
  -e RESUMEPILOT_ENABLE_WORKER_LOOP=1 backend \
  python -m app.worker_cli --confirm-live --max-jobs 1 --max-idle 1
```

This is a request cap, not a dollar cap. Review saved history, folders and originals manually. All candidates initially enter Needs Review. No automatic rejection. Queue inputs expire after 24 hours; interrupted jobs need controlled recovery. Production worker supervision, full-batch credit reservation, payment integration and real scale validation remain outstanding. Do not use real candidate data in staging.
