import pytest
from app.auth import connection
from app.original_sync import sync_originals
from app.batch_journal import claim_and_reserve, fingerprint_batch, complete_batch
from app.job_queue import stage_job_inputs
from app.saved_resumes import list_saved_resumes, read_saved_resume
from test_async_failure_recovery import environment


def test_archive_and_replay(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES','1')
    uploads = [('cv.pdf',b'synthetic')]
    claim_and_reserve(uid,'archive',fingerprint_batch('Python',uploads),1)
    stage_job_inputs(uid,'archive','Python',uploads)
    complete_batch(uid,'archive', [{'evidence':[]}])
    assert sync_originals(uid,'archive') == 1
    assert sync_originals(uid,'archive') == 0
    items = list_saved_resumes(uid)
    assert len(items) == 1
    assert read_saved_resume(uid,items[0]['file_id']) == uploads[0]
    with pytest.raises(LookupError):
        sync_originals('other-owner','archive')


def test_disabled(monkeypatch):
    monkeypatch.delenv('RESUMEPILOT_ENABLE_SAVED_RESUMES',raising=False)
    with pytest.raises(RuntimeError,match='disabled'):
        sync_originals('u','r')
