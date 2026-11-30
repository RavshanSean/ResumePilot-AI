import pytest
from app.bulk_sessions import create_session
from app.bulk_storage import store_chunk
from app.temporary_storage import read_resume
from test_async_failure_recovery import environment


def test_chunk_storage(environment):
    _, uid, _, _ = environment
    sid = create_session(uid, [3, 4])['session_id']
    uploads = [('a.pdf', b'abc'), ('b.docx', b'defg')]
    with pytest.raises(LookupError):
        store_chunk('other', sid, 0, uploads)
    with pytest.raises(ValueError):
        store_chunk(uid, sid, 0, [('a.pdf', b'x')])
    ids = store_chunk(uid, sid, 0, uploads)
    assert [read_resume(uid, fid) for fid in ids] == uploads
    with pytest.raises(ValueError):
        store_chunk(uid, sid, 0, uploads)
