from app.deployment_check import production_issues


def configured():
    env = {f'RESUMEPILOT_ENABLE_{flag}': '1' for flag in (
        'OPENAI', 'AI_WORKER', 'WORKER_LOOP', 'BULK_UPLOAD', 'BULK_SCHEDULER',
        'LIBRARY', 'SAVED_RESUMES', 'POST_COMPLETION')}
    env.update(RESUMEPILOT_DATABASE='/private/db.sqlite',
               RESUMEPILOT_TEMP_STORAGE='/private/uploads',
               OPENAI_API_KEY='synthetic-secret', RESUMEPILOT_OPENAI_MODEL='test-model',
               RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT='100')
    return env


def test_production_configuration():
    assert production_issues(configured()) == []
    assert production_issues({})


def test_unsafe_configuration():
    env = configured()
    env.update(RESUMEPILOT_TEST_BYPASS_AUTH='1', RESUMEPILOT_ENABLE_RECOVERY_SWEEP='1',
               RESUMEPILOT_ENABLE_LIBRARY='0', RESUMEPILOT_DATABASE='relative')
    issues = production_issues(env)
    assert len(issues) == 4
    assert 'synthetic-secret' not in str(issues)


def test_budget_boundaries():
    for value in ('', '0', '-1', '100001', '1.5', '９', '9'*100):
        env = configured()
        env['RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT'] = value
        assert len(production_issues(env)) == 1
