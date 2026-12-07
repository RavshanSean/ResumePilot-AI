from app.payment_preflight import payment_issues


def test_missing_configuration():
    assert len(payment_issues({})) == 2


def test_mode_separation():
    env = {'STRIPE_SECRET_KEY': 'sk_test_synthetic', 'STRIPE_WEBHOOK_SECRET': 'whsec_synthetic'}
    assert payment_issues(env) == []
    assert payment_issues(env, live=True)
    env['STRIPE_SECRET_KEY'] = 'sk_live_synthetic'
    assert payment_issues(env)
    assert payment_issues(env, live=True) == []


def test_no_secret_disclosure():
    secret = 'private-synthetic-value'
    assert secret not in str(payment_issues({'STRIPE_SECRET_KEY': secret}))
