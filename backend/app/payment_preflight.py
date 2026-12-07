"""Offline Stripe configuration checks; no network or payment operations."""
import os


def payment_issues(env=None, *, live=False):
    env = os.environ if env is None else env
    issues = []
    prefix = 'sk_live_' if live else 'sk_test_'
    secret = env.get('STRIPE_SECRET_KEY', '')
    if not secret.startswith(prefix) or len(secret) <= len(prefix) or any(c.isspace() for c in secret):
        issues.append('Stripe secret key missing or incompatible with selected mode.')
    webhook = env.get('STRIPE_WEBHOOK_SECRET', '')
    if not webhook.startswith('whsec_') or len(webhook) <= 6 or any(c.isspace() for c in webhook):
        issues.append('Stripe webhook signing secret missing or malformed.')
    return issues


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    issues = payment_issues(live=args.live)
    for issue in issues:
        print(issue)
    print('Offline format checks only; payment readiness is not certified.')
    return int(bool(issues))


if __name__ == '__main__':
    raise SystemExit(main())
