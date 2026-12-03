from app.batch_journal import claim_and_reserve, fingerprint_batch, complete_batch
from app.job_queue import stage_job_inputs
from app.saved_resumes import list_saved_resumes, delete_saved_resume
from app.sync_recovery import recover_completed
from app.candidate_folders import list_folder, set_review_category
from test_async_failure_recovery import environment


def test_recovery_respects_deletion(environment, monkeypatch):
    _, uid, _, _ = environment
    monkeypatch.setenv('RESUMEPILOT_ENABLE_POST_COMPLETION', '1')
    monkeypatch.setenv('RESUMEPILOT_ENABLE_SAVED_RESUMES', '1')
    uploads = [('cv.pdf', b'synthetic')]
    claim_and_reserve(uid, 'recover', fingerprint_batch('Python', uploads), 1)
    stage_job_inputs(uid, 'recover', 'Python', uploads)
    complete_batch(uid, 'recover', [{'evidence': []}])
    recover_completed(uid, 'recover')
    set_review_category(uid, 'recover', 0, 'Review First')
    assert delete_saved_resume(uid, list_saved_resumes(uid)[0]['file_id'])
    recover_completed(uid, 'recover')
    assert list_saved_resumes(uid) == []
    assert len(list_folder(uid, 'Review First')['items']) == 1
