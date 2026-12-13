import pytest
from app.provider_budget import reserve_provider_attempt


@pytest.fixture
def budget(tmp_path, monkeypatch):
    settings = {
        "RESUMEPILOT_DATABASE": str(tmp_path / "financial.sqlite"),
        "RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT": "100",
        "RESUMEPILOT_PAID_AI_STOP": "0",
        "RESUMEPILOT_BUDGET_MODEL": "test-model",
        "RESUMEPILOT_OPENAI_CALL_CEILING_MICROUSD": "100",
        "RESUMEPILOT_OPENAI_DAILY_MICROUSD": "1000",
        "RESUMEPILOT_OPENAI_MONTHLY_MICROUSD": "10000",
    }
    for key, value in settings.items():
        monkeypatch.setenv(key, value)
    return {"model": "test-model"}


def test_daily_financial_limit(budget, monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_OPENAI_DAILY_MICROUSD", "200"
    )
    reserve_provider_attempt(budget)
    reserve_provider_attempt(budget)
    with pytest.raises(RuntimeError, match="Financial reservation"):
        reserve_provider_attempt(budget)


def test_monthly_financial_limit(budget, monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_OPENAI_MONTHLY_MICROUSD", "200"
    )
    reserve_provider_attempt(budget)
    reserve_provider_attempt(budget)
    with pytest.raises(RuntimeError, match="Financial reservation"):
        reserve_provider_attempt(budget)


def test_emergency_shutdown(budget, monkeypatch):
    monkeypatch.setenv("RESUMEPILOT_PAID_AI_STOP", "1")
    with pytest.raises(RuntimeError, match="Paid AI stopped"):
        reserve_provider_attempt(budget)


def test_unapproved_model(budget):
    with pytest.raises(RuntimeError, match="Unapproved budget model"):
        reserve_provider_attempt({"model": "unknown-model"})


def test_exact_budget_boundary(budget, monkeypatch):
    monkeypatch.setenv(
        "RESUMEPILOT_OPENAI_DAILY_MICROUSD", "100"
    )
    reserve_provider_attempt(budget)
    with pytest.raises(RuntimeError, match="Financial reservation"):
        reserve_provider_attempt(budget)
