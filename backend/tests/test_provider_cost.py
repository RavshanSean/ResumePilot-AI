import pytest
from app.provider_cost import (
    APPROVED_MODEL, CALL_CEILING_MICROUSD, MAX_INPUT_TOKENS_ESTIMATE,
    MAX_OUTPUT_TOKENS, MAX_MESSAGE_BYTES, InputCostLimitError,
    estimate_microusd, validate_paid_payload, verify_paid_usage,
)
from app.provider_budget import reserve_provider_attempt
from app import openai_provider


def approved_payload(text="Synthetic Python resume"):
    return {
        "model": APPROVED_MODEL,
        "messages": [{"role": "system", "content": "Return JSON."},
                     {"role": "user", "content": text}],
        "response_format": {"type": "json_object"},
        "max_completion_tokens": MAX_OUTPUT_TOKENS,
        "reasoning_effort": "none", "service_tier": "default", "store": False,
    }


def test_full_envelope_fits_ceiling():
    assert estimate_microusd(MAX_INPUT_TOKENS_ESTIMATE, MAX_OUTPUT_TOKENS) == 3857
    assert estimate_microusd(MAX_INPUT_TOKENS_ESTIMATE, MAX_OUTPUT_TOKENS) <= CALL_CEILING_MICROUSD
    assert validate_paid_payload(approved_payload()) < CALL_CEILING_MICROUSD


@pytest.mark.parametrize("text", ["x"*MAX_MESSAGE_BYTES, "😀"*6000])
def test_utf8_envelope_rejection(text):
    with pytest.raises(InputCostLimitError):
        validate_paid_payload(approved_payload(text))


@pytest.mark.parametrize("change", [
    {"model": "other-model"}, {"service_tier": "fast"},
    {"reasoning_effort": "high"}, {"max_completion_tokens": 1501},
    {"max_completion_tokens": True}, {"n": 2}, {"tools": []},
    {"store": True}, {"response_format": {"type": "text"}},
])
def test_disallowed_settings(change):
    with pytest.raises(RuntimeError):
        validate_paid_payload({**approved_payload(), **change})


def test_usage_is_reconciled_before_success():
    payload = approved_payload()
    assert verify_paid_usage({"prompt_tokens": 1000, "completion_tokens": 100,
                              "total_tokens": 1100}, payload) == 193
    for bad in (None, {}, {"prompt_tokens": -1, "completion_tokens": 3},
                {"prompt_tokens": MAX_INPUT_TOKENS_ESTIMATE+1, "completion_tokens": 0},
                {"prompt_tokens": 30, "completion_tokens": 1501},
                {"prompt_tokens": 30, "completion_tokens": 4, "total_tokens": 999}):
        with pytest.raises(ValueError):
            verify_paid_usage(bad, payload)


@pytest.fixture
def configured(tmp_path, monkeypatch):
    settings = {
        "RESUMEPILOT_DATABASE": str(tmp_path / "cost.sqlite"),
        "RESUMEPILOT_DATABASE_ENGINE": "sqlite",
        "RESUMEPILOT_ENABLE_OPENAI": "1",
        "OPENAI_API_KEY": "fake",
        "RESUMEPILOT_OPENAI_MODEL": APPROVED_MODEL,
        "RESUMEPILOT_BUDGET_MODEL": APPROVED_MODEL,
        "RESUMEPILOT_PAID_AI_STOP": "0",
        "RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT": "3",
        "RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD": "4000",
        "RESUMEPILOT_OPENAI_DAILY_MICROUSD": "12000",
        "RESUMEPILOT_OPENAI_MONTHLY_MICROUSD": "12000",
    }
    for name, value in settings.items():
        monkeypatch.setenv(name, value)


def test_oversize_never_contacts_provider_or_reserves(configured, monkeypatch):
    monkeypatch.setattr(openai_provider.urllib.request, "urlopen",
                        lambda *a, **k: pytest.fail("Provider contacted"))
    with pytest.raises(InputCostLimitError):
        openai_provider.analyze_json("Python", "X"*25000)
    for _ in range(3):
        reserve_provider_attempt(approved_payload())
    with pytest.raises(RuntimeError):
        reserve_provider_attempt(approved_payload())


def test_under_reservation_never_contacts_provider(configured, monkeypatch):
    monkeypatch.setenv("RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD", "3999")
    monkeypatch.setattr(openai_provider.urllib.request, "urlopen",
                        lambda *a, **k: pytest.fail("Provider contacted"))
    with pytest.raises(openai_provider.ProviderError):
        openai_provider.analyze_json("Python", "Python")


def test_worker_input_limit_does_not_stop_other_resumes(monkeypatch):
    from app import ai_worker
    monkeypatch.setenv("RESUMEPILOT_ENABLE_AI_WORKER", "1")
    monkeypatch.setenv("RESUMEPILOT_ENABLE_OPENAI", "1")
    monkeypatch.delenv("RESUMEPILOT_ENABLE_POST_COMPLETION", raising=False)
    claim = {"request_id": "test"}
    uploads = [("long.pdf", b"long"), ("ok.pdf", b"Python")]
    results = []
    def analyze(requirements, text, **kwargs):
        if text == "long":
            raise InputCostLimitError("Too long")
        return {"evidence": []}
    monkeypatch.setattr(ai_worker, "analyze_evidence", analyze)
    monkeypatch.setattr(ai_worker, "execute_one",
                        lambda processor, lease_seconds: (claim, processor("Python", uploads)))
    monkeypatch.setattr(ai_worker, "persist_outcomes",
                        lambda c, outcomes: results.extend(outcomes) or True)
    assert ai_worker.process_one(lambda name, data: data.decode(), stop_on_provider_failure=True)
    assert results == [{"error": "analysis_failed"}, {"result": {"evidence": []}}]

def test_sync_oversize_never_contacts_provider(configured, monkeypatch):
    import asyncio
    import httpx
    from app import matcher
    monkeypatch.setattr(matcher, "AI_PROVIDER", "openai")
    monkeypatch.setattr(matcher, "OPENAI_MODEL", APPROVED_MODEL)
    monkeypatch.setattr(matcher, "_openai_requests", 0)
    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda *a, **k: pytest.fail("Provider contacted"))
    with pytest.raises(matcher.MatchingError, match="size limit"):
        asyncio.run(matcher.match_resume("Python", "x"*25000))
    assert matcher._openai_requests == 0
