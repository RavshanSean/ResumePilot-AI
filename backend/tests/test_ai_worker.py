import pytest
from app import ai_worker


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_AI_WORKER', raising=False)
    with pytest.raises(RuntimeError, match='disabled'):
        ai_worker.process_one(None)


def test_mocked_pipeline(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_AI_WORKER', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_OPENAI', '1')
    claim = {'request_id': 'test'}
    monkeypatch.setattr(ai_worker, 'execute_one', lambda processor, lease_seconds: (claim, processor('Python', [('cv.pdf', b'Python')])))
    monkeypatch.setattr(ai_worker, 'analyze_evidence', lambda req, text, transport: {'evidence': [{'requirement': req, 'quote': text}]})
    settled = []
    def persist(c, results):
        settled.append((c, results))
        return True
    monkeypatch.setattr(ai_worker, 'persist_success', persist)
    assert ai_worker.process_one(lambda name, data: data.decode()) is True
    assert settled == [(claim, [{'evidence': [{'requirement': 'Python', 'quote': 'Python'}]}])]
