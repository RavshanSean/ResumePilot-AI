import hashlib
import hmac
import json
import time
from test_billing import account, create_order, paid_event
from app import credits


def test_signed_webhook_mode_and_replay(account, monkeypatch):
    client, uid, _ = account
    monkeypatch.setenv('RESUMEPILOT_STRIPE_TEST_MODE', '1')
    monkeypatch.setenv('STRIPE_SECRET_KEY', 'sk_test_fake')
    monkeypatch.setenv('STRIPE_WEBHOOK_SECRET', 'whsec_fake')
    create_order(uid)
    def post(event):
        body = json.dumps(event).encode()
        ts = str(int(time.time()))
        sig = hmac.new(b'whsec_fake', ts.encode()+b'.'+body, hashlib.sha256).hexdigest()
        return client.post('/api/billing/webhook', content=body, headers={'Stripe-Signature': f't={ts},v1={sig}'})
    event = paid_event()
    event['livemode'] = True
    assert post(event).status_code == 400
    assert credits.balance(uid) == 5
    event['livemode'] = False
    assert post(event).json()['credits_granted'] is True
    assert post(event).json()['credits_granted'] is False
    assert credits.balance(uid) == 105
    assert client.post('/api/billing/webhook', content=b'x'*262145).status_code == 413
