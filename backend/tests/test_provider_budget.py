import pytest
from concurrent.futures import ThreadPoolExecutor
from app.provider_budget import reserve_provider_attempt
from app import openai_provider


def test_concurrent_cap(tmp_path, monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_DATABASE', str(tmp_path / 'budget.sqlite'))
    monkeypatch.setenv('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', '3')
    def attempt(_):
        try:
            reserve_provider_attempt()
            return True
        except RuntimeError:
            return False
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(attempt, range(12))) == 3
    with pytest.raises(RuntimeError, match='exhausted'):
        reserve_provider_attempt()


def test_missing_budget_blocks_network(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_OPENAI', '1')
    monkeypatch.setenv('OPENAI_API_KEY', 'fake')
    monkeypatch.setenv('RESUMEPILOT_OPENAI_MODEL', 'fake')
    monkeypatch.delenv('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', raising=False)
    calls = []
    monkeypatch.setattr(openai_provider.urllib.request, 'urlopen', lambda *a, **k: calls.append(a))
    with pytest.raises(openai_provider.ProviderError):
        openai_provider.analyze_json('Python', 'Python')
    assert not calls
