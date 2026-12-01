import pytest
from app import saved_resumes as saved
from test_async_failure_recovery import environment


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', raising=False)
    with pytest.raises(RuntimeError):
        saved.list_saved_resumes('owner')


def test_owner_persistence_and_deletion(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', '1')
    fid = saved.save_resume(uid, 'cv.pdf', b'example')
    assert saved.read_saved_resume(uid, fid) == ('cv.pdf', b'example')
    assert saved.list_saved_resumes(uid)[0]['file_id'] == fid
    assert saved.list_saved_resumes(uid, after=fid) == []
    assert saved.list_saved_resumes('other') == []
    with pytest.raises(FileNotFoundError):
        saved.read_saved_resume('other', fid)
    assert not saved.delete_saved_resume('other', fid)
    assert saved.delete_saved_resume(uid, fid)
    assert not saved.delete_saved_resume(uid, fid)
    with pytest.raises(FileNotFoundError):
        saved.read_saved_resume(uid, fid)
