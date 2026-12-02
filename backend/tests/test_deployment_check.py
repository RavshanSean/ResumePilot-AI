from app.deployment_check import configuration_issues


def test_missing_paths():
    assert len(configuration_issues({})) == 2


def test_staging_config():
    assert configuration_issues({'RESUMEPILOT_DATABASE': '/private/data/db.sqlite', 'RESUMEPILOT_TEMP_STORAGE': '/private/data/uploads'}) == []


def test_unsafe_flags_and_no_secret_disclosure():
    env = {'RESUMEPILOT_DATABASE': '/data/db.sqlite', 'RESUMEPILOT_TEMP_STORAGE': '/data/uploads', 'RESUMEPILOT_ENABLE_OPENAI': '1', 'RESUMEPILOT_TEST_BYPASS_AUTH': '1', 'OPENAI_API_KEY': 'secret-example'}
    issues = configuration_issues(env)
    assert len(issues) == 2
    assert 'secret-example' not in str(issues)
