import pytest
from app.bulk_sessions import create_session
from app.bulk_storage import store_chunk
from app.bulk_completion import upload_status
from test_async_failure_recovery import environment


def test_readiness_and_expiry(environment):
    _, uid, _, _ = environment
    session = create_session(uid, [3])['session_id']
    assert upload_status(uid, session) == {'file_count': 1, 'uploaded_count': 0, 'ready': False}
    with pytest.raises(LookupError):
        upload_status('other-owner', session)
    store_chunk(uid, session, 0, [('resume.pdf', b'abc')])
    assert upload_status(uid, session)['ready'] is True
    assert upload_status(uid, session, now=10**12)['ready'] is False
