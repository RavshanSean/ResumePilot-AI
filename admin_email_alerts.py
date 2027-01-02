"""EmailJS notifications for local operational checks; disabled by default."""
import os, json, time, sqlite3, urllib.request
from pathlib import Path
from admin_alert_worker import check


def reserve(db, alerts, now):
    db.execute('CREATE TABLE IF NOT EXISTS attempts(ts INTEGER)')
    db.execute('CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY, alerts TEXT, sent INTEGER)')
    db.commit()
    db.execute('BEGIN IMMEDIATE')
    db.execute('DELETE FROM attempts WHERE ts<?', (now-31*86400,))
    prior = db.execute('SELECT alerts,sent FROM state WHERE id=1').fetchone()
    current = json.dumps(sorted(alerts))
    count = db.execute('SELECT count(*) FROM attempts').fetchone()[0]
    last = db.execute('SELECT max(ts) FROM attempts').fetchone()[0]
    if count >= 30 or (last is not None and now-last<3600) or (not prior and not alerts) or (prior and prior[0]==current and (not alerts or now-prior[1]<86400)):
        db.commit(); return False
    db.execute('INSERT INTO attempts VALUES(?)',(now,)); db.commit(); return True


def email_payload(alerts):
    payload = {
        k: os.getenv(v)
        for k, v in {
            "service_id": "EMAILJS_SERVICE_ID",
            "template_id": "EMAILJS_TEMPLATE_ID",
            "user_id": "EMAILJS_PUBLIC_KEY",
            "accessToken": "EMAILJS_PRIVATE_KEY",
        }.items()
    }
    account = os.getenv("EMAILJS_ACCOUNT_TEMPLATE_ID")
    operator = os.getenv("RESUMEPILOT_ALERT_OPERATOR_EMAIL", "")
    if not all(payload.values()) or not account or payload["template_id"] == account:
        raise RuntimeError("Fixed operator template required")
    if operator.count("@") != 1 or any(c.isspace() for c in operator):
        raise RuntimeError("Operator email required")

    payload["template_params"] = {
        "customer_email": operator,
        "user_id": "system",
        "category": "Operational alert",
        "subject": "ResumePilot operational alert" if alerts else "ResumePilot recovery",
        "message": "; ".join(alerts) if alerts else "All monitored checks recovered.",
    }
    return payload


def deliver(alerts):
    payload = email_payload(alerts)
    req=urllib.request.Request('https://api.emailjs.com/api/v1.0/email/send',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=15) as response:
        if response.status!=200: raise RuntimeError('Delivery failed')


def main():
    if os.getenv('RESUMEPILOT_ALERT_EMAIL_ENABLED')!='1':
        print('Email alerts disabled',flush=True); return
    email_payload([])
    path=Path(os.environ['RESUMEPILOT_DATABASE'])
    with sqlite3.connect('/alert-state/state.sqlite') as db:
        while True:
            now=int(time.time()); alerts=check(path,now)
            if reserve(db,alerts,now):
                try: deliver(alerts)
                except Exception: print('Email delivery failed; cooldown applies',flush=True)
                else:
                    db.execute('INSERT OR REPLACE INTO state VALUES(1,?,?)',(json.dumps(sorted(alerts)),now)); db.commit()
                    print('Email accepted by provider',flush=True)
            time.sleep(60)

if __name__=='__main__': main()
