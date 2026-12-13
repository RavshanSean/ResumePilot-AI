FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /parser

RUN groupadd -g 10002 parser && \
    useradd -u 10002 -g parser parser

COPY backend/requirements.txt /tmp/requirements.txt

RUN pip install --no-cache-dir -r /tmp/requirements.txt

USER 10002:10002

COPY --chown=10002:10002 backend/app/parser_logic.py /parser/parser_logic.py
COPY --chown=10002:10002 security/parser/server.py /parser/server.py
CMD ["python", "/parser/server.py"]
