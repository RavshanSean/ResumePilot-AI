import pytest
from app import bulk_analysis as module


def test_invalid_requirements():
    with pytest.raises(ValueError):
        next(module.iter_analysis_chunks('owner', 'session', ' '))


def test_incomplete_upload(monkeypatch):
    monkeypatch.setattr(module, 'initialize_bulk_sessions', lambda: None)
    monkeypatch.setattr(module, 'upload_status', lambda *args: {'ready': False})
    with pytest.raises(ValueError, match='incomplete'):
        next(module.iter_analysis_chunks('owner', 'session', 'Python'))


def test_owner_lookup_failure(monkeypatch):
    monkeypatch.setattr(module, 'initialize_bulk_sessions', lambda: None)
    def unavailable(*args):
        raise LookupError('Session unavailable.')
    monkeypatch.setattr(module, 'upload_status', unavailable)
    with pytest.raises(LookupError):
        next(module.iter_analysis_chunks('other', 'session', 'Python'))
