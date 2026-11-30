import pytest
from app.bulk_sessions import create_session
from app.bulk_ingestion import register_chunk


def test_chunk_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_DATABASE', str(tmp_path / 'bulk.sqlite'))
    sid = create_session('owner', [10] * 31)['session_id']
    with pytest.raises(LookupError):
        register_chunk('other', sid, 0, [10] * 30)
    with pytest.raises(ValueError):
        register_chunk('owner', sid, 0, [11] * 30)
    with pytest.raises(ValueError):
        register_chunk('owner', sid, 2, [10])
    assert register_chunk('owner', sid, 1, [10])
    assert register_chunk('owner', sid, 0, [10] * 30)
    assert not register_chunk('owner', sid, 0, [10] * 30)
