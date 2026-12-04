from app import recovery_cli
from test_async_failure_recovery import environment


def test_checkpoint_resume(environment, monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_RECOVERY_SWEEP', '1')
    seen = []
    def page(*, limit, after):
        seen.append(after)
        return {'succeeded': 1, 'failed': 0, 'next_cursor': ['u','r'] if after is None else None}
    monkeypatch.setattr(recovery_cli, 'recover_page', page)
    assert recovery_cli.run_checkpointed(max_pages=1)[0]['more']
    assert not recovery_cli.run_checkpointed(max_pages=1)[0]['more']
    assert seen == [None, ['u','r']]
    recovery_cli.run_checkpointed(max_pages=1)
    assert seen[-1] is None


def test_failed_page_not_skipped(environment, monkeypatch):
    monkeypatch.setenv('RESUMEPILOT_ENABLE_RECOVERY_SWEEP', '1')
    seen = []
    def page(*, limit, after):
        seen.append(after)
        return {'succeeded': 0, 'failed': 1, 'next_cursor': ['u','r']}
    monkeypatch.setattr(recovery_cli, 'recover_page', page)
    for _ in range(2):
        totals, cursor = recovery_cli.run_checkpointed()
        assert totals['failed'] == 1 and totals['more'] and cursor is None
    assert seen == [None, None]
