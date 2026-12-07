import pytest
from app.provider_smoke import smoke


def test_smoke_requires_confirmation():
    with pytest.raises(RuntimeError):
        smoke(analyze=lambda *_: pytest.fail('Unexpected call'))


def test_smoke_budget_and_single_invocation(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_OPENAI', '1')
    monkeypatch.setenv('OPENAI_API_KEY', 'synthetic-key')
    monkeypatch.setenv('RESUMEPILOT_OPENAI_MODEL', 'synthetic-model')
    monkeypatch.delenv('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', raising=False)
    calls = []
    def fake(*args):
        calls.append(args)
    with pytest.raises(RuntimeError):
        smoke(confirmed=True, analyze=fake)
    assert not calls
    monkeypatch.setenv('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', '1')
    smoke(confirmed=True, analyze=fake)
    assert calls == [('Python', 'Synthetic candidate fixture. Experience: Python.')]
