# Docker staging and private preview

## Local development

Run `docker compose -f compose.staging.yaml up --build -d` and open
http://localhost:8080. This is local-only staging, with paid processing and
checkout disabled. Stop with `docker compose -f compose.staging.yaml down`;
do not add `-v` when retaining data.

Verify that the frontend uses relative `/api` URLs. No provider or payment
credentials are passed by the base staging overlay. The legacy Ollama path
is not configured by this file.

## Private server preview

The server preview layers security, PostgreSQL, storage, hardening and
provider settings over staging. Use the reviewed
[preview compose wrapper](scripts/vps_preview_compose.sh) on the server.
Do not substitute the base staging command or expose container ports to
make remote testing easier.

The deployed preview supports library and bulk workflow testing using
synthetic documents. Payments and continuous paid workers remain disabled.
Customer support delivery is also feature-gated. A private preview is
distinct from a public release, even when the domain and HTTPS exist.

When changing a backend-only file, rebuild and restart only the backend
with dependencies preserved where appropriate. Check health, the changed
workflow, and safety flags after the change. Persistent volumes are not
inherently encrypted; see [storage security](STORAGE_SECURITY.md).
