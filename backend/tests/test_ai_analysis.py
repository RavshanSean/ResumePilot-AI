import json
import io
import pytest
from app.ai_analysis import analyze_evidence
from app.openai_provider import ProviderError


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_OPENAI', '1')
    monkeypatch.setenv('OPENAI_API_KEY', 'fake-test-key')
    monkeypatch.setenv('RESUMEPILOT_OPENAI_MODEL', 'test-model')


def transport_for(result):
    def transport(request, timeout):
        assert timeout == 30
        return io.BytesIO(json.dumps({'choices': [{'message': {'content': json.dumps(result)}}]}).encode())
    return transport


def test_valid_evidence(configured):
    result = {'evidence': [{'requirement': 'Python', 'quote': 'Built Python tools'}]}
    assert analyze_evidence('Python required', 'Built Python tools', transport=transport_for(result)) == result


@pytest.mark.parametrize('item', [
    {'requirement': 'Python', 'quote': 'Invented experience'},
    {'requirement': 'Java', 'quote': 'Built Python tools'},
])
def test_unsupported_evidence(configured, item):
    with pytest.raises(ValueError):
        analyze_evidence('Python required', 'Built Python tools', transport=transport_for({'evidence': [item]}))


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_OPENAI', raising=False)
    def forbidden(*args, **kwargs):
        pytest.fail('Disabled provider attempted network access')
    with pytest.raises(ProviderError):
        analyze_evidence('Python', 'Python', transport=forbidden)
