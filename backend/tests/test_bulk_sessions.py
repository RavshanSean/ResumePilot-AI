import pytest
from app.bulk_sessions import create_session, get_session


def test_persistent_owner_scoped_session(tmp_path, monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_DATABASE', str(tmp_path / 'bulk.sqlite'))
    session = create_session('owner', [1024] * 1001)
    assert session['file_count'] == 1001
    assert len(session['chunks']) == 34
    assert get_session('owner', session['session_id']) == session
    assert get_session('other', session['session_id']) is None


def test_invalid_session(tmp_path, monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_DATABASE', str(tmp_path / 'bulk.sqlite'))
    with pytest.raises(ValueError):
        create_session('owner', [0])
    with pytest.raises(ValueError):
        create_session('', [1])
