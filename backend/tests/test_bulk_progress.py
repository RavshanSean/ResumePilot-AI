import pytest
from app.bulk_sessions import create_session
from app.bulk_progress import bulk_progress
from test_async_failure_recovery import environment


def test_unscheduled_and_owner(environment):
    _, uid, _, _ = environment
    session = create_session(uid, [1]*1001)
    result = bulk_progress(uid, session['session_id'], 'Python')
    assert result['file_count'] == 1001
    assert result['chunk_count'] == 34
    assert result['counts']['unscheduled'] == 1001
    assert sum(result['counts'].values()) == 1001
    with pytest.raises(LookupError):
        bulk_progress('other-owner', session['session_id'], 'Python')
    with pytest.raises(ValueError):
        bulk_progress(uid, session['session_id'], '')
