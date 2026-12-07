"""Explicit synthetic provider smoke test; never run on startup."""
import argparse
import os
from app.ai_analysis import analyze_evidence


def smoke(*, confirmed=False, analyze=None):
    if not confirmed:
        raise RuntimeError('Explicit paid-call confirmation required.')
    if os.getenv('RESUMEPILOT_ENABLE_OPENAI') != '1':
        raise RuntimeError('Provider disabled.')
    raw = os.getenv('RESUMEPILOT_DAILY_PROVIDER_CALL_LIMIT', '')
    if not (raw.isascii() and raw.isdecimal() and len(raw) <= 6 and 1 <= int(raw) <= 100000):
        raise RuntimeError('Provider budget unavailable.')
    if not os.getenv('OPENAI_API_KEY') or not os.getenv('RESUMEPILOT_OPENAI_MODEL'):
        raise RuntimeError('Provider configuration missing.')
    analyze = analyze or analyze_evidence
    analyze('Python', 'Synthetic candidate fixture. Experience: Python.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-paid-call', action='store_true')
    args = parser.parse_args()
    try:
        smoke(confirmed=args.confirm_paid_call)
    except Exception:
        print('Provider smoke test failed or disabled. No automatic retry.')
        return 1
    print('Synthetic provider response passed existing validation.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
