from app import ai_worker


def test_partial_worker(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_AI_WORKER', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_OPENAI', '1')
    claim = {'request_id': 'test'}
    uploads = [('ok.pdf', b'Python'), ('bad.pdf', b''), ('last.pdf', b'Python')]
    monkeypatch.setattr(ai_worker, 'execute_one', lambda processor, lease_seconds: (claim, processor('Python', uploads)))
    calls = []
    def analyze(req, text, transport):
        calls.append(text)
        return {'evidence': []}
    monkeypatch.setattr(ai_worker, 'analyze_evidence', analyze)
    saved = []
    monkeypatch.setattr(ai_worker, 'persist_outcomes', lambda c, r: saved.append((c,r)) or True)
    assert ai_worker.process_one(lambda name, data: data.decode())
    assert calls == ['Python', 'Python']
    assert saved == [(claim, [{'result': {'evidence': []}}, {'error': 'analysis_failed'}, {'result': {'evidence': []}}])]
