import pytest
from app import post_completion as post


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_POST_COMPLETION', raising=False)
    post.synchronize_completed({})


def test_opt_in(monkeypatch):
    calls = []
    monkeypatch.setenv('RESUMEPILOT_ENABLE_POST_COMPLETION', '1')
    monkeypatch.delenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', raising=False)
    monkeypatch.setattr(post, 'sync_completed_job', lambda *args: calls.append(('folder', args)))
    monkeypatch.setattr(post, 'sync_originals', lambda *args: calls.append(('archive', args)))
    claim = {'user_id': 'u', 'request_id': 'r'}
    post.synchronize_completed(claim)
    assert calls == [('folder', ('u', 'r'))]
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', '1')
    post.synchronize_completed(claim)
    assert calls[-2:] == [('folder', ('u', 'r')), ('archive', ('u', 'r'))]


def test_failure_propagates(monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_POST_COMPLETION', '1')
    def fail(*args):
        raise OSError('storage unavailable')
    monkeypatch.setattr(post, 'sync_completed_job', fail)
    with pytest.raises(OSError):
        post.synchronize_completed({'user_id': 'u', 'request_id': 'r'})
