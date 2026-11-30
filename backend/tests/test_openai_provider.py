import io
import json
import pytest
from app.openai_provider import analyze_json, ProviderError


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_OPENAI', raising=False)
    with pytest.raises(ProviderError, match='disabled'):
        analyze_json('Python', 'Resume', transport=lambda *a, **k: pytest.fail('Network called'))


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_OPENAI', '1')
    monkeypatch.setenv('OPENAI_API_KEY', 'fake-test-key')
    monkeypatch.setenv('RESUMEPILOT_OPENAI_MODEL', 'test-model')


def test_mock_response(configured):
    def transport(request, timeout):
        assert timeout == 30
        assert request.full_url == 'https://api.openai.com/v1/chat/completions'
        assert json.loads(request.data)['model'] == 'test-model'
        return io.BytesIO(json.dumps({'choices': [{'message': {'content': '{"evidence": []}'}}]}).encode())
    assert analyze_json('Python', 'Resume', transport=transport) == {'evidence': []}


def test_invalid_response(configured):
    with pytest.raises(ProviderError):
        analyze_json('Python', 'Resume', transport=lambda *a, **k: io.BytesIO(b'bad'))


def test_timeout(configured):
    def transport(*a, **k):
        raise TimeoutError('private details')
    with pytest.raises(ProviderError, match='^OpenAI analysis failed.$'):
        analyze_json('Python', 'Resume', transport=transport)
